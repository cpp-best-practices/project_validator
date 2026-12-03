"""The tooling score (upstream #295), version 1: how many of the quality gates that apply to a project are in place.

**100% means every gate that applies to each part of the project is in place.** A part is a language in a unit (one
check's result there is a *slot*); the gates of the whole project (a licence, CI) are one slot each.

- **Fill.** A passing slot is filled, a warning half filled, anything else empty. A skip is not a slot (the gate does
  not apply), and an error stays one: hiding something never helps. An error fills what the facts that were read
  earn (`Result.floor`, upstream #478), so deleting what could not be read never raises the score. A slot whose tools
  reach only part of the product's code (`Result.share`, upstream #333) is filled by the share of its lines they
  reach.
- **Weight.** A check's priority (`PRIORITY`, upstream #492) multiplies its slots' weight: the gates that find
  defects most directly weigh most, the ones that find none least. A language's core slots weigh its share of its
  unit's product lines (`sizes`), at least `FLOOR` (upstream #331); every language is still asked for every gate.
  Every slot of a unit also weighs the unit's share of the whole project's product lines (`unit_sizes`), at least
  `FLOOR` too (upstream #483), so a 6-line helper unit weighs a tenth of the product, not as much. Auxiliary code
  (`--auxiliary`) weighs half, never more than its language's core slots, and is not asked for the gates of the
  product alone (`NOT_FOR_AUXILIARY`: fuzzing tests, measuring their coverage, ...). Cosmetic checks (`COSMETIC`)
  are reported, not scored. The defects the validator finds itself (`FINDINGS`) only take points away: only the
  processes a project puts in place earn them.
- **Pooled.** `percent = 100 * filled / slots`: a folder of data files with one gate weighs one slot.
- **Extra credit**, only for gates where more tools find more (`EXTRA_CREDIT`: analysers, scanners, auditors,
  fuzzers, sanitizers, type checkers): a second distinct tool in a slot earns a quarter slot more, a third a tenth;
  tools of one family (ruff and flake8; golangci-lint and the linters it bundles) count once. It is **held** until
  every slot is filled, so passing 100% always means every gate is in place.

A next step is every slot not filled, with the points filling it is worth: the most first.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from project_validator import policy_tables
from project_validator.addresses import place_id, step_id
from project_validator.core import FILLS, Result, Status, filled_by
from project_validator.facts import Facts
from project_validator.hints import hint
from project_validator.judging import NOT_FOR_AUXILIARY
from project_validator.runner import Report
from project_validator.strength import COVERED, TurnedOff

if TYPE_CHECKING:
    from project_validator.losses import Losses

# 2: each language's slots weigh its share of its unit's code (upstream #331).
# 3: what the validator finds itself (`FINDINGS`) earns nothing; 4: tools' strength weighs their slots.
# 5: style disables cost nothing; 6: ruff's linter and flake8 are one family, as `FAMILIES` meant (upstream #440).
# 7: a comment turning off lint rules that find no bugs costs nothing, each rule's comments are held below turning the
# rule off, and a slot is filled as far as its strongest tool is strong (upstream #295).
# 8: levels are gone; a check's priority weighs its slots (upstream #492).
# 9: the gates that find defects outweigh formatting, and a language with no product lines weighs the floor.
# 10: an unknown gate fills what the facts that were read earn (upstream #478).
# 11: mutation testing weighs as the other gates that find what the tests miss.
# 12: a unit's slots weigh its share of the project's product lines (upstream #483).
# 13: jscpd with no threshold exits 0 whatever it finds, so copy-paste detection by it is a warning (upstream #477).
SCORE_VERSION = "13"
# The digest of the scored policy files (`policy_tables.SCORED`) this version stands for: a test fails when they change
# without a new SCORE_VERSION, and gives the new digest to put here.
POLICY_DIGEST = "1d1091eeb912dce7"

# The tables are policy, with the comments that say why: policy/score.toml (upstream #440).
_TABLE = policy_tables.load("score")
# What each check in a priority group has its slots multiplied by: its group's weight. Every other check's weigh
# `DEFAULT_PRIORITY`.
PRIORITY: Mapping[str, float] = {
    check: group["weight"] for group in _TABLE["priority"]["groups"].values() for check in group["checks"]
}
DEFAULT_PRIORITY: float = _TABLE["priority"]["default"]

# Reported, never scored.
COSMETIC = frozenset(_TABLE["unscored"]["cosmetic"])
# Defects the validator finds itself: they can take points away but never add them.
FINDINGS = frozenset(_TABLE["unscored"]["findings"])
# The checks that never earn points: the cosmetic ones are not scored at all.
UNSCORED = COSMETIC | FINDINGS
# The gates where each more tool finds more, and the extra credit of the 2nd, 3rd, ... distinct tool family in a slot.
EXTRA_CREDIT = frozenset(_TABLE["extra_credit"]["checks"])
EXTRA: tuple[float, ...] = tuple(_TABLE["extra_credit"]["steps"])
# Tools that are one tool for the extra credit: reimplementations of each other's rules.
FAMILIES: Mapping[str, str] = dict(_TABLE["families"])

CORE, AUXILIARY, PROJECT = "core", "auxiliary", "project"
_WEIGHT: Mapping[str, float] = dict(_TABLE["tiers"])
# The least a language's core slots weigh, whatever its share of its unit's code, and the least a unit's slots weigh,
# whatever its share of the project's: a gap in a small language, or a small unit, still costs.
FLOOR: float = _TABLE["weights"]["floor"]

# Each language's (an ecosystem's, by its label) share of its unit's product lines: (label, unit) -> share.
type Sizes = Mapping[tuple[str, str], float]
# Each unit's share of the whole project's product lines: unit -> share.
type UnitSizes = Mapping[str, float]


def weight_of(tier: str) -> float:
    """What a slot of `tier` (`CORE`, `AUXILIARY`, `PROJECT`) weighs, before its language's share."""
    return _WEIGHT[tier]


