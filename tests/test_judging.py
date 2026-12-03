"""Judging: how results are built, settled before a policy judges, and combined across what was judged."""

from __future__ import annotations

import unittest
from collections.abc import Callable, Mapping
from types import MappingProxyType

from project_validator.checks.static_analysis import static_analysis
from project_validator.core import Check, Options, Placed, Result, Status
from project_validator.ecosystems.cpp import CXX
from project_validator.ecosystems.python import PYTHON
from project_validator.facts import Facts
from project_validator.facts.coverage import Granularity
from project_validator.facts.tools import handling
from project_validator.judging import answered_check, by_ecosystem, combined, judged
from project_validator.policy import skipped_or_unknown, unknown
from project_validator.questions import Answer, LanguageAnswers
from project_validator.questions.coverage import CoverageAnswer, GranularityAnswer
from project_validator.questions.tooling import Ran, ToolAnswer, aspect_answers
from tests.support import make_context, temp_project


class ResultTests(unittest.TestCase):
    def test_skipped_is_a_result_like_the_others(self) -> None:
        self.assertEqual(
            Result.skipped("no known tool formats Zig", "why"),
            Result(status=Status.SKIP, message="no known tool formats Zig", details=("why",)),
        )

    def test_statuses_are_ordered_by_severity(self) -> None:
        statuses = (Status.ERROR, Status.SKIP, Status.WARN, Status.PASS, Status.FAIL)
        self.assertEqual(
            sorted(statuses, key=lambda status: status.severity),
            [Status.SKIP, Status.PASS, Status.WARN, Status.FAIL, Status.ERROR],
        )


class SkippedOrUnknownTests(unittest.TestCase):
    def _settled(self, answer: Answer, *, allow_unknown: bool = False) -> Result | None:
        return skipped_or_unknown(
            answer,
            ("ci.yml: not read",),
            impossible="no known tool formats Zig",
            asks="whether CI enforces the formatting",
            hint="consider zig fmt --check",
            allow_unknown=allow_unknown,
        )

    def test_an_impossible_answer_is_skipped(self) -> None:
        self.assertEqual(self._settled(Answer.IMPOSSIBLE), Result.skipped("no known tool formats Zig"))

    def test_an_unknown_answer_is_an_error_unless_allowed(self) -> None:
        settled = self._settled(Answer.UNKNOWN)
        self.assertEqual(
            settled, unknown("whether CI enforces the formatting", ("ci.yml: not read",), "consider zig fmt --check")
        )
        self.assertEqual(settled.status if settled else None, Status.ERROR)
        self.assertIsNone(self._settled(Answer.UNKNOWN, allow_unknown=True))

    def test_yes_and_no_are_left_to_the_policy(self) -> None:
        self.assertIsNone(self._settled(Answer.YES))
        self.assertIsNone(self._settled(Answer.NO))


class CombinedTests(unittest.TestCase):
    PASSED, FAILED, SKIPPED = Result.passed("fine"), Result.failed("bad"), Result.skipped("n/a")

    def _combined(self, results: dict[str, Result]) -> Result:
        return combined(results, label=lambda key, _keys: key.upper(), none="nothing judged")

    def test_one_result_when_all_agree(self) -> None:
        self.assertEqual(self._combined({"c": self.PASSED, "d": self.PASSED}), self.PASSED)

    def test_skipped_results_are_left_out_unless_all_are(self) -> None:
        self.assertEqual(self._combined({"c": self.SKIPPED, "d": self.FAILED}), self.FAILED)
        self.assertEqual(self._combined({"c": self.SKIPPED, "d": self.SKIPPED}), self.SKIPPED)

    def test_results_that_differ_are_labelled_and_the_worst_wins(self) -> None:
        self.assertEqual(
            self._combined({"c": self.PASSED, "d": self.FAILED}),
            Result(status=Status.FAIL, message="C: fine; D: bad"),
        )

    def test_labels_see_the_keys_that_are_kept(self) -> None:
        """A label may depend on what else is named: `judged` names a language only when several are."""
        kept: list[tuple[str, ...]] = []

        def label(key: str, keys: tuple[str, ...]) -> str:
            kept.append(keys)
            return key

        combined({"c": self.SKIPPED, "d": self.PASSED, "e": self.FAILED}, label=label, none="")
        self.assertEqual(kept, [("d", "e"), ("d", "e")])

    def test_nothing_judged(self) -> None:
        self.assertEqual(self._combined({}), Result.skipped("nothing judged"))


