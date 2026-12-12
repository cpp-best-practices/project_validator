"""The views of an analysis: plain text, console, HTML report, progress, and TUI.

Each shows what was detected, how the project was read, every result, and the score."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import io
import json
import re
import tempfile
import unittest
from collections.abc import AsyncIterator
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, ClassVar
from unittest import mock

from project_validator.addresses import check_id
from project_validator.analysis import Analysis, analyse
from project_validator.cli import EXIT_FAILURE, EXIT_USAGE
from project_validator.core import Check, ExtractionError, Placed, Progress, Result, Status
from project_validator.plugins import discover
from project_validator.runner import Report
from project_validator.score import Score, score
from project_validator.views import common, html, text, tui
from project_validator.views import console as console_view
from project_validator.views.common import LanguageView, language_views
from project_validator.views.progress import ProgressView
from tests.support import FIXTURES, json_output, make_context, requires_rich, temp_project
from tests.test_cli import run_cli

requires_textual = unittest.skipUnless(tui.available(), "textual is not installed")

MIXED = {
    "CMakeLists.txt": "project(app CXX)\n",
    "src/main.cpp": "",
    "tests/test_main.cpp": "",
    "scripts/release.py": "",
    "third_party/lib/lib.c": "",
    "README.md": "<script>alert('readme')</script>",
}


TESTS_RUN = Check(name="tests-run", description="", run=lambda _: Result.passed(""))


def _units_score(**units: Status) -> Score:
    """The score of tests-run in C++ in each of `units` (unit -> status), and of a project-wide licence."""
    places = tuple(
        Placed(ecosystem="C++", unit=unit, result=Result(status=status, message="")) for unit, status in units.items()
    )
    tests_run = Report(check=TESTS_RUN, result=Result(status=Status.FAIL, message="", places=places))
    return score([tests_run, Report(check=dataclasses.replace(TESTS_RUN, name="ci-present"), result=Result.passed(""))])


def _units_analysis() -> Analysis:
    """The analysis of MIXED, scored as if its C++ were in two units: lib, which passes its tests, and app."""
    return dataclasses.replace(_analysis(), score=_units_score(lib=Status.PASS, app=Status.FAIL))


def _named_analysis() -> Analysis:
    """MIXED scored with nothing lost and code named apart."""
    scored = dataclasses.replace(_units_score(lib=Status.PASS), scope={"auxiliary": {"tools": "a generator"}})
    return dataclasses.replace(_analysis(), score=scored)


def _analysis(files: dict[str, str] | None = None, *, fixture: str | None = None) -> Analysis:
    if fixture is not None:
        return analyse(make_context(FIXTURES / fixture), discover().checks)
    with temp_project(files or MIXED) as root:
        return analyse(make_context(root), discover().checks)


class _Tags(HTMLParser):
    """The tags of an HTML document, and the external resources it loads."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.external: list[str] = []
        self.open: list[str] = []
        self.unbalanced: list[str] = []

    VOID = frozenset({"meta", "link", "br", "input", "img", "circle", "hr"})

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        if found.get("id"):
            self.ids.add(str(found["id"]))
        for name in ("src", "href"):
            value = found.get(name) or ""
            if tag in ("script", "link", "img") and value.startswith(("http:", "https:", "//")):
                self.external.append(value)
        if tag not in self.VOID:
            self.open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.VOID:
            return
        if self.open and self.open[-1] == tag:
            self.open.pop()
        else:
            self.unbalanced.append(tag)


class CommonTests(unittest.TestCase):
    def test_the_score_is_broken_down_by_language_and_by_unit_when_there_are_several(self) -> None:
        units = _units_score(lib=Status.PASS, app=Status.FAIL)
        rounded = {
            heading: [(name, round(percent), filled, slots) for name, percent, filled, slots in rows]
            for heading, rows in common.score_parts(units)
        }
        self.assertEqual(
            rounded,
            {
                "language": [("the whole project", 100, 2, 2), ("C++", 50, 2, 4)],  # each slot weighs 2: `PRIORITY`
                "unit": [("the whole project", 100, 2, 2), ("app", 0, 0, 2), ("lib", 100, 2, 2)],
            },
        )
        root = _units_score(**{".": Status.PASS, "lib": Status.PASS})
        self.assertIn((". (the root)", 100.0, 2.0, 2.0), dict(common.score_parts(root))["unit"])
        self.assertEqual([heading for heading, _ in common.score_parts(score([]))], ["language"])

    def test_a_place_is_named_by_language_unit_and_what_named_it_auxiliary(self) -> None:
        from project_validator.core import Placed

        self.assertEqual(common.place_label(Placed(ecosystem="C++", unit=".", result=Result.passed(""))), "C++")
        place = Placed(ecosystem="Python", unit="tools", result=Result.passed(""), auxiliary=("tooling",))
        self.assertEqual(common.place_label(place), "Python in tools (auxiliary: tooling)")

    def test_the_checks_are_grouped_by_category_worst_first_without_the_skipped(self) -> None:
        groups = common.grouped(_analysis().reports)
        self.assertEqual([group.category for group in groups][:2], ["Build", "Tests"])
        for group in groups:
            statuses = [common.STATUS_ORDER.index(report.result.status) for report in group.reports]
            self.assertEqual(statuses, sorted(statuses))
            self.assertNotIn(Status.SKIP, {report.result.status for report in group.reports})

    def test_extra_credit_is_shown_in_tenths_below_a_point(self) -> None:
        self.assertEqual((common.credit(0.42), common.credit(3.9)), ("0.4", "3"))

    def test_a_detached_checkout_says_so(self) -> None:
        from project_validator.analysis import Git

        self.assertEqual(common.branch_label(Git(branch="HEAD")), "detached")
        self.assertEqual(common.branch_label(Git(branch="main")), "main")

    def test_a_project_that_could_not_be_read_has_no_languages_or_units(self) -> None:
        unread = dataclasses.replace(_analysis(), structure=None)
        self.assertEqual((common.ecosystems(unread), common.units(unread)), ([], []))

    def test_what_git_ignores_is_said_to_be_left_out(self) -> None:
        """Files git ignores are not read; the report says how many were left out, if any (#316)."""
        self.assertNotIn("ignore", common.reading(_analysis()))
        left_out = dataclasses.replace(_analysis(), ignored=("generated/", "debug.log"))
        self.assertRegex(common.reading(left_out), r"\d facts; 2 paths git ignores left out$")

    def test_what_was_read_only_in_part_is_said_and_listed(self) -> None:
        """A script the parser follows only in part is noted where the report says what was read, not judged."""
        from project_validator.facts import Facts, Origin, PartlyRead

        noted = PartlyRead(origin=Origin(path="ci.sh"), subject="the command 'echo \"x'", reason="No closing quotation")
        analysis = _analysis()
        analysis = dataclasses.replace(analysis, facts=Facts((*analysis.facts, noted)))
        self.assertRegex(common.reading(analysis), r"\d facts; 1 place read only in part$")
        self.assertIn(
            "  Read in part: the command 'echo \"x': No closing quotation (ci.sh)", text.detected_lines(analysis)
        )

    def test_code_named_auxiliary_is_judged_so(self) -> None:
        from project_validator.analysis import RoleSummary

        found = RoleSummary(role="test", directories=("tests",), files=1, languages=("C++",), auxiliary=True)
        self.assertEqual(common.role_judgement(found), "judged as auxiliary code (--auxiliary)")


