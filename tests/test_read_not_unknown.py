"""What CI runs that is read, not unknown: a checkout moved into a folder, and cibuildwheel's test command."""

from __future__ import annotations

import json
import unittest

from project_validator.facts import Command, Unknown, resolved
from tests.support import make_context, temp_project


def _workflow(*steps: dict[str, object]) -> dict[str, str]:
    workflow = {"on": "pull_request", "jobs": {"test": {"runs-on": "ubuntu-latest", "steps": list(steps)}}}
    return {".github/workflows/ci.yml": json.dumps(workflow)}


def _ran(files: dict[str, str]) -> tuple[list[tuple[str, ...]], list[str]]:
    with temp_project(files) as root:
        facts = make_context(root).facts
    return [resolved(command) for command in facts.of(Command)], [fact.subject for fact in facts.of(Unknown)]


class MovedCheckoutTests(unittest.TestCase):
    def test_paths_under_the_checkout_folder_are_the_repositorys(self) -> None:
        checkout = {"uses": "actions/checkout@v4", "with": {"path": "source"}}
        action = {"runs": {"using": "composite", "steps": [{"run": "ctest", "shell": "bash"}]}}
        files = {
            "ci/build.sh": "#!/bin/sh\ncmake --build build\n",
            ".github/actions/run/action.yml": json.dumps(action),
            **_workflow(checkout, {"run": "source/ci/build.sh"}, {"uses": "./source/.github/actions/run"}),
        }
        ran, unknown = _ran(files)
        self.assertIn(("cmake", "--build", "build"), ran)
        self.assertIn(("ctest",), ran)
        self.assertEqual(unknown, [])

    def test_another_repositorys_checkout_moves_nothing(self) -> None:
        checkout = {"uses": "actions/checkout@v4", "with": {"repository": "o/tools", "path": "tools"}}
        _, unknown = _ran(_workflow(checkout, {"run": "tools/run.sh"}))
        self.assertEqual(unknown, ["the script tools/run.sh"])


class CibuildwheelTests(unittest.TestCase):
    def test_the_test_command_from_the_step_environment_runs(self) -> None:
        step = {"uses": "pypa/cibuildwheel@v3", "env": {"CIBW_TEST_COMMAND": "pytest {project}/tests"}}
        ran, unknown = _ran(_workflow(step))
        self.assertIn(("pytest", "./tests"), ran)
        self.assertEqual(unknown, [])

    def test_the_test_command_from_the_configuration_file_runs(self) -> None:
        config = '[tool.cibuildwheel]\ntest-command = "python -m pytest {package}"\n'
        step = {"uses": "pypa/cibuildwheel@v3", "with": {"config-file": "cibw.toml"}}
        ran, _ = _ran({"cibw.toml": config, **_workflow(step)})
        self.assertIn(("python", "-m", "pytest", "."), ran)

    def test_without_a_test_command_it_tests_nothing(self) -> None:
        ran, unknown = _ran(_workflow({"uses": "pypa/cibuildwheel@v3"}))
        self.assertEqual(ran, [("cibuildwheel",)])
        self.assertEqual(unknown, [])


if __name__ == "__main__":
    unittest.main()


class ComposedRunTests(unittest.TestCase):
    """libgit2: a checkout to `source`, its own composite action with an input expression as its shell, a job env from
    the matrix, and `cd ${BUILD_WORKSPACE:-.}/build && ../source/ci/test.sh` (a folder CI makes)."""

    _ACTION = {
        "inputs": {"command": {"required": True}, "shell": {"default": "bash"}},
        "runs": {
            "using": "composite",
            "steps": [{"run": "${{ inputs.command }}", "shell": "${{ inputs.shell != '' && inputs.shell || 'bash' }}"}],
        },
    }
    _WORKFLOW = {
        "on": "pull_request",
        "jobs": {
            "build": {
                "runs-on": "ubuntu-latest",
                "strategy": {"matrix": {"platform": [{"env": {"CFLAGS": "-fsanitize=address"}, "shell": "bash"}]}},
                "env": "${{ matrix.platform.env }}",
                "steps": [
                    {"uses": "actions/checkout@v4", "with": {"path": "source"}},
                    {
                        "uses": "./source/.github/actions/run-build",
                        "with": {
                            "command": "cd ${BUILD_WORKSPACE:-.}/build && ../source/ci/test.sh",
                            "shell": "${{ matrix.platform.shell }}",
                        },
                    },
                ],
            }
        },
    }

    def test_the_script_runs_and_the_matrix_env_is_the_job_s(self) -> None:
        files = {
            ".github/workflows/ci.yml": json.dumps(self._WORKFLOW),
            ".github/actions/run-build/action.yml": json.dumps(self._ACTION),
            "ci/test.sh": "#!/bin/sh\nset -e\nctest --output-on-failure\n",
        }
        with temp_project(files) as root:
            facts = make_context(root).facts
            ran = [command for command in facts.of(Command) if resolved(command)[:1] == ("ctest",)]
            self.assertTrue(ran)
            self.assertEqual(ran[0].env.get("CFLAGS"), "-fsanitize=address")
            self.assertEqual([u for u in facts.of(Unknown) if "test.sh" in u.subject], [])
