from __future__ import annotations

import unittest
from functools import partial
from unittest import mock

from project_validator import ci, yaml_support
from project_validator.ci import CiAnalysis, _matrix_text, find_ci_files
from project_validator.core import Project
from project_validator.facts import Command, Facts
from project_validator.facts.formatting import FORMAT
from project_validator.facts.jobs import Toolchain
from project_validator.facts.tools import Run, Tool
from project_validator.plugins import discover
from tests.support import CI_FILES, PROJECT_LAYOUTS, ci_jobs, github_job, layout_project, make_context, temp_project


class FindCiFilesTests(unittest.TestCase):
    def test_finds_files_for_every_provider(self) -> None:
        files = {
            ".github/workflows/a.yml": "",
            ".github/workflows/b.yaml": "",
            ".github/workflows/readme.md": "",
            ".gitlab-ci.yml": "",
            "Jenkinsfile": "",
        }
        with temp_project(files) as root:
            found = find_ci_files(Project(root), discover().providers)
        self.assertEqual(
            sorted((f.provider.name, f.path) for f in found),
            [
                ("GitHub Actions", ".github/workflows/a.yml"),
                ("GitHub Actions", ".github/workflows/b.yaml"),
                ("GitLab CI", ".gitlab-ci.yml"),
                ("Jenkins", "Jenkinsfile"),
            ],
        )

    def test_finds_every_provider_in_every_layout(self) -> None:
        for layout in PROJECT_LAYOUTS:
            for provider, path in CI_FILES.items():
                with layout_project(self, layout, {path: ""}, ci=provider) as root:
                    found = find_ci_files(Project(root), discover().providers)
                    self.assertEqual([(f.provider.name, f.path) for f in found], [(provider, path)])


class HeuristicJobsTests(unittest.TestCase):
    """Configuration that is not parsed: one job per OS it names, judged by the whole file."""

    def test_one_job_per_operating_system(self) -> None:
        jobs = ci_jobs({".drone.yml": "os: [ubuntu-latest, windows-latest]\ncxx: [g++, clang++]\n"})
        self.assertEqual([job.os for job in jobs], ["linux", "windows"])
        self.assertTrue(all(job.compilers == {"gcc", "clang"} and job.heuristic for job in jobs))

    def test_the_operating_systems_are_those_the_runners_are_configured_with(self) -> None:
        """Only the keys that configure a runner name its OS; a description, comment or command naming one does not."""
        for path, text, expected in (
            (
                "Jenkinsfile",
                "environment {\n  DIST_IMAGE = 'ubuntu'\n}\nsh 'docker build --label \"desc=on Windows\"'\n",
                ["linux"],
            ),
            ("azure-pipelines.yml", "pool:\n  vmImage: 'windows-latest'\nsteps:\n- script: echo linux\n", ["windows"]),
            (".circleci/config.yml", "jobs:\n  b:\n    macos:\n      xcode: 15.0\n    steps: [run: make]\n", ["macos"]),
            ("appveyor.yml", "image: Visual Studio 2022  # ported from linux\n# os: linux\n", ["windows"]),
            ("Jenkinsfile", "pipeline {\n  agent { label 'windows' }\n}\n", ["windows"]),
            (".drone.yml", "matrix:\n  include:\n    - os: osx\n    - os: linux\n", ["macos", "linux"]),
            # A sequence written at its key's indentation (scalafmt's AppVeyor), and an image behind an anchor (envoy).
            ("appveyor.yml", "image:\n- Visual Studio 2017\nbuild: off\n", ["windows"]),
            (".drone.yml", "build-image: &image\n  envoyproxy/build-ubuntu:f4a8\nsteps: []\n", ["linux"]),
        ):
            with self.subTest(path=path, text=text.splitlines()[0]):
                self.assertEqual(sorted(job.os for job in ci_jobs({path: text})), sorted(expected))

    def test_runner_default_when_no_compiler_is_named(self) -> None:
        [job] = ci_jobs({".drone.yml": "os: osx\n"})
        self.assertEqual((job.compilers, job.default_compiler), (frozenset({"appleclang"}), True))

    def test_unknown_operating_system(self) -> None:
        [job] = ci_jobs({".drone.yml": "script: make\n"})
        self.assertEqual((job.os, job.compilers), ("unknown", frozenset()))

    def test_build_types_come_from_the_lines_that_could_be_commands(self) -> None:
        [job] = ci_jobs(
            {".drone.yml": "os: linux\nscript:\n  - cmake -S . -DCMAKE_BUILD_TYPE=Debug\n  - 'cargo test --release'\n"}
        )
        self.assertEqual({configuration.build_type for configuration in job.configurations}, {"debug", "release"})


