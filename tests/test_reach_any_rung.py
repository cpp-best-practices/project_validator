"""Missed code fails whatever the rung of the reached code (ground-truth rules, section 4)."""

from __future__ import annotations

import unittest
from dataclasses import dataclass, replace

from project_validator.core import Result, Status
from project_validator.judging import _reached
from project_validator.questions.reach import Reach


@dataclass(frozen=True)
class _Answer:
    reach: Reach
    language: str = "Python"


_MISSED = _Answer(Reach(share=0.75, lines=100, missed=(("tools", 25),)))


@dataclass(frozen=True)
class _LateAnswer:
    """With what the runs after merge add (`ToolAnswer.late_reach`); None: they reach the rest."""

    reach: Reach | None
    late_reach: Reach | None
    language: str = "Python"


class ReachAnyRungTests(unittest.TestCase):
    def test_a_warning_that_misses_code_fails(self) -> None:
        result = _reached(Result.warned("runs after merge only"), _MISSED, allow_unknown=False)
        self.assertEqual(result.status, Status.FAIL)

    def test_a_failing_warning_keeps_only_a_warning_s_credit_for_what_it_reaches(self) -> None:
        """Otherwise missing code would score above covering all of it after merge (0.75 > 0.5)."""
        result = _reached(Result.warned("runs after merge only"), _MISSED, allow_unknown=False)
        self.assertAlmostEqual(result.floor, 0.375)

    def test_a_pass_that_misses_code_keeps_its_reached_share(self) -> None:
        result = _reached(Result.passed("ruff runs"), _MISSED, allow_unknown=False)
        self.assertEqual((result.status, result.floor), (Status.FAIL, 0.75))


class StrongestToolTests(unittest.TestCase):
    """The strongest tool wins, per file: code only runs after merge reach warns, code nothing reaches fails."""

    def test_code_only_runs_after_merge_reach_warns(self) -> None:
        answer = _LateAnswer(reach=_MISSED.reach, late_reach=None)
        result = _reached(Result.passed("ruff check runs"), answer, allow_unknown=False)
        self.assertEqual(result.status, Status.WARN)
        self.assertEqual(result.message, "ruff check runs, but only after merge on tools")
        self.assertIn("only runs after merge reach tools (25 lines, 25% of the Python lines)", result.details)

    def test_code_no_run_reaches_still_fails_with_credit_for_each_rung(self) -> None:
        late = Reach(share=0.9, lines=100, missed=(("bench", 10),))
        answer = _LateAnswer(reach=Reach(share=0.75, lines=100, missed=(("tools", 15), ("bench", 10))), late_reach=late)
        result = _reached(Result.passed("ruff check runs"), answer, allow_unknown=False)
        self.assertEqual(result.status, Status.FAIL)
        self.assertAlmostEqual(result.floor, 0.75 + 0.5 * 0.15)
        self.assertIn("no run reaches bench (10 lines, 10% of the Python lines)", result.details)

    def test_runs_only_after_merge_on_all_the_code_warn(self) -> None:
        answer = _LateAnswer(reach=Reach(share=0.0, lines=100, missed=(("src", 100),)), late_reach=None)
        warned = replace(Result.warned("ruff check runs only after merge"), held="after-merge")
        self.assertEqual(_reached(warned, answer, allow_unknown=False).status, Status.WARN)


if __name__ == "__main__":
    unittest.main()
