"""Data files with a published schema (dependabot.yml, CITATION.cff, codecov.yml, ...): CI validates each, with
check-jsonschema or a tool that refuses an invalid file (ground-truth rule 12). Joined to `schema-validation`."""

from __future__ import annotations

from project_validator.core import Context, Placed, Result
from project_validator.facts.roles import role
from project_validator.facts.structure import CONFIGURATION_DIRECTORIES
from project_validator.questions.published import commands, entries, entry_for, validated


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
    missing = [(path, entry) for path, entry in files if not validated(path, entry, ran)]
    count = len(files)
    if not missing:
        return Placed(
            ecosystem="Published schemas", unit=".", result=Result.passed(f"CI validates all {count} file(s) with a published schema")
        )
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
