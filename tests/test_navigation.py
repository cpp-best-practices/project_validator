"""Navigation between the views and to the docs (upstream #551): every link a report holds finds its target, each check
links what it means on the site's Checks page, each language its ecosystem's page, and a detail the file it names."""

from __future__ import annotations

import asyncio
import dataclasses
import re
import unittest
from typing import ClassVar
from unittest import mock

from project_validator import grid
from project_validator.addresses import SITE, Located, checks_url, loss_id
from project_validator.analysis import Analysis, Git, analyse
from project_validator.core import Placed, Result
from project_validator.plugins import discover
from project_validator.runner import Report
from project_validator.views import html, tui
from tests.support import make_context, temp_project
from tests.test_grid import cxx, language_check, linked, placed_report, universal

PROJECT = {
    "CMakeLists.txt": "project(app CXX)\n",
    "src/main.cpp": "",
    "scripts/release.py": "",
    ".github/workflows/ci.yml": "on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
    "      - uses: actions/checkout@v4\n      - run: cmake -B build && cmake --build build\n",
}
GIT = Git(commit="c" * 40, branch="main", web="https://github.com/o/r")


def analysed(files: dict[str, str] = PROJECT) -> Analysis:
    with temp_project(files) as root:
        return analyse(make_context(root), discover().checks)