def _passes(answer: ToolAnswer, /, *, allow_unknown: bool = False) -> Result:
    return Result.passed("ok")


class AnsweredCheckTests(unittest.TestCase):
    def _check(self, *, aspect: str | None = None, languages: Callable[[], frozenset[str]] | None = None) -> Check:
        return answered_check(
            name="x",
            description="x",
            answers=aspect_answers("format", "check"),
            judge=_passes,
            aspect=aspect,
            languages=languages,
        )

    def test_an_aspect_names_the_languages_its_tools_handle(self) -> None:
        check = self._check(aspect="format")
        self.assertEqual(check.aspect, "format")
        self.assertEqual(check.languages, handling("format")())
        self.assertIn("Python", check.languages)

    def test_languages_may_be_given_without_an_aspect(self) -> None:
        check = self._check(languages=lambda: frozenset({"Zig"}))
        self.assertIsNone(check.aspect)
        self.assertEqual(check.languages, frozenset({"Zig"}))

    def test_running_the_check_judges_each_ecosystem_s_answers(self) -> None:
        seen: list[tuple[str, str, str, bool]] = []

        def judge(answer: ToolAnswer, *, allow_unknown: bool) -> Result:
            seen.append((answer.language, answer.aspect, answer.level, allow_unknown))
            return Result.passed(f"{answer.language} ok")

        check = answered_check(
            name="x",
            description="what x checks",
            answers=aspect_answers("format", "check"),
            judge=judge,
            aspect="format",
            aliases=("old-x",),
        )
        self.assertEqual((check.name, check.description, check.aliases), ("x", "what x checks", ("old-x",)))
        with temp_project({"a.py": "x = 1\n", "b.go": "package b\n"}) as root:
            result = check.run(make_context(root))
            allowed = check.run(make_context(root, Options(allow_unknown=True)))
        self.assertEqual((result.status, result.message), (Status.PASS, "Go: Go ok; Python: Python ok"))
        self.assertEqual(allowed.message, result.message)
        self.assertEqual(
            seen,
            [
                ("Go", "format", "check", False),
                ("Python", "format", "check", False),
                ("Go", "format", "check", True),
                ("Python", "format", "check", True),
            ],
        )

    def test_an_aspect_or_languages_is_required(self) -> None:
        with self.assertRaisesRegex(TypeError, "aspect or languages"):
            self._check()


def _answer(language: str, unit: str, *tools: str) -> ToolAnswer:
    return ToolAnswer(
        aspect="format",
        language=language,
        unit=unit,
        level="check",
        answer=Answer.YES,
        runs=tuple(Ran(name=tool, levels=frozenset({"check"})) for tool in tools),
    )


