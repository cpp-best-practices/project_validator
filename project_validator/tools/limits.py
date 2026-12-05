"""lizard, a multi-language function length limiter (`function_length_limiters`)."""

from __future__ import annotations

import re
from collections.abc import Iterator

from project_validator.facts import Command, Facts, resolved
from project_validator.facts.arguments import starts_with
from project_validator.facts.limits import FUNCTION_LENGTH, LIMITS, limited, no_limit
from project_validator.facts.tools import Definition, Run, Tool

SUGGESTED_LIZARD = "lizard --length 30"

# A lizard length limit: `-L 30`, `--length=30`, `-T length=30`, `-Tnloc=30`. Options are case-sensitive (`-l` picks a
# language). lizard's default of 1000 lines is no real limit.
_LENGTH_THRESHOLD = re.compile(r"(?:length|nloc)=(\d+)")


def _limits(argv: tuple[str, ...]) -> Iterator[tuple[str, int]]:
    """The function length limits in lizard's arguments, as (as given, lines)."""
    for word, following in zip(argv, (*argv[1:], ""), strict=True):
        name, equals, value = word.partition("=")
        given = value if equals else following
        if name in ("-L", "--length") and given.isdigit():
            yield (f"{name} {given}", int(given))
        elif word.startswith("-L") and word[2:].isdigit():
            yield (word, int(word[2:]))
        elif name in ("-T", "--Threshold") and (found := _LENGTH_THRESHOLD.fullmatch(given)):
            yield (f"{name} {given}", int(found[1]))
        elif word.startswith("-T") and (found := _LENGTH_THRESHOLD.fullmatch(word[2:])):
            yield (word, int(found[1]))


def _lizard(command: Command, _facts: Facts) -> Run | None:
    """lizard limits function length when given a limit; an unreachable limit counts as none (upstream #477)."""
    argv = resolved(command)
    if not starts_with(argv, ("lizard",)):
        return None
    limits = tuple(_limits(argv))
    return limited(active=bool(limits), unlimited=no_limit(limits))


def function_length_limiters(languages: frozenset[str]) -> tuple[Tool, ...]:
    """lizard, as a function length limiter of `languages`."""
    return (
        Tool(
            name="lizard",
            languages=languages,
            can={FUNCTION_LENGTH: {LIMITS: SUGGESTED_LIZARD}},
            claims=_lizard,
            definitions={FUNCTION_LENGTH: Definition(found=lambda _facts: (), describe="a --length limit")},
        ),
    )


__all__ = ["SUGGESTED_LIZARD", "function_length_limiters"]
