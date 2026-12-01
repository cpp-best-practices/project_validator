"""The tests question: for each language, in each unit of the project that has it, are there tests, and does CI run
them? The files of examples and test data are fixtures, not tests, unless CI runs a test runner where they are; a unit
that takes all its code from elsewhere holds no code to test (upstream #482)."""

from __future__ import annotations

import posixpath
from collections.abc import Iterable
from dataclasses import replace

from project_validator.facts import Facts
from project_validator.facts.roles import fixture_directory
from project_validator.facts.structure import CodeElsewhere, Unit
from project_validator.facts.testing import RUNS, TEST, TestedThrough
from project_validator.facts.tools import ToolRun, owner, within
from project_validator.questions import EVERY_KIND, Answer, Question, runs_of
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


def _verdict(answers: Iterable[ToolAnswer]) -> Answer:
    verdicts = {answer.answer for answer in answers}
    return next((verdict for verdict in (Answer.YES, Answer.UNKNOWN) if verdict in verdicts), Answer.NO)


def _bound(answer: ToolAnswer, facts: Facts, units: tuple[str, ...]) -> list[TestedThrough]:
    """The native modules of the answer's language that its unit builds, with the tests that import each."""
    found = facts.where(TestedThrough, language=answer.language)
    return [module for module in found if owner(posixpath.dirname(module.origin.path) or ".", units) == answer.unit]


def _hosts(bound: list[TestedThrough], facts: Facts, units: tuple[str, ...]) -> list[ToolAnswer]:
    """The tests answers of the host languages, in the units that hold the tests that import the modules."""
    tests = {path for module in bound for path in module.tests}
    owners = {owner(posixpath.dirname(path) or ".", units) for path in tests}
    languages = sorted({module.host for module in bound if module.tests})
    return [host for language in languages for host in _answers(language, facts).units if host.unit in owners]


def _defined(hosts: list[ToolAnswer], tests: set[str]) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """The host runners that define `tests`, each with those it defines."""
    found = ((name, tuple(sorted(tests & set(paths)))) for host in hosts for name, paths in host.defined)
    return tuple((name, kept) for name, kept in found if kept)


def _tested_by(answer: ToolAnswer, bound: list[TestedThrough], hosts: list[ToolAnswer]) -> ToolAnswer:
    """`answer` with the host answers' tests of the modules `bound` as its own, run as CI runs them; as it is when no
    host runner defines them."""
    defined = _defined(hosts, {path for module in bound for path in module.tests})
    if not defined:
        return answer
    return replace(
        answer,
        answer=_verdict(hosts),
        runs=tuple(ran for host in hosts for ran in host.runs),
        defined=defined,
        known=(*answer.known, *(tool for host in hosts for tool in host.known if tool not in answer.known)),
        unknowns=tuple(dict.fromkeys(unknown for host in hosts for unknown in host.unknowns)),
        through=tuple(sorted({module.module for module in bound if module.tests and module.module})),
    )


def _through(answer: ToolAnswer, facts: Facts) -> ToolAnswer:
    """`answer`, when its unit has no tests of its language but builds a native module another language imports
    (a PyO3 crate, a pybind11 module): the tests of that language that import it are its tests, run as CI runs them
    (the maintainer, on upstream #526). Whether there are any is unknown when a module's name could not be read."""
    if answer.definitions() or answer.unknown_definitions or not answer.holds_code:
        return answer
    units = tuple(unit.directory for unit in facts.of(Unit))
    bound = _bound(answer, facts, units)
    tested = _tested_by(answer, bound, _hosts(bound, facts, units))
    if tested is not answer:
        return tested
    unread = tuple(f"the name of the module {module.origin.path} builds" for module in bound if not module.module)
    return replace(answer, unknown_definitions=unread)


def tests(language: str, facts: Facts) -> LanguageToolAnswers:
    """For `language`: whether there are tests in each unit that has it, and whether CI runs them."""
    found = _answers(language, facts)
    elsewhere = frozenset(fact.directory for fact in facts.of(CodeElsewhere))
    units = (_through(_of_tests(answer, facts, elsewhere), facts) for answer in found.units)
    return replace(found, units=tuple(units))


TESTS_QUESTION = Question(
    name="tests",
    description="Are there tests of each language in each unit, and does CI run them?",
    answer=tests,
    kinds=EVERY_KIND,
)

__all__ = ["TESTS_QUESTION", "tests"]
