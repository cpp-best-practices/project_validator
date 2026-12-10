"""Shell strict mode: every script has it (ground-truth rule 1); the share without it fails."""

from __future__ import annotations

from dataclasses import replace

from project_validator.core import Result
from project_validator.ecosystems.shell import POWERSHELL
from project_validator.questions.strict_mode import StrictModeAnswer


def judge_strict_mode(answer: StrictModeAnswer, *, allow_unknown: bool) -> Result:
    del allow_unknown
    if not answer.scripts:
        return Result.skipped("no script with a shebang")
    lax = [(path, lacks) for path, lacks in answer.scripts if lacks]
    count = len(answer.scripts)
    mode = (
        "Set-StrictMode and $ErrorActionPreference = 'Stop'" if answer.language == POWERSHELL else "set -euo pipefail"
    )
    if not lax:
        return Result.passed(f"strict mode is on in all {count} script(s)")
    details = [f"{path}: lacks {lacks}" for path, lacks in lax[:20]]
    if len(lax) > 20:
        details.append(f"and {len(lax) - 20} more")
    hint = f"start each script with {mode}"
    # A script without it fails, as code no run reaches does; the slot keeps the share that has it (ground-truth
    # rule, 2026-12-08).
    found = Result.failed(
        f"strict mode is off in {'all' if len(lax) == count else f'{len(lax)} of'} {count} script(s)", *details, hint
    )
    return replace(found, floor=(count - len(lax)) / count)


__all__ = ["judge_strict_mode"]