def priority_of(check: str) -> float:
    """What `check`'s slots are multiplied by (see `PRIORITY`)."""
    return PRIORITY.get(check, DEFAULT_PRIORITY)


def family(tool: str) -> str:
    """The family a tool counts in for the extra credit: a bundled linter's bundle (`golangci-lint's gosec`), a
    reimplementation's original, else the tool itself."""
    bundle, separator, _ = tool.partition("'s ")
    return bundle if separator else FAMILIES.get(tool, tool)


@dataclass(frozen=True, slots=True, kw_only=True)
class Cell:
    """One slot: a check's result for a language in a unit (or for the whole project)."""

    check: str
    ecosystem: str  # "" for the whole project
    unit: str  # "" for the whole project
    tier: str
    status: Status
    tools: tuple[str, ...]
    message: str = ""
    hint: str = ""
    # The share of the gate's code its tools reach (see `Result.share`), which fills a passing slot that far.
    share: float = 1.0
    # For an unknown slot, what the known facts alone fill (see `Result.floor`).
    floor: float = 0.0
    # The language's share of its unit's product lines (see `sizes`), which a core slot weighs, at least `FLOOR`.
    size: float = 1.0
    # The unit's share of the project's product lines (see `unit_sizes`), which its slots weigh, at least `FLOOR`.
    unit_size: float = 1.0
    # Each of its tools' strength (see `project_validator.strength`), in the order of `tools`: none when nothing weakens
    # them.
    strengths: tuple[float, ...] = ()

    @property
    def strength(self) -> float:
        """Its strongest tool's strength: the slot is filled only when it is at least `COVERED`."""
        return max(self.strengths, default=1.0)

    @property
    def passes(self) -> bool:
        """Whether the gate is in place: it passes, and its strongest tool is strong enough (see `COVERED`)."""
        return self.status is Status.PASS and self.strength >= COVERED

    @property
    def power(self) -> float:
        """Its tools' mean strength, by which its extra credit is scaled."""
        return sum(self.strengths) / len(self.strengths) if self.strengths else 1.0

    @property
    def weight(self) -> float:
        """Its tier's weight by its priority; a core slot's by its language's size and its unit's too, and an
        auxiliary slot's never more than the same language's core slot would weigh, so naming code auxiliary never
        makes its gaps cost more."""
        size = max(FLOOR, self.size)
        if self.tier == CORE:
            tier = weight_of(CORE) * size
        elif self.tier == AUXILIARY:
            tier = min(weight_of(AUXILIARY), weight_of(CORE) * size)
        else:
            return weight_of(self.tier) * priority_of(self.check)
        return tier * max(FLOOR, self.unit_size) * priority_of(self.check)

    @property
    def reach(self) -> float:
        """How far the gate is in place, before its tools' strength: a finding's (`FINDINGS`) slot, there only when it
        found a defect, never; nor one whose strongest tool is turned off more than half (see `COVERED`)."""
        if self.check in FINDINGS or self.strength < COVERED:
            return 0.0
        return filled_by(self.status, self.share, self.floor)

    @property
    def fill(self) -> float:
        """How much of the slot is filled: as far as the gate is in place, and as far as its strongest tool is strong,
        so that whatever turns a tool off shows in the score."""
        return self.reach * self.strength

    @property
    def filled(self) -> float:
        return self.weight * self.fill

    def lacks(self) -> Iterator[tuple[str, float]]:
        """What the slot lacks, in slots, by cause (see `project_validator.losses`): together, its weight less what it
        fills."""
        found = FILLS.get(self.status, 0.0)
        if self.check in FINDINGS:
            yield "found", self.weight
        elif self.status is Status.ERROR:
            yield "unknown", self.weight * (1.0 - self.reach)
            yield "turned-off", self.weight * self.reach * (1.0 - self.strength)
        elif not found:
            yield "failing", self.weight
        elif self.strength < COVERED:
            yield "turned-off", self.weight
        else:
            yield "warning", self.weight * (1.0 - found)
            yield "reach", self.weight * found * (1.0 - self.share)
            yield "turned-off", self.weight * found * self.share * (1.0 - self.strength)

    @property
    def families(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(family(tool) for tool in self.tools))

    @property
    def extra(self) -> float:
        """The extra credit the slot earns, in slots: for each distinct tool family past the first, in a gate where
        more tools find more."""
        if self.check not in EXTRA_CREDIT or not self.reach:
            return 0.0
        return sum(EXTRA[: max(0, len(self.families) - 1)]) * self.weight * self.reach * self.power

    def as_dict(self) -> dict[str, object]:
        return {
            "check": self.check,
            "ecosystem": self.ecosystem,
            "unit": self.unit,
            "place": place_id(self.check, self.ecosystem, self.unit),
            "tier": self.tier,
            "status": str(self.status),
            "tools": list(self.tools),
            "weight": self.weight,
            "filled": self.filled,
            "extra": _number(self.extra),
            "strength": _number(self.strength),
        }


