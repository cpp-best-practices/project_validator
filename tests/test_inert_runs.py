"""Inert runs (upstream #476): a command that names a tool but checks no code (`bats --version`, `cargo mutants
--list`) is no run of it, so it satisfies no check; the finding says it runs, and why it checks nothing."""

from __future__ import annotations

import json
import unittest
from collections.abc import Mapping

from project_validator.checks.static_analysis import static_analysis
from project_validator.core import Status
from project_validator.facts.tools import InertRun, ToolRun
from tests.support import GITHUB_WORKFLOW, make_context, temp_project

PYTHON = {"pyproject.toml": "[project]\nname = 'app'\n", "src/app.py": "x = 1\n"}


def _workflow(*runs: str) -> dict[str, str]:
    steps: list[Mapping[str, object]] = [{"run": run} for run in runs]
    return {GITHUB_WORKFLOW: json.dumps({"jobs": {"check": {"runs-on": "ubuntu-latest", "steps": steps}}})}


class InertRunTests(unittest.TestCase):
    def test_a_command_that_only_prints_the_tool_s_version_or_help_is_no_run(self) -> None:
        runs = ("ruff check --version", "mypy --help", "pytest --cov --cov-branch --version")
        with temp_project({**PYTHON, **_workflow(*runs)}) as root:
            facts = make_context(root).facts
        self.assertEqual(facts.of(ToolRun), ())
        inert = {(run.tool, run.reason) for run in facts.of(InertRun)}
        self.assertIn(("ruff check", "it only prints its version"), inert)
        self.assertIn(("mypy", "it only prints its help"), inert)

    def test_an_info_flag_after_the_separator_is_the_program_s_own_argument(self) -> None:
        with temp_project({**PYTHON, **_workflow("ruff check . -- --version")}) as root:
            self.assertEqual([run.tool for run in make_context(root).facts.of(ToolRun)], ["ruff check"])

    def test_the_finding_says_the_tool_runs_but_checks_nothing(self) -> None:
        with temp_project({**PYTHON, **_workflow("ruff check --version")}) as root:
            result = static_analysis.run(make_context(root))
        self.assertEqual(result.status, Status.FAIL, result)
        self.assertIn("ruff check runs in CI but checks nothing (it only prints its version)", result.details, result)


if __name__ == "__main__":
    unittest.main()
