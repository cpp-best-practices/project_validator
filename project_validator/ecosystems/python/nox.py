"""nox: the commands `nox -s <sessions>` runs, from the sessions of noxfile.py (upstream #486).

noxfile.py is Python, read with the standard library's parser and never run. A session is a function decorated with
`@nox.session` (or `session` imported from nox), named by the function or the decorator's `name=`; one with several
Pythons is also each `<name>-<python>`. It runs the commands of its `session.run(...)` and `session.run_always(...)`
calls, and those of the noxfile's functions it calls in turn. An argument that is not a string is written as a
variable (`$SOURCES`), and `*session.posargs` adds nothing; a program that is not a string is unknown. `nox` with no
`-s` runs `nox.options.sessions`, or every session.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass, field

from project_validator.core import Context
from project_validator.facts import Command, Origin, Unknown, resolved
from project_validator.facts.arguments import program
from project_validator.facts.expansion import CommandExpander, Expansion, Invocation, found_at
from project_validator.parsing import Span

NOXFILE = "noxfile.py"
_RUNS = frozenset({"run", "run_always"})
_SESSION_OPTIONS = frozenset({"-s", "-e", "--session", "--sessions"})
_UNREAD_OPTIONS = frozenset({"-k", "--keywords", "-t", "--tags"})
# antsibull-nox's configuration, whose sessions the Ansible profile reads.
_ANTSIBULL_NOX = "antsibull-nox.toml"
# Options that list or explain rather than run a session.
_LISTING = frozenset({"-l", "--list", "--list-sessions", "--json", "--help", "-h", "--version"})


@dataclass(slots=True)
class _Noxfile:
    path: str
    # Each session's name and its function; each module-level function by name.
    sessions: dict[str, ast.FunctionDef] = field(default_factory=dict)
    functions: dict[str, ast.FunctionDef] = field(default_factory=dict)
    default: list[str] | None = None


def _is_session(decorator: ast.expr) -> bool:
    target = decorator.func if isinstance(decorator, ast.Call) else decorator
    return (isinstance(target, ast.Attribute) and target.attr == "session") or (
        isinstance(target, ast.Name) and target.id in {"session", "nox_session"}
    )


def _session_name(function: ast.FunctionDef, decorator: ast.expr) -> str:
    keywords = decorator.keywords if isinstance(decorator, ast.Call) else []
    named = next((keyword.value for keyword in keywords if keyword.arg == "name"), None)
    return named.value if isinstance(named, ast.Constant) and isinstance(named.value, str) else function.name


def _default_sessions(statement: ast.stmt) -> list[str] | None:
    """`nox.options.sessions = ["lint"]`: the sessions nox runs when not told which."""
    if not isinstance(statement, ast.Assign) or ast.unparse(statement.targets[0]) != "nox.options.sessions":
        return None
    value = statement.value
    if not isinstance(value, (ast.List, ast.Tuple)):
        return None
    return [
        element.value for element in value.elts if isinstance(element, ast.Constant) and isinstance(element.value, str)
    ]


def _read(path: str, text: str) -> _Noxfile:
    noxfile = _Noxfile(path)
    for statement in ast.parse(text).body:
        if isinstance(statement, ast.FunctionDef):
            noxfile.functions[statement.name] = statement
            decorator = next((found for found in statement.decorator_list if _is_session(found)), None)
            if decorator is not None:
                noxfile.sessions[_session_name(statement, decorator)] = statement
        elif (default := _default_sessions(statement)) is not None:
            noxfile.default = default
    return noxfile


def _word(node: ast.expr) -> str | None:
    """An argument as a word: a string, `$name` for any other value, None for `*session.posargs`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Starred) and ast.unparse(node.value).endswith("posargs"):
        return None
    return f"${ast.unparse(node.value if isinstance(node, ast.Starred) else node)}"