class PlacesTests(unittest.TestCase):
    def _judged(
        self, answers_by_place: dict[tuple[str, str], ToolAnswer], statuses: dict[tuple[str, str], Result]
    ) -> Result:
        def answers(language: str, facts: Facts) -> LanguageAnswers[ToolAnswer]:
            return LanguageAnswers(
                language=language, units=tuple(a for (lang, _), a in answers_by_place.items() if lang == language)
            )

        def judge(answer: ToolAnswer, /, *, allow_unknown: bool = False) -> Result:
            return statuses[(answer.language, answer.unit)]

        with temp_project({"a.c": "", "b.cpp": ""}) as root:
            return judged(frozenset({"C", "C++"}), make_context(root), answers, judge)

    def test_one_place_per_unit_with_the_tools_that_ran(self) -> None:
        result = self._judged(
            {("C", "."): _answer("C", ".", "clang-format"), ("C++", "."): _answer("C++", ".", "clang-format", "other")},
            {("C", "."): Result.passed("fine"), ("C++", "."): Result.failed("bad")},
        )
        self.assertEqual(result, Result(status=Status.FAIL, message="C: fine; C++: bad"))
        self.assertEqual(
            result.places,
            (
                Placed(
                    ecosystem="",
                    unit=".",
                    result=Result(status=Status.FAIL, message="C: fine; C++: bad"),
                    tools=("clang-format", "other"),
                ),
            ),
        )

    def test_coverage_places_name_the_tools_of_every_granularity_once(self) -> None:
        answer = CoverageAnswer(
            language="C",
            granularities={
                Granularity.LINE: GranularityAnswer(answer=Answer.YES, tools=("gcovr",)),
                Granularity.BRANCH: GranularityAnswer(answer=Answer.YES, tools=("gcovr", "lcov")),
            },
        )

        def answers(language: str, facts: Facts) -> LanguageAnswers[CoverageAnswer]:
            return LanguageAnswers(language=language, units=(answer,))

        with temp_project({"a.c": ""}) as root:
            result = judged(frozenset({"C"}), make_context(root), answers, lambda found, /, **_: Result.passed("ok"))
        self.assertEqual([placed.tools for placed in result.places], [("gcovr", "lcov")])

    def test_places_do_not_take_part_in_equality_and_survive_with_details(self) -> None:
        placed = Placed(ecosystem="X", unit=".", result=Result.passed("ok"))
        with_places = Result(status=Status.PASS, message="ok", places=(placed,))
        self.assertEqual(with_places, Result.passed("ok"))
        self.assertEqual(with_places.with_details("more").places, (placed,))

    def test_by_ecosystem_names_the_places_and_makes_one_of_a_plain_result(self) -> None:
        inner = Result(
            status=Status.PASS,
            message="ok",
            places=(Placed(ecosystem="", unit="lib", result=Result.passed("ok"), tools=("t",)),),
        )
        result = by_ecosystem({CXX: inner, PYTHON: Result.skipped("n/a")})
        self.assertEqual(result, Result.passed("ok"))
        self.assertEqual(
            result.places,
            (
                Placed(ecosystem="C++", unit="lib", result=Result.passed("ok"), tools=("t",)),
                Placed(ecosystem="Python", unit="", result=Result.skipped("n/a")),
            ),
        )


PRODUCT = MappingProxyType(
    {
        "pyproject.toml": "[project]\nname = 'app'\n\n[tool.ruff]\nline-length = 100\n",
        "src/app.py": "",
        ".github/workflows/ci.yml": "jobs:\n  lint:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - run: ruff check .\n",
    }
)
BENCHMARK = MappingProxyType(
    {"benches/Cargo.toml": "[package]\nname = 'bench'\nversion = '0.1.0'\n", "benches/src/lib.rs": ""}
)


class AuxiliaryUnitTests(unittest.TestCase):
    """A unit the map itself names test, benchmark, example, docs or tooling code is not the product: its failure is a
    warning that says so, so long as a product unit is judged too (#183)."""

    def _result(self, files: Mapping[str, str]) -> Result:
        with temp_project(files) as root:
            return static_analysis.run(make_context(root))

    def test_a_benchmark_units_failure_beside_a_passing_product_warns(self) -> None:
        result = self._result({**PRODUCT, **BENCHMARK})
        self.assertEqual(result.status, Status.WARN, result)
        # Rust, written only in the benchmark, is auxiliary code by its language (upstream #182): its label says so,
        # once (upstream #549), and no detail repeats it.
        self.assertIn("Rust (benchmarks only): ", result.message, result)
        self.assertFalse(any("auxiliary code" in detail for detail in result.details), result)
        self.assertFalse(any("benches is benchmark code" in detail for detail in result.details), result)

    def test_a_benchmark_unit_alone_is_judged_as_it_is(self) -> None:
        result = self._result(BENCHMARK)
        self.assertEqual(result.status, Status.FAIL, result)

    def test_a_documentation_site_alone_is_judged_as_it_is(self) -> None:
        """Sphinx's conf.py is Python, but configuration of the site is no product beside it."""
        docs = {"conf.py": 'project = "guide"\n', "index.rst": "Guide\n=====\n"}
        ci = {".github/workflows/ci.yml": PRODUCT[".github/workflows/ci.yml"]}
        result = self._result({**docs, **ci})
        self.assertEqual(result.status, Status.FAIL, result)

    def test_a_documentation_sites_failure_beside_a_passing_product_warns(self) -> None:
        docs = {"docs/conf.py": 'project = "app"\n', "docs/index.rst": "App\n===\n"}
        result = self._result({**PRODUCT, **docs})
        self.assertEqual(result.status, Status.WARN, result)
        self.assertTrue(
            any("a warning, not a failure: the documentation site is not the product" in d for d in result.details),
            result,
        )
