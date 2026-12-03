"""The dependency updates policy: an automated updater updates everything the project depends on that one can update,
each unit's dependencies and the references its CI and pre-commit reuse. Updated passes; not updated warns (an update
bot is advice more than a defect, as before upstream #581), naming how to update it. What no updater can update is
skipped, as is a unit that declares no dependencies."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from project_validator.core import Detail, Result
from project_validator.policy import both, either, skipped_or_unknown
from project_validator.questions.updates import (
    PRE_COMMIT_CI,
    Configured,
    ReusedAnswer,
    Updatable,
    UpdatesAnswer,
    off_by_default,
    updated_by,
)
from project_validator.tools.updaters import DEPENDABOT, RENOVATE, SCALA_STEWARD

NOTHING = "no automated dependency updates configured"
_UPDATES_NOTHING = "{path} has no `updates` entries, so it updates nothing"


def _dependabot_directory(directory: str) -> str:
    return "/" if directory == "." else f"/{directory}"


def _quoted(names: Iterable[str]) -> str:
    return either(f"`{name}`" for name in names)


def _ways(subject: str, directories: tuple[str, ...], found: Configured) -> Iterator[tuple[str, str]]:
    """Each updater that can update `subject` in `directories`, with how."""
    can = updated_by(subject)
    if names := can.get(DEPENDABOT):
        where = both(f"`{_dependabot_directory(directory)}`" for directory in directories)
        entry = f"an entry for {_quoted(names)} in {where}"
        yield (
            DEPENDABOT,
            (
                f"add {entry} to the Dependabot configuration"
                if found.configures(DEPENDABOT)
                else f"add .github/dependabot.yml with {entry}"
            ),
        )
    if managers := can.get(RENOVATE):
        turn_on = f"turn on Renovate's {_quoted(managers)} manager"
        if found.configures(RENOVATE):
            yield RENOVATE, turn_on
        else:
            off = all(manager in off_by_default() for manager in managers)
            yield RENOVATE, "add a Renovate configuration (renovate.json)" + (f" and {turn_on}" if off else "")
    if can.get(SCALA_STEWARD):
        yield SCALA_STEWARD, "run Scala Steward"
    if can.get(PRE_COMMIT_CI):
        yield PRE_COMMIT_CI, "run pre-commit.ci, whose autoupdate updates the hooks"


def _hint(subject: str, directories: tuple[str, ...], found: Configured) -> str:
    """How to update `subject` in `directories`: by the updaters the project configures that can, if any; else by
    any that can."""
    ways = list(_ways(subject, directories, found))
    configured_ = [how for updater, how in ways if found.configures(updater)]
    return "; or ".join(configured_ or [how for _, how in ways])


def _not_updated(message: str, missing: tuple[Updatable, ...], found: Configured) -> Result:
    """A warning that `missing` is not updated, with how to update each subject of it."""
    if not found.updaters:
        message = NOTHING + (f": {', '.join(found.empty)} updates nothing" if found.empty else "")
    nothing = (Detail.about(_UPDATES_NOTHING.format(path=path), (path,)) for path in found.empty)
    subjects = dict.fromkeys(updatable.subject for updatable in missing)
    hints = (
        _hint(subject, tuple(dict.fromkeys(item.directory for item in missing if item.subject == subject)), found)
        for subject in subjects
    )
    return Result.warned(message, *nothing, *hints, *found.files())


def _updated(found: tuple[Updatable, ...], configured: Configured, what: str) -> Result:
    by = both(dict.fromkeys(name for updatable in found for name in updatable.by))
    return Result.passed(f"{what} updated by {by}", *configured.files())


def _judged(found: tuple[Updatable, ...], configured: Configured, what: str, *, named: bool) -> Result:
    """Warns naming where `what` is not updated (with its managers, when `named`) and how to update it; else passes."""
    if missing := tuple(updatable for updatable in found if not updatable.by):
        paths = ", ".join(path for updatable in missing for path in updatable.paths)
        managers = f" ({both(dict.fromkeys(updatable.subject for updatable in missing))})" if named else ""
        return _not_updated(f"the {what} in {paths}{managers} are not updated", missing, configured)
    return _updated(found, configured, f"the {what} are")


def judge_updates(answer: UpdatesAnswer, *, allow_unknown: bool) -> Result:
    """Every manifest an updater can update is updated: passes; one is not: warns, naming its manager and how to update
    it. A unit that declares nothing, or only what no updater can update, is skipped. An unknown answer is an error
    unless `allow_unknown`."""
    if not answer.declared:
        return Result.skipped("no dependencies are declared, so there are none to update")
    settled = skipped_or_unknown(
        answer.answer,
        answer.configured.unknowns,
        impossible=f"no updater can update the dependencies ({both(answer.declared)})",
        asks="whether the dependencies are updated",
        allow_unknown=allow_unknown,
    )
    if settled is not None:
        return settled
    return _judged(answer.found, answer.configured, "dependencies", named=True)


def judge_reused(answer: ReusedAnswer, *, allow_unknown: bool) -> Result:
    """The references of one kind are updated wherever they are read from: passes; somewhere not: warns, naming where
    and how to update them. An unknown answer is an error unless `allow_unknown`."""
    settled = skipped_or_unknown(
        answer.answer,
        answer.configured.unknowns,
        impossible="",
        asks=f"whether the {answer.language} references are updated",
        allow_unknown=allow_unknown,
    )
    if settled is not None:
        return settled
    return _judged(answer.found, answer.configured, "references", named=False)


__all__ = ["NOTHING", "judge_reused", "judge_updates"]
