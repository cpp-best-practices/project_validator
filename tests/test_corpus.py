"""The project corpus (`corpus/`) is consistent: projects pinned, every profile represented, issues numbered.

These tests read only the manifest and run the recording tools on a hand-made recording; nothing is fetched.
"""

from __future__ import annotations

import io
import json
import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from corpus import EXPECTED, REFERENCE, CorpusProject, projects, render, shard, shortfalls, unexpected, unexplained
from corpus.__main__ import main
from project_validator.ecosystems import BUILT_IN
from tests.support import temp_project

COMMIT = re.compile(r"^[0-9a-f]{40}$")
MANIFEST = Path(__file__).parent.parent / "corpus" / "projects.toml"
NO_ISSUES = CorpusProject(name="o/r", commit="0" * 40, ecosystems=("Rust",))
RECORDED: dict[str, object] = {
    "commit": "0" * 40,
    "map": {"ecosystems": {"Rust": [".rs files"]}},
    "results": [],
    "strict": {},
}


class CorpusManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.projects = projects()

    def test_every_project_is_pinned_and_its_issues_are_sorted_numbers(self) -> None:
        self.assertTrue(self.projects)
        for project in self.projects:
            with self.subTest(project=project.name):
                self.assertRegex(project.commit, COMMIT)
                self.assertRegex(project.name, r"^[\w.-]+/[\w.-]+$")
                self.assertEqual(sorted(set(project.issues)), list(project.issues))
                self.assertTrue(all(number > 0 for number in project.issues))

    def test_names_are_unique(self) -> None:
        names = [project.name for project in self.projects]
        self.assertEqual(sorted(set(names)), sorted(names))

    def test_every_ecosystem_has_a_project_that_stands_for_it(self) -> None:
        labels = {ecosystem.label for ecosystem in BUILT_IN}
        for project in self.projects:
            self.assertLessEqual(set(project.ecosystems), labels, project.name)
        for label in sorted(labels):
            with self.subTest(ecosystem=label):
                self.assertTrue(any(label in project.ecosystems for project in self.projects), label)

    def test_the_manifest_is_what_the_runner_reads(self) -> None:
        self.assertEqual(projects(MANIFEST), self.projects)


class ReferenceManifestTests(unittest.TestCase):
    """The reference projects (#552): pinned, and a signed-off report only for a project listed."""

    def setUp(self) -> None:
        self.projects = projects(REFERENCE)

    def test_every_project_is_pinned_once(self) -> None:
        self.assertTrue(self.projects)
        labels = {ecosystem.label for ecosystem in BUILT_IN}
        for project in self.projects:
            with self.subTest(project=project.name):
                self.assertRegex(project.commit, COMMIT)
                self.assertLessEqual(set(project.ecosystems), labels)
        names = [project.name for project in self.projects]
        self.assertEqual(len(set(names)), len(names))

    def test_every_signed_off_report_is_a_listed_project_s(self) -> None:
        signed = {path.name for path in EXPECTED.glob("*")} if EXPECTED.is_dir() else set()
        self.assertLessEqual(signed, {project.recording(EXPECTED).name for project in self.projects})


class ShardTests(unittest.TestCase):
    """Corpus shards (`--shard K/N`): each project is in exactly one, chosen by name, so adding one moves no other."""

    def setUp(self) -> None:
        self.projects = projects()

    def test_the_shards_divide_the_corpus_evenly(self) -> None:
        parts = [shard(self.projects, part, 4) for part in range(1, 5)]
        self.assertEqual(sorted(p.name for part in parts for p in part), sorted(p.name for p in self.projects))
        for part in parts:
            self.assertGreater(len(part), len(self.projects) * 0.15)

    def test_a_project_s_shard_is_its_own(self) -> None:
        first = shard(self.projects, 2, 4)
        self.assertEqual(shard(self.projects[::2], 2, 4), [p for p in first if p in self.projects[::2]])

    def test_one_shard_is_the_whole_corpus(self) -> None:
        self.assertEqual(shard(self.projects, 1, 1), self.projects)

    def test_the_option_selects_a_shard_and_refuses_a_wrong_one(self) -> None:
        fetched: list[str] = []
        fetching = mock.patch("corpus.__main__.fetch", side_effect=lambda project, _: fetched.append(project.name))
        with fetching, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["fetch", "--shard", "3/4", "--cache", "unused"]), 0)
        self.assertEqual(sorted(fetched), sorted(p.name for p in shard(self.projects, 3, 4)))  # fetched in threads
        for wrong in ("0/4", "5/4", "1", "a/b", "1/0"):
            with self.subTest(wrong=wrong), redirect_stderr(io.StringIO()) as said, self.assertRaises(SystemExit):
                main(["fetch", "--shard", wrong])
            self.assertIn("--shard", said.getvalue())


