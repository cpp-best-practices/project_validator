"""The tests policy: the project has tests, and CI runs them."""

from __future__ import annotations

from project_validator.core import Result
from project_validator.facts.roles import fixture_directory
from project_validator.facts.testing import RUNS
from project_validator.policy import both, either, unknown
from project_validator.policy import files as listed
from project_validator.questions import Answer
from project_validator.questions.tooling import ToolAnswer


def _suggested_kinds(answer: ToolAnswer) -> list[str]:
    """The kinds of tests the language's runners run, not the runners' descriptions: two runners of the same kinds say
    them once. A runner never suggested (the tests of another language's compiled code: pg_regress for an extension's
    C) names none."""
    suggested = (tool for tool in answer.known if any(tool.can.values()))
    return list(dict.fromkeys(kind for tool in suggested for kind in (tool.kinds or (tool.describe,)) if kind))


def judge_tests(answer: ToolAnswer, *, allow_unknown: bool) -> Result:
    """Tests must exist (as each language's runners define them) and CI must run them; tests CI never runs warn. An
    unknown answer is an error unless `allow_unknown`. Fixtures (examples' and test data's files no CI test run runs)
    are said, never counted."""
    if answer.answer is Answer.IMPOSSIBLE:
        return Result.skipped(f"no known test runner runs {answer.language}")
    files = answer.definitions()
    if not files and answer.unknown_definitions and not allow_unknown:
        return unknown("whether there are tests", answer.unknown_definitions)
    result = _found(answer, files, allow_unknown=allow_unknown) if files else _none_found(answer)
    said = f"fixtures, not tests (no CI test run runs them): {listed(answer.fixtures)}"
    return result.with_details(said) if answer.fixtures else result


def _none_found(answer: ToolAnswer) -> Result:
    """No file defines tests: a unit that holds no code of its own, or that is itself an example or test data with
    only fixtures, has none to run; any other fails."""
    if not answer.holds_code:
        return Result.skipped("holds no code to test")
    if answer.fixtures and fixture_directory(answer.unit, directory=True) is not None:
        return Result.skipped("its tests are fixtures, which no CI test run runs")
    kinds = _suggested_kinds(answer)
    refused = f"; not counted: {'; '.join(answer.placeholders)}" if answer.placeholders else ""
    return Result.failed(f"no tests found ({either(kinds)}){refused}" if kinds else f"no tests found{refused}")


def _found(answer: ToolAnswer, files: tuple[str, ...], *, allow_unknown: bool) -> Result:
    through = f" through {', '.join(answer.through)}" if answer.through else ""
    found = f"{_kinds(answer) or 'tests'}{through}: {len(files)} file(s){_lent(answer)}"
    if answer.answer is Answer.YES:
        return Result.passed(f"{found}, run by {both(answer.providing())}")
    if answer.answer is Answer.UNKNOWN and not allow_unknown:
        return unknown("whether CI runs the tests", answer.unknowns)
    return Result.warned(f"{found}, but no CI configuration runs {either(answer.how(RUNS))}")


def _lent(answer: ToolAnswer) -> str:
    """Whose the files are, when units of tests lend them all (tokio's benches have none of their own)."""
    return f" in {', '.join(answer.lent_by)}" if answer.lent_by else ""


def _kinds(answer: ToolAnswer) -> str:
    """What the files found are, as the runners that define tests by them say (`busted specs (spec/**/*_spec.lua)`,
    the mkdocs site's configuration)."""
    defining = {name for name, paths in answer.defined if paths}
    kinds = (kind for tool in answer.known if tool.name in defining for kind in (tool.kinds or (tool.describe,)))
    return both(dict.fromkeys(kind for kind in kinds if kind))


__all__ = ["judge_tests"]