class LanguageViewTests(unittest.TestCase):
    """One language's own view (upstream #388): where its files are, and what each check says of it."""

    def test_each_language_has_its_files_and_its_results(self) -> None:
        views = {view.language: view for view in language_views(_analysis())}
        python = views["Python"]
        self.assertEqual([place.directory for place in python.places], ["scripts"])
        checks = {result.check: result for result in python.results}
        self.assertIn("static-analysis", checks)
        self.assertNotIn("compile-commands", checks)  # a C and C++ check says nothing of Python
        self.assertIn("C++", views)

    def test_a_formats_results_come_through_its_ecosystem(self) -> None:
        """YAML's checks speak of it as Data."""
        workflow = "on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: cmake .\n"
        views = {
            view.language: view for view in language_views(_analysis({**MIXED, ".github/workflows/ci.yml": workflow}))
        }
        self.assertIn("data-wellformed", {result.check for result in views["YAML"].results})

    def test_a_language_without_files_or_checks_says_so(self) -> None:
        self.assertEqual(tui.language_page(_analysis(), "Rust"), "No Rust files were found.")
        lonely = LanguageView(language="Typst", files="1 file (10%)", places=(), results=())
        with mock.patch.object(tui, "language_views", return_value=[lonely]):
            self.assertIn("no check judges it", tui.language_page(_analysis(), "Typst"))

    def test_a_run_that_read_no_structure_has_no_views(self) -> None:
        unread = dataclasses.replace(_analysis(), structure=None)
        self.assertEqual((language_views(unread), common.unit_views(unread)), ([], []))

    def test_the_terminal_page_shows_the_view(self) -> None:
        page = tui.language_page(_analysis(), "Python")
        self.assertIn("Python", page)
        self.assertIn("scripts/", page)
        self.assertIn("static-analysis", page)


class UnitViewTests(unittest.TestCase):
    """The grid of units by languages, seen both ways: a language's verdict is its worst unit's, a unit's its worst
    language's (decided 2026-12-07)."""

    def test_worst_is_the_worst_status(self) -> None:
        self.assertEqual(common.worst([Status.PASS, Status.FAIL, Status.WARN]), Status.FAIL)
        self.assertEqual(common.worst([]), Status.SKIP)

    def test_each_unit_has_its_languages_results(self) -> None:
        views = common.unit_views(_analysis())
        self.assertEqual(views[0].unit, ".")
        root = {(result.check, result.place) for result in views[0].results}
        self.assertIn(("static-analysis", "Python"), root)
        self.assertIn(("static-analysis", "C++"), root)

    def test_the_terminal_pages_show_both_views(self) -> None:
        analysis = _analysis()
        unit = tui.unit_page(analysis, ".")
        self.assertIn("Each check, by language", unit)
        self.assertIn("static-analysis", unit)
        self.assertIn("Each check, by unit", tui.language_page(analysis, "Python"))
        self.assertEqual(tui.unit_page(analysis, "gone"), "There is no unit gone.")

    def test_checks_of_the_whole_project_are_a_view_of_their_own(self) -> None:
        analysis = _analysis()
        place = Placed(ecosystem="Rust", unit="", result=Result.failed("no"))
        whole = Report(check=TESTS_RUN, result=Result(status=Status.FAIL, message="no", places=(place,)))
        analysis = dataclasses.replace(analysis, reports=(*analysis.reports, whole))
        last = common.unit_views(analysis)[-1]
        self.assertEqual((last.unit, [(found.check, found.unit) for found in last.results]), ("", [("tests-run", "")]))
        self.assertIn("the whole project", tui.unit_page(analysis, ""))

    def test_a_unit_page_with_nothing_judged_or_to_do_or_too_wide_a_grid(self) -> None:
        analysis = _analysis()
        self.assertIn("no check judges it", tui.unit_page(dataclasses.replace(analysis, reports=()), "."))
        place = Placed(ecosystem="C++", unit=".", result=Result.passed("ok"))
        passing = Report(check=TESTS_RUN, result=Result(status=Status.PASS, message="ok", places=(place,)))
        judged = dataclasses.replace(analysis, reports=(passing,))
        self.assertNotIn("What needs work", tui.unit_page(judged, "."))
        with mock.patch.object(tui, "GRID_WIDTH", 10):
            self.assertIn(f"  tests-run  {tui.status_markup(Status.PASS)} C++", tui.unit_page(judged, "."))