class CompilerTests(unittest.TestCase):
    def test_a_cmake_generator_names_the_compiler_only_when_the_command_names_none(self) -> None:
        """MinGW Makefiles builds with gcc and Visual Studio with MSVC by default, unless the command names compilers
        (`cl`, Intel's `icx`); a `-T ClangCL` toolset is clang."""
        for line, expected in (
            ('cmake -G "MinGW Makefiles" -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=icx ..', {"msvc", "intel"}),
            ('cmake -G "MinGW Makefiles" ..', {"gcc"}),
            ('cmake -G "Visual Studio 17 2022" -T ClangCL ..', {"clang"}),
            ("cmake -GNinja -DCMAKE_CXX_COMPILER:FILEPATH=icpx ..", {"intel"}),
        ):
            with self.subTest(line=line):
                [job] = ci_jobs(github_job("windows-latest", line))
                self.assertEqual(set(job.compilers), expected)


class BuildingJobsTests(unittest.TestCase):
    """A job counts as a platform the project is built on only when it may build or test it (#489)."""

    # A job that only locks old issues (tmux) was counted as a C linux/gcc build.
    LOCK = (
        "on:\n  schedule:\n    - cron: '0 0 * * *'\njobs:\n  action:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: dessant/lock-threads@89ae32b08ed1a541efecbab17912962a5e38981c # v6\n"
        "        with:\n          issue-inactive-days: '30'\n"
    )

    def test_a_job_that_only_uses_actions_that_run_none_of_the_project_is_no_build(self) -> None:
        files = {**github_job("ubuntu-latest", "make"), ".github/workflows/lock.yml": self.LOCK, "tmux.c": "int x;\n"}
        self.assertEqual([job.name for job in ci_jobs(files)], [".github/workflows/ci.yml: build"])

    def test_a_job_that_runs_a_command_or_an_unread_action_may_build(self) -> None:
        for step in (
            "      - run: make\n",
            "      - uses: someone/builds-it@v1\n",
            "      - uses: github/codeql-action/autobuild@v3\n",
        ):
            with self.subTest(step=step):
                files = {".github/workflows/lock.yml": self.LOCK + step, "tmux.c": "int x;\n"}
                self.assertEqual(len(ci_jobs(files)), 1)

    # cmake_template's auto-clang-format job (#682): it formats the code and commits the changes.
    FORMAT = (
        "jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
        "      - uses: DoozyX/clang-format-lint-action@v0.20\n        with:\n          clangFormatVersion: 19\n"
        "          inplace: True\n      - uses: EndBug/add-and-commit@v9\n"
    )

    def test_a_job_that_only_formats_the_code_is_no_build(self) -> None:
        for workflow in (
            self.FORMAT,
            self.FORMAT.replace(
                "      - uses: DoozyX", "      - run: clang-format --dry-run -Werror a.cpp\n      - uses: DoozyX"
            ),
        ):
            with self.subTest(workflow=workflow):
                files = {".github/workflows/format.yml": workflow, "a.cpp": "int x;\n"}
                self.assertEqual(ci_jobs(files), ())

    def test_a_formatting_job_that_runs_anything_else_may_build(self) -> None:
        for step in ("      - run: make\n", "      - uses: someone/builds-it@v1\n", "      - run: clang-tidy a.cpp\n"):
            with self.subTest(step=step):
                files = {".github/workflows/format.yml": self.FORMAT + step, "a.cpp": "int x;\n"}
                self.assertEqual(len(ci_jobs(files)), 1)

    # compiler-explorer's lint-actions job (#745): it lints the workflows and builds none of the project.
    LINT = (
        "jobs:\n  actionlint:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
        "      - uses: docker://rhysd/actionlint:1.7.12\n"
    )

    def test_a_job_that_only_lints_the_ci_configuration_is_no_build(self) -> None:
        for workflow in (self.LINT, self.LINT + "      - run: zizmor .github\n      - run: clang-format -i a.cpp\n"):
            with self.subTest(workflow=workflow):
                files = {".github/workflows/lint.yml": workflow, "a.cpp": "int x;\n"}
                self.assertEqual(ci_jobs(files), ())

    def test_a_job_that_lints_the_ci_configuration_and_runs_anything_else_may_build(self) -> None:
        for step in ("      - run: make\n", "      - run: clang-tidy a.cpp\n"):
            with self.subTest(step=step):
                files = {".github/workflows/lint.yml": self.LINT + step, "a.cpp": "int x;\n"}
                self.assertEqual(len(ci_jobs(files)), 1)

    # ChaiScript's publishing job (#724): it downloads what another job built and publishes it.
    PUBLISH = (
        "jobs:\n  publish:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/download-artifact@v4\n"
        "        with:\n          name: web\n          path: artifacts\n      - run: |\n"
        "          find artifacts -type f -name 'app.js' -exec cp {} . \\;\n"
        "          gh release delete latest -y 2>/dev/null || true\n          gh release create latest app.js\n"
        "          echo published\n"
    )

    def test_a_job_that_only_handles_files_and_publishes_is_no_build(self) -> None:
        files = {".github/workflows/publish.yml": self.PUBLISH, "a.cpp": "int x;\n"}
        self.assertEqual(ci_jobs(files), ())

    def test_a_job_that_only_prints_is_left_to_the_placeholder_rule(self) -> None:
        files = {**github_job("ubuntu-latest", "echo built || true"), "a.cpp": "int x;\n"}
        self.assertEqual(len(ci_jobs(files)), 1)

    def test_a_publishing_job_that_runs_anything_else_may_build(self) -> None:
        for step in (
            "      - run: make\n",
            "      - run: ./publish.sh\n",
            "      - run: find . -name '*.cpp' -exec g++ -c {} \\;\n",
            "      - uses: someone/builds-it@v1\n",
        ):
            with self.subTest(step=step):
                files = {".github/workflows/publish.yml": self.PUBLISH + step, "a.cpp": "int x;\n"}
                self.assertEqual(len(ci_jobs(files)), 1)

    def test_a_formatter_is_known_by_its_claim_on_the_project_s_facts(self) -> None:
        seen: list[object] = []

        def claims(_command: Command, facts: Facts) -> Run | None:
            seen.append(facts)
            return None

        formatter = Tool(name="f", languages=frozenset(), can={FORMAT: {}}, claims=claims)
        files = {".github/workflows/format.yml": self.FORMAT, "a.cpp": "int x;\n"}
        with mock.patch.object(ci, "known_tools", return_value=(formatter,)):
            self.assertEqual(len(ci_jobs(files)), 1)  # clang-format is not this formatter's run
        self.assertTrue(seen)
        self.assertTrue(all(isinstance(facts, Facts) for facts in seen))


