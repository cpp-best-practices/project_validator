"""Automation detected outside CI (`facts.local`): named in the headline, earning nothing, with how to automate it."""

from __future__ import annotations

import json
import unittest

from project_validator.checks.code_formatting import code_formatting
from project_validator.checks.link_check import link_check
from project_validator.core import Status
from project_validator.facts.local import LocalRun
from project_validator.runner import run_check
from tests.support import github_job, make_context, temp_project

_PACKAGE = {"name": "x", "devDependencies": {"prettier": "3"}, "scripts": {"format:check": "prettier --check ."}}
_FILES = {"src/a.js": "export const a = 1\n", ".prettierrc": "{}\n"}


def _package(**extra: object) -> dict[str, str]:
    return {"package.json": json.dumps({**_PACKAGE, **extra})}


class LocalAutomationTests(unittest.TestCase):
    def test_a_script_ci_never_runs_is_named_in_the_headline(self) -> None:
        files = {**_FILES, **_package(), **github_job("ubuntu-latest", "node --version")}
        with temp_project(files) as root:
            result = run_check(code_formatting, make_context(root))
        self.assertEqual(result.status, Status.FAIL)
        self.assertIn("prettier runs only from the format:check script in package.json", result.message)
        self.assertIn("run that script in CI", " ".join(map(str, result.details)))
        # The detail says where it runs, as the headline does.
        self.assertIn(
            "prettier runs only from the format:check script in package.json, which CI never runs", result.details
        )

    def test_a_script_ci_runs_is_not_local(self) -> None:
        files = {**_FILES, **_package(), **github_job("ubuntu-latest", "npm ci", "npm run format:check")}
        with temp_project(files) as root:
            context = make_context(root)
            self.assertFalse(context.facts.of(LocalRun))
            self.assertEqual(run_check(code_formatting, context).status, Status.PASS)

    def test_a_makefile_target_named_scripts_is_not_a_package_script(self) -> None:
        """compiler-explorer: CI runs `make dist`, which needs a `scripts` target; reading its commands as package.json
        scripts crashed the extraction."""
        makefile = "dist: scripts\n\techo dist\n\nscripts:\n\tmkdir -p out/scripts\n"
        files = {**_FILES, **_package(), "Makefile": makefile, **github_job("ubuntu-latest", "make dist")}
        with temp_project(files) as root:
            result = run_check(code_formatting, make_context(root))
        self.assertEqual(result.status, Status.FAIL)
        self.assertIn("prettier runs only from the format:check script in package.json", result.message)

    def test_a_git_hook_is_named_and_earns_nothing(self) -> None:
        package = _package(scripts={}, **{"lint-staged": {"*.js": "prettier --check"}})
        files = {**_FILES, **package, **github_job("ubuntu-latest", "node --version")}
        with temp_project(files) as root:
            result = run_check(code_formatting, make_context(root))
        self.assertEqual(result.status, Status.FAIL)
        self.assertIn("prettier runs only from lint-staged (package.json) in a git hook", result.message)

    def test_husky_lefthook_and_lint_staged_commands_in_git_hooks_are_local(self) -> None:
        hook = "{}:\n  commands:\n    x:\n      run: {}\n"
        lefthook = hook.format("pre-commit", "prettier --check .") + hook.format("post-merge", "npm ci")
        files = {
            "lefthook.yml": lefthook,
            ".lintstagedrc.json": json.dumps({"*.js": ["eslint --fix", 5]}),
            ".husky/pre-push": "npm test\n",
            **github_job("ubuntu-latest", "true"),
        }
        with temp_project(files) as root:
            local = {(run.command.origin.path, run.command.line) for run in make_context(root).facts.of(LocalRun)}
        expected = {
            ("lefthook.yml", "sh -c prettier --check ."),
            (".lintstagedrc.json", "sh -c eslint --fix"),
            (".husky/pre-push", "sh .husky/pre-push"),
        }
        self.assertLessEqual(expected, local)
        self.assertNotIn(("lefthook.yml", "sh -c npm ci"), local)  # not a git hook it knows

    def test_pre_commit_that_pre_commit_ci_runs_is_not_local(self) -> None:
        config = "ci:\n  autofix_prs: false\nrepos: []\n"
        files = {".pre-commit-config.yaml": config, "a.py": "", **github_job("ubuntu-latest", "true")}
        with temp_project(files) as root:
            self.assertFalse(make_context(root).facts.of(LocalRun))

    def test_a_run_that_cannot_fail_ci_is_named_not_missing(self) -> None:
        files = {"docs/conf.py": 'project = "Shop"\nextensions = []\n', "docs/index.rst": "Shop\n====\n"}
        files |= github_job("ubuntu-latest", "sphinx-build -b linkcheck docs out || true")
        with temp_project(files) as root:
            result = run_check(link_check, make_context(root))
        self.assertEqual(result.status, Status.FAIL)
        self.assertIn("cannot fail CI (|| true)", result.message)
        self.assertIn("remove `|| true`", " ".join(map(str, result.details)))


if __name__ == "__main__":
    unittest.main()
