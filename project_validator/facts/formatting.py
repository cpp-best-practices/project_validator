"""Formatting as a tool aspect: whether a run enforces the project's formatting.

A run checks (`ruff format --check`) or applies (`black .`). Applying also enforces when the changes fail the job or
are committed: a pre-commit hook, `git diff --exit-code`, or a commit back.
"""

from __future__ import annotations

import enum
import re
from collections.abc import Iterable, Mapping

from project_validator.facts import ActionStep, Command, Facts, Setting, resolved
from project_validator.facts.arguments import has_option, program, starts_with
from project_validator.facts.expansion import from_hook
from project_validator.facts.tools import Claim, Definition, Run, Tool, provided

FORMAT = "format"


class Enforcement(enum.StrEnum):
    """`check`: the run fails when a file is not formatted. `apply`: it rewrites the files."""

    CHECK = "check"
    APPLY = "apply"


def format_tool(
    *,
    name: str,
    languages: frozenset[str],
    can: Mapping[Enforcement, str],
    formats: Claim,
    style: Definition,
    reads: tuple[str, ...] = (),
) -> Tool:
    """A formatter: `can` maps each enforcement to how to ask for it; `style` is where the project defines its
    formatting, and whether there is a default."""
    return Tool(
        name=name,
        languages=languages,
        can={FORMAT: {str(level): how for level, how in can.items()}},
        claims=formats,
        reads=reads,
        definitions={FORMAT: style},
    )


# Actions that commit a job's changes back to the repository.
_COMMITTING_ACTIONS = frozenset(
    {"stefanzweifel/git-auto-commit-action", "peter-evans/create-pull-request", "endbug/add-and-commit"}
)


def _keeps(command: Command) -> bool | None:
    """True if `command` fails on changes (`git diff --exit-code`) or commits them; False if it only shows them
    (`git diff`, `git status --porcelain`, a tested `git diff --quiet`); None otherwise."""
    argv = resolved(command)
    if program(argv) != "git" or len(argv) < 2:
        return None
    if argv[1] == "commit" or (
        argv[1] == "diff" and has_option(argv, "--exit-code", "--quiet") and not command.advisory
    ):
        return True
    return False if argv[1] == "diff" or (argv[1] == "status" and has_option(argv, "--porcelain", "-s")) else None


# An earlier step's output used in a later step's condition (`if: steps.diff.outputs.has_diff == 'true'`).
_STEP_OUTPUT = re.compile(r"\bsteps\.[\w-]+\.outputs\.")


def _fails_on_a_step(facts: Facts, job: str) -> bool:
    """Whether a step fails the job (`exit 1`, `false`) conditioned on an earlier step's output, such as a diff."""
    for command in facts.where(Command, job=job):
        argv = resolved(command)
        fails = argv[:1] == ("false",) or (argv[:1] == ("exit",) and argv[1:2] not in ((), ("0",)))
        if fails and command.condition and _STEP_OUTPUT.search(command.condition):
            return True
    return False


def changes_enforced(command: Command, facts: Facts) -> bool | None:
    """Whether `command`'s changes fail CI or are committed.

    True for a pre-commit hook, or a job that checks, commits or fails on the diff. False when the job only shows the
    diff (upstream #285). None when nothing looks at the changes.
    """
    if from_hook(command):
        return True
    steps = facts.where(ActionStep, job=command.job)
    if any(step.uses.partition("@")[0].lower() in _COMMITTING_ACTIONS for step in steps):
        return True
    kept = [found for other in facts.where(Command, job=command.job) if (found := _keeps(other)) is not None]
    if not kept:
        return None
    return any(kept) or _fails_on_a_step(facts, command.job)


def formatted(
    command: Command,
    facts: Facts,
    *,
    checks: bool,
    applies: bool = True,
    read: Iterable[Setting | str] = (),
    heuristic: bool = False,
) -> Run | None:
    """A formatter run, enforcing when it `checks`, or `applies` with enforced changes (see `changes_enforced`). A run
    that does neither (only prints) is None."""
    if not (checks or applies or from_hook(command)):
        return None
    enforced = None if checks else changes_enforced(command, facts)
    level = Enforcement.CHECK if checks or enforced else Enforcement.APPLY
    return provided(FORMAT, level, read=read, heuristic=heuristic)


def _given(argv: tuple[str, ...], words: frozenset[str]) -> bool:
    return any(has_option(argv, word) if word.startswith("-") else word in argv[1:] for word in words)


def flagged(
    *prefixes: tuple[str, ...], checks: Iterable[str] | None = None, applies: Iterable[str] | None = None
) -> Claim:
    """Claim formatter runs by commands starting with one of `prefixes` (`("ruff", "format")`).

    It checks when a `checks` word is given and applies when an `applies` word is; None for either means "when not
    the other". Words starting with `-` are options; others may appear anywhere after the prefix.
    """
    checking = None if checks is None else frozenset(checks)
    applying = None if applies is None else frozenset(applies)

    def claims(command: Command, facts: Facts) -> Run | None:
        argv = resolved(command)
        if starts_with(argv, *prefixes) is None:
            return None
        applied = applying is not None and _given(argv, applying)
        checked = not applied if checking is None else _given(argv, checking)
        return formatted(command, facts, checks=checked, applies=applied if applying is not None else not checked)

    return claims


__all__ = ["FORMAT", "Enforcement", "changes_enforced", "flagged", "format_tool", "formatted"]
