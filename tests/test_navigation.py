"""Navigation between the views and to the docs (upstream #551): every link a report holds finds its target, each check
links what it means on the site's Checks page, each language its ecosystem's page, and a detail the file it names."""

from __future__ import annotations

import re
import unittest
from unittest import mock
from typing import ClassVar

from project_validator.addresses import SITE, Located, checks_url, loss_id
from project_validator.analysis import Analysis, Git, analyse
from project_validator.plugins import discover
from project_validator.views import html
from tests.support import make_context, temp_project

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
        assert scored is not None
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
