"""Data files with a published schema (dependabot.yml, CITATION.cff, codecov.yml, ...): CI validates each, with
check-jsonschema or a tool that refuses an invalid file (ground-truth rule 12). Joined to `schema-validation`."""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.core import Context, Placed, Result, Status
from project_validator.facts import Command, resolved
from project_validator.facts.arguments import program
from project_validator.facts.roles import role
from project_validator.facts.structure import CONFIGURATION_DIRECTORIES


@dataclass(frozen=True, slots=True)
class _Entry:
    names: tuple[str, ...]
    hooks: tuple[str, ...]
    programs: tuple[tuple[str, ...], ...]
    builtin: str


def _entries() -> tuple[_Entry, ...]:
    return tuple(
        _Entry(
            tuple(found["names"]),
            tuple(found.get("hooks", ())),
            tuple(tuple(argv) for argv in found.get("programs", ())),
            str(found.get("builtin", "")),
        )
        for found in policy_tables.load("published_schemas")["file"]
    )


def _matches(path: str, names: tuple[str, ...]) -> bool:
    """A name with a folder matches the whole path (globs allowed); a bare name matches any folder's file."""
    base = PurePosixPath(path).name
    return any(fnmatchcase(path, name) if "/" in name else base == name for name in names)


def _starts(argv: tuple[str, ...], prefix: tuple[str, ...]) -> bool:
    if not argv or program(argv) != prefix[0]:
        return False
    return all(word in argv[1:] for word in prefix[1:])


def published(context: Context) -> Placed | None:
    """One place for the project: each published-schema file and whether CI validates it; None when there is none."""
    entries = _entries()
    found = (
        (path, next((entry for entry in entries if _matches(path, entry.names)), None))
        for path in context.project.files(hidden=CONFIGURATION_DIRECTORIES)
        if role(path) not in ("vendored", "test")
    )
    files = [(path, entry) for path, entry in found if entry is not None]
    if not files:
        return None
    commands = [resolved(command) for command in context.facts.of(Command)]
    missing = []
    for path, entry in files:
        validated = any(
            (argv and argv[0] in entry.hooks)
            or any(_starts(argv, prefix) for prefix in entry.programs)
            or (argv and program(argv) == "check-jsonschema" and any(path.endswith(word) for word in argv[1:]))
            for argv in commands
        )
        if not validated:
            missing.append((path, entry))
    count = len(files)
    if not missing:
        result = Result.passed(f"CI validates all {count} file(s) with a published schema")
    else:
        details = [
            f"{path}: check-jsonschema --builtin-schema {entry.builtin} {path}"
            if entry.builtin.startswith("vendor.")
            else f"{path}: validate against {entry.builtin}"
            if entry.builtin.startswith("http")
            else f"{path}: run {entry.builtin}"
            for path, entry in missing
        ]
        status = Result.failed if len(missing) == count else Result.warned
        result = status(
            f"{len(missing)} of {count} file(s) with a published schema are not validated in CI",
            *details,
            "validate them in CI, e.g. with check-jsonschema (or its pre-commit hooks)",
        )
    return Placed(ecosystem="Published schemas", unit=".", result=result)


__all__ = ["published"]
