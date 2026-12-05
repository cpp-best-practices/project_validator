"""CI builds compiled languages on each platform in Debug and Release, with and without sanitizers."""

from __future__ import annotations

from dataclasses import replace

from project_validator.facts.axes import handled
from project_validator.judging import answered_check
from project_validator.policy.platforms import judge_build_types
from project_validator.questions.platforms import platform_answers

# Only CI can satisfy it: judged at an entry level without CI (upstream #384).
ci_build_types = replace(
    answered_check(
        name="ci-build-types",
        description="CI builds Debug and Release, with and without sanitizers, everywhere",
        languages=handled(compiled=True),
        answers=platform_answers,
        judge=judge_build_types,
    ),
    ci_only=True,
)