class RecordingTests(unittest.TestCase):
    def test_shortfalls_are_a_crash_or_an_ecosystem_not_detected(self) -> None:
        self.assertEqual(shortfalls(NO_ISSUES, RECORDED), [])
        undetected: dict[str, object] = {**RECORDED, "map": {"ecosystems": {}}}
        self.assertEqual(shortfalls(NO_ISSUES, undetected), ["Rust is not detected"])
        crashed: dict[str, object] = {"commit": "0" * 40, "extraction_error": "boom", "results": [], "strict": {}}
        self.assertEqual(shortfalls(NO_ISSUES, crashed), ["the extraction failed: boom"])

    def test_a_shortfall_is_fatal_only_without_an_issue_to_account_for_it(self) -> None:
        problems = ["Rust is not detected"]
        self.assertEqual(unexplained(NO_ISSUES, problems), problems)
        known = CorpusProject(name="o/r", commit="0" * 40, ecosystems=("Rust",), issues=(180,))
        self.assertEqual(unexplained(known, problems), [])

    def test_diff_says_which_checks_changed_status(self) -> None:
        before = {
            **RECORDED,
            "results": [{"check": "license", "status": "PASS"}, {"check": "ci-lint", "status": "WARN"}],
        }
        after = {
            **RECORDED,
            "results": [{"check": "license", "status": "FAIL"}, {"check": "ci-lint", "status": "WARN"}],
        }
        files = {
            "base/o--r.json": json.dumps(before),
            "head/o--r.json": json.dumps(after),
            "base/o--same.json": json.dumps(RECORDED),
            "head/o--same.json": json.dumps(RECORDED),
            "head/o--new.json": json.dumps({**RECORDED, "extraction_error": "boom"}),
        }
        printed = io.StringIO()
        with temp_project(files) as root, redirect_stdout(printed):
            self.assertEqual(main(["diff", str(root / "base"), str(root / "head")]), 0)
        self.assertIn("o/r: license: PASS → FAIL", printed.getvalue())
        self.assertIn("o/new: extraction: crashes now", printed.getvalue())
        self.assertIn("2 of 3 projects differ", printed.getvalue())
        self.assertNotIn("o/same", printed.getvalue())


class SignedOffTests(unittest.TestCase):
    """`record --expected`: a recording must match the project's signed-off report, when it has one."""

    def _record(self, signed: dict[str, str]) -> tuple[int, str]:
        files = {
            "manifest.toml": '[[project]]\nname = "o/r"\ncommit = "' + "0" * 40 + '"\necosystems = ["Rust"]\n',
            **{f"signed/{name}": text for name, text in signed.items()},
        }
        printed = io.StringIO()
        with (
            temp_project(files) as root,
            mock.patch("corpus.__main__.fetch"),
            mock.patch("corpus.__main__.ProcessPoolExecutor", ThreadPoolExecutor),
            mock.patch("corpus.__main__.observed", side_effect=lambda project, _: (project, render(RECORDED))),
            redirect_stdout(printed),
        ):
            arguments = ["--manifest", str(root / "manifest.toml"), "record", str(root / "out"), "--cache", "unused"]
            code = main([*arguments, "--expected", str(root / "signed")])
        return code, printed.getvalue()

    def test_a_recording_like_its_signed_off_report_passes(self) -> None:
        code, printed = self._record({"o--r.json": render(RECORDED)})
        self.assertEqual(code, 0)
        self.assertIn("0 differ from their signed-off reports", printed)

    def test_a_project_without_a_signed_off_report_passes(self) -> None:
        self.assertEqual(self._record({})[0], 0)

    def test_any_difference_fails_and_is_shown(self) -> None:
        code, printed = self._record({"o--r.json": render({**RECORDED, "results": [{"check": "license"}]})})
        self.assertEqual(code, 1)
        self.assertIn("o/r: differs from its signed-off report\n--- signed off\n+++ now", printed)
        self.assertIn('-  "results": [\n', printed)
        self.assertIn("1 differ from their signed-off reports", printed)

    def test_the_difference_is_a_unified_diff(self) -> None:
        with temp_project({"o--r.json": "a\nb\n"}) as root:
            self.assertEqual(unexpected(NO_ISSUES, "a\nb\n", root), [])
            self.assertEqual(unexpected(NO_ISSUES, "a\nc\n", root)[2:], ["@@ -1,2 +1,2 @@", " a", "-b", "+c"])
            self.assertEqual(unexpected(NO_ISSUES, "x", root / "none"), [])


