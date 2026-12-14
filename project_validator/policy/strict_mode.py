"""Shell strict mode: every script has it (ground-truth rule 1); the share without it fails."""

from __future__ import annotations

from dataclasses import replace

from project_validator.core import Result
from project_validator.ecosystems.docker import DOCKERFILE
from project_validator.ecosystems.shell import POWERSHELL
from project_validator.questions.strict_mode import StrictModeAnswer

_HINTS = {
    POWERSHELL: "start each script with Set-StrictMode and $ErrorActionPreference = 'Stop'",
    DOCKERFILE: "start each RUN with set -e, or join its commands with &&",
}
_FILES = {DOCKERFILE: "Dockerfile(s)"}


def judge_strict_mode(answer: StrictModeAnswer, *, allow_unknown: bool) -> Result:
    del allow_unknown
    lax = [(path, lacks) for path, lacks in answer.scripts if lacks]
    count = len(answer.scripts)
    files = _FILES.get(answer.language, "script(s)")
    if not lax:
        return Result.passed(f"strict mode is on in all {count} {files}")
    details = [f"{path}: lacks {lacks}" for path, lacks in lax[:20]]
    if len(lax) > 20:
        details.append(f"and {len(lax) - 20} more")
    hint = _HINTS.get(answer.language, "start each script with set -euo pipefail")
    off = [path for path, _ in lax if path not in answer.rest_only]
    if not off:
        # Each stops on the first failure (the core rule, docs/rules.md section 2); the rest is missing.
        return Result.warned(
            f"all {count} {files} stop on the first failure, but {len(lax)} lack the rest of strict mode",
            *details,
            hint,
            held="rest",
        )
    # A script that goes on after a failing command fails, as code no run reaches does; the slot keeps the share
    # that stops (ground-truth rule, 2026-12-08).
    found = Result.failed(
        f"strict mode is off in {'all' if len(off) == count else f'{len(off)} of'} {count} {files}", *details, hint
    )
    return replace(found, floor=(count - len(off)) / count)


__all__ = ["judge_strict_mode"]
