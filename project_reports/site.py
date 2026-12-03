"""The project reports' pages, for the documentation site (`tests/build_site.py --project-reports DATA`) to render with
its navigation and style: each page's source by site path (a title heading, then HTML), and the files served as they
are.

    project-reports/index.html                     every project's report, by name, with tabs to filter
    project-reports/projects/<owner>--<repo>.html  a project: its score, history, what changed, next steps, every gate
    project-reports/reports/<owner>--<repo>.html   its full HTML report, from the night it was scored
    project-reports/badges/<owner>--<repo>.json    a shields.io endpoint: `project_validator | 91%`
    project-reports/data/latest.json               every project's numbers, for anyone to use (the `project-reports`
                                                   JSON format: project_validator/schemas)

The index is a directory of reports, not a ranking (upstream #455): sorted by name, sortable by any column, with no
position, and each row's change is the project's own since its last report. Tabs filter it by language, by kind (the
entry's) and by size (`SIZES`, by the product's lines of code). Everything the projects supply is escaped.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path

from project_reports import Entry
from project_reports.history import latest, movement, points_since, previous, read_history, scored
from project_validator.addresses import place_id, step_id
from project_validator.cli import versioned
from project_validator.core import Status
from project_validator.losses import in_points
from project_validator.score import SCORE_VERSION, floor_percent, where
from project_validator.views.html import bar, bullets, e, pill, ring, table, with_code

# Where the pages are on the site.
SITE = "project-reports"
NEXT_STEPS = 10
# The sizes a project's product code is filtered by, by its lines: under each bound, that size; past the last, large.
SIZES = ((10_000, "small"), (100_000, "medium"))
LARGE = "large"
SPARKLINE_NIGHTS = 60
# A badge's color, by the quarter of the gates in place: the last, bright green, is every gate in place.
_BADGE_COLORS = ("red", "orange", "yellow", "yellowgreen", "brightgreen")
_BADGE_BAND = 25


def size(lines: object) -> str:
    """The size a project of `lines` lines of product code is filtered by; "" when it was never measured."""
    if not isinstance(lines, int):
        return ""
    return next((name for bound, name in SIZES if lines < bound), LARGE)


def percent(value: object) -> str:
    """A score's percent as the pages show it: floored, so 99.9% is never shown as 100%."""
    return f"{math.floor(round(float(value), 6))}%" if isinstance(value, int | float) else "-"


def _score(result: Mapping[str, object]) -> Mapping[str, object] | None:
    return scored(result)


def _unscored(result: Mapping[str, object]) -> str:
    """Why a result has no score to show: its error, or the earlier score version that scored it."""
    found = result.get("score")
    if isinstance(found, dict):
        return f"scored by score version {found.get('version')}; this version scores it next"
    return str(result.get("error", "no result"))


def _slug(name: str) -> str:
    return name.replace("/", "--")


def _number(value: object) -> float:
    return float(value) if isinstance(value, int | float) else 0.0


def _score_cell(scored: Mapping[str, object] | None) -> str:
    if scored is None:
        return '<span class="muted">-</span>'
    return f'<div class="scorebar">{bar(_number(scored["percent"]))}<strong>{percent(scored["percent"])}</strong></div>'


def _row(result: Mapping[str, object], before: Mapping[str, object] | None, changes: Sequence[str], kind: str) -> str:
    """A project's row: what a column is sorted by, when it is not its text, is the cell's `data-sort`."""
    name, language, scored = str(result["name"]), str(result["language"]), _score(result)
    seed = ' <span class="chip">seed</span>' if result.get("seed") else ""
    if scored is None:
        status = f'<span class="pill s-ERROR">error</span> <span class="muted">{e(result.get("error", ""))}</span>'
    else:
        status = f'<span class="muted">{e(", ".join(changes) or "-")}</span>'
    lines, sized = result.get("lines"), size(result.get("lines"))
    measured = f'{e(sized)} <span class="muted">{lines:,} lines</span>' if isinstance(lines, int) else ""
    percent_sort = _number(scored["percent"]) if scored else -1
    return (
        f'<tr data-language="{e(language)}" data-kind="{e(kind)}" data-size="{e(sized)}">'
        f'<td><a href="projects/{e(_slug(name))}.html"><strong>{e(name)}</strong></a>{seed}</td>'
        f'<td>{e(language)}</td><td>{e(kind)}</td><td data-sort="{lines if isinstance(lines, int) else -1}">'
        f'{measured}</td><td data-sort="{percent_sort}">{_score_cell(scored)}</td>'
        f'<td data-sort="{points_since(before, result) or 0.0}">{status}</td></tr>'
    )


