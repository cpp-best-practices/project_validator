from __future__ import annotations

from project_validator.facts.testing import TEST
from project_validator.judging import answered_check
from project_validator.policy.testing import judge_tests
from project_validator.questions.testing import tests

tests_run = answered_check(
    name="tests-run",
    description="Tests exist (registered with CTest or Meson for C and C++) and CI runs them",
    aspect=TEST,
    answers=tests,
    judge=judge_tests,
    aliases=("ctest-runs",),
    # An auxiliary unit (e.g. a cargo-fuzz crate) is judged only if it has tests (upstream #230) or fixture test
    # files, to say so (upstream #482).
    auxiliary_unit=lambda answer: bool(answer.definitions() or answer.unknown_definitions or answer.fixtures),
)
