"""The values a POSIX shell script's variables may hold at each of its commands, read from its syntax tree without
running it (upstream #482).

A variable's value at a command is the set of values of every assignment that reaches it, along every path the script
may take: both branches of an `if`, every arm of a `case` and none, a loop's body run any number of times, and a
function's body where it is called; a path that leaves the script (`exit`) reaches nothing after it. The value is known
only when every assignment that reaches it is: an assignment of text, of other variables whose values are known, or the
value the command that runs the script gives it (`Command.env`). Anything else that may set it (a command
substitution, `read`, `eval`, a `source`d file, an array) leaves it unknown (None), as does a set of more values than
`policy/limits.toml`'s `most_values`. pi-hole's `test/run.sh` sets its container runtime with `if command -v docker
…; then RUNTIME="docker"; elif …; then RUNTIME="podman"; else exit 1; fi`: at `"${RUNTIME}" run`, it is docker or
podman.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from itertools import product

from project_validator import policy_tables
from project_validator.facts.shell_syntax import (
    Arithmetic,
    Assignment,
    Case,
    Compounded,
    For,
    Function,
    Group,
    If,
    Item,
    Loop,
    Pipeline,
    Script,
    Simple,
    Subshell,
    Text,
    Word,
    parse,
)
from project_validator.parsing import Span

MOST_VALUES: int = policy_tables.load("limits")["shell"]["most_values"]
# The arguments the script was run with (`"$@"`), as one value, joined by `ARGUMENT_SEPARATOR`; `shift` and `set`
# change them, and a function has its own.
ARGUMENTS = "@"
ARGUMENT_SEPARATOR = "\x1f"
# How many times a loop's body is followed before what still changes is unknown.
_PASSES = 4
# How many sets of values a function's body is followed with; past them, what it sets is not known.
_CALLS = 4

type Values = frozenset[str] | None
"""What a variable may hold: each value, or None when not all are known."""


@dataclass(slots=True)
class _State:
    """The variables a path has set (those it has not hold what the script was given), and whether something may have
    set any (`eval`, `source`): then the variables it has not set are unknown too."""

    variables: dict[str, Values] = field(default_factory=dict)
    opened: bool = False

    def copy(self) -> _State:
        return _State(dict(self.variables), self.opened)


def _joined_values(first: Values, second: Values) -> Values:
    if first is None or second is None:
        return None
    union = first | second
    return union if len(union) <= MOST_VALUES else None


class _Analysis:
    """One walk of a script's tree, recording the variables' values at each simple command it reaches."""

    def __init__(self, given: Mapping[str, str]) -> None:
        self.given = given
        self.functions: dict[str, Simple | Compounded] = {}
        self.calling: list[str] = []
        # What each function's body left, by the values it was called with, and how many it has been followed with.
        self.called: dict[tuple[str, tuple[object, ...]], _State | None] = {}
        self.followed: dict[str, int] = {}
        self.returned: list[list[_State]] = []
        self.at: dict[Span, _State] = {}

    # values

    def initial(self, state: _State, name: str) -> Values:
        if name in state.variables:
            return state.variables[name]
        if state.opened or name not in self.given:
            return None
        return frozenset({self.given[name]})

    def join(self, first: _State | None, second: _State | None) -> _State | None:
        if first is None or second is None:
            return second if first is None else first
        joined = _State(opened=first.opened or second.opened)
        for name in first.variables.keys() | second.variables.keys():
            joined.variables[name] = _joined_values(self.initial(first, name), self.initial(second, name))
        return joined

    def joined(self, states: Iterable[_State | None]) -> _State | None:
        result: _State | None = None
        for state in states:
            result = self.join(result, state)
        return result

    def value(self, word: Word, state: _State, text: str) -> Values:
        """The values `word` takes: its text with each variable's values put in place; None when it holds anything
        else that is expanded (a command substitution, `$1`, `${X:-y}`, `$((…))`) or a single quote."""
        return self.substituted(word.value, state) if _plain(word, text) else None

    def substituted(self, written: str, state: _State) -> Values:
        pieces = _REFERENCE.split(written)
        if any("$" in piece for piece in pieces[::3]):
            return None
        names = [braced or bare for braced, bare in zip(pieces[1::3], pieces[2::3], strict=True)]
        choices = [self.initial(state, name) for name in names]
        if any(choice is None for choice in choices):
            return None
        results: set[str] = set()
        for chosen in product(*(sorted(choice or ()) for choice in choices)):
            results.add("".join(piece + value for piece, value in zip(pieces[::3], (*chosen, ""), strict=False)))
            if len(results) > MOST_VALUES:
                return None
        return frozenset(results)

    # walking

    def script(self, script: Script, state: _State | None, text: str) -> _State | None:
        for item in script.items:
            state = self.item(item, state, text)
        return state

    def item(self, item: Item, state: _State | None, text: str) -> _State | None:
        """An and-or list: each pipeline after the first may not run."""
        pipelines = item.list.pipelines
        state = self.pipeline(pipelines[0], state, text)
        for pipeline in pipelines[1:]:
            state = self.join(state, self.pipeline(pipeline, state.copy() if state else None, text))
        return state

    def pipeline(self, pipeline: Pipeline, state: _State | None, text: str) -> _State | None:
        """A pipeline of several commands runs each in a subshell of its own, which sets nothing after it."""
        if state is None:
            return None
        commands = [command for command in pipeline.commands if not _empty(command)]
        if len(commands) == 1:
            return self.command(commands[0], state, text)
        for command in commands:
            self.command(command, state.copy(), text)
        return state

    def command(self, command: Simple | Compounded, state: _State, text: str) -> _State | None:
        if isinstance(command, Simple):
            return self.simple(command, state, text)
        inner = command.command
        if isinstance(inner, Subshell):
            self.script(inner.body, state.copy(), text)
            return state
        if isinstance(inner, Group):
            return self.script(inner.body, state, text)
        if isinstance(inner, If):
            return self.branches(inner, state, text)
        if isinstance(inner, (Loop, For)):
            return self.loop(inner, state, text)
        if isinstance(inner, Case):
            arms = [self.script(arm.body, state.copy(), text) for arm in inner.items]
            matched = any(pattern.value == "*" for arm in inner.items for pattern in arm.patterns)
            return self.joined(arms if matched else [state, *arms])
        if isinstance(inner, Function):
            body = inner.body
            self.functions[inner.name] = body if isinstance(body, Simple) else Compounded(body, ())
        elif isinstance(inner, Arithmetic):
            _unknown(state, _arithmetic_names(text[inner.start : inner.end]))
        return state

    def branches(self, command: If, state: _State, text: str) -> _State | None:
        ends: list[_State | None] = []
        current: _State | None = state
        for clause in command.clauses:
            current = self.script(clause.condition, current, text)
            ends.append(self.script(clause.body, current.copy() if current else None, text))
        ends.append(self.script(command.otherwise, current, text) if command.otherwise is not None else current)
        return self.joined(ends)

    def loop(self, command: Loop | For, state: _State, text: str) -> _State | None:
        """A loop's body may run any number of times: what it sets is joined with what held before, until nothing
        changes, or what still changes after `_PASSES` is unknown."""
        current: _State | None = state
        for _ in range(_PASSES):
            entry = current.copy() if current else None
            if isinstance(command, For) and entry is not None:
                entry.variables[command.variable] = None
            if isinstance(command, Loop):
                entry = self.script(command.condition, entry, text)
            after = self.join(current, self.script(command.body, entry, text))
            if after == current:
                return after
            current = after
        if current is not None:
            _unknown(current, list(current.variables))
        return current

    def simple(self, command: Simple, state: _State, text: str) -> _State | None:
        for word in _words(command):
            for substitution in word.substitutions():
                self.script(substitution.script, state.copy(), text)  # a substitution sets nothing after it
            _unknown(state, _ASSIGNING.findall(word.value))
        if not command.words:
            for assignment in command.assignments:
                state.variables[assignment.name] = self.assigned(assignment, state, text)
            return state
        self.at[command.span] = self.joined([self.at.get(command.span), state.copy()]) or state.copy()
        return self.builtin(tuple(word.value for word in command.words), command, state, text)

    def assigned(self, assignment: Assignment, state: _State, text: str) -> Values:
        if assignment.elements is not None or not _plain(assignment.value, text):
            return None
        return self.substituted(assignment.value.value.split("=", 1)[1], state)

    def builtin(self, argv: tuple[str, ...], command: Simple, state: _State, text: str) -> _State | None:
        """What a command does to the variables: a declaration sets them, a reader makes them unknown, `eval` and
        `source` may set any, `exit` ends the path, `return` ends the function's, and a function runs its body."""
        name, words = argv[0], command.words[1:]
        if name in _DECLARES:
            self.declared(words, state, text)
        elif name in _READERS:
            _unknown(state, _read_names(name, argv[1:]))
        elif name in _OPENS:
            state.opened, state.variables = True, {}
        elif name == "shift" or (name == "set" and _sets_arguments(argv[1:])):
            state.variables[ARGUMENTS] = None
        elif name == "exit" or (name == "exec" and len(argv) > 1):
            return None
        elif name == "return" and self.returned:
            self.returned[-1].append(state)
            return None
        elif name in self.functions:
            return self.call(name, state, text)
        return state

    def declared(self, words: tuple[Word, ...], state: _State, text: str) -> None:
        arrays = any(word.value.startswith("-") and set(word.value) & {"a", "A"} for word in words)
        for word in words:
            if word.value.startswith(("-", "+")):
                continue
            target, equals, _value = word.value.partition("=")
            if equals and _NAME.fullmatch(target):
                rest = word.value.split("=", 1)[1]
                state.variables[target] = None if arrays or not _plain(word, text) else self.substituted(rest, state)
            elif arrays and _NAME.fullmatch(target):
                state.variables[target] = None

    def call(self, name: str, state: _State, text: str) -> _State | None:
        """A function's body where it is called, its `local` variables kept to it. A body is followed once for each
        set of values it is called with, for at most `_CALLS` of them; past that, and in a function that calls itself,
        what its body may set is not known."""
        body, key = self.functions[name], (name, _key(state))
        if key in self.called:
            return _copy(self.called[key])
        if name in self.calling or self.followed.get(name, 0) >= _CALLS:
            return _unsettled(state, body, text)
        self.followed[name] = self.followed.get(name, 0) + 1
        before = state.copy()
        state.variables[ARGUMENTS] = None  # the function's own
        self.calling.append(name)
        self.returned.append([])
        ended = self.command(body, state, text)
        returns = self.returned.pop()
        self.calling.pop()
        after = self.joined([ended, *returns])
        if after is not None:
            for local in _locals(body, text):
                after.variables.pop(local, None)
                if local in before.variables:
                    after.variables[local] = before.variables[local]
            after.variables[ARGUMENTS] = self.initial(before, ARGUMENTS)
        self.called[key] = _copy(after)
        return after