class HtmlLinkTests(unittest.TestCase):
    analysis: ClassVar[Analysis]
    document: ClassVar[str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.analysis = analysed()
        cls.document = html.render(cls.analysis)

    def _ids(self) -> set[str]:
        return set(re.findall(r' id="([^"]+)"', self.document))

    def test_every_link_inside_the_report_finds_its_target(self) -> None:
        targets = set(re.findall(r'href="#([^"]+)"', self.document))
        self.assertEqual(targets - self._ids(), set())

    def test_each_check_says_what_it_means_where_its_steps_are_and_what_it_loses(self) -> None:
        scored = self.analysis.score
        if scored is None:
            self.fail("the analysis has no score")
        step = scored.next_steps[0]
        check = self.document[self.document.index(f'id="check-{step.check}"') :]
        links = check[check.index('<p class="check-links">') : check.index("</details>")]
        worth = sum(found.points for found in scored.next_steps if found.check == step.check)
        self.assertIn(f"Worth +{worth:.1f}", links)
        self.assertIn(f'<a href="#{step.id}">in Next steps ↑</a>', links)
        cause = next(each.cause for each in scored.losses() if any(lost.check == step.check for lost in each.slots))
        self.assertIn(f'<a href="#{loss_id(cause)}">in Points lost ↑</a>', links)
        self.assertIn(f'<a href="{checks_url(step.check)}">what this check means ↗</a>', links)

    def test_a_check_with_nothing_to_do_only_says_what_it_means(self) -> None:
        check = self.document[self.document.index('id="check-large-files"') :]
        links = check[check.index('<p class="check-links">') : check.index("</p>", check.index("check-links"))]
        self.assertNotIn("Worth", links)
        self.assertNotIn("Points lost", links)
        self.assertIn(checks_url("large-files"), links)

    def test_the_hero_steps_and_the_lost_slots_link_their_places(self) -> None:
        hero = self.document[self.document.index("<h3>Next steps</h3>") : self.document.index("All next steps")]
        self.assertTrue(re.search(r'<a href="#check-[a-z-]+--[a-z-]+(--[a-z-]+)?"><code>', hero))
        lost = self.document[self.document.index('id="lost"') : self.document.index('id="next"')]
        self.assertTrue(re.search(r'<ul class="slots"><li><a href="#check-', lost))
        self.assertIn('id="loss-failing"', lost)

    def test_a_matrix_row_links_its_check(self) -> None:
        matrix = self.document[self.document.index('id="matrix"') :]
        self.assertIn('<th scope="row" class="row"><a href="#check-coverage">coverage</a></th>', matrix)

    def test_a_language_s_view_links_what_its_ecosystem_accepts_for_each_check(self) -> None:
        view = self.document[self.document.index('id="language-cpp"') :]
        self.assertIn(f'<a href="{SITE}docs/ecosystems/cpp.html"><strong>C++</strong></a>', view)
        self.assertIn(f'<a class="aside" href="{SITE}docs/ecosystems/cpp.html#coverage">what C++ accepts ↗</a>', view)

    def test_a_plugin_s_language_links_its_official_page_and_nothing_for_a_check(self) -> None:
        with mock.patch.object(html, "page_of", return_value=None), mock.patch.object(html, "link", return_value="u"):
            self.assertEqual(html._ecosystem_page("Crystal"), "u")
            self.assertIsNone(html._ecosystem_page("Crystal", "coverage"))
            self.assertEqual(html._accepts("Crystal", "coverage"), "")


class DetailLinkTests(unittest.TestCase):
    """A detail links the file and line it points at: only its own `file` and `line` say so (upstream #551 L2)."""

    def test_a_detail_with_a_file_and_line_links_them(self) -> None:
        found = Located(text="`x` runs", file=".github/workflows/ci.yml", line=12)
        self.assertEqual(
            html.detail(found, GIT),
            '<code>x</code> runs <a class="aside" href="https://github.com/o/r/blob/'
            + "c" * 40
            + '/.github/workflows/ci.yml#L12">.github/workflows/ci.yml:12 ↗</a>',
        )

    def test_a_detail_with_a_file_alone_links_the_file(self) -> None:
        found = Located(text="unpinned", file="ci.yml")
        self.assertIn(f'href="https://github.com/o/r/blob/{"c" * 40}/ci.yml">ci.yml ↗</a>', html.detail(found, GIT))

    def test_no_link_without_a_file_or_a_remote(self) -> None:
        self.assertEqual(html.detail(Located(text="see ci.yml:3"), GIT), "see ci.yml:3")
        self.assertEqual(html.detail(Located(text="a", file="ci.yml", line=3), Git()), "a")
        self.assertEqual(html.detail("see ci.yml:3", GIT), "see ci.yml:3")


if __name__ == "__main__":
    unittest.main()


class MarkdownTests(unittest.TestCase):
    """The Markdown (upstream #551 M2-M4): a grid without empty rows and columns, a table per unit when wide, findings
    folded, files linked on GitHub Actions, and a summary past what a comment holds."""

    def test_a_row_or_a_column_that_is_all_dashes_is_left_out(self) -> None:
        both = placed_report(cxx("a"), Placed(ecosystem="C++", unit=".", result=Result.passed("ok")))
        neither = Report(check=language_check("b", "Rust"), result=Result.passed("fine"))
        python = placed_report(cxx("c"), Placed(ecosystem="Python", unit="py", result=Result.skipped("n/a")))
        out = grid.render_grid([both, neither, python])
        self.assertIn(f"| Check | C++ in the root | Python in py |\n|---|---|---|\n| {linked('a')} | ✅ | — |\n", out)
        self.assertNotIn(linked("b"), out)

    def test_a_wide_grid_is_a_table_per_unit(self) -> None:
        places = [Placed(ecosystem="Python", unit=f"p{n}", result=Result.passed("ok")) for n in range(5)]
        places += [Placed(ecosystem="C++", unit=f"p{n}", result=Result.passed("ok")) for n in range(5)]
        out = grid.render_grid([placed_report(cxx("a"), *places)])
        self.assertIn(f"### In p0\n\n| Check | C++ | Python |\n|---|---|---|\n| {linked('a')} | ✅ | ✅ |\n", out)
        self.assertEqual(out.count("### In p"), 5)
        whole = [*places[:9], Placed(ecosystem="Rust", unit="", result=Result.failed("no"))]
        self.assertIn("### The whole project\n\n| Check | Rust |", grid.render_grid([placed_report(cxx("a"), *whole)]))

    def test_on_github_actions_a_detail_s_file_links_it_at_the_commit(self) -> None:
        environment = {
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_SHA": "f" * 40,
            "GITHUB_RUN_ID": "7",
        }
        where = grid.where_from(environment, Git(commit="a" * 40))
        self.assertEqual(where, grid.Where(git=Git(commit="f" * 40, web="https://github.com/o/r"), run=RUN))
        self.assertEqual(grid.where_from({}, GIT), grid.Where())
        self.assertEqual(grid.where_from({**environment, "GITHUB_RUN_ID": ""}, GIT).run, None)
        self.assertEqual(grid.where_from({**environment, "GITHUB_SHA": ""}, GIT).git.commit, "c" * 40)
        found = Located(text="unpinned_x", file="ci.yml", line=3)
        url = f"https://github.com/o/r/blob/{'f' * 40}/ci.yml#L3"
        self.assertEqual(grid._detail(found, where.git), f"unpinned\\_x ([ci.yml:3]({url}))")
        self.assertEqual(grid._detail(Located(text="a", file="ci.yml"), where.git), f"a ([ci.yml]({url[:-3]}))")
        self.assertEqual(grid._detail(Located(text="a", file="ci.yml"), Git()), "a")

    def test_past_what_a_comment_holds_the_results_are_summed_up(self) -> None:
        many = [Report(check=universal(f"c{n}"), result=Result.failed("no", "x" * 1_000)) for n in range(70)]
        out = grid.render_grid(many, where=grid.Where(run=RUN))
        self.assertLess(len(out), grid.MOST_CHARACTERS)
        self.assertIn(f"too many for a comment: see the HTML report among [the run's artifacts]({RUN}).", out)
        self.assertIn(f"- ❌ {linked('c0')}: no\n", out)
        self.assertNotIn("x" * 1_000, out)
        self.assertNotIn("<details>", out)
        self.assertIn("see the HTML report (`--html`).", grid.render_grid(many))


RUN = "https://github.com/o/r/actions/runs/7"


async def _jump_from(branch: str) -> tuple[int, str, str]:
    """The TUI on a mixed project: the leaves under `branch`, the first one's label, and the page it shows."""
    from tests.test_views import _analysed_tui

    async with _analysed_tui() as (app, pilot):
        node = next(child for child in app.query_one("#nav").root.children if str(child.label) == branch)
        first = node.children[0]
        app.on_tree_node_selected(type("Selected", (), {"node": first})())
        await pilot.pause(0.05)
        shown = str(app.query_one("#pane").render())
        await pilot.press("q")
        return len(node.children), str(first.label), shown


@unittest.skipUnless(tui.available(), "textual is not installed")
class TuiJumpTests(unittest.TestCase):
    """The TUI's Next steps and Where points are lost list their entries, each showing its check (upstream #551 N9)."""

    def test_a_next_step_shows_its_check(self) -> None:
        count, label, shown = asyncio.run(_jump_from("Next steps"))
        self.assertGreater(count, 0)
        self.assertIn("Looks for: ", shown)
        self.assertIn(label.split()[1], shown.split("\n", 1)[0])

    def test_a_slot_that_loses_points_shows_its_check(self) -> None:
        count, label, shown = asyncio.run(_jump_from("Where points are lost"))
        self.assertGreater(count, 0)
        self.assertIn(label.split()[1], shown.split("\n", 1)[0])


class TuiEntryTests(unittest.TestCase):
    def test_the_entries_say_the_points_the_check_and_where(self) -> None:
        analysis = analysed()
        steps, lost = tui.step_entries(analysis), tui.lost_entries(analysis)
        scored = analysis.score
        if scored is None:
            self.fail("the analysis has no score")
        self.assertEqual([check for _, check in steps], [step.check for step in scored.next_steps])
        self.assertTrue(any("[dim]C++[/]" in label for label, _ in steps))
        self.assertTrue(lost and all(label.startswith("[red]-") for label, _ in lost))
        unscored = dataclasses.replace(analysis, score=None)
        self.assertEqual((tui.step_entries(unscored), tui.lost_entries(unscored)), ([], []))