class TextTests(unittest.TestCase):
    def test_the_report_says_what_was_detected_before_the_results(self) -> None:
        report = text.render(_analysis())
        detected, _, results = report.partition("\n\n")
        self.assertIn("  C++: build file CMakeLists.txt", detected)
        self.assertIn("  Unit the root (product): built with CMake;", detected)
        self.assertIn("Code of tests: tests/ (1 file, C++): judged as the product; --auxiliary test", detected)
        self.assertIn("Code of vendored code: third_party/ (1 file, C): other projects' code: never judged", detected)
        self.assertIn("  CI: none found", detected)
        self.assertRegex(detected, r"(?m)^  Read: [\d,]+ facts$")
        self.assertIn("[FAIL] ci-present:", results)
        self.assertRegex(report, r"\n\d+ checks: \d+ passed")

    def test_the_summary_is_followed_by_how_to_see_one_check_and_what_it_means(self) -> None:
        lines = text.render(_analysis()).splitlines()
        index = next(n for n, line in enumerate(lines) if re.match(r"\d+ checks: ", line))
        self.assertEqual(lines[index + 1], common.HOW_TO_READ_ON.replace("`", ""))
        self.assertIn("--only <check> -v", lines[index + 1])
        self.assertIn("--explain <check>", lines[index + 1])

    def test_the_score_is_appended_when_asked(self) -> None:
        analysis = _analysis()
        self.assertNotIn("Score:", text.render(analysis))
        self.assertIn("Score: ", text.render(analysis, scored=True))
        self.assertIn("Next steps:", text.render(analysis, scored=True))

    def test_several_units_are_scored_each(self) -> None:
        lines = text.render(_units_analysis(), scored=True).splitlines()
        self.assertIn("By unit:", lines)
        self.assertIn("  - app: 0% (0 of 2 slots)", lines)
        self.assertIn("  - lib: 100% (2 of 2 slots)", lines)
        self.assertNotIn("By unit:", text.render(_analysis(), scored=True))

    def test_repeated_details_are_said_once(self) -> None:
        from project_validator.core import Check
        from project_validator.runner import Report

        report = Report(
            check=Check(name="c", description="", run=lambda _: Result.passed("")),
            result=Result.warned("m", "same", "same", "other"),
        )
        self.assertEqual(text.report_lines([report]), ["[WARN] c: m", "    same", "    other"])

    def test_a_project_that_could_not_be_read_says_why(self) -> None:
        with temp_project(MIXED) as root:
            context = make_context(root)
            context._extracted = ExtractionError("the CI configuration", ValueError("broken"))
            analysis = analyse(context, discover().checks)
        self.assertRegex(text.render(analysis), r"could not be read: .*the CI configuration raised ValueError")


