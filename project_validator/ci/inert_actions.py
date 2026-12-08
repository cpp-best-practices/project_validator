"""GitHub Actions known to run none of the project's code (upstream #273), listed in
`project_validator/policy/inert_actions.toml` (upstream #440).

An unread remote action may run any tool, so its job's work is unknown. A job using only listed actions is known to
run nothing the checks look for."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from project_validator import policy_tables


@dataclass(frozen=True, slots=True)
class InertGroup:
    """Actions that run none of the project's code, and what they do instead."""

    does: str
    actions: tuple[str, ...]


_TABLE = policy_tables.load("inert_actions")
INERT_ACTIONS = tuple(InertGroup(group["does"], tuple(group["actions"])) for group in _TABLE["groups"])
_PROGRAMS = {action: re.compile(pattern) for action, pattern in _TABLE["programs"].items()}


def inert(repository: str) -> bool:
    """Whether the action `repository` (`owner/repo[/path]`, no `@ref`) is listed (or under a listed path)."""
    name = repository.lower()
    return any(name == listed or name.startswith(f"{listed}/") for group in INERT_ACTIONS for listed in group.actions)


def starts_programs(repository: str, inputs: Mapping[str, str]) -> bool:
    """Whether a listed action that runs the script its step gives (`actions/github-script`) is given one that starts
    programs, so what it runs is unknown."""
    found = _PROGRAMS.get(repository.lower())
    return found is not None and any(found.search(value) for value in inputs.values())


__all__ = ["INERT_ACTIONS", "InertGroup", "inert", "starts_programs"]
