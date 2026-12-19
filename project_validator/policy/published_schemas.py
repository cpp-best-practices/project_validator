"""Data files with a published schema (dependabot.yml, CITATION.cff, codecov.yml, ...): CI validates each, with
check-jsonschema or a tool that refuses an invalid file (ground-truth rule 12). Joined to `schema-validation`."""

from __future__ import annotations

from dataclasses import replace

from project_validator.core import Context, Placed, Result
from project_validator.facts.roles import role
from project_validator.facts.structure import CONFIGURATION_DIRECTORIES
from project_validator.questions.published import Entry, commands, entries, entry_for, project_files, validated
from project_validator.words import every, share


def published(context: Context) -> Placed | None:
    """One place for the project: each published-schema file and whether CI validates it; None when there is none."""
    known = entries()
    found = (
        (path, entry_for(path, known))
        for path in context.project.files(hidden=CONFIGURATION_DIRECTORIES)
        if role(path) not in ("vendored", "test")
    )
    files = [(path, entry) for path, entry in found if entry is not None and entry.builtin]
    if not files:
        return None
    ran = commands(context.facts)
    read = project_files(context.facts)
    missing = [(path, entry) for path, entry in files if not validated(path, entry, ran, read)]
    count = len(files)
    if not missing:
        return Placed(
            ecosystem="Published schemas",
            unit=".",
            result=Result.passed(f"CI validates {every(count, 'file')} with a published schema"),
        )
    return Placed(ecosystem="Published schemas", unit=".", result=_unvalidated(missing, count))


def _unvalidated(missing: list[tuple[str, Entry]], count: int) -> Result:
    """The failure for files with a published schema CI does not validate, keeping the validated share."""
    # A file left unvalidated fails, as code no run reaches does; the slot keeps the validated share (ground-truth
    # rule, 2026-12-08).
    result = Result.failed(
        f"{share(len(missing), count, 'file')} with a published schema {'is' if len(missing) == 1 else 'are'} not "
        "validated in CI",
        *(_validate(path, entry) for path, entry in missing),
        "validate them in CI, e.g. with check-jsonschema (or its pre-commit hooks)",
    )
    return replace(result, floor=(count - len(missing)) / count)


def _validate(path: str, entry: Entry) -> str:
    """How to validate `path` against its published schema."""
    if entry.builtin.startswith("vendor."):
        return f"{path}: check-jsonschema --builtin-schema {entry.builtin} {path}"
    if entry.builtin.startswith("http"):
        return f"{path}: validate against {entry.builtin}"
    return f"{path}: run {entry.builtin}"


__all__ = ["published"]