@requires_rich
class ConsoleTests(unittest.TestCase):
    def _render(self, analysis: Analysis, **options: bool) -> str:
        stream = io.StringIO()
        console_view.render(analysis, stream, width=120, **options)
        return re.sub(r"\x1b\[[0-9;]*m", "", stream.getvalue())

    def test_the_report_has_a_header_detection_results_and_score(self) -> None:
        output = self._render(_analysis())
        for expected in ("project_validator", "What was detected", "Recognised by", "Code: tests", "Build", "Score"):
            with self.subTest(expected=expected):
                self.assertIn(expected, output)
        self.assertRegex(output, r"\d+% +\S+ +\d+ of \d+ gates in place")
        self.assertNotIn("Level", output)

    def test_code_named_apart_is_listed_with_the_score(self) -> None:
        output = self._render(_named_analysis())
        self.assertLess(output.index("Code named apart"), output.index("auxiliary: tools (a generator)"))

    def test_the_header_says_how_to_see_one_check_and_what_it_means(self) -> None:
        output = self._render(_analysis())
        self.assertIn(common.HOW_TO_READ_ON.replace("`", ""), output)

    def test_a_place_s_details_use_the_full_width(self) -> None:
        detail = "word " * 30
        report = Report(
            check=Check(name="static-analysis", description="x", run=lambda _: Result.passed("")),
            result=Result(
                status=Status.FAIL,
                message="C++: none; Python: none",
                places=(
                    Placed(ecosystem="C++", unit=".", result=Result.failed("none", detail.strip())),
                    Placed(ecosystem="Python", unit=".", result=Result.failed("none")),
                ),
            ),
        )
        output = self._render(dataclasses.replace(_analysis(), reports=(report,), score=None))
        self.assertRegex(output, r"✘ FAIL static-analysis *\n +✘ FAIL C\+\+ *\n +none *\n")
        line = next(line for line in output.splitlines() if line.strip().startswith("word"))
        self.assertGreater(len(line.strip()), 100)

    def test_several_units_are_scored_each(self) -> None:
        output = self._render(_units_analysis())
        self.assertRegex(output, r"By unit\n.*\napp +\S+ +0% +0 of 2 slots")
        self.assertRegex(output, r"lib +\S+ +100% +2 of 2 slots")
        self.assertNotIn("By unit", self._render(_analysis()))

    def test_the_skipped_checks_are_counted_unless_verbose(self) -> None:
        analysis = _analysis()
        self.assertIn("checks do not apply here", self._render(analysis))
        verbose = self._render(analysis, verbose=True)
        self.assertIn("Not applicable", verbose)
        self.assertIn("the project's structure:", verbose)

    def test_a_result_of_several_places_has_a_line_for_each(self) -> None:
        output = self._render(_analysis())
        self.assertRegex(output, r"✘ FAIL C\+\+ *\n +no static analyzer runs")
        self.assertRegex(output, r"✘ FAIL Python *\n +no static analyzer runs")  # scripts/ is product code

    def test_long_details_are_cut_unless_verbose(self) -> None:
        analysis = _analysis(fixture="well_configured_cpp")
        self.assertIn("more (--verbose shows them)", self._render(analysis))
        self.assertNotIn("more (--verbose shows them)", self._render(analysis, verbose=True))

    def test_a_project_that_could_not_be_read_says_why(self) -> None:
        with temp_project(MIXED) as root:
            context = make_context(root)
            context._extracted = ExtractionError("the CI configuration", ValueError("broken"))
            output = self._render(analyse(context, discover().checks))
        self.assertIn("could not be read", output)

    def test_the_score_is_coloured_by_how_much_is_in_place(self) -> None:
        styles = [console_view.score_style(percent) for percent in (100, 80, 60, 10)]
        self.assertEqual(styles, ["bold green", "green", "yellow", "red"])

    def test_a_checkout_shows_its_branch_and_commit_and_unknown_suffixes_are_listed(self) -> None:
        from project_validator.analysis import Git

        analysis = _analysis({**MIXED, "data/a.zyx": "", "data/b.zyx": ""})
        output = self._render(dataclasses.replace(analysis, git=Git(commit="c" * 40, branch="main")))
        self.assertIn(f"main @ {'c' * 10}", output)
        self.assertRegex(output, r"Not recognised +\.zyx \(2\)")

    def test_without_rich_installed_nothing_is_imported(self) -> None:
        with mock.patch("importlib.import_module", side_effect=ImportError("rich")):
            self.assertIsNone(console_view._import_rich())

    def test_without_rich_it_is_an_error(self) -> None:
        with mock.patch.object(console_view, "_rich", None):
            self.assertFalse(console_view.available())
            with self.assertRaisesRegex(console_view.ConsoleError, "rich is not available"):
                console_view.render(_analysis(), io.StringIO())


