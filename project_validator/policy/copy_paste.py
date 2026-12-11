"""Copy-paste policy: CI runs a duplicate code detector over the code."""

from __future__ import annotations

from project_validator.facts.copy_paste import DETECTED
from project_validator.policy.tooling import required

judge_copy_paste = required(
    level=DETECTED,
    impossible="no known tool detects copy-paste in {language} code",
    passed="CI runs copy-paste detection with {tools}",
    asks="whether CI runs copy-paste detection",
    missing="no copy-paste detection found in CI configuration",
)

__all__ = ["judge_copy_paste"]