def _call(noxfile: _Noxfile, name: str, call: ast.Call) -> Expansion | None:
    """What a call in a session runs: a command, or that its program is unknown; None for any other call."""
    if not (isinstance(call.func, ast.Attribute) and call.func.attr in _RUNS and call.args):
        return None
    origin = Origin(
        path=noxfile.path,
        at=(name,),
        span=Span(call.lineno, call.col_offset + 1, call.end_lineno, (call.end_col_offset or 0) + 1),
    )
    first = call.args[0]
    if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
        reason = f"its program is not a string the {NOXFILE} writes"
        return Unknown(origin=origin, subject=f"the nox session {name}'s command", reason=reason, hides="commands")
    argv = tuple(word for node in call.args if (word := _word(node)) is not None)
    return Invocation(argv=argv, line=ast.unparse(call), origin=origin)


def _commands(noxfile: _Noxfile, name: str, function: ast.FunctionDef, seen: set[str]) -> Iterator[Expansion]:
    """The commands a session's function runs, and those of the noxfile's functions it calls, each once."""
    seen.add(function.name)
    for node in ast.walk(function):
        if not isinstance(node, ast.Call):
            continue
        if (found := _call(noxfile, name, node)) is not None:
            yield found
        elif (
            isinstance(node.func, ast.Name)
            and (called := noxfile.functions.get(node.func.id))
            and called.name not in seen
        ):
            yield from _commands(noxfile, name, called, seen)


def _chosen(noxfile: _Noxfile, wanted: str) -> str | None:
    """The session a name chooses: its own, or one of its Pythons' (`tests-3.12`) or parameters' (`tests(a=1)`)."""
    return next(
        (name for name in noxfile.sessions if wanted == name or wanted.startswith((f"{name}-", f"{name}("))), None
    )


def _session_names(argv: tuple[str, ...]) -> list[str] | None:
    """The sessions `-s`/`--session` name (each option takes the words after it), or None when none does."""
    names: list[str] | None = None
    taking = False
    for word in argv[1:]:
        option, equals, value = word.partition("=")
        if option in _SESSION_OPTIONS:
            names = [*(names or []), *([value] if equals else [])]
            taking = not equals
        elif word.startswith("-"):
            taking = False
        elif taking and names is not None:
            names.append(word)
    return names


def _unknown(command: Command, reason: str) -> Iterator[Expansion]:
    return iter((Unknown(origin=command.origin, subject="the nox sessions", reason=reason, hides="commands"),))


def _sessions(noxfile: _Noxfile, names: list[str], command: Command) -> Iterator[Expansion]:
    for wanted in dict.fromkeys(names):
        if (name := _chosen(noxfile, wanted)) is None:
            reason = f"{NOXFILE} defines none"
            yield Unknown(origin=command.origin, subject=f"the nox session {wanted}", reason=reason, hides="commands")
        else:
            yield from _commands(noxfile, name, noxfile.sessions[name], set())


def _nox(command: Command, context: Context) -> Iterator[Expansion] | None:
    """`nox -s lint tests-3.12`, `nox --session=lint`, or `nox` (its default sessions, or all of them)."""
    argv = resolved(command)
    if program(argv) != "nox":
        return None
    if any(word in _LISTING for word in argv):
        return iter(())
    if any(word.partition("=")[0] in _UNREAD_OPTIONS for word in argv):
        return _unknown(command, "the sessions -k or -t chooses are not read")
    antsibull = found_at(context, command.directory, (_ANTSIBULL_NOX,)) is not None
    if (path := found_at(context, command.directory, (NOXFILE,))) is None:
        return None if antsibull else _unknown(command, f"no {NOXFILE} is found")
    text = context.project.read_text(path)
    try:
        noxfile = _read(path, text)
    except SyntaxError as error:
        return _unknown(command, f"{NOXFILE} does not parse: {error.msg} (line {error.lineno})")
    if not noxfile.sessions and antsibull:
        return None  # antsibull-nox's sessions, which its own configuration defines (see the Ansible profile)
    names = _session_names(argv) or noxfile.default or list(noxfile.sessions)
    return _sessions(noxfile, names, command)


NOX = CommandExpander(name="nox sessions", expand=_nox)

__all__ = ["NOX", "NOXFILE"]
