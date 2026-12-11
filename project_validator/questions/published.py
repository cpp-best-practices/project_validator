"""Files a tool refuses when invalid, and files with a published schema (`policy/published_schemas.toml`): which
entry a path is, and whether a command CI runs validates it. Shared by schema-validation and data-wellformed."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.facts import Command, Facts, resolved
from project_validator.facts.arguments import program


@dataclass(frozen=True, slots=True)
class Entry:
    names: tuple[str, ...]
    hooks: tuple[str, ...]
    programs: tuple[tuple[str, ...], ...]
    builtin: str


def entries() -> tuple[Entry, ...]:
    return tuple(
        Entry(
            tuple(found["names"]),
            tuple(found.get("hooks", ())),
            tuple(tuple(argv) for argv in found.get("programs", ())),
            str(found.get("builtin", "")),
        )
        for found in policy_tables.load("published_schemas")["file"]
    )


def entry_for(path: str, known: Iterable[Entry]) -> Entry | None:
    """The first entry naming `path`: a name with a folder matches the whole path (globs allowed), a bare name any
    folder's file."""
    base = PurePosixPath(path).name
    return next(
        (entry for entry in known if any(fnmatchcase(path, n) if "/" in n else base == n for n in entry.names)), None
    )


def commands(facts: Facts) -> tuple[tuple[str, ...], ...]:
    """What CI runs that can fail it: local and advisory commands validate nothing in CI."""
    return tuple(argv for argv in (resolved(c) for c in facts.of(Command) if not c.advisory) if argv)


def _starts(argv: tuple[str, ...], prefix: tuple[str, ...]) -> bool:
    return program(argv) == prefix[0] and all(word in argv[1:] for word in prefix[1:])


def validated(path: str, entry: Entry, ran: Iterable[tuple[str, ...]]) -> str:
    """What CI runs that validates `path` (a hook id, a program refusing an invalid file, check-jsonschema naming
    it), or ""."""
    for argv in ran:
        if argv[0] in entry.hooks:
            return argv[0]
        if any(_starts(argv, prefix) for prefix in entry.programs):
            return program(argv)
        # Naming the file, or a glob matching it (`.github/ISSUE_TEMPLATE/*.yml`).
        if program(argv) == "check-jsonschema" and any(
            path.endswith(word) or fnmatchcase(path, word.removeprefix("./")) for word in argv[1:]
        ):
            return "check-jsonschema"
    return ""


__all__ = ["Entry", "commands", "entries", "entry_for", "validated"]
