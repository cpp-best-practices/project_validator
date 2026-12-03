"""The actions of other repositories that the corpus review found unread (upstream #478): each is modelled (what it
runs), counted as a fuzzing run, or listed as setup, so a job of them is no longer unknown; and the unknown an unread
action is tells the project what it can do."""

from __future__ import annotations

import json
import unittest
from collections.abc import Mapping

from project_validator.checks.fuzz_testing import fuzz_testing
from project_validator.core import Status
from project_validator.ecosystems.python import PYTHON
from project_validator.facts import Command, Facts, Unknown
from tests.support import (
    GITHUB_WORKFLOW,
    WELL_CONFIGURED_PYTHON,
    argvs,
    github_steps,
    make_context,
    run_as,
    temp_project,
)

CIFUZZ = "google/oss-fuzz/infra/cifuzz/actions"
CLUSTERFUZZLITE = "google/clusterfuzzlite/actions"


def _action(uses: str, inputs: Mapping[str, str]) -> dict[str, str]:
    steps = [{"uses": uses, "with": dict(inputs)}]
    return {GITHUB_WORKFLOW: json.dumps({"jobs": {"build": {"runs-on": "ubuntu-latest", "steps": steps}}})}


def _facts(files: Mapping[str, str]) -> Facts:
    with temp_project(files) as root:
        return make_context(root).facts


def _runs(uses: str, **inputs: str) -> list[tuple[str, ...]]:
    """What the action `uses` runs with `inputs` (written with `_` for `-`), where nothing it runs is unknown."""
    facts = _facts(_action(uses, {name.replace("_", "-"): value for name, value in inputs.items()}))
    if facts.of(Unknown):
        raise AssertionError(facts.of(Unknown))
    return [command.argv for command in facts.of(Command) if not command.via]


class UnreadActionHintTests(unittest.TestCase):
    def test_the_unknown_says_what_the_project_can_do_not_where_the_validator_keeps_its_tables(self) -> None:
        """The hint names what the project can change, a plain `run:` step, and `--fetch-remote`; the validator's own
        `inert_actions.toml` is for its contributors, not for the project (upstream #478)."""
        [unknown] = _facts(github_steps("uses: some-org/lint-action@v1")).of(Unknown)
        self.assertIn("run the tool it runs in a plain `run:` step", unknown.reason)
        self.assertIn("--fetch-remote", unknown.reason)
        self.assertNotIn("inert_actions", unknown.reason)
        self.assertNotIn("project_validator", unknown.reason)

    def test_the_hint_is_short_and_leads_with_how_to_read_it(self) -> None:
        """It repeats for every place the action is used: one sentence, how to read it first (upstream #549)."""
        [unknown] = _facts(github_steps("uses: some-org/lint-action@v1")).of(Unknown)
        self.assertTrue(unknown.reason.startswith("run with `--fetch-remote` to read its action.yml"), unknown.reason)
        self.assertLess(len(unknown.reason), 100)
        self.assertNotIn("(", unknown.reason)


class SetupActionTests(unittest.TestCase):
    def test_setup_actions_run_nothing_of_the_project(self) -> None:
        """rhai's `actions-rs/toolchain`, zustand's `pnpm/action-setup` and amp-embedded-infra-lib's ccache and
        Ninja setup install or cache a tool without running it."""
        for uses in (
            "actions-rs/toolchain@v1",
            "pnpm/action-setup@v4",
            "hendrikmuhs/ccache-action@v1.2",
            "seanmiddleditch/gha-setup-ninja@v5",
        ):
            with self.subTest(uses=uses):
                self.assertEqual(_facts(github_steps(f"uses: {uses}")).of(Unknown), ())


class ActionsRsCargoTests(unittest.TestCase):
    def test_cargo_runs_its_command_with_its_arguments(self) -> None:
        """rhai's `actions-rs/cargo` with `command: test` and `args: --all-features`."""
        self.assertEqual(
            _runs("actions-rs/cargo@v1", command="test", args="--all-features --workspace"),
            [("cargo", "test", "--all-features", "--workspace")],
        )

    def test_cargo_runs_the_toolchain_it_names_or_through_cross(self) -> None:
        self.assertEqual(
            _runs("actions-rs/cargo@v1", command="build", toolchain="nightly"), [("cargo", "+nightly", "build")]
        )
        self.assertEqual(_runs("actions-rs/cargo@v1", command="test", use_cross="true"), [("cross", "test")])

    def test_cargo_without_a_command_runs_nothing(self) -> None:
        self.assertEqual(_runs("actions-rs/cargo@v1"), [])


