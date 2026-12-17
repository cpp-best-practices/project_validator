"""What a GitHub job runs where another repository is checked out: outside the project (upstream #742)."""

from __future__ import annotations

import json
import unittest
from collections.abc import Mapping

from project_validator.checks.static_analysis import static_analysis
from project_validator.core import Status
from project_validator.facts import Command, Unknown
from tests.support import make_context, run_check, temp_project

OWN = {"uses": "actions/checkout@v4"}
ORIGIN = {".git/config": '[remote "origin"]\n\turl = https://github.com/Octo/app.git\n'}
PROJECT = {"pyproject.toml": "[project]\nname = 'app'\nversion = '1'\n", "app.py": "x = 1\n"}
MAKEFILE = {"Makefile": "lint:\n\truff check .\n"}


def _other(repository: str = "octo/infra", **inputs: str) -> dict[str, object]:
    """A step checking `repository` out, to the workspace root unless `inputs` name a `path`."""
    return {"uses": "actions/checkout@v4", "with": {"repository": repository, **inputs}}


def _workflow(*steps: str | Mapping[str, object]) -> dict[str, str]:
    parsed = [{"run": step} if isinstance(step, str) else step for step in steps]
    workflow = {"on": "pull_request", "jobs": {"test": {"runs-on": "ubuntu-latest", "steps": parsed}}}
    return {".github/workflows/ci.yml": json.dumps(workflow)}


def _ran(files: Mapping[str, str]) -> tuple[dict[tuple[str, ...], str | None], list[str]]:
    """Where each command runs, and what was not read."""
    with temp_project({**PROJECT, **files}) as root:
        facts = make_context(root).facts
    return {command.argv: command.directory for command in facts.of(Command)}, [u.subject for u in facts.of(Unknown)]


class WorkspaceRootTests(unittest.TestCase):
    def test_a_make_target_there_is_the_other_repositorys(self) -> None:
        ran, unknown = _ran({**MAKEFILE, **_workflow(_other(), "make ce", "make lint")})
        self.assertEqual(ran, {("make", "ce"): "/", ("make", "lint"): "/"})
        self.assertEqual(unknown, [])

    def test_a_tool_there_checks_none_of_the_project(self) -> None:
        result = run_check(static_analysis, {**PROJECT, **_workflow(_other(), "ruff check .")})
        self.assertEqual((result.status, result.message), (Status.FAIL, "no static analyzer runs"))

    def test_a_folder_below_it_is_the_other_repositorys_too(self) -> None:
        here = {"run": "ruff format .", "working-directory": "."}
        ran, _ = _ran(_workflow(_other(), "cd tools && ruff check .", here))
        self.assertEqual((ran[("ruff", "check", ".")], ran[("ruff", "format", ".")]), ("/tools", "/"))

    def test_a_folder_a_variable_names_is_left_as_written(self) -> None:
        ran, _ = _ran(_workflow(_other(), "cd $BUILD_DIR && ctest"))
        self.assertEqual(ran[("ctest",)], "$BUILD_DIR")

    def test_the_root_is_the_projects_before_the_checkout_and_after_its_own(self) -> None:
        steps = _workflow(OWN, "make lint", _other(), "make ce", OWN, "ruff format /srv/copy")
        ran, _ = _ran({**MAKEFILE, **steps})
        found = (ran[("make", "lint")], ran[("make", "ce")], ran[("ruff", "format", "/srv/copy")])
        self.assertEqual(found, (None, "/", None))
        self.assertIn(("ruff", "check", "."), ran)

    def test_a_repository_an_expression_names_may_be_the_projects(self) -> None:
        for repository in ("${{ github.repository }}", "${{ github.event.pull_request.head.repo.full_name }}", " "):
            with self.subTest(repository=repository):
                ran, _ = _ran({**MAKEFILE, **_workflow(_other(repository), "make lint")})
                self.assertIn(("ruff", "check", "."), ran)

    def test_the_projects_own_name_is_the_project(self) -> None:
        steps = _workflow(_other("octo/App"), "make lint")
        self.assertIn(("ruff", "check", "."), _ran({**MAKEFILE, **ORIGIN, **steps})[0])
        self.assertNotIn(("ruff", "check", "."), _ran({**MAKEFILE, **steps})[0])
        self.assertNotIn(("ruff", "check", "."), _ran({**MAKEFILE, **ORIGIN, **_workflow(_other(), "make lint")})[0])


class FolderTests(unittest.TestCase):
    def test_a_command_in_another_repositorys_folder_runs_outside_the_project(self) -> None:
        there = {"run": "ruff check .", "working-directory": "./infra/tools"}
        ran, _ = _ran(_workflow(OWN, _other(path="infra"), "cd infra && make ce", there, "make lint"))
        outside = {("cd", "infra"): "/infra", ("make", "ce"): "/infra", ("ruff", "check", "."): "/infra/tools"}
        self.assertEqual(ran, {**outside, ("make", "lint"): None})

    def test_a_tool_there_checks_none_of_the_project(self) -> None:
        steps = _workflow(OWN, _other(path="infra"), "cd infra && ruff check .")
        result = run_check(static_analysis, {**PROJECT, **steps})
        self.assertEqual((result.status, result.message), (Status.FAIL, "no static analyzer runs"))

    def test_a_folder_that_only_starts_with_its_name_is_not_it(self) -> None:
        ran, _ = _ran(_workflow(OWN, _other(path="infra"), "cd infrastructure && ruff check ."))
        self.assertEqual(ran[("ruff", "check", ".")], "infrastructure")

    def test_a_folder_an_expression_names_is_not_known(self) -> None:
        there = {"run": "ruff check .", "working-directory": "${{ inputs.folder }}"}
        ran, _ = _ran(_workflow(OWN, _other(path="${{ inputs.folder }}"), there))
        self.assertEqual(ran[("ruff", "check", ".")], "${{ inputs.folder }}")

    def test_a_command_there_keeps_its_words_as_written(self) -> None:
        project = {"uses": "actions/checkout@v4", "with": {"repository": "${{ github.repository }}", "path": "source"}}
        steps = _workflow(project, _other(path="infra"), "cd infra && ./lint.sh ../source/ci", "make -C source lint")
        ran, _ = _ran({**MAKEFILE, **steps})
        self.assertEqual(ran[("./lint.sh", "../source/ci")], "/infra")
        self.assertIn(("ruff", "check", "."), ran)

    def test_the_project_checked_out_to_a_folder_is_read_beside_another_at_the_root(self) -> None:
        project = {"uses": "actions/checkout@v4", "with": {"path": "source"}}
        steps = _workflow(_other(), project, "make ce", "make -C source lint", "cd source && ruff format .")
        ran, unknown = _ran({**MAKEFILE, **steps})
        found = (ran[("make", "ce")], ran[("make", "-C", ".", "lint")], ran[("ruff", "format", ".")])
        self.assertEqual(found, ("/", None, None))
        self.assertIn(("ruff", "check", "."), ran)
        self.assertEqual(unknown, [])


if __name__ == "__main__":
    unittest.main()
