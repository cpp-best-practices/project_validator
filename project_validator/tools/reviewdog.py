"""The reviewdog actions (`reviewdog/action-eslint`, `reviewdog/action-golangci-lint`, …, upstream #564): each runs
one linter, as the policy table `reviewdog.toml` says, and only reports what it finds unless its inputs make it fail
(`fail_level`, or the older `fail_on_error`)."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import Any

from project_validator import policy_tables
from project_validator.facts.expansion import Action
from project_validator.facts.shell import split_words

_TABLE = policy_tables.load("reviewdog")
_LEVELS: list[str] = _TABLE["levels"]["order"]
# The actions' own defaults: every action listed reports at `error`, and fails on nothing.
_LEVEL = "error"
_NONE = "none"


def _runs(entry: Mapping[str, Any]) -> Callable[[Mapping[str, str]], Iterator[tuple[str, ...]]]:
    """The `runs` of an action the table describes by `entry`."""
    command = tuple(str(word) for word in entry["command"])
    inputs = tuple((str(name), str(default)) for name, default in entry.get("inputs", ()))
    workdir = str(entry.get("workdir", ""))

    def runs(given: Mapping[str, str]) -> Iterator[tuple[str, ...]]:
        """The linter's command, after a `cd` into the directory the action runs in, when one is given."""
        if workdir and (directory := given.get(workdir, ".").strip()) not in ("", "."):
            yield ("cd", directory)
        added = (split_words(given.get(name, default)) for name, default in inputs)
        yield (*command, *(word for words in added for word in words))

    return runs


def advisory(given: Mapping[str, str]) -> str:
    """Why the action's linter cannot fail the pipeline, else "": its `fail_level` is none (the default) and its
    `fail_on_error` false, or its `fail_level` is above the `level` it reports findings at."""
    fail_level = given.get("fail_level", _NONE).strip().lower() or _NONE
    level = given.get("level", _LEVEL).strip().lower() or _LEVEL
    if fail_level == _NONE:
        if given.get("fail_on_error", "false").strip().lower() == "true":
            return ""
        return "reviewdog only reports: its fail_level is none (the default) and fail_on_error is false"
    if fail_level in _LEVELS and level in _LEVELS and _LEVELS.index(level) < _LEVELS.index(fail_level):
        return f"reviewdog reports at level {level}, below its fail_level {fail_level}, so nothing fails"
    return ""


REVIEWDOG_ACTIONS = tuple(
    Action(name=f"reviewdog/action-{name}", runs=_runs(entry), advisory=advisory)
    for name, entry in _TABLE["actions"].items()
)

__all__ = ["REVIEWDOG_ACTIONS", "advisory"]