def _sets_arguments(words: tuple[str, ...]) -> bool:
    """Whether `set` replaces the arguments: with `--`, or a word that is no option (`set -e` and `set -o pipefail`
    do not)."""
    rest = iter(words)
    for word in rest:
        if word == "--" or not word.startswith(("-", "+")):
            return True
        if word.endswith("o"):
            next(rest, None)  # `-o pipefail`, and a cluster that ends with it (`-euo pipefail`)
    return False


def _key(state: _State) -> tuple[object, ...]:
    return (state.opened, *sorted(state.variables.items(), key=lambda item: item[0]))


def _copy(state: _State | None) -> _State | None:
    return state.copy() if state is not None else None


def _unsettled(state: _State, body: Simple | Compounded, text: str) -> _State:
    """What a function's body may leave, not followed: every variable it assigns is not known, and every one at all
    when it may set any (`eval`, `source`)."""
    start, end = (body.start, body.end) if isinstance(body, Simple) else (body.command.start, body.command.end)
    written = text[start:end]
    if re.search(r"(?:^|[;&|]\s*|\s)(?:eval|source|\.)\s", written):
        return _State(opened=True)
    after = state.copy()
    _unknown(after, assigned(written))
    return after


def _empty(command: Simple | Compounded) -> bool:
    """Whether a command is nothing at all (before a `|` that opens a line)."""
    return isinstance(command, Simple) and not (command.words or command.assignments or command.redirections)