def _tab_group(name: str, everything: str, values: Sequence[str]) -> str:
    """A row of toggle buttons that filters the index by `name` (language, kind, size): one for every project, one per
    value; the one pressed says so (`aria-pressed`), and the row is a group named for what it filters."""
    buttons = [
        f'<button type="button" class="tab" data-filter="{name}" data-value="" aria-pressed="true">{everything} '
        f'<span class="n">{len(values)}</span></button>'
    ]
    for value in sorted(set(values), key=str.lower):
        buttons.append(
            f'<button type="button" class="tab" data-filter="{name}" data-value="{e(value)}" aria-pressed="false">'
            f'{e(value)} <span class="n">{values.count(value)}</span></button>'
        )
    return f'<div class="tabs" role="group" aria-label="Filter by {name}">{"".join(buttons)}</div>'


def _tabs(results: Sequence[Mapping[str, object]], kinds: Mapping[str, str]) -> str:
    sized = [size(result.get("lines")) for result in results]
    return (
        _tab_group("language", "All languages", [str(result["language"]) for result in results])
        + _tab_group("kind", "All kinds", [kinds[str(result["name"])] for result in results])
        + _tab_group("size", "All sizes", [found for found in sized if found])
    )


# The tabs filter the rows by every group at once.
FILTER_SCRIPT = (
    "<script>var f={};document.querySelectorAll('.tabs .tab').forEach(function(t){t.addEventListener('click',"
    "function(){var g=t.dataset.filter;f[g]=t.dataset.value;document.querySelectorAll('.tabs .tab').forEach("
    "function(b){if(b.dataset.filter===g)b.setAttribute('aria-pressed',String(b===t))});"
    "document.querySelectorAll('.reports tbody tr').forEach(function(r){var ok=Object.keys(f).every(function(k){"
    "return !f[k]||r.dataset[k]===f[k]});r.style.display=ok?'':'none'})})});</script>"
)
# A column's button sorts the rows by it, ascending, then descending when clicked again: a number column by its cells'
# `data-sort`, the rest by their text.
SORT_SCRIPT = (
    "<script>document.querySelectorAll('.reports th button').forEach(function(b){b.addEventListener('click',"
    "function(){var th=b.parentNode,i=Array.prototype.indexOf.call(th.parentNode.children,th),"
    "up=th.getAttribute('aria-sort')!=='ascending',n=th.dataset.type==='number',body=th.closest('table').tBodies[0];"
    "th.parentNode.querySelectorAll('th').forEach(function(o){o.removeAttribute('aria-sort')});"
    "th.setAttribute('aria-sort',up?'ascending':'descending');"
    "function v(r){var c=r.children[i];return n?parseFloat(c.dataset.sort):c.textContent.trim().toLowerCase()}"
    "Array.prototype.slice.call(body.rows).sort(function(x,y){var a=v(x),z=v(y),d=n?a-z:a.localeCompare(z);"
    "return up?d:-d}).forEach(function(r){body.appendChild(r)})})});</script>"
)
# The index's columns, and whether each sorts by number or by text.
COLUMNS = (
    ("Project", "text"),
    ("Language", "text"),
    ("Kind", "text"),
    ("Size", "number"),
    ("Score", "number"),
    ("Since the last report", "number"),
)


INTRO = (
    "Reports on open-source projects that opted in, refreshed every night by the latest validator. Each project's "
    "page says where it loses points and what to do next. **100% means every quality gate that applies to the "
    "project is in place**; complementary tools earn extra credit above it ([how the score works](../docs/score.md)). "
    "The score measures tooling, not code quality. Seeds await a maintainer's confirmation. "
    "[How to add your project's report](../project_reports/README.md)."
)


def _alphabetical(results: Sequence[Mapping[str, object]]) -> list[Mapping[str, object]]:
    return sorted(results, key=lambda result: str(result["name"]).lower())