def _report(level: int, findings: list[dict[str, object]], gaming: list[dict[str, object]]) -> str:
    """A per-project review report (corpus/review/REPORT-FORMAT.md) with only the fields the summary reads."""
    return json.dumps(
        {
            "format": "corpus-review",
            "score": {"percent": 50.0, "level": level},
            "findings": findings,
            "meaningful": [{"verdict": "real"}, {"verdict": "busywork"}],
            "actionable": [{"verdict": "unclear"}],
            "gaming": gaming,
            "proportionate": {"order_matches": "no"},
            "experiment": None,
        }
    )


class ReviewSummaryTests(unittest.TestCase):
    """`python -m corpus review OUT` combines per-project review reports into the summary's counts."""

    def summarised(self, files: dict[str, str]) -> tuple[str, str]:
        printed, warned = io.StringIO(), io.StringIO()
        with temp_project(files) as root, redirect_stdout(printed), redirect_stderr(warned):
            self.assertEqual(main(["review", str(root)]), 0)
        return printed.getvalue(), warned.getvalue()

    def test_findings_are_counted_by_kind_and_severity_and_listed_by_check(self) -> None:
        hole: dict[str, object] = {
            "kind": "gaming-hole",
            "severity": "high",
            "checks": ["coverage"],
            "title": "a threshold of 0",
        }
        files = {
            "o--a/report.json": _report(0, [hole], []),
            "o--b/report.json": _report(1, [hole, {"kind": "wrong-result", "severity": "low", "title": "t"}], []),
        }
        printed, _ = self.summarised(files)
        self.assertIn("2 reports", printed)
        self.assertIn("gaming-hole      high    2", printed)
        self.assertIn("## gaming-hole / coverage: 2 project(s)", printed)
        self.assertIn("o/b: [high] a threshold of 0", printed)
        self.assertIn("## wrong-result / (none): 1 project(s)", printed)
        self.assertIn("Levels: {0: 1, 1: 1}", printed)
        self.assertIn("Meaningful: {'real': 2, 'busywork': 2}", printed)

    def test_gaming_moves_are_measured_against_what_was_caught(self) -> None:
        moves: list[dict[str, object]] = [
            {"move": "--version", "points": 7.5, "caught": "no"},
            {"move": "empty test", "points": 1.0, "caught": "no"},
            {"move": "|| true", "points": 3.0, "caught": "yes"},
            {"move": "not run", "points": None, "caught": "not-tested"},
        ]
        files = {
            "o--a/report.json": _report(0, [], moves),
            "o--b/report.json": _report(0, [], moves[1:2]),
            "o--broken/report.json": "{",
        }
        printed, warned = self.summarised(files)
        self.assertIn(
            "5 moves tried, 3 measured and not caught: median +1.0, largest +7.5;"
            " 1 of 2 projects have one worth 2 points or more",
            printed,
        )
        self.assertIn("o/a: 7.5 pts, caught=no: --version", printed)
        self.assertIn("unreadable:", warned)