def _plain(word: Word, text: str) -> bool:
    """Whether a word is text and variables only: no command substitution, arithmetic or opaque text, and no single
    quote, inside which a `$` is text."""
    return all(isinstance(part, Text) for part in word.parts) and "'" not in text[word.start : word.end]


def _unknown(state: _State, names: Iterable[str]) -> None:
    for name in names:
        state.variables[name] = None


def _words(command: Simple) -> Iterator[Word]:
    for assignment in command.assignments:
        yield assignment.value
        yield from assignment.elements or ()
    yield from command.words
    yield from (redirection.target for redirection in command.redirections if redirection.target is not None)


def _read_names(name: str, words: tuple[str, ...]) -> list[str]:
    """The variables a reader sets: `read [-r] A B`, `getopts spec NAME`, `mapfile -t NAME`, `printf -v NAME`,
    `unset NAME`, `let x=1`."""
    if name == "let":
        return [found for word in words for found in _arithmetic_names(word)]
    if name == "printf":
        return [words[index + 1] for index, word in enumerate(words[:-1]) if word == "-v"]
    names = [word for word in words if _NAME.fullmatch(word)]
    if name == "getopts":
        return names[1:2]
    return names


def _arithmetic_names(written: str) -> list[str]:
    return [first or second for first, second in _ARITHMETIC.findall(written)]


