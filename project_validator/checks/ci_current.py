"""Every CI configuration is in use: a leftover from an abandoned CI misleads readers about what is tested."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from project_validator.ci.defunct import Defunct
from project_validator.core import Context, Result, repository_check
from project_validator.policy import both, unknown

REMOVE_HINT = (
    "remove a CI configuration the project no longer runs, or bring it back to life: "
    "one that does not run misleads its readers about what is tested"
)
HISTORY_NOTE = (
    "neither the git history nor the file dates (alike in a fresh or shallow clone) tell when each CI configuration "
    "last changed, so their ages are not compared"
)


@repository_check(
    name="ci-current",
    description="Every CI configuration is in use, none left from a CI the project moved away from",
    ci_only=True,
)
def ci_current(context: Context) -> Result:
    if not context.ci_files:
        return Result.skipped("no CI configuration")
    found = context.ci_currency
    note = (HISTORY_NOTE,) if found.undated else ()
    reasons = tuple(reason for defunct in found.defunct for reason in (*defunct.certain, *defunct.history))
    if certain := [defunct for defunct in found.defunct if defunct.certain]:
        return Result.failed(
            f"{_count(certain)} {_be(certain, 'is', 'are')} defunct: {_names(certain)}", *reasons, REMOVE_HINT, *note
        )
    unsettled = tuple(found.reason for found in found.unsettled)
    if unsettled and not context.options.allow_unknown:
        names = [found.provider for found in context.ci_currency.unsettled]
        providers = f"{both(names)} {'run' if len(names) > 1 else 'runs'}"
        # Judged as live everywhere else; only this check errs, and the ledger books it on its own (rule 16).
        found_unknown = unknown(f"whether {providers}", (), *unsettled, because="nothing in the repository shows it")
        return replace(found_unknown, held="unproven")
    note = (*unsettled, *note)
    if found.defunct:
        return _left_behind(found.defunct, reasons)
    return Result.passed("no CI configuration is known to be defunct", *note)


def _left_behind(defunct: Iterable[Defunct], reasons: tuple[str, ...]) -> Result:
    """Configurations only their history shows fell years behind the CI that runs: say that, not what the project
    intends."""
    names = [found.provider for found in defunct]
    one = len(names) == 1
    message = f"{both(names)} {'is' if one else 'are'} not shown to run here, so {'it' if one else 'they'} can"
    return Result.warned(f"{message} break unnoticed", *reasons, REMOVE_HINT)


def _count(defunct: list[Defunct]) -> str:
    return f"{len(defunct)} CI configuration{'' if len(defunct) == 1 else 's'}"


def _be(defunct: list[Defunct], one: str, more: str) -> str:
    return one if len(defunct) == 1 else more


def _names(defunct: list[Defunct]) -> str:
    return ", ".join(found.provider for found in defunct)