class JobFactsTests(unittest.TestCase):
    def test_a_toolchain_the_project_pins_is_the_job_s(self) -> None:
        files = {
            **github_job("ubuntu-latest", "cargo build"),
            "Cargo.toml": "[package]\nname='a'\n",
            "rust-toolchain.toml": '[toolchain]\nchannel = "1.80"\n',
        }
        [job] = ci_jobs(files)
        self.assertEqual(job.toolchains, frozenset({Toolchain(language="Rust", version="1.80")}))

    def test_the_runner_s_compiler_is_taken_only_in_a_project_that_compiles(self) -> None:
        [python] = ci_jobs({**github_job("ubuntu-latest", "./run.sh"), "pyproject.toml": "[project]\nname='a'\n"})
        self.assertEqual((python.compilers, python.default_compiler), (frozenset(), False))
        [c] = ci_jobs({**github_job("ubuntu-latest", "./run.sh"), "a.c": "int x;\n"})
        self.assertEqual((c.compilers, c.default_compiler), (frozenset({"gcc"}), True))


WORKFLOW = {".github/workflows/ci.yml": "jobs:\n  a:\n    runs-on: ubuntu-latest\n    steps: []\n"}


class ParseJobsTests(unittest.TestCase):
    def _parse(self, files: dict[str, str]) -> CiAnalysis:
        with temp_project(files) as root:
            return make_context(root).ci_analysis

    def test_structured_parsing_has_no_notes(self) -> None:
        analysis = self._parse(WORKFLOW)
        self.assertEqual(analysis.notes, ())
        self.assertEqual([job.name for job in analysis.jobs], [".github/workflows/ci.yml: a"])

    def test_missing_pyyaml_is_reported(self) -> None:
        with mock.patch.object(yaml_support, "_yaml", None):
            analysis = self._parse(WORKFLOW)
        self.assertIn(yaml_support.MISSING_MESSAGE, analysis.notes[0])

    def test_invalid_yaml_is_scanned_heuristically(self) -> None:
        analysis = self._parse({".gitlab-ci.yml": "a: [unclosed\n"})
        self.assertIn("invalid YAML", analysis.notes[0])

    def test_unstructured_providers_are_noted(self) -> None:
        analysis = self._parse({".drone.yml": "os: linux\ncompiler: gcc\n"})
        self.assertEqual(analysis.notes, (".drone.yml: Drone is scanned heuristically",))


