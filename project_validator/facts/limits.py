"""The function length aspect of tools (see `project_validator.facts.tools`): a run limits how long functions may be,
with a measuring tool told a limit (lizard) or with a linter's rule (clang-tidy's readability-function-size, RuboCop's
Metrics/MethodLength).

A linter limits function length only while its rule is on: some rules are on by default unless the project's settings
turn them off, others only once the settings turn them on. Limiters are ordinary `Tool`s; `limiter` only spells them.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from project_validator import policy_tables
from project_validator.facts import Command, Facts, Setting
from project_validator.facts.tools import Claim, Definition, Run, Tool, provided

FUNCTION_LENGTH = "function-length"
# `measures`: the run measures functions (a limiter whose limit is off, which fails on nothing). `limits`: it fails on
# a function longer than its limit.
MEASURES = "measures"
LIMITS = "limits"


def _none(_facts: Facts) -> Sequence[Setting]:
    return ()


def _never(_command: Command) -> bool:
    return False


def _limited(_facts: Facts) -> str:
    return ""


@dataclass(frozen=True, slots=True, kw_only=True)
class Rule:
    """A linter's rule that limits function length: `enabled`, the settings that turn it on, and `disabled`, those
    that turn it off; `default`, whether it is on without either; `flagged`, whether a command turns it on itself
    (`phpmd src text codesize`). `describe` says how to turn it on."""

    describe: str
    enabled: Callable[[Facts], Sequence[Setting]] = _none
    disabled: Callable[[Facts], Sequence[Setting]] = _none
    default: bool = False
    flagged: Callable[[Command], bool] = _never
    # Why its limits let every function through, when they do (see `unlimited`): it can fail on nothing.
    unlimited: Callable[[Facts], str] = _limited


def limited(
    *, active: bool = True, read: Sequence[Setting | str] = (), heuristic: bool = False, unlimited: str = ""
) -> Run:
    """A run that limits function length, or, not `active`, one that only measures it (a limiter without a limit).
    `unlimited` says why its limit lets every function through, when it does: the run can't fail CI (upstream #477)."""
    run = provided(FUNCTION_LENGTH, MEASURES, LIMITS if active else None, read=read, heuristic=heuristic)
    return replace(run, advisory=unlimited) if active and unlimited else run


def no_limit(limits: Iterable[tuple[str, int]]) -> str:
    """Why the `limits` (each as given, and its number of lines or statements) let every function through: each is at
    least policy/thresholds.toml's `no_limit_from`, or negative (off); else "", and "" for none (upstream #477)."""
    limits = tuple(limits)
    least = policy_tables.load("thresholds")["function_length"]["no_limit_from"]
    if not limits or any(0 <= number < least for _, number in limits):
        return ""
    return f"its limit lets every function through: {', '.join(given for given, _ in limits)}"


def unlimited(tool: str, limits: Mapping[str, int | None]) -> Callable[[Facts], str]:
    """Why the settings of `tool` let every function through (see `no_limit`): the `limits` by key (which matches a
    setting's key, or its end after a dot: `funlen.lines` matches `linters-settings.funlen.lines`), each with the
    limit the tool keeps when it is not set (None: none). Nothing is judged when none is set."""

    def why(facts: Facts) -> str:
        found: dict[str, tuple[str, int]] = {}
        for setting in facts.settings(tool):
            key = next((key for key in limits if setting.key == key or setting.key.endswith(f".{key}")), None)
            if key is not None and (number := _number(setting.value)) is not None:
                found.setdefault(key, (f"{setting.key}: {number}", number))
        kept = ((f"{key}: {limit} by default", limit) for key, limit in limits.items() if key not in found and limit)
        return no_limit((*found.values(), *kept)) if found else ""

    return why


def _written(value: object) -> str:
    """A setting's value as its file writes it: `false`, not Python's `False`; a list as `[a, b]`."""
    if isinstance(value, tuple):
        return f"[{', '.join(map(_written, value))}]"
    return str(value).lower() if isinstance(value, bool) else str(value)


def _number(value: object) -> int | None:
    try:
        return int(str(value))
    except ValueError:
        return None


def _definition(name: str, rule: Rule) -> Definition:
    """Where the project turns `rule` on; a setting that turns it off defines no limit, and the findings name it
    (upstream #596)."""
    return Definition(
        found=lambda facts: (setting.path for setting in rule.enabled(facts)),
        default=rule.default,
        describe=rule.describe,
        placeholders=lambda facts: (
            (setting.path, f"{setting.path} turns {name} off ({setting.key}: {_written(setting.value)})")
            for setting in rule.disabled(facts)
        ),
    )


def limiter(
    *, name: str, languages: frozenset[str], how: str, runs: Claim, rule: Rule, reads: tuple[str, ...] = ()
) -> Tool:
    """A linter whose `rule` limits function length, run as the linter's own claim `runs` reads (any aspect): `how`
    to run it with the rule on."""

    def claims(command: Command, facts: Facts) -> Run | None:
        run = runs(command, facts)
        if run is None:
            return None
        on, off = rule.enabled(facts), rule.disabled(facts)
        active = rule.flagged(command) or bool(on) or (rule.default and not off)
        read: tuple[Setting | str, ...] = (*run.read, *(on or off))
        return limited(active=active, read=read, heuristic=run.heuristic, unlimited=rule.unlimited(facts))

    definition = _definition(name, rule)
    return Tool(
        name=name,
        languages=languages,
        can={FUNCTION_LENGTH: {LIMITS: how}},
        claims=claims,
        reads=reads,
        definitions={FUNCTION_LENGTH: definition},
    )


__all__ = ["FUNCTION_LENGTH", "LIMITS", "MEASURES", "Rule", "limited", "limiter", "no_limit", "unlimited"]