def _head() -> str:
    """The index's column headings, each a button that sorts by it; the projects come by name first."""
    return "".join(
        f'<th scope="col" data-type="{kind}"{' aria-sort="ascending"' if label == COLUMNS[0][0] else ""}>'
        f'<button type="button">{label}</button></th>'
        for label, kind in COLUMNS
    )


def index(
    listed: Sequence[Entry],
    results: Mapping[str, Mapping[str, object]],
    changes: Mapping[str, list[str]],
    before: Mapping[str, Mapping[str, object] | None] | None = None,
) -> str:
    """Every listed project's report, by name; each row's change is against its report `before` (by name)."""
    earlier = before or {}
    shown = [results[entry.name] for entry in listed if entry.name in results]
    if not shown:
        cards = "".join(
            f'<div class="card"><a href="{e(entry.url)}"><strong>{e(entry.name)}</strong></a>'
            f'<div class="muted">{e(entry.language)}</div></div>'
            for entry in listed
        )
        return (
            f'# Project reports\n\n{INTRO}\n\n<div class="report-index"><h2>No nightly results yet</h2>'
            f'<div class="grid three">{cards}</div></div>\n'
        )
    kinds = {entry.name: entry.kind for entry in listed}
    names = [str(result["name"]) for result in _alphabetical(shown)]
    rows = "".join(_row(results[name], earlier.get(name), changes[name], kinds[name]) for name in names)
    return (
        f'# Project reports\n\n{INTRO}\n\n<div class="report-index">{_tabs(shown, kinds)}'
        '<div class="card table-wrap"><table class="reports"><caption class="sr-only">Every project\'s report</caption>'
        f"<thead><tr>{_head()}</tr></thead><tbody>{rows}</tbody>"
        f"</table></div>{FILTER_SCRIPT}{SORT_SCRIPT}</div>\n"
    )


def sparkline(values: Sequence[float], width: int = 240, height: int = 40) -> str:
    """An inline SVG of the values (the score's percent) over the nights, oldest first, from 0 to 100% (or the most
    extra credit)."""
    if len(values) < 2:
        return ""
    top = max(100.0, *values)
    step = width / (len(values) - 1)
    points = " ".join(f"{index * step:.1f},{height - value / top * height:.1f}" for index, value in enumerate(values))
    return (
        f'<svg class="sparkline" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="the score over the last {len(values)} nights">'
        f'<polyline fill="none" stroke="currentColor" stroke-width="2" points="{points}"/></svg>'
    )


def _facts(entry: Entry | None, result: Mapping[str, object], report: bool) -> str:
    name = str(result["name"])
    url = entry.url if entry else f"https://github.com/{name}"
    facts = [f'<a href="{e(url)}">{e(name)}</a>, a {e(result["language"])} project']
    if result.get("seed"):
        facts.append("a seed, awaiting a maintainer's confirmation")
    if commit := result.get("commit"):
        facts.append(f'commit <a href="{e(url)}/commit/{e(commit)}"><code>{e(str(commit)[:12])}</code></a>')
    scored = _score(result)
    version = f", score version {e(scored['version'])}" if scored else ""
    facts.append(
        f"evaluated {e(result.get('evaluated', '?'))} by validator <code>{e(str(result.get('validator'))[:12])}</code>"
        f"{version}"
    )
    if unknowns := result.get("unknowns"):
        facts.append(f"{e(unknowns)} check(s) judged by what could be read (--allow-unknown): validator gaps to fix")
    if report:
        facts.append(f'<a href="../reports/{e(_slug(name))}.html"><strong>the full report →</strong></a>')
    return "".join(f"<li>{fact}</li>" for fact in facts)


def _step_row(step: Mapping[str, object]) -> tuple[str, ...]:
    where = " in ".join(str(part) for part in (step["ecosystem"], step["unit"]) if part and part != ".")
    return (
        f'<strong class="plus">+{_number(step["points"]):.1f}</strong>',
        f"<code>{e(step['check'])}</code>",
        e(where or "the project"),
        pill(Status(str(step["status"]))),
        e(step.get("hint") or step.get("message") or ""),
    )