class HtmlTests(unittest.TestCase):
    analysis: ClassVar[Analysis]
    document: ClassVar[str]
    tags: ClassVar[_Tags]

    @classmethod
    def setUpClass(cls) -> None:
        cls.analysis = _analysis()
        cls.document = html.render(cls.analysis)
        cls.tags = _Tags()
        cls.tags.feed(cls.document)

    def test_every_section_the_navigation_links_is_in_the_report(self) -> None:
        """compiler-explorer's report, whose facts could not be extracted, linked to sections it did not have."""
        error = ExtractionError("local automation", IndexError("tuple index out of range"))
        for analysis in (
            self.analysis,
            dataclasses.replace(self.analysis, structure=None, error=error, score=None, reports=()),
        ):
            document = html.render(analysis)
            for anchor in re.findall(r'href="#([\w-]+)"', document):
                self.assertIn(f'id="{anchor}"', document)

    def test_the_hero_shows_the_counts_once_and_the_run_says_them_in_words(self) -> None:
        page = self.document
        hero = page[page.index('id="overview"') : page.index("</section>", page.index('id="overview"'))]
        run = page[page.index('id="run"') :]
        sentence = common.summary(self.analysis.reports)
        self.assertNotIn(sentence, hero)
        self.assertIn(sentence, run)

    def test_it_is_one_self_contained_document(self) -> None:
        self.assertTrue(self.document.startswith("<!DOCTYPE html>"))
        self.assertEqual(self.tags.external, [])
        self.assertIn("<style>", self.document)
        self.assertEqual(self.tags.unbalanced, [])

    def test_it_has_every_section(self) -> None:
        for anchor, _ in html.SECTIONS:
            with self.subTest(section=anchor):
                self.assertIn(anchor, self.tags.ids)

    def test_every_check_has_a_result_to_link_to(self) -> None:
        for report in self.analysis.reports:
            self.assertIn(check_id(report.check.name), self.tags.ids)

    def test_each_language_links_to_its_own_view(self) -> None:
        self.assertIn("language-python", self.tags.ids)
        self.assertIn('href="#language-python"', self.document)
        self.assertIn(".language-view:target", self.document)  # shown when its link is followed

    def test_arrow_keys_open_and_close_the_trees(self) -> None:
        self.assertIn("ArrowRight", self.document)
        self.assertIn("ArrowLeft", self.document)

    def test_what_the_project_supplies_is_escaped(self) -> None:
        # A job's name, not a file's: Windows forbids "<" in a file name.
        workflow = "on: push\njobs:\n  evil:\n    name: evil<script>alert(1)</script>\n    runs-on: ubuntu-latest\n"
        workflow += "    steps:\n      - run: pytest\n"
        with temp_project({**MIXED, ".github/workflows/ci.yml": workflow}) as root:
            document = html.render(analyse(make_context(root), discover().checks))
        self.assertNotIn("<script>alert", document)
        self.assertIn("evil&lt;script&gt;alert(1)", document)  # in the page
        self.assertIn("evil\\u003cscript>alert(1)\\u003c/script>", document)  # in the facts' JSON, no "<" to end it

    def test_the_facts_travel_as_json_with_each_kind_described(self) -> None:
        payload = self.document.split('<script type="application/json" id="facts-data">', 1)[1]
        data = json.loads(payload.split("</script>", 1)[0])
        self.assertEqual(len(data["facts"]), len(self.analysis.facts.all))
        kinds = {kind: doc for kind, _, doc in data["kinds"]}
        self.assertIn("SourceFile", kinds)
        self.assertTrue(kinds["SourceFile"].startswith("A source file"))

    def test_the_score_and_the_roles_are_explained(self) -> None:
        self.assertIn("100% means every quality gate", self.document)
        self.assertIn("--auxiliary test would judge it as auxiliary", self.document)

    def test_several_units_are_scored_each(self) -> None:
        document = html.render(_units_analysis())
        self.assertIn("<h3>Gates in place, by unit</h3>", document)
        self.assertIn("<div>lib</div>", document)
        self.assertNotIn("by unit", self.document)

    def test_each_language_links_to_its_page(self) -> None:
        url = "https://cpp-best-practices.github.io/project_validator/docs/ecosystems/cpp.html"
        self.assertIn(f'<a href="{url}"><strong>C++</strong></a>', self.document)

    def test_a_checkout_links_its_files_and_commit(self) -> None:
        from project_validator.analysis import Git

        git = Git(commit="a" * 40, branch="main", web="https://github.com/o/r")
        analysis = dataclasses.replace(self.analysis, git=git)
        document = html.render(analysis)
        self.assertIn(f"https://github.com/o/r/commit/{'a' * 40}", document)
        self.assertIn(f"https://github.com/o/r/blob/{'a' * 40}/src/main.cpp", document)

    def test_many_ci_jobs_are_folded(self) -> None:
        document = html.render(_analysis(fixture="well_configured_cpp"))
        self.assertIn("more jobs</summary>", document)

    def test_every_matrix_cell_says_its_result_in_words(self) -> None:
        """A cell is a symbol and a colour; a screen reader reads its label (upstream #467)."""
        matrix = self.document.split('<section class="wrap" id="matrix">', 1)[1].split("</section>", 1)[0]
        cells = re.findall(r'<td class="cell s-(\w+)"><a [^>]*aria-label="([^"]*)"', matrix)
        self.assertTrue(cells)
        for status, label in cells:
            self.assertRegex(label, rf"^[\w-]+, .+: {status}: ")
        self.assertEqual(len(cells), matrix.count('<td class="cell'))
        self.assertIn(
            '<td class="none"><span aria-hidden="true">·</span><span class="sr-only">not judged</span>', matrix
        )

    def test_every_table_has_a_caption_and_scoped_headers(self) -> None:
        tables = re.findall(r"<table.*?</table>", self.document, re.DOTALL)
        self.assertTrue(tables)
        for found in tables:
            with self.subTest(table=found[:80]):
                if "<th " in found or "<th>" in found:
                    self.assertRegex(found, r"^<table[^>]*><caption")
                self.assertEqual(re.findall(r"<th(?=[ >])(?![^>]*scope=)[^>]*>", found), [])
        self.assertNotIn("<th></th>", self.document)
        self.assertIn('<th scope="row" class="row">', self.document)

    def test_keyboard_focus_shows_and_motion_can_be_reduced(self) -> None:
        self.assertIn(":focus-visible", self.document)
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.document)
        self.assertIn(".sr-only", self.document)

    def test_a_project_that_could_not_be_read_says_why(self) -> None:
        with temp_project(MIXED) as root:
            context = make_context(root)
            context._extracted = ExtractionError("the CI configuration", ValueError("broken"))
            document = html.render(analyse(context, discover().checks))
        self.assertRegex(document, r"could not be read: .*the CI configuration raised ValueError")
        self.assertNotIn('id="next"', document)


class ProgressViewTests(unittest.TestCase):
    @requires_rich
    def test_the_stages_are_listed_as_they_finish(self) -> None:
        stream = io.StringIO()
        with ProgressView(stream) as view:
            view(Progress(kind="stage", name="the CI jobs", done=False))
            view(Progress(kind="stage", name="the CI jobs", done=True, seconds=0.25, found=12))
            view(Progress(kind="check", name="coverage", done=False, index=3, total=40))
            view(Progress(kind="check", name="coverage", done=True, index=3, total=40))
        output = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", stream.getvalue())
        self.assertIn("Working out what each CI job builds, and on what 12 facts, 0.25 s", output)

    def test_without_rich_it_shows_nothing(self) -> None:
        stream = io.StringIO()
        with mock.patch("project_validator.views.progress.available", return_value=False), ProgressView(stream) as view:
            view(Progress(kind="stage", name="x", done=True))
        self.assertEqual(stream.getvalue(), "")


