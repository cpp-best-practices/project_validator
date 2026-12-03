"""The wellformed policy: every data file of the product (its docs' and tooling's too) parses; a test suite's
malformed data and files too large to read are reported, not judged."""

from __future__ import annotations

from collections.abc import Iterator, Mapping

from project_validator.core import Detail, Result, reworded
from project_validator.policy import files
from project_validator.questions.wellformed import WellformedAnswer


def _files(count: int, format_: str) -> str:
    return f"{count} {format_} file{'s' * (count != 1)}"


def _unread(unread: Mapping[str, str], format_: str) -> Iterator[str]:
    """Why files were not parsed: a file alone is named, the files that share a reason (a chart's templates) are
    counted."""
    by_reason: dict[str, list[str]] = {}
    for path, why in unread.items():
        by_reason.setdefault(why, []).append(path)
    for why, paths in by_reason.items():
        if len(paths) == 1:
            yield Detail(f"{paths[0]}: not parsed, {why}", file=paths[0])
        else:
            yield f"{_files(len(paths), format_)} not parsed, {why}"


def judge_wellformed(answer: WellformedAnswer, *, allow_unknown: bool) -> Result:
    """Every judged file must parse. Nothing is unknown here (the validator reads the files itself), so
    `allow_unknown` changes nothing."""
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
    return Result.passed(f"{_files(count, answer.language)} parse{'s' * (count == 1)}", *noted)


__all__ = ["judge_wellformed"]