def losses_card(scored: Mapping[str, object]) -> str:
    """Where the score loses its points, by cause, and what corrects each: nothing for a night recorded before the
    score said."""
    found = scored.get("losses")
    if not isinstance(found, list) or not found:
        return ""
    rows = [
        (
            f'<strong style="color:var(--fail)">-{e(in_points(float(each["points"])))}</strong>',
            f"<strong>{e(each['title'])}</strong><br><span class=muted>{with_code(str(each['correct']))}</span>",
            bullets(
                (
                    f"<code>{e(slot['check'])}</code> {e(where(slot['ecosystem'], slot['unit']))} "
                    f'<span class="muted">{e(in_points(float(slot["points"])))}</span>'
                    for slot in each["slots"][:NEXT_STEPS]
                ),
                "slots",
            ),
        )
        for each in found
    ]
    listed = table(("Points", "Cause", "Slots"), rows, "Where points are lost")
    return f'<h2>Where points are lost</h2><div class="card">{listed}</div>'


def _next_steps(scored: Mapping[str, object]) -> str:
    found = scored.get("next_steps")
    steps = found if isinstance(found, list) else []
    if not steps:
        return "<p>Every quality gate that applies is in place.</p>"
    more = f'<p class="muted">And {len(steps) - NEXT_STEPS} more.</p>' if len(steps) > NEXT_STEPS else ""
    shown = steps[:NEXT_STEPS]
    ids = [step_id(*_slot(step)) for step in shown]
    return (
        table(("Points", "Gate", "Where", "Now", "To do"), [_step_row(step) for step in shown], "Next steps", ids)
        + more
    )


def _cell_row(cell: Mapping[str, object]) -> tuple[str, ...]:
    found = cell["tools"]
    tools = "".join(f'<span class="tool">{e(tool)}</span>' for tool in found) if isinstance(found, list) else ""
    extra = f" +{e(cell['extra'])}" if cell.get("extra") else ""
    return (
        f"<code>{e(cell['check'])}</code>",
        e(cell["ecosystem"] or "the project"),
        e(cell["unit"] or "-"),
        e(cell["tier"]),
        pill(Status(str(cell["status"]))),
        f'<span class="tools">{tools}</span>' if tools else '<span class="muted">-</span>',
        f"{e(cell['filled'])} of {e(cell['weight'])}{extra}",
    )


def _cells(scored: Mapping[str, object]) -> str:
    found = scored.get("cells")
    cells = found if isinstance(found, list) else []
    ordered = sorted(cells, key=lambda cell: (cell["check"], cell["unit"], cell["ecosystem"]))
    headers = ("Gate", "Language", "Unit", "Code", "Status", "Tools", "Filled")
    ids = [place_id(*_slot(cell)) for cell in ordered]
    return table(headers, [_cell_row(cell) for cell in ordered], "Every gate", ids)


def _slot(found: Mapping[str, object]) -> tuple[str, str, str]:
    """A slot's check, ecosystem and unit, which its ids are built from (a night recorded before the ids had none)."""
    return str(found["check"]), str(found["ecosystem"]), str(found["unit"])


def _history(history: Sequence[Mapping[str, object]]) -> str:
    values = [
        float(value)
        for night in history
        if night.get("version") == SCORE_VERSION and isinstance(value := night.get("percent"), int | float)
    ]
    drawn = sparkline(values[-SPARKLINE_NIGHTS:], width=520, height=80)
    return drawn or '<p class="muted">The history starts after a second night.</p>'


def _badge_section(badge_url: str) -> str:
    image = f"![project_validator score](https://img.shields.io/endpoint?url={badge_url})"
    return (
        f'<h2>Badge</h2><div class="card"><p><img alt="project_validator score" '
        f'src="https://img.shields.io/endpoint?url={e(badge_url)}"></p><pre><code>{e(image)}</code></pre></div>'
    )