class TuiPageTests(unittest.TestCase):
    def test_the_pages_say_what_the_other_views_say(self) -> None:
        analysis = _analysis()
        self.assertRegex(tui.overview(analysis), r"\d+%")
        self.assertIn("Languages and formats", tui.detected(analysis))
        self.assertIn("Next steps", tui.next_steps(analysis))
        report = next(report for report in analysis.reports if report.check.name == "static-analysis")
        self.assertIn("static-analysis", tui.report_page(report))
        self.assertIn("Static analysers find", tui.report_page(report))

    def test_several_units_are_scored_each(self) -> None:
        overview = tui.overview(_units_analysis())
        self.assertIn("By unit", overview)
        self.assertRegex(overview, r"lib +.* 100%")
        self.assertNotIn("By unit", tui.overview(_analysis()))

    def test_the_facts_are_listed_by_kind_and_searched(self) -> None:
        analysis = _analysis()
        self.assertIn("SourceFile", tui.facts_page(analysis, "SourceFile"))
        self.assertIn("matching", tui.facts_page(analysis, None, "release.py"))
        # The source file, and the repository's files, which list it (upstream #476).
        self.assertIn("2 of", tui.facts_page(analysis, None, "release.py"))

    def test_a_project_that_could_not_be_read_says_why(self) -> None:
        error = ExtractionError("the CI configuration", ValueError("broken"))
        unread = dataclasses.replace(_analysis(), structure=None, error=error)
        self.assertIn(f"could not be read:[/] {tui.markup(error)}", tui.detected(unread))

    def test_the_ci_jobs_are_listed_with_their_os(self) -> None:
        workflow = "on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: cmake --build b\n"
        detected = tui.detected(_analysis({**MIXED, ".github/workflows/ci.yml": workflow}))
        self.assertRegex(detected, r"build \[dim\]linux")

    def test_a_result_of_the_whole_project_lists_its_details(self) -> None:
        report = next(report for report in _analysis().reports if report.check.name == "ci-present")
        page = tui.report_page(dataclasses.replace(report, result=Result.failed("none", "detail one")))
        self.assertIn("[dim]detail one[/]", page)

    def test_with_nothing_lost_the_losses_page_says_so_and_lists_code_named_apart(self) -> None:
        page = tui.losses_page(_named_analysis())
        self.assertTrue(page.startswith("No points are lost."), page)
        self.assertIn("auxiliary: tools (a generator)", page)

    def test_each_next_step_says_its_points_once(self) -> None:
        page = tui.next_steps(_analysis())
        self.assertRegex(page, r"\[bold green\]\+ *[\d.]+\[/\]  [\w-]+")
        self.assertNotRegex(page, r"\+[\d.]+ points")

    def test_with_nothing_left_to_do_the_next_steps_say_so(self) -> None:
        analysis = _analysis()
        score = analysis.score
        self.assertIsNotNone(score)
        done = dataclasses.replace(analysis, score=dataclasses.replace(score, next_steps=()))  # type: ignore[type-var]
        self.assertEqual(tui.next_steps(done), "Every quality gate that applies is in place.")

    def test_only_the_first_facts_are_listed(self) -> None:
        with mock.patch.object(tui, "FACTS_SHOWN", 2):
            page = tui.facts_page(_analysis(), None)
        self.assertIn("more; search to narrow them", page)
        self.assertEqual(page.count("\n  [dim]"), 2)

    def test_markup_in_the_project_s_text_is_escaped(self) -> None:
        self.assertEqual(tui.markup("[bold]x"), r"\[bold]x")

    def test_without_textual_the_option_says_how_to_get_it(self) -> None:
        with mock.patch.object(tui, "available", return_value=False):
            code, _, errors = run_cli("--tui", str(FIXTURES / "bare_python"))
        self.assertEqual(code, EXIT_USAGE)
        self.assertIn("pip install project_validator[tui]", errors)


@contextlib.asynccontextmanager
async def _analysed_tui() -> AsyncIterator[tuple[Any, Any]]:
    """The TUI on MIXED, and its pilot, once the analysis is read."""
    with temp_project(MIXED) as root:
        app = tui.build_app(make_context(root), discover().checks)
        async with app.run_test() as pilot:
            for _ in range(100):
                await pilot.pause(0.05)
                if app.analysis is not None:  # type: ignore[attr-defined]
                    break
            yield app, pilot


async def _drive_tui() -> list[str]:
    """Run the TUI on MIXED: wait for the analysis, search the facts, open what was detected, then five pages."""
    async with _analysed_tui() as (app, pilot):
        seen = [str(app.sub_title)]
        await pilot.press("slash", *"release")
        await pilot.pause(0.1)
        seen.append(str(app.query_one("#pane").render()))
        await pilot.press("escape", "down", "down", "enter")
        await pilot.pause(0.1)
        seen.append(str(app.query_one("#pane").render()))
        analysis = app.analysis
        report = next(report for report in analysis.reports if report.check.name == "static-analysis")
        pages = (("facts", "SourceFile"), ("next", None), ("report", report), ("language", "Python"), ("unit", "."))
        for page, value in pages:
            app._page(page, value)
            seen.append(str(app.query_one("#pane").render()))
        await pilot.press("q")
        return seen


async def _help_screen() -> tuple[str, str, str]:
    """Run the TUI on MIXED, open the help with ?, then close it with escape: the top screen each time."""
    async with _analysed_tui() as (app, pilot):
        await pilot.press("question_mark")
        await pilot.pause(0.1)
        shown, text = type(app.screen).__name__, str(app.screen.query_one("#help").render())
        await pilot.press("escape")
        await pilot.pause(0.1)
        after = type(app.screen).__name__
        await pilot.press("q")
        return shown, text, after


async def _arrow_keys() -> list[bool]:
    """Walk the TUI's tree with arrow keys: Left collapses or goes to the parent, Right expands or enters."""
    async with _analysed_tui() as (app, pilot):
        tree = app.query_one("#nav")
        seen = [tree.root.is_expanded]
        await pilot.press("left")
        seen.append(tree.root.is_expanded)
        await pilot.press("right")
        seen.append(tree.root.is_expanded)
        await pilot.press("right")
        seen.append(tree.cursor_node is tree.root.children[0])
        await pilot.press("right")  # a leaf: nowhere further to go
        seen.append(tree.cursor_node is tree.root.children[0])
        await pilot.press("left")
        seen.append(tree.cursor_node is tree.root)
        await pilot.press("q")
        return seen