def where(ecosystem: str, unit: str) -> str:
    """`C++ in lib`: a slot's language and unit, leaving out the project's root and the whole project's own gates."""
    return " in ".join(part for part in (ecosystem, {"": "", ".": ""}.get(unit, unit)) if part)


@dataclass(frozen=True, slots=True, kw_only=True)
class NextStep:
    """A slot not filled, and what filling it is worth."""

    check: str
    ecosystem: str
    unit: str
    tier: str
    status: Status
    points: float  # how much the percent rises
    message: str = ""
    hint: str = ""

    @property
    def where(self) -> str:
        return where(self.ecosystem, self.unit)

    def describe(self, *, worth: bool = True) -> str:
        """`coverage (C++ in lib): +4.2 points; consider running gcovr in CI`; without what it is `worth` for a view
        that shows the points beside it, `coverage (C++ in lib): consider running gcovr in CI`."""
        where = f"{self.check} ({self.where})" if self.where else self.check
        said: list[str] = []
        if worth:
            said.append(f"+{_points(self.points)} points")
        if self.hint:
            said.append(self.hint)
        return f"{where}: {'; '.join(said)}" if said else where

    @property
    def id(self) -> str:
        """Where the step is listed (see `project_validator.addresses`)."""
        return step_id(self.check, self.ecosystem, self.unit)

    @property
    def place(self) -> str:
        """Where the result of the slot it fills is shown."""
        return place_id(self.check, self.ecosystem, self.unit)

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "check": self.check,
            "ecosystem": self.ecosystem,
            "unit": self.unit,
            "place": self.place,
            "tier": self.tier,
            "status": str(self.status),
            "points": round(self.points, 2),
            "message": self.message,
            "hint": self.hint,
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class Score:
    filled: float
    slots: float
    extra_slots: float
    cells: tuple[Cell, ...]
    next_steps: tuple[NextStep, ...] = field(default=())
    # What weakens each tool: (what its configuration turns off, what the comments in the code do), as
    # `project_validator.strength.causes` says.
    weakened: Mapping[str, tuple[float, float]] = field(default_factory=dict)

    @property
    def base(self) -> float:
        """The share of the slots filled, in percent."""
        return 100.0 * self.filled / self.slots if self.slots else 100.0

    @property
    def complete(self) -> bool:
        return math.isclose(self.filled, self.slots)

    @property
    def extra(self) -> float:
        """The extra credit, in percent: counted once every slot is filled."""
        return 100.0 * self.extra_slots / self.slots if self.slots and self.complete else 0.0

    @property
    def held(self) -> float:
        """The extra credit earned but held until every slot is filled, in percent."""
        return 100.0 * self.extra_slots / self.slots if self.slots and not self.complete else 0.0

    @property
    def percent(self) -> float:
        return 100.0 + self.extra if self.complete else self.base

    @property
    def gates(self) -> int:
        return sum(1 for cell in self.cells if cell.fill)

    def summary(self) -> str:
        """`87% · 41 of 47 gates in place`."""
        head = f"{floor_percent(self.percent)}%"
        if self.complete:
            gates = f"all {len(self.cells)} gates in place"
            return f"{head} · {gates}, +{_credit(self.extra)} extra credit" if self.extra else f"{head} · {gates}"
        gates = f"{self.gates} of {len(self.cells)} gates in place"
        held = f" (+{_credit(self.held)} extra credit held until every gate is in place)" if self.held else ""
        return f"{head} · {gates}{held}"

    def _tally(self, key: Callable[[Cell], str]) -> dict[str, tuple[float, float]]:
        """`key` of each slot -> (filled, slots)."""
        found: dict[str, tuple[float, float]] = {}
        for cell in self.cells:
            filled, slots = found.get(key(cell), (0.0, 0.0))
            found[key(cell)] = (filled + cell.filled, slots + cell.weight)
        return found

    def breakdown(self) -> dict[str, tuple[float, float]]:
        """Language -> (filled, slots); the whole project's own gates are under ""."""
        return self._tally(lambda cell: cell.ecosystem)

    def units(self) -> dict[str, tuple[float, float]]:
        """Unit -> (filled, slots), for a project of several (upstream #295); the whole project's own gates are under
        ""."""
        return self._tally(lambda cell: cell.unit)

    @property
    def several_units(self) -> bool:
        return len({cell.unit for cell in self.cells} - {""}) > 1

    def losses(self) -> tuple[Losses, ...]:
        """Where the score loses its points, by cause, the heaviest first (see `project_validator.losses`)."""
        from project_validator.losses import losses  # it reads the cells this module defines

        return losses(self)

    def as_dict(self) -> dict[str, object]:
        return {
            "version": SCORE_VERSION,
            "percent": round(self.percent, 2),
            "base": round(self.base, 2),
            "extra": round(self.extra, 2),
            "held": round(self.held, 2),
            "filled": _number(self.filled),
            "slots": _number(self.slots),
            "summary": self.summary(),
            "breakdown": {name: [_number(a), _number(b)] for name, (a, b) in self.breakdown().items()},
            "units": {name: [_number(a), _number(b)] for name, (a, b) in self.units().items()},
            "cells": [cell.as_dict() for cell in self.cells],
            "next_steps": [step.as_dict() for step in self.next_steps],
            "losses": [lost.as_dict() for lost in self.losses()],
        }