def _locals(body: Simple | Compounded, text: str) -> list[str]:
    """The variables a function's body declares `local`."""
    start, end = (body.start, body.end) if isinstance(body, Simple) else (body.command.start, body.command.end)
    return [name for line in _LOCAL.findall(text[start:end]) for name in _NAMES.findall(line)]


_NAME = re.compile(r"[A-Za-z_]\w*")
_NAMES = re.compile(r"(?:^|\s)([A-Za-z_]\w*)(?==|\s|$)")
_LOCAL = re.compile(r"\blocal\b((?:[ \t]+[^\s;&|]+)+)")
# `$NAME` and `${NAME}`: what a value is put in place of; any other `$` (`$1`, `${X:-y}`, `$(…)`) is not known.
_REFERENCE = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")
# What sets a variable while a word is expanded: `${X:=default}`, `$((x = 1))`, `$((i++))`.
_ASSIGNING = re.compile(r"\$\{([A-Za-z_]\w*):?=")
_ARITHMETIC = re.compile(r"([A-Za-z_]\w*)\s*(?:(?:[-+*/%&|^]|<<|>>)?=(?!=)|\+\+|--)|(?:\+\+|--)\s*([A-Za-z_]\w*)")
# What sets a shell variable in a script: an assignment (`export NAME=`), a loop (`for NAME in`), `read NAME`.
_ASSIGNED = re.compile(
    r"(?:^|[;&|(\s])(?:(?:export|local|readonly|declare|typeset)\s+(?:-\w+\s+)*)?(\w+)\+?="
    r"|\bfor\s+(\w+)\s+in\b|\bread\s+(?:-\w+\s+)*(\w+)",
    re.MULTILINE,
)


def assigned(script: str) -> frozenset[str]:
    """The variables a script's text may set, as it is written."""
    return frozenset(name for match in _ASSIGNED.finditer(script) for name in match.groups() if name)


_DECLARES = frozenset({"export", "readonly", "local", "declare", "typeset"})
_READERS = frozenset({"read", "getopts", "mapfile", "readarray", "printf", "unset", "let"})
_OPENS = frozenset({"eval", "source", "."})


def values_at(
    script: str,
    given: Mapping[str, str],
    *,
    opaque: re.Pattern[str] | None = None,
    arguments: tuple[str, ...] | None = None,
) -> dict[Span, dict[str, Values]]:
    """For each simple command a path through `script` reaches (by where it is), the values of the variables the script
    sets on the paths to it, and of those it was `given`, and its `arguments` (`ARGUMENTS`) when known; a command no
    path reaches (in a function never called) is left out."""
    analysis = _Analysis(given)
    start = _State()
    if arguments is not None:
        start.variables[ARGUMENTS] = frozenset({ARGUMENT_SEPARATOR.join(arguments)})
    analysis.script(parse(script, opaque=opaque), start, script)
    return {
        span: {name: analysis.initial(state, name) for name in {*state.variables, *given}}
        for span, state in analysis.at.items()
    }


__all__ = ["ARGUMENTS", "ARGUMENT_SEPARATOR", "MOST_VALUES", "Values", "assigned", "values_at"]
