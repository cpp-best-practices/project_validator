"""CI validates each format's documents against their schemas (e.g. check-jsonschema, kubeconform), and data files
with a published schema (rule 12)."""

from __future__ import annotations

from dataclasses import replace

from project_validator.checks.published_schemas import published
from project_validator.core import Context, Result, Status
from project_validator.facts.schema import SCHEMA
from project_validator.judging import answered_check
from project_validator.policy.schema import judge_schema_validation
from project_validator.questions.schema import schema_validation as schema_answers

def _own():  # type: ignore[no-untyped-def]
    return answered_check(
        name="schema-validation",
        description="CI validates each format's documents in each unit against their schemas (check-jsonschema, "
        "ajv, kubeconform, helm lint --strict), and data files with a published schema",
        aspect=SCHEMA,
        answers=schema_answers,
        judge=judge_schema_validation,
    )


_INNER = {"check": _own()}

_ORDER = {Status.FAIL: 5, Status.ERROR: 4, Status.WARN: 3, Status.PASS: 2, Status.SKIP: 1}


def _run(context: Context) -> Result:
    own = _INNER["check"].run(context)
    found = published(context)
    if found is None:
        return own
    places = (*(own.places if own.status is not Status.SKIP else ()), found)
    worst = max((place.result for place in places), key=lambda result: _ORDER.get(result.status, 0))
    if own.status is Status.SKIP:
        return replace(found.result, places=places)
    message = f"{own.message}; Published schemas: {found.result.message}"
    return replace(own, status=worst.status, message=message, places=places)


schema_validation = replace(_INNER["check"], run=_run, languages_from=lambda: frozenset())