class MatrixToolchainTests(unittest.TestCase):
    def test_matrix_values_that_are_objects_are_read_as_written(self) -> None:
        self.assertEqual(
            _matrix_text({"versions": '{"ghc": "9.6"}', "os": "ubuntu"}), '{"versions": {"ghc": "9.6"}, "os": "ubuntu"}'
        )
        self.assertEqual(_matrix_text({"odd": "{not json"}), '{"odd": "{not json"}')


class CargoProfileTests(unittest.TestCase):
    def test_a_custom_profile_builds_what_it_inherits(self) -> None:
        from project_validator.ecosystems.rust import cargo_profile_build_types
        from tests.support import command

        manifest = (
            '[profile.fast]\ninherits = "release"\n[profile.slow]\ninherits = "dev"\n'
            '[profile.loop]\ninherits = "loop"\n[profile.none]\nlto = true\n'
        )
        cases = {
            "cargo build --profile fast": manifest,
            "cargo test --profile slow": manifest,
            "cargo build --profile loop": manifest,
            "cargo build --profile none": manifest,
            "cargo build --profile fast ": "[profile",
            "cargo build": manifest,
            "cargo fmt --profile fast": manifest,
        }
        expected = [{"release"}, {"debug"}, set(), set(), set(), set(), set()]
        for (line, text), wanted in zip(cases.items(), expected, strict=True):
            with self.subTest(line=line):
                found = cargo_profile_build_types(command(line), partial(_same, text))
                self.assertEqual(found, frozenset(wanted))
        self.assertEqual(
            cargo_profile_build_types(command("cargo build --profile fast"), lambda _path: None), frozenset()
        )


def _same(text: str, _path: str) -> str | None:
    return text
