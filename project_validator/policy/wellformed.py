"""Wellformed policy: every data file (docs' and tooling's too) parses.

Malformed test data and files too large to read are reported, not judged.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping

from project_validator.core import Detail, Result, reworded
from project_validator.policy import files
from project_validator.questions.wellformed import WellformedAnswer


def _files(count: int, format_: str) -> str:
    return f"{count} {format_} file{'s' * (count != 1)}"


def _unread(unread: Mapping[str, str], format_: str) -> Iterator[str]:
    """Why files were not parsed: named when alone, counted when several share a reason."""
    by_reason: dict[str, list[str]] = {}
    for path, why in unread.items():
        by_reason.setdefault(why, []).append(path)
    for why, paths in by_reason.items():
        if len(paths) == 1:
            yield Detail(f"{paths[0]}: not parsed, {why}", file=paths[0])
        else:
            yield f"{_files(len(paths), format_)} not parsed, {why}"


def judge_wellformed(answer: WellformedAnswer, *, allow_unknown: bool) -> Result:
    """Every judged file must parse; never unknown, since the files are read here."""
    noted = (
        *(reworded(f"test data, not judged: {problem}", problem) for problem in answer.test_problems),
        *_unread(answer.unread, answer.language),
    )
    if answer.problems:
        count = len(answer.problems)
        verb = "does" if count == 1 else "do"
        broken = dict.fromkeys(problem.split(":")[0] for problem in answer.problems)
        fix = f"fix {files(broken)} so that {'it parses' if len(broken) == 1 else 'they parse'}"
        return Result.failed(f"{_files(count, answer.language)} {verb} not parse", *answer.problems, *noted, fix)
    if not answer.parsed and answer.test_data:
        return Result.passed(f"{_files(len(answer.test_data), answer.language)} of test data, not judged", *noted)
    if not answer.parsed and answer.unread:
        return Result.passed(f"{_files(len(answer.unread), answer.language)} not parsed", *noted)
    if not answer.parsed:
        return Result.passed(f"no {answer.language} file to parse", *noted)
    count = len(answer.parsed)
    parsed = f"{_files(count, answer.language)} parse{'s' * (count == 1)}"
    if answer.language not in _HINTS:  # other formats (images, INI) have no checker asked here
        return Result.passed(parsed, *noted)
    if answer.checked_by:
        return Result.passed(f"{parsed}, and CI checks them with {', '.join(answer.checked_by)}", *noted)
    readers = sorted(set(answer.read_by.values()))
    unchecked = [path for path in answer.parsed if path not in answer.read_by]
    if not unchecked:
        return Result.passed(f"{parsed}, and CI reads them with {', '.join(readers)}", *noted)
    # Rule 12: parsing here is a snapshot; nothing stops the next commit from breaking a file.
    hint = _HINTS.get(answer.language, "parse these files in CI")
    read = f" ({len(answer.read_by)} more are read by {', '.join(readers)})" if readers else ""
    return Result.warned(
        f"{_files(len(unchecked), answer.language)} parse{'s' * (len(unchecked) == 1)} today, but nothing in CI "
        f"checks {'it' if len(unchecked) == 1 else 'them'}{read}",
        *(Detail(path, file=path) for path in unchecked[:_LISTED]),
        *([f"and {len(unchecked) - _LISTED} more"] if len(unchecked) > _LISTED else []),
        *noted,
        hint,
    )


_LISTED = 5


_HINTS = {
    "JSON": "check them in CI: the check-json pre-commit hook, check-jsonschema or prettier --check",
    "YAML": "check them in CI: the check-yaml pre-commit hook, yamllint or check-jsonschema",
    "TOML": "check them in CI: the check-toml pre-commit hook or taplo check",
    "XML": "check them in CI: the check-xml pre-commit hook or xmllint --noout",
}


__all__ = ["judge_wellformed"]
