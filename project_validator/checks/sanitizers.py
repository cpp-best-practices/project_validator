"""Sanitizers are used in some configuration: ASan and UBSan for C and C++ (one warns, neither fails), Miri or
`-Zsanitizer` for Rust, `go test -race` for Go. `ci-build-types` asks for builds with and without them."""

from __future__ import annotations

from project_validator.c_family.sanitizers import FUZZED
from project_validator.core import Result, Status
from project_validator.facts.practices import PracticeName, handled
from project_validator.judging import answered_check
from project_validator.policy.practices import judge_settings
from project_validator.questions.practices import PracticeAnswer, sanitizer_answers


def _judge(answer: PracticeAnswer, *, allow_unknown: bool) -> Result:
    """The settings policy, warning when only fuzz targets run under the sanitizers: only what they reach is checked,
    not the tests (ground-truth rule 8)."""
    result = judge_settings(answer, allow_unknown=allow_unknown)
    shown = answer.shown()
    if result.status is Status.PASS and shown and all(found.endswith(FUZZED) for found in shown):
        runners = " and ".join(dict.fromkeys(shown))
        return Result.warned(
            f"sanitizers run only in the {runners}: only what they reach is checked",
            "run the tests under -fsanitize=address,undefined too",
        )
    return result


sanitizers = answered_check(
    name=PracticeName.SANITIZERS,
    description="Sanitizers are used in some configuration: AddressSanitizer and UndefinedBehaviorSanitizer for "
    "C and C++ (one of the two warns), cargo miri test or -Zsanitizer for Rust, go test -race for Go",
    languages=handled(PracticeName.SANITIZERS),
    answers=sanitizer_answers,
    judge=_judge,
)