class RunCMakeTests(unittest.TestCase):
    def test_run_cmake_configures_builds_and_tests_its_presets(self) -> None:
        """amp-embedded-infra-lib's: `configurePreset`, `buildPreset` and `testPreset`, with the configure preset's
        additional arguments, written as a list."""
        self.assertEqual(
            _runs(
                "lukka/run-cmake@v10",
                configurePreset="host",
                buildPreset="host-Debug",
                testPreset="host",
                configurePresetAdditionalArgs="['-DCMAKE_C_COMPILER_LAUNCHER=ccache', \"-DX=a b\"]",
                testPresetAdditionalArgs="['--output-on-failure']",
            ),
            [
                ("cmake", "--preset", "host", "-DCMAKE_C_COMPILER_LAUNCHER=ccache", "-DX=a b"),
                ("cmake", "--build", "--preset", "host-Debug"),
                ("ctest", "--preset", "host", "--output-on-failure"),
            ],
        )

    def test_run_cmake_runs_a_workflow_preset_and_packages(self) -> None:
        self.assertEqual(_runs("lukka/run-cmake@v10", workflowPreset="ci"), [("cmake", "--workflow", "--preset", "ci")])
        self.assertEqual(
            _runs("lukka/run-cmake@v10", configurePreset="rel", packagePreset="zip"),
            [("cmake", "--preset", "rel"), ("cpack", "--preset", "zip")],
        )

    def test_run_cmake_v3_configures_and_builds_its_cmakelists(self) -> None:
        """simdjson's `lukka/run-cmake@v3`: `cmakeListsTxtPath`, `buildDirectory`, `cmakeBuildType`,
        `cmakeAppendedArgs` and `buildWithCMake`."""
        self.assertEqual(
            _runs(
                "lukka/run-cmake@v3",
                cmakeListsOrSettingsJson="CMakeListsTxtAdvanced",
                cmakeListsTxtPath="src/CMakeLists.txt",
                buildDirectory="out",
                cmakeBuildType="Release",
                cmakeAppendedArgs="-DWERROR=ON",
                buildWithCMake="true",
            ),
            [
                ("cmake", "-S", "src", "-B", "out", "-DCMAKE_BUILD_TYPE=Release", "-DWERROR=ON"),
                ("cmake", "--build", "out"),
            ],
        )
        self.assertEqual(
            _runs("lukka/run-cmake@v3", cmakeListsOrSettingsJson="CMakeListsTxtBasic"),
            [("cmake", "-S", ".")],
        )

    def test_additional_arguments_that_are_no_list_of_quoted_strings_are_unknown(self) -> None:
        for written in ("-DX", "['-DX' -DY]"):
            with self.subTest(written=written):
                inputs = {"configurePreset": "x", "configurePresetAdditionalArgs": written}
                facts = _facts(_action("lukka/run-cmake@v10", inputs))
                [unknown] = facts.of(Unknown)
                self.assertEqual((unknown.subject, unknown.hides), ("the action lukka/run-cmake@v10", "commands"))
                self.assertEqual(argvs(facts), [])


class FuzzingActionTests(unittest.TestCase):
    def test_cifuzz_and_clusterfuzzlite_are_known_and_run_the_fuzzers(self) -> None:
        """CLI11's, gson's and cxxopts' CIFuzz job, and amp-embedded-infra-lib's ClusterFuzzLite job, of only the
        two actions, are known: their runs count for fuzz-testing, and they hide no other gate's tool."""
        for actions in (CIFUZZ, CLUSTERFUZZLITE):
            steps = (f"uses: {actions}/build_fuzzers@v1", f"uses: {actions}/run_fuzzers@v1")
            with self.subTest(actions=actions):
                files = {**WELL_CONFIGURED_PYTHON, **github_steps(*steps)}
                self.assertEqual(_facts(files).of(Unknown), ())
                self.assertEqual(run_as(self, fuzz_testing, files, PYTHON).status, Status.PASS)


if __name__ == "__main__":
    unittest.main()