def _number(value: float) -> float | int:
    return int(value) if float(value).is_integer() else round(value, 2)


def floor_percent(value: float) -> int:
    """A percent as the score shows it: whole points, rounded down (99.9999999 is 100)."""
    return math.floor(round(value, 6))


def _credit(value: float) -> str:
    """Extra credit, in percent: a tenth below one point, whole points above."""
    return f"{value:.1f}" if value < 1 else str(floor_percent(value))


def _points(value: float) -> str:
    return str(_number(round(value, 1)))


def _product_lines(facts: Facts) -> tuple[dict[tuple[str, str], int], dict[str, int]]:
    """The product lines of each ecosystem in each unit it is in ((label, unit) -> lines), and of each unit (every
    unit, with none for a unit of no product's code), by the source files' lines; test, tooling, example and vendored
    code count for none."""
    from project_validator.ecosystems import registered
    from project_validator.facts.roles import role
    from project_validator.facts.structure import ContentLanguages, SourceFile, Unit
    from project_validator.facts.tools import owner

    units = tuple(found.directory for found in facts.of(Unit)) or (".",)
    labels = {language: ecosystem.label for ecosystem in registered() for language in ecosystem.languages}
    lines: dict[tuple[str, str], int] = {}
    totals = dict.fromkeys(units, 0)
    for source in facts.of(SourceFile):
        if source.language not in labels:
            continue
        unit = owner(str(PurePosixPath(source.path).parent), units)
        key = (labels[source.language], unit)
        counted = source.lines if source.role == "product" else 0
        lines[key] = lines.get(key, 0) + counted
        totals[unit] = totals.get(unit, 0) + counted
    # What an ecosystem's probe finds outside the product's folders (XSLT among test data) is no product line of its.
    for content in facts.of(ContentLanguages):
        if role(content.origin.path, directory=True) != "product":
            lines.setdefault((content.ecosystem, owner(content.origin.path, units)), 0)
    return lines, totals


