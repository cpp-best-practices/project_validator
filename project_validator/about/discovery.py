"""You could also use (ground-truth rule 13): tools for practices no check asks for that CI runs none of, from
`policy/could_also_use.toml`. Shown to help a developer learn what exists; nothing here affects the score."""

from __future__ import annotations

from collections.abc import Iterator
from fnmatch import fnmatchcase

from project_validator import policy_tables
from project_validator.about.detail import Detail
from project_validator.facts import Command, Facts, resolved
from project_validator.facts.arguments import program
from project_validator.facts.structure import SourceFile


def _ran(facts: Facts) -> set[str]:
    """Each program CI runs, and each pre-commit hook id (a hook's argv is its id)."""
    found: set[str] = set()
    for command in facts.of(Command):
        if command.advisory:
            continue  # only on developers' machines, or unable to fail CI: still worth suggesting
        argv = resolved(command)
        if argv:
            found |= {argv[0], program(argv)}
    return found


def discovery(facts: Facts) -> Iterator[Detail]:
    """One detail per practice whose files the project has and whose tools CI runs none of."""
    ran, paths = _ran(facts), [source.path for source in facts.of(SourceFile)]
    if not paths:
        return  # nothing to apply them to
    for entry in policy_tables.load("could_also_use")["tool"]:
        if set(entry["tools"]) & ran:
            continue
        when = entry.get("when", [])
        if when and not any(fnmatchcase(path, glob) for path in paths for glob in when):
            continue
        text = f"{entry['how']}: {entry['why']}"
        yield Detail(group="You could also use", subject=entry["practice"], text=text, data={"how": entry["how"]})


__all__ = ["discovery"]
