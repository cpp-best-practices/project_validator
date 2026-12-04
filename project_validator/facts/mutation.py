"""Mutation testing as a tool aspect: a run tests the mutants of the code, incrementally when only changed code is
mutated."""

from __future__ import annotations

from collections.abc import Iterable

from project_validator.facts import NOTHING, Command, Facts, Setting, resolved
from project_validator.facts.arguments import has_option
from project_validator.facts.tools import Claim, Definition, Run, Tool, provided, starts

MUTATION = "mutation"
RUNS = "runs"
INCREMENTAL = "incremental"


def mutation_tool(
    *,
    name: str,
    languages: frozenset[str],
    how: str,
    runs: Claim,
    reads: tuple[str, ...] = (),
    defined: Definition | None = None,
    incremental_how: str = "",
) -> Tool:
    """A mutation tool for `languages`: `how` to run it, and `incremental_how` to run it on changed code only."""
    levels = {RUNS: how, **({INCREMENTAL: incremental_how} if incremental_how else {})}
    return Tool(
        name=name,
        languages=languages,
        can={MUTATION: levels},
        claims=runs,
        reads=reads,
        definitions={MUTATION: defined} if defined else NOTHING,
    )


def mutated(*, incremental: bool = False, read: Iterable[Setting | str] = (), heuristic: bool = False) -> Run:
    return provided(MUTATION, RUNS, INCREMENTAL if incremental else None, read=read, heuristic=heuristic)


def incremental_when(*prefix: str, options: tuple[str, ...]) -> Claim:
    """Claim commands starting with `prefix`; incremental when one of `options` is given (alone, `=value` or
    `:value`)."""
    starting = starts(prefix)

    def claim(command: Command, _facts: Facts) -> Run | None:
        if not starting(command):
            return None
        argv = resolved(command)
        # Stryker.NET also takes `--since:main`, which `has_option` does not see.
        return mutated(
            incremental=has_option(argv, *options) or any(word.partition(":")[0] in options for word in argv)
        )

    return claim


__all__ = ["INCREMENTAL", "MUTATION", "RUNS", "incremental_when", "mutated", "mutation_tool"]
