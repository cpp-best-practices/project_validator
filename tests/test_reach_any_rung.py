"""Missed code fails whatever the rung of the reached code (ground-truth rules, section 4)."""

from __future__ import annotations

import unittest
from dataclasses import dataclass

from project_validator.core import Result, Status
from project_validator.judging import _reached
from project_validator.questions.reach import Reach


@dataclass(frozen=True)
class _Answer:
    reach: Reach
    language: str = "Python"


_MISSED = _Answer(Reach(share=0.75, lines=100, missed=(("tools", 25),)))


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


if __name__ == "__main__":
    unittest.main()
