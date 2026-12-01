"""The tests question: for each language, in each unit of the project that has it, are there tests, and does CI run
them? The files of examples and test data are fixtures, not tests, unless CI runs a test runner where they are; a unit
that takes all its code from elsewhere holds no code to test (upstream #482)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from project_validator.facts import Facts
from project_validator.facts.roles import fixture_directory
from project_validator.facts.structure import CodeElsewhere
from project_validator.facts.testing import RUNS, TEST
from project_validator.facts.tools import ToolRun, within
from project_validator.questions import EVERY_KIND, Question, runs_of
from project_validator.questions.tooling import LanguageToolAnswers, ToolAnswer, aspect_answers, lending_units

_answers = aspect_answers(TEST, RUNS)


def _ran_in(path: str, directory: str, runs: Iterable[ToolRun]) -> bool:
    """Whether a test run is in `directory` (of examples or test data) and reaches `path`: run there (`cd
    examples/app && cabal test`), or given a path there (`latexmk -cd examples/cv.tex`)."""
    return any(within(found, directory) and within(path, found) for run in runs for found in (*run.scope, *run.paths))


def _fixtures(answer: ToolAnswer, facts: Facts) -> tuple[str, ...]:
    """The files that define tests for the answer but are examples' or test data's that no CI test run runs."""
    runs = runs_of(TEST, answer.language, answer.unit, facts, auxiliary=answer.auxiliary)
    return tuple(
        path
        for path in answer.definitions()
        if (directory := fixture_directory(path)) is not None and not _ran_in(path, directory, runs)
    )


def _of_tests(answer: ToolAnswer, facts: Facts, elsewhere: frozenset[str]) -> ToolAnswer:
    """`answer`, with its fixtures kept out of the files that define tests (and lend them), and whether its unit holds
    code of its own to test."""
    fixtures = frozenset(_fixtures(answer, facts))
    kept = ((name, tuple(path for path in paths if path not in fixtures)) for name, paths in answer.defined)
    defined = tuple((name, paths) for name, paths in kept if paths)
    return replace(
        answer,
        defined=defined,
        lent_by=lending_units(defined, facts, answer.unit),
        fixtures=tuple(sorted(fixtures)),
        holds_code=answer.unit not in elsewhere,
    )


def tests(language: str, facts: Facts) -> LanguageToolAnswers:
    """For `language`: whether there are tests in each unit that has it, and whether CI runs them."""
    found = _answers(language, facts)
    elsewhere = frozenset(fact.directory for fact in facts.of(CodeElsewhere))
    return replace(found, units=tuple(_of_tests(answer, facts, elsewhere) for answer in found.units))


TESTS_QUESTION = Question(
    name="tests",
    description="Are there tests of each language in each unit, and does CI run them?",
    answer=tests,
    kinds=EVERY_KIND,
)

__all__ = ["TESTS_QUESTION", "tests"]