def sizes(facts: Facts) -> dict[tuple[str, str], float]:
    """Each ecosystem's share of the product lines of each unit it is in (its languages' and formats' together), by
    the source files' lines; test, tooling, example and vendored code count for none, so a language of only those
    (pandas' XSLT test data, which its probe finds) has a share of 0 and weighs the floor. A unit with no product
    lines has no shares."""
    lines, totals = _product_lines(facts)
    return {key: count / totals[key[1]] for key, count in lines.items() if totals.get(key[1])}


def unit_sizes(facts: Facts) -> dict[str, float]:
    """Each unit's share of the whole project's product lines, counted as `sizes` counts them: a unit of only tests,
    tooling or examples has a share of 0 and weighs the floor. A project with no product lines has no shares."""
    _, totals = _product_lines(facts)
    whole = sum(totals.values())
    return {unit: count / whole for unit, count in totals.items()} if whole else {}


def _report_cells(report: Report, sizes_: Sizes, units: UnitSizes) -> Iterator[Cell]:
    """The report's slots: one per place that does not skip, or one for a check of the whole project; auxiliary
    places of the product's own gates, and unscored checks, are left out."""
    name = report.check.name
    if name in COSMETIC or (name in FINDINGS and report.result.status is Status.PASS):
        return
    result = report.result
    if not result.places:
        if result.status is not Status.SKIP:
            yield _cell(name, "", "", PROJECT, result, ())
        return
    for place in result.places:
        tier = AUXILIARY if place.auxiliary else CORE
        if place.result.status is Status.SKIP or (tier == AUXILIARY and name in NOT_FOR_AUXILIARY):
            continue
        if name in FINDINGS and place.result.status is Status.PASS:
            continue  # no defect found here: nothing to take away
        cell = _cell(name, place.ecosystem, place.unit, tier, place.result, place.tools)
        size = sizes_.get((place.ecosystem, place.unit), 1.0)
        yield replace(cell, size=size, unit_size=units.get(place.unit, 1.0))


def _cell(check: str, ecosystem: str, unit: str, tier: str, result: Result, tools: tuple[str, ...]) -> Cell:
    return Cell(
        check=check,
        ecosystem=ecosystem,
        unit=unit,
        tier=tier,
        status=result.status,
        tools=tools,
        message=result.message,
        hint=hint(result.details),
        share=result.share,
        floor=result.floor,
    )


def _rank(step: NextStep) -> tuple[float, str, str, str]:
    """The most points first; steps worth as much by check, then language, then unit."""
    return (-round(step.points, 6), step.check, step.ecosystem, step.unit)


_WEAKENED = "its tools are turned off more than half (strength {strength:.2f})"
_WEAKENED_HINT = "turn back on what their configuration and the code's suppressions turn off, and fix what they find"


def _next_steps(cells: Sequence[Cell], slots: float) -> Iterator[NextStep]:
    return (
        NextStep(
            check=cell.check,
            ecosystem=cell.ecosystem,
            unit=cell.unit,
            tier=cell.tier,
            status=cell.status,
            points=100.0 * (cell.weight - cell.filled) / slots,
            message=cell.message if cell.status is not Status.PASS else _WEAKENED.format(strength=cell.strength),
            hint=cell.hint if cell.status is not Status.PASS else _WEAKENED_HINT,
        )
        for cell in cells
        if not cell.passes
    )


def _weighed(cells: Iterable[Cell], strengths: Mapping[str, float]) -> tuple[Cell, ...]:
    """The cells, each with its tools' `strengths` (a tool not given is at full strength)."""
    return tuple(
        replace(cell, strengths=tuple(strengths.get(tool, 1.0) for tool in cell.tools))
        if any(tool in strengths for tool in cell.tools)
        else cell
        for cell in cells
    )


# The fewest points a re-enabling step must be worth to be shown.
SMALLEST_STEP: float = _TABLE["next_steps"]["smallest_step"]