def project_page(
    entry: Entry | None,
    result: Mapping[str, object],
    history: Sequence[Mapping[str, object]],
    changes: Sequence[str],
    badge_url: str,
    *,
    report: bool = False,
) -> str:
    """A project's page: its score and the facts of its night, then where it loses points and its next steps, then
    its history and what changed, and every gate."""
    title = f"# {e(result['name'])}\n\n"
    scored = _score(result)
    facts = f'<ul class="facts-list">{_facts(entry, result, report)}</ul>'
    if scored is None:
        return title + f'<div class="card">{facts}<p>Not scored tonight: {e(_unscored(result))}</p></div>\n'
    value = _number(scored["percent"])
    since = "".join(f"<li>{e(change)}</li>" for change in changes) or "<li>No change.</li>"
    return title + (
        f'<div class="card project-hero">{ring(value, f"score {value:.0f} percent")}<div>'
        f'<div class="chips"><span class="chip">{e(_gates(scored))}</span></div>{facts}</div></div>'
        f"{losses_card(scored)}"
        f'<h2>Next steps</h2><div class="card">{_next_steps(scored)}</div>'
        f'<div class="grid two" style="margin-top:1rem"><div class="card"><h3>The score, night by night</h3>'
        f'{_history(history)}</div><div class="card"><h3>Since the last report</h3><ul>{since}</ul></div></div>'
        f'<h2>Every gate</h2><div class="card">{_cells(scored)}</div>{_badge_section(badge_url)}\n'
    )


def _gates(scored: Mapping[str, object]) -> str:
    """The score's summary without the percent the page shows already: `31 of 51 gates in place`."""
    return " · ".join(str(scored["summary"]).split(" · ")[1:])


def badge(result: Mapping[str, object]) -> dict[str, object]:
    """A shields.io endpoint for the project's README."""
    scored = _score(result)
    if scored is None:
        return {"schemaVersion": 1, "label": "project_validator", "message": "error", "color": "lightgrey"}
    band = min(floor_percent(_number(scored["percent"])) // _BADGE_BAND, len(_BADGE_COLORS) - 1)
    return {
        "schemaVersion": 1,
        "label": "project_validator",
        "message": percent(scored["percent"]),
        "color": _BADGE_COLORS[band],
    }


def _summary(result: Mapping[str, object], kind: str) -> dict[str, object]:
    scored = _score(result) or {}
    return {
        "name": result["name"],
        "language": result["language"],
        "kind": kind,
        "lines": result.get("lines"),
        "size": size(result.get("lines")),
        "commit": result.get("commit"),
        "evaluated": result.get("evaluated"),
        "score_version": scored.get("version"),
        **{key: scored.get(key) for key in ("percent", "filled", "slots")},
    }


def _kept_report(data: Path | None, slug: str) -> str | None:
    """The project's full HTML report from its last night, when one was kept."""
    report = data / "reports" / f"{slug}.html" if data else None
    return report.read_text(encoding="utf-8") if report is not None and report.is_file() else None


def build(listed: Sequence[Entry], data: Path | None, pages_url: str) -> tuple[dict[str, str], dict[str, str]]:
    """The project reports' pages (by site path) and their other files (text by site path), from the results in `data`
    (none yet when it is None or empty). `pages_url` is where the site is published, for the badges."""
    results = latest(data) if data is not None else {}
    by_name = {entry.name: entry for entry in listed}
    current = {name: result for name, result in results.items() if name in by_name}
    before = {name: previous(data, _slug(name)) if data else None for name in current}
    changes = {name: movement(before[name], result) for name, result in current.items()}
    pages = {f"{SITE}/index.html": index(listed, current, changes, before)}
    files: dict[str, str] = {}
    for name, result in current.items():
        slug = _slug(name)
        history = read_history(data / "history" / f"{slug}.jsonl") if data else []
        if (kept := _kept_report(data, slug)) is not None:
            files[f"{SITE}/reports/{slug}.html"] = kept
        badge_url = f"{pages_url.rstrip('/')}/{SITE}/badges/{slug}.json"
        pages[f"{SITE}/projects/{slug}.html"] = project_page(
            by_name[name], result, history, changes[name], badge_url, report=kept is not None
        )
        files[f"{SITE}/badges/{slug}.json"] = json.dumps(badge(result), sort_keys=True) + "\n"
    summaries = [_summary(result, by_name[str(result["name"])].kind) for result in _alphabetical([*current.values()])]
    latest_json = versioned("project-reports", summaries)
    files[f"{SITE}/data/latest.json"] = json.dumps(latest_json, indent=2, sort_keys=True) + "\n"
    return pages, files


__all__ = ["badge", "build", "index", "percent", "project_page", "size", "sparkline"]