async def _lone_tree(*keys: str, show_root: bool = True) -> Any:
    """A navigation tree of its root alone, expanded, after the keys are pressed."""
    from textual.app import App, ComposeResult

    from project_validator.views.tui_app import NavTree

    class _One(App[None]):
        def compose(self) -> ComposeResult:
            tree: NavTree = NavTree("root", id="nav")
            tree.show_root = show_root
            tree.root.expand()
            yield tree

    app = _One()
    async with app.run_test() as pilot:
        tree = app.query_one("#nav", NavTree)
        tree.focus()
        await pilot.press(*keys)
        return tree


async def _results_without_skipped() -> list[str]:
    """The results branches of a run in which every check applied."""
    from textual.widgets import Tree

    from project_validator.views.tui_app import _add_results

    analysis = _analysis()
    applied = dataclasses.replace(analysis, reports=tuple(r for r in analysis.reports if not common.is_skipped(r)))
    tree: Tree[Any] = Tree("results")
    _add_results(tree.root, applied)
    return [str(node.label) for node in tree.root.children]


@requires_textual
class TuiAppTests(unittest.TestCase):
    def test_right_on_an_empty_branch_stays(self) -> None:
        tree = asyncio.run(_lone_tree("right"))
        self.assertIs(tree.cursor_node, tree.root)

    def test_left_on_a_collapsed_root_stays(self) -> None:
        tree = asyncio.run(_lone_tree("left", "left"))
        self.assertIs(tree.cursor_node, tree.root)
        self.assertFalse(tree.root.is_expanded)

    def test_the_arrow_keys_do_nothing_with_no_node_under_the_cursor(self) -> None:
        tree = asyncio.run(_lone_tree("right", "left", show_root=False))
        self.assertIsNone(tree.cursor_node)
        self.assertTrue(tree.root.is_expanded)

    def test_with_every_check_applied_there_is_no_not_applicable_branch(self) -> None:
        labels = asyncio.run(_results_without_skipped())
        self.assertTrue(labels)
        self.assertFalse([label for label in labels if label.startswith("Not applicable")])

    def test_arrow_keys_collapse_expand_and_move(self) -> None:
        self.assertEqual(asyncio.run(_arrow_keys()), [True, False, True, True, True, True])

    def test_question_mark_shows_every_key_and_escape_closes_it(self) -> None:
        """The help screen (upstream #467) lists every key the app and its tree are bound to."""
        from textual.binding import Binding

        from project_validator.views.tui_app import NavTree, Validator

        shown, text, after = asyncio.run(_help_screen())
        self.assertEqual((shown, after), ("HelpScreen", "Screen"))
        for binding in [*Validator.BINDINGS, *NavTree.BINDINGS]:
            key = binding.key if isinstance(binding, Binding) else binding[0]
            with self.subTest(key=key):
                self.assertIn(tui.KEY_NAMES.get(key, key), text)
        for found in ("up", "down", "enter"):
            self.assertIn(tui.KEY_NAMES[found], text)

    def test_it_reads_the_project_then_browses_it(self) -> None:
        title, facts, detected, kind, steps, report, language, unit = asyncio.run(_drive_tui())
        self.assertRegex(title, r"\d+% · \d+ of \d+ gates in place")
        self.assertIn("release", facts)
        self.assertIn("Languages and formats", detected)
        self.assertIn("SourceFile", kind)
        self.assertIn("Next steps", steps)
        self.assertIn("Static analysers find", report)
        self.assertIn("scripts/", language)
        self.assertIn("Each check, by language", unit)

    def test_its_exit_code_is_the_app_s_or_0(self) -> None:
        app = mock.Mock()
        app.run.return_value = None
        with mock.patch.object(tui, "build_app", return_value=app):
            self.assertEqual(tui.run(make_context(FIXTURES / "bare_python"), ()), 0)


