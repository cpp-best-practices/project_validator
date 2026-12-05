"""A strict warning set (compiler warnings or equivalent linters) is on for each compiler CI builds with."""

from __future__ import annotations

from project_validator.facts.practices import PracticeName, handled
from project_validator.judging import answered_check
from project_validator.policy.practices import judge_warnings
from project_validator.questions.practices import warning_answers

compiler_warnings = answered_check(
    name=PracticeName.WARNINGS,
    description="A strict compiler warning (or lint) set is enabled",
    languages=handled(PracticeName.WARNINGS),
    answers=warning_answers,
    judge=judge_warnings,
)
