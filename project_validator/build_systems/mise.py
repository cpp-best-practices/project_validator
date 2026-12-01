"""mise: the tasks `mise run <task> [argument ...]` runs, dependencies first (CPM.cmake, upstream #486).

A task is defined in `[tasks]` of mise.toml (or .mise.toml, .config/mise.toml, .config/mise/config.toml or
mise/config.toml, where mise runs): a command, or a table with its `run` (a command, or a list of them), the tasks it
`depends` on (a name, or a list), and the `dir` it runs in (from the configuration's directory). A file task is an
executable script in mise-tasks/ or .mise/tasks/ (`fmt:check` is `mise-tasks/fmt/check`). A task takes the command
line's arguments after its command; one no configuration defines is unknown.
"""

from __future__ import annotations

import posixpath
import tomllib
from collections.abc import Iterator, Mapping

from project_validator.core import Context
from project_validator.facts import Command, Origin, Unknown, resolved
from project_validator.facts.arguments import starts_with
from project_validator.facts.expansion import CommandExpander, Expansion, Launched, Script, found_at, inside, joined
from project_validator.facts.shell import quoted

_CONFIGURATIONS = ("mise.toml", ".mise.toml", ".config/mise.toml", ".config/mise/config.toml", "mise/config.toml")
_FILE_TASKS = ("mise-tasks", ".mise/tasks", "mise/tasks", ".config/mise/tasks")
_WITH_VALUES = frozenset({"-C", "--cd", "-E", "--env", "-j", "--jobs", "--output", "-o", "--timeout"})

type Tasks = Mapping[str, object]


def _tasks(context: Context, path: str | None) -> Tasks:
    """The `[tasks]` of a configuration; empty when it does not parse."""
    if path is None:
        return {}
    try:
        tasks = tomllib.loads(context.project.read_text(path)).get("tasks")
    except tomllib.TOMLDecodeError:
        return {}
    return tasks if isinstance(tasks, Mapping) else {}


def _words(argv: tuple[str, ...]) -> list[str]:
    """The task and its arguments after `mise run` (or `mise r`) and its options."""
    words: list[str] = []
    rest = iter(argv[2:])
    for word in rest:
        if words:
            words.append(word)
        elif word.partition("=")[0] in _WITH_VALUES and "=" not in word:
            next(rest, None)
        elif word == "--" or not word.startswith("-"):
            words.extend(() if word == "--" else (word,))
    return words


def _listed(value: object) -> list[str]:
    entries = [value] if isinstance(value, str) else value if isinstance(value, list) else []
    return [entry for entry in entries if isinstance(entry, str)]


def _run(tasks: Tasks, path: str, name: str, given: list[str], visited: set[str]) -> Iterator[Script]:
    """A task defined in a configuration, after its dependencies, each once."""
    if name in visited or name not in tasks:
        return
    visited.add(name)
    found = tasks[name]
    task: Mapping[str, object] = found if isinstance(found, Mapping) else {"run": found}
    for dependency in _listed(task.get("depends")):
        yield from _run(tasks, path, dependency, [], visited)
    home, directory = posixpath.dirname(path) or None, task.get("dir")
    where = joined(home, directory) if isinstance(directory, str) else home or "."
    origin = Origin(path=path, at=("tasks", name))
    for line in _listed(task.get("run")):
        yield Script(text=" ".join((line, *(quoted(word) for word in given))), origin=origin, directory=where)


def _file_task(context: Context, command: Command, name: str, given: list[str]) -> Launched | None:
    """A file task: the script it names in a task directory."""
    relative = name.replace(":", "/")
    found = found_at(context, command.directory, [f"{directory}/{relative}" for directory in _FILE_TASKS])
    return None if found is None else Launched(argv=(found, *given))


def _mise_run(command: Command, context: Context) -> Iterator[Expansion] | None:
    argv = resolved(command)
    if not starts_with(argv, ("mise", "run"), ("mise", "r")) or not inside(context, command.directory):
        return None
    words = _words(argv)
    if not words:
        return None
    path = found_at(context, command.directory, _CONFIGURATIONS)
    tasks = _tasks(context, path)
    if words[0] in tasks and path is not None:
        return _run(tasks, path, words[0], words[1:], set())
    if (launched := _file_task(context, command, words[0], words[1:])) is not None:
        return iter((launched,))
    reason = "no mise configuration or task directory defines it"
    return iter((Unknown(origin=command.origin, subject=f"the mise task {words[0]}", reason=reason),))


MISE_TASKS = CommandExpander(name="mise tasks", expand=_mise_run)
