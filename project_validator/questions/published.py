"""Files a tool refuses when invalid, and files with a published schema (`policy/published_schemas.toml`): which
entry a path is, and whether a command CI runs validates it. Shared by schema-validation and data-wellformed."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.ecosystems.javascript.analysis import _tsconfig
from project_validator.facts import Command, Facts, resolved
from project_validator.facts.arguments import program

# The programs that read one project file: the one its `-p` or `-b` names, else tsconfig.json where it runs (#755).
PROJECT_READERS = ("tsc", "vue-tsc")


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


def project_files(facts: Facts) -> dict[str, str]:
    """The project file each tsc or vue-tsc run in CI reads, whatever its name, by the program reading it (#946)."""
    read = {}
    for command in facts.of(Command):
        if not command.advisory and (argv := resolved(command)) and program(argv) in PROJECT_READERS:
            read[_tsconfig(command)] = program(argv)
    return read


def _starts(argv: tuple[str, ...], prefix: tuple[str, ...]) -> bool:
    return program(argv) == prefix[0] and all(word in argv[1:] for word in prefix[1:])


def validated(path: str, entry: Entry, ran: Iterable[tuple[str, ...]], read: Mapping[str, str] = {}) -> str:
    """What CI runs that validates `path` (a hook id, a program refusing an invalid file, check-jsonschema naming
    it), or ""; a program that reads one project file validates `path` only when `read` names it."""
    for argv in ran:
        if argv[0] in entry.hooks:
            return argv[0]
        if any(_starts(argv, prefix) for prefix in entry.programs) and (
            program(argv) not in PROJECT_READERS or path in read
        ):
            return program(argv)
        # Naming the file, or a glob matching it (`.github/ISSUE_TEMPLATE/*.yml`).
        if program(argv) == "check-jsonschema" and any(
            path.endswith(word) or fnmatchcase(path, word.removeprefix("./")) for word in argv[1:]
        ):
            return "check-jsonschema"
    return ""


__all__ = ["Entry", "commands", "entries", "entry_for", "project_files", "validated"]