class CliTests(unittest.TestCase):
    def test_html_writes_the_report_beside_any_format(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.html"
            code, output, _ = run_cli("--html", str(path), "--format", "json", str(FIXTURES / "bare_python"))
            self.assertEqual(code, EXIT_FAILURE)
            self.assertIsInstance(json_output(output, "results"), list)
            self.assertTrue(path.read_text(encoding="utf-8").startswith("<!DOCTYPE html>"))

    def test_markdown_leads_with_the_score_when_asked(self) -> None:
        _, output, _ = run_cli("--format", "markdown", "--score", str(FIXTURES / "bare_python"))
        self.assertRegex(output, r"## Score\n\n\*\*\d+%\*\* · \d+ of \d+ gates in place")
        self.assertLess(output.index("## Score"), output.index("## Results by ecosystem"))

    def test_format_html_prints_the_report(self) -> None:
        _, output, _ = run_cli("--format", "html", str(FIXTURES / "bare_python"))
        self.assertTrue(output.startswith("<!DOCTYPE html>"))

    @requires_rich
    def test_verbose_shows_every_detail_in_the_console(self) -> None:
        _, output, _ = run_cli("--color", "always", "--verbose", str(FIXTURES / "well_configured_cpp"))
        self.assertIn("Not applicable", output)

    @requires_rich
    def test_progress_is_shown_on_a_terminal_s_stderr_only(self) -> None:
        from argparse import Namespace

        from project_validator.cli import _progress

        shown = Namespace(tui=False, color="auto")
        with mock.patch("sys.stderr") as stderr:
            stderr.isatty.return_value = True
            self.assertIsInstance(_progress(shown), ProgressView)
            self.assertNotIsInstance(_progress(Namespace(tui=False, color="never")), ProgressView)
            self.assertNotIsInstance(_progress(Namespace(tui=True, color="auto")), ProgressView)
            stderr.isatty.return_value = False
            self.assertNotIsInstance(_progress(shown), ProgressView)


# A colour, set in the foreground or the background (rich's bold and dim are not colours).
COLOUR = re.compile(r"\x1b\[[0-9;]*(?:3[0-9]|4[0-9]|9[0-7]|10[0-7])(?:;[0-9;]*)?m")


@requires_rich
class TerminalTests(unittest.TestCase):
    """The console report in a narrow terminal and without colour (upstream #467): nothing told by colour alone."""

    def _console(self, **environment: str) -> str:
        with mock.patch.dict("os.environ", environment):
            _, output, _ = run_cli("--color", "always", "--score", str(FIXTURES / "bare_python"))
        return output

    def test_forty_columns_hold_every_line(self) -> None:
        output = re.sub(r"\x1b\[[0-9;]*m", "", self._console(COLUMNS="40"))
        self.assertIn("Score", output)
        self.assertEqual([line for line in output.splitlines() if len(line) > 40], [])

    def test_without_colour_the_bars_and_statuses_say_it_in_shapes_and_words(self) -> None:
        output = self._console(NO_COLOR="1", COLUMNS="120")
        self.assertIsNone(COLOUR.search(output))
        bars = re.findall(r"[█░]{20,}", output)
        self.assertTrue(bars)
        self.assertTrue(any("░" in bar for bar in bars))  # what is not filled is drawn too
        plain = re.sub(r"\x1b\[[0-9;]*m", "", output)
        self.assertRegex(plain, r"✘ FAIL +\S")
        self.assertRegex(plain, r"✔ PASS +\S")

    def test_the_statuses_say_their_word_in_colour_too(self) -> None:
        output = re.sub(r"\x1b\[[0-9;]*m", "", self._console(COLUMNS="120"))
        self.assertRegex(output, r"✘ FAIL +\S")
        self.assertNotIn("░", output)  # rich draws its own bars when it has colour

    def test_no_color_alone_gives_the_plain_text(self) -> None:
        with mock.patch.dict("os.environ", {"NO_COLOR": "1", "COLUMNS": "40"}):
            _, output, _ = run_cli("--score", str(FIXTURES / "bare_python"), terminal=True)
        self.assertNotIn("\x1b[", output)
        self.assertIn("[FAIL]", output)


if __name__ == "__main__":
    unittest.main()


class AboutRowTests(unittest.TestCase):
    """An unjudged row names its subject only when it adds to its group (upstream #549): `CI`, not `CI (the CI)`."""

    def _rows(self, *details: tuple[str, str]) -> list[tuple[str, str]]:
        from project_validator.about.detail import Detail

        found = tuple(Detail(group=group, subject=subject, text="t") for group, subject in details)
        return common.about_rows(dataclasses.replace(_analysis(), about=found))

    def test_a_subject_that_repeats_its_group_is_left_out(self) -> None:
        self.assertEqual(self._rows(("CI", "the CI")), [("CI", "t")])

    def test_any_other_subject_is_named(self) -> None:
        self.assertEqual(self._rows(("Size", "C")), [("Size (C)", "t")])


class GlossaryTests(unittest.TestCase):
    """The HTML report defines its terms (upstream #549): a glossary on the score card, linked from first use."""

    def test_each_term_is_defined_and_linked_at_its_first_use(self) -> None:
        page = html.render(_analysis())
        for term, _ in html.GLOSSARY:
            anchor = html.term_anchor(term)
            with self.subTest(term=term):
                self.assertIn(f'<dt id="{anchor}">', page)
                self.assertIn(f'href="#{anchor}"', page)


class DenseHtmlTests(unittest.TestCase):
    """Readable HTML prose (upstream #549): lines of at most 75 characters, details past two folded, slots as lists."""

    def test_prose_is_at_most_75_characters_wide(self) -> None:
        self.assertIn("max-width: 75ch", html.render(_analysis()))

    def test_details_past_the_first_two_are_folded(self) -> None:
        report = Report(
            check=Check(name="x", description="x", run=lambda _: Result.passed("")),
            result=Result.failed("m", "one", "two", "three", "four"),
        )
        found = html._places_table(_analysis(), report)
        self.assertIn('<li>one</li><li>two</li></ul><details><summary class="muted">2 more</summary>', found)
        self.assertIn("<li>three</li><li>four</li>", found)

    def test_two_details_are_not_folded(self) -> None:
        report = Report(
            check=Check(name="x", description="x", run=lambda _: Result.passed("")),
            result=Result.failed("m", "one", "two"),
        )
        self.assertNotIn("<details>", html._places_table(_analysis(), report))

    def test_each_cause_lists_its_slots(self) -> None:
        page = html.render(_analysis())
        lost = page[page.index('id="lost"') : page.index('id="next"')]
        self.assertIn('<ul class="slots"><li>', lost)
        self.assertNotIn("<br>static-analysis", lost)


class CodeMarkTests(unittest.TestCase):
    """A detail's Markdown `code` shows as code in HTML and plain in text (upstream #549)."""

    REPORT = Report(
        check=Check(name="x", description="x", run=lambda _: Result.passed("")),
        result=Result.failed("m", "add a step `uses: ./`"),
    )

    def test_the_text_report_drops_the_marks(self) -> None:
        self.assertIn("    add a step uses: ./", text.report_lines([self.REPORT]))

    def test_the_html_report_shows_code(self) -> None:
        self.assertIn("<li>add a step <code>uses: ./</code></li>", html._places_table(_analysis(), self.REPORT))

    def test_the_tui_drops_the_marks(self) -> None:
        self.assertIn("add a step uses: ./", tui.report_page(self.REPORT))
