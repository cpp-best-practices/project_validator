"""The results of one project as Markdown (`--format markdown`): the score first when asked for, then a grid of checks
against the ecosystems in each of its units, the whole project's checks and the findings."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from project_validator.addresses import check_id, place_id
from project_validator.core import Placed, Status
from project_validator.ecosystems import applies_to
from project_validator.facts.auxiliary import auxiliary_label
from project_validator.losses import Lost, in_points
from project_validator.runner import Report
from project_validator.score import Score, floor_percent
from project_validator.views.common import dedupe, judged_places, place_label, score_parts
from project_validator.views.text import LOST_SLOTS, NEXT_STEPS
from project_validator.words import folder

MARKS: Mapping[Status, str] = {
    Status.PASS: "✅",
    Status.WARN: "⚠️",
    Status.FAIL: "❌",
    Status.ERROR: "❔",
    Status.SKIP: "⏭️",
}

_Column = tuple[str, str]  # (unit, ecosystem); a unit of "" is the whole project
_HEAD = (
    "# project_validator results",
    "",
    "✅ pass · ⚠️ warn · ❌ fail · ❔ unknown · ⏭️ skip · — does not apply",
)


def _md(text: str) -> str:
    """The text with every character markdown would read as markup escaped."""
    return "".join(f"\\{char}" if char in "\\`*_[]<>|~" else char for char in text)


def _columns(rows: Sequence[Report]) -> list[_Column]:
    places = [place for row in rows for place in row.result.places]
    units = {(place.unit, place.ecosystem) for place in places if place.unit}
    whole = {("", place.ecosystem) for place in places} - {("", ecosystem) for _, ecosystem in units}
    return sorted(units | whole, key=lambda column: (column[0] not in ("", "."), column[0], column[1]))


def _auxiliary(rows: Sequence[Report]) -> dict[_Column, tuple[str, ...]]:
    """What named each column's code auxiliary, from any check that judged it so: the column says it once."""
    found: dict[_Column, dict[str, None]] = {}
    for place in (place for row in rows for place in row.result.places if place.auxiliary):
        found.setdefault((place.unit, place.ecosystem), {}).update(dict.fromkeys(place.auxiliary))
    return {column: tuple(names) for column, names in found.items()}


def _heading(column: _Column, single_unit: bool, auxiliary: tuple[str, ...] = ()) -> str:
    unit, ecosystem = column
    name = ecosystem if single_unit or not unit else f"{ecosystem} in {folder(unit, slash=False)}"
    return _md(f"{name} ({auxiliary_label(auxiliary)})" if auxiliary else name)


def _cell(row: Report, column: _Column) -> str:
    places = row.result.places
    if not places:
        return MARKS[row.result.status] if column[1] in applies_to(row.check) else "—"
    ecosystem = column[1]
    by_place = {(place.unit, place.ecosystem): place for place in reversed(places)}
    found = by_place.get(column) or by_place.get(("", ecosystem))
    if found is None:
        return "—"
    tools = ", ".join(_md(tool) for tool in found.tools)
    return " ".join(part for part in (MARKS[found.result.status], tools) if part)


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    lines = [f"| {' | '.join(headers)} |", "|" + "---|" * len(headers)]
    return lines + [f"| {' | '.join(cells)} |" for cells in rows]


_NO_ECOSYSTEM = (
    "No ecosystem was recognised in this project: the checks of every project ran, and those of a language or format "
    "did not apply."
)


def _grid_section(reports: Sequence[Report]) -> list[str]:
    rows = [report for report in reports if report.check.languages]
    columns = _columns(rows)
    if not columns:
        return ["## Results by ecosystem", "", _NO_ECOSYSTEM] if rows else []
    single_unit = len({unit for unit, _ in columns}) == 1
    auxiliary = _auxiliary(rows)
    headers = ["Check", *(_heading(column, single_unit, auxiliary.get(column, ())) for column in columns)]
    body = [[f"`{row.check.name}`", *(_cell(row, column) for column in columns)] for row in rows]
    return ["## Results by ecosystem", "", *_table(headers, body)]


def _whole_project_section(reports: Sequence[Report]) -> list[str]:
    rows = [
        [f"`{r.check.name}`", f"{MARKS[r.result.status]} {_md(r.result.message)}"]
        for r in reports
        if not r.check.languages
    ]
    if not rows:
        return []
    return ["## Whole project", "", *_table(["Check", "Result"], rows)]


