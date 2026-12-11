"""mise: the tasks `mise run <task> [argument ...]` runs, dependencies first (CPM.cmake, upstream #486).

A task in mise.toml's `[tasks]` is a command, or a table with `run` (one or more commands), `depends` and `dir`
(relative to the configuration). A file task is a script in mise-tasks/ or .mise/tasks/ (`fmt:check` is
`mise-tasks/fmt/check`). Arguments after the task name are appended to its commands; an undefined task is unknown.
"""

from __future__ import annotations

import posixpath
from collections.abc import Iterator, Mapping

from project_validator.core import Context
from project_validator.facts import Command, Origin, Unknown, resolved
from project_validator.facts.arguments import starts_with
from project_validator.facts.expansion import CommandExpander, Expansion, Launched, Script, found_at, inside, joined
from project_validator.facts.manifests import Unreadable, read_toml, table_at
from project_validator.facts.shell import quoted

_CONFIGURATIONS = ("mise.toml", ".mise.toml", ".config/mise.toml", ".config/mise/config.toml", "mise/config.toml")
_FILE_TASKS = ("mise-tasks", ".mise/tasks", "mise/tasks", ".config/mise/tasks")
_WITH_VALUES = frozenset({"-C", "--cd", "-E", "--env", "-j", "--jobs", "--output", "-o", "--timeout"})

type Tasks = Mapping[str, object]


def _tasks(context: Context, path: str | None) -> Tasks | Unreadable:
    """The `[tasks]` of a configuration."""
    if path is None:
        return {}
    document = read_toml(context.project.read_text(path))
    return document if isinstance(document, Unreadable) else table_at(document, "tasks")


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
    if isinstance(tasks, Unreadable):
        return iter((tasks.unknown(str(path), f"the mise task {words[0]}"),))
    if words[0] in tasks and path is not None:
        return _run(tasks, path, words[0], words[1:], set())
    if (launched := _file_task(context, command, words[0], words[1:])) is not None:
        return iter((launched,))
    reason = "no mise configuration or task directory defines it"
    return iter((Unknown(origin=command.origin, subject=f"the mise task {words[0]}", reason=reason),))


MISE_TASKS = CommandExpander(name="mise tasks", expand=_mise_run)
