"""Secrets committed by mistake are caught: CI, or a pre-commit hook, runs a secret scanner."""

from __future__ import annotations

from project_validator.core import Context, Result, repository_check
from project_validator.judging import not_enforced
from project_validator.policy.secrets import judge_secret_scanning
from project_validator.questions.secrets import secret_scanning_answer


@repository_check(name="secret-scanning", description="CI scans for committed secrets (e.g. gitleaks, TruffleHog)")
def secret_scanning(context: Context) -> Result:
    answer = secret_scanning_answer(context.facts)
    return not_enforced(judge_secret_scanning(answer, allow_unknown=context.options.allow_unknown), answer)