def _restored(cell: Cell, off: TurnedOff) -> Cell:
    """`cell` with what `off` turns off of its tool turned back on."""
    found = cell.strengths or (1.0,) * len(cell.tools)
    strengths = (
        min(1.0, strength + off.weight) if tool == off.tool else strength
        for tool, strength in zip(cell.tools, found, strict=True)
    )
    return replace(cell, strengths=tuple(strengths))


def _reenabled(cells: Sequence[Cell], slots: float, turned: Iterable[TurnedOff]) -> Iterator[NextStep]:
    """A next step for each diagnostic that finds bugs a tool's configuration turns off, where turning it back on
    restores points: the slots of the tool's gates filled again, or their extra credit."""
    for off in turned:
        found = [cell for cell in cells if off.tool in cell.tools and cell.status is Status.PASS]
        restored = (_restored(cell, off) for cell in found)
        gained = sum(new.filled + new.extra - old.filled - old.extra for old, new in zip(found, restored, strict=True))
        points = 100.0 * gained / slots
        if points >= SMALLEST_STEP:
            yield NextStep(
                check=found[0].check,
                ecosystem=found[0].ecosystem,
                unit=found[0].unit,
                tier=found[0].tier,
                status=found[0].status,
                points=points,
                message=f"re-enable {off.diagnostic} in {off.path} ({off.tool})",
                hint=f"re-enable {off.diagnostic} in {off.path} and fix what {off.tool} finds"
                + (f"; {off.why}" if off.why else ""),
            )


def score(
    reports: Iterable[Report],
    sizes: Sizes | None = None,
    strengths: Mapping[str, float] | None = None,
    turned_off: Iterable[TurnedOff] = (),
    weakened: Mapping[str, tuple[float, float]] | None = None,
    units: UnitSizes | None = None,
) -> Score:
    """The score of a run, from its reports. Each check's slots weigh its priority (see `PRIORITY`); each language's
    core slots weigh its `sizes` share (see `sizes`), at least `FLOOR`, and a language with no share given weighs in
    full; each unit's slots weigh its `units` share (see `unit_sizes`), at least `FLOOR`, and a unit with no share
    given weighs in full. Each tool's `strengths` (see `project_validator.strength`) weigh the slots it fills: a tool
    not given is at full strength."""
    found = (cell for report in reports for cell in _report_cells(report, sizes or {}, units or {}))
    cells = _weighed(found, strengths or {})
    slots = sum(cell.weight for cell in cells)
    steps = (*_next_steps(cells, slots), *_reenabled(cells, slots, turned_off))
    return Score(
        filled=sum(cell.filled for cell in cells),
        slots=slots,
        extra_slots=sum(cell.extra for cell in cells),
        cells=cells,
        next_steps=tuple(sorted(steps, key=_rank)),
        weakened=dict(weakened or {}),
    )


def _not_in_place(found: Score, check: str) -> str | None:
    """`tests-run: 2 of 5 slots not in place`: how far `check` is from every slot of it passing; None when none falls
    short, or it has no slot (it does not apply)."""
    slots = [cell for cell in found.cells if cell.check == check]
    if missing := sum(1 for cell in slots if not cell.passes):
        return f"{check}: {missing} of {len(slots)} slots not in place"
    return None


def shortfalls(found: Score, *, require: Iterable[str] = (), min_completeness: float | None = None) -> list[str]:
    """How the score falls short of the floors `--require` and `--min-completeness` set (none when it meets them, or
    none is set). A required check needs every slot of it to pass (see `Cell.passes`); one with no slot is met.
    Completeness is the share of the gates in place: extra credit is no completeness."""
    short = [reason for check in require if (reason := _not_in_place(found, check)) is not None]
    if min_completeness is not None and found.base < min_completeness:
        short.append(
            f"{_number(found.base)}% of the gates in place is below --min-completeness {_number(min_completeness)}"
        )
    return short


__all__ = [
    "COSMETIC",
    "DEFAULT_PRIORITY",
    "EXTRA",
    "EXTRA_CREDIT",
    "FAMILIES",
    "FINDINGS",
    "FLOOR",
    "NOT_FOR_AUXILIARY",
    "POLICY_DIGEST",
    "PRIORITY",
    "SCORE_VERSION",
    "SMALLEST_STEP",
    "UNSCORED",
    "Cell",
    "NextStep",
    "Score",
    "family",
    "floor_percent",
    "priority_of",
    "score",
    "shortfalls",
    "sizes",
    "unit_sizes",
    "weight_of",
]