def _anchor(id_: str) -> str:
    """An anchor a link can point at (`#check-coverage`), as GitHub keeps one (see `project_validator.addresses`)."""
    return f'<a id="{id_}"></a>'


def _place_anchor(report: Report, place: Placed) -> str:
    return _anchor(place_id(report.check.name, place.ecosystem, place.unit))


def _finding(report: Report) -> list[str]:
    """A check's finding: its message and details; for one of several places, each place once, its details below.
    The check and each place it judged have their anchors."""
    result = report.result
    places = judged_places(report)
    check = _anchor(check_id(report.check.name))
    if len(places) <= 1:
        anchors = check + "".join(_place_anchor(report, place) for place in places)
        return [
            f"- {MARKS[result.status]} {anchors}`{report.check.name}`: {_md(result.message)}",
            *(f"  - {_md(detail)}" for detail in result.details),
        ]
    lines = [f"- {MARKS[result.status]} {check}`{report.check.name}`"]
    for place in places:
        label = f"{_place_anchor(report, place)}{_md(place_label(place))}"
        lines.append(f"  - {MARKS[place.result.status]} {label}: {_md(place.result.message)}")
        lines.extend(f"    - {_md(detail)}" for detail in dedupe(place.result.details))
    return lines


def _findings_section(reports: Sequence[Report]) -> list[str]:
    lines = [
        line
        for report in reports
        if report.result.status in (Status.WARN, Status.FAIL, Status.ERROR)
        for line in _finding(report)
    ]
    return ["## Findings", "", *lines] if lines else []


def _in_cell(text: str) -> str:
    """Text the validator writes, kept as Markdown (its `code` spans too), with what would end a table cell
    escaped."""
    return text.replace("|", "\\|")


def _breakdown(scored: Score) -> list[str]:
    lines: list[str] = []
    for heading, rows in score_parts(scored):
        body = [
            [_md(name), f"{floor_percent(percent)}%", f"{round(filled, 2):g} of {round(slots, 2):g}"]
            for name, percent, filled, slots in rows
        ]
        lines += ["", f"### By {heading}", "", *_table([heading.capitalize(), "Gates in place", "Slots filled"], body)]
    return lines


def _next_steps(scored: Score) -> list[str]:
    if not scored.next_steps:
        return []
    body = [
        [
            f"+{step.points:.1f}",
            f"{_anchor(step.id)}`{step.check}`",
            _md(step.where or "the whole project"),
            _md(step.hint or step.message),
        ]
        for step in scored.next_steps[:NEXT_STEPS]
    ]
    return ["", "### Next steps", "", *_table(["Points", "Gate", "Where", "What to do"], body)]


def _lost_slots(slots: Sequence[Lost]) -> str:
    named = [_md(lost.describe()) for lost in slots[:LOST_SLOTS]]
    if len(slots) > LOST_SLOTS:
        named.append(f"and {len(slots) - LOST_SLOTS} more")
    return "<br>".join(named)


def _losses(scored: Score) -> list[str]:
    if not (found := scored.losses()):
        return []
    body = [
        [f"-{in_points(each.points)}", _md(each.title), _in_cell(each.correct), _lost_slots(each.slots)]
        for each in found
    ]
    return ["", "### Where points are lost", "", *_table(["Points", "Cause", "What corrects it", "Slots"], body)]


def score_section(scored: Score) -> list[str]:
    """`## Score`: the percent and the gates in place, the breakdown, the next steps and where points are lost, each
    a table."""
    head, _, rest = scored.summary().partition(" · ")
    summary = f"**{head}** · {_md(rest)}" if rest else f"**{head}**"
    return ["## Score", "", summary, *_breakdown(scored), *_next_steps(scored), *_losses(scored)]


def render_grid(reports: Sequence[Report], *, scored: Score | None = None) -> str:
    """Render the reports as markdown sections: the score when `scored`, the grid, the whole-project table and the
    findings."""
    sections = [
        section
        for section in (
            score_section(scored) if scored is not None else [],
            _grid_section(reports),
            _whole_project_section(reports),
            _findings_section(reports),
        )
        if section
    ]
    if not sections:
        return ""
    return "\n".join(["\n".join(_HEAD) + "\n", *("\n".join(lines) + "\n" for lines in sections)])
