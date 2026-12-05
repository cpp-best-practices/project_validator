"""CI limits function length, with lizard or a linter rule (e.g. clang-tidy's readability-function-size)."""

from __future__ import annotations

from project_validator.facts.limits import FUNCTION_LENGTH
from project_validator.judging import answered_check
from project_validator.policy.limits import judge_limits
from project_validator.questions.limits import function_limits as limit_answers

function_limits = answered_check(
    name="function-limits",
    description="Function length is limited (lizard, or each language's linter rule)",
    aspect=FUNCTION_LENGTH,
    answers=limit_answers,
    judge=judge_limits,
)
