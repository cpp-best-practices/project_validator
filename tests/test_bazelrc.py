"""`.bazelrc` (upstream #207): a bazel command gets the options its rc files give it, as if written on it."""

from __future__ import annotations

import json
import unittest

from project_validator.build_systems.bazel.build import BAZEL
from project_validator.checks.warnings_as_errors import warnings_as_errors
from project_validator.core import Status
from project_validator.facts import Command, Facts
from tests.support import GITHUB_WORKFLOW, github_job, make_context, temp_project

CXX = {"MODULE.bazel": 'module(name = "app")\n', "BUILD.bazel": 'cc_test(name = "t", srcs = ["t.cc"])\n', "t.cc": ""}

# googletest's: configs named on the command line, one bringing another.
GOOGLETEST_RC = """\
# Comments and blank lines are passed over.

common --show_timestamps
build --copt=-Wextra
test --test_output=errors
build:linux --cxxopt=-std=c++17 --host_cxxopt=-std=c++17
build:linux --copt=-Wall
build:linux --copt=-Werror
build:gcc --config=linux --platforms=//ci:linux_gcc
build:windows-msvc --copt=/WX
"""

# Catch2's: the config named for the host's OS applies by itself.
CATCH2_RC = """\
build --enable_platform_specific_config
build:linux --config=gcc11
build:gcc11 --cxxopt=-std=c++2a
build:windows --copt=/WX
"""


# Each OS's own config, as `build:<os>` lines.
PLATFORM_RC = """\
build --copt=-Wextra
build:linux --copt=-Wlinux
build:macos --copt=-Wmacos
build:windows --copt=/Wwindows
"""
PLATFORM_OPTIONS = {
    "ubuntu-latest": "--copt=-Wlinux",
    "macos-latest": "--copt=-Wmacos",
    "windows-latest": "--copt=/Wwindows",
}


def _facts(files: dict[str, str]) -> Facts:
    with temp_project({**CXX, **files}) as root:
        return make_context(root).facts


def _expanded(facts: Facts) -> list[tuple[str, ...]]:
    return [command.argv for command in facts.of(Command) if "--ignore_all_rc_files" in command.argv]


class BazelrcTests(unittest.TestCase):
    def test_a_command_takes_the_options_of_its_commands_and_configs(self) -> None:
        facts = _facts({".bazelrc": GOOGLETEST_RC, **github_job("ubuntu-latest", "bazel test --config gcc //...")})
        self.assertEqual(
            _expanded(facts),
            [
                (
                    *("bazel", "--ignore_all_rc_files", "test", "--show_timestamps", "--copt=-Wextra"),
                    *("--test_output=errors", "--cxxopt=-std=c++17", "--host_cxxopt=-std=c++17", "--copt=-Wall"),
                    *("--copt=-Werror", "--platforms=//ci:linux_gcc", "//..."),
                )
            ],
        )
        # A build takes neither the test command's options nor a config it is not given.
        facts = _facts({".bazelrc": GOOGLETEST_RC, **github_job("ubuntu-latest", "bazelisk build //...")})
        self.assertEqual(
            _expanded(facts),
            [("bazelisk", "--ignore_all_rc_files", "build", "--show_timestamps", "--copt=-Wextra", "//...")],
        )

    def test_a_config_the_rc_file_names_for_a_command_is_written_out(self) -> None:
        rc = "build --config=ci\nbuild:ci --copt=-Werror\n"
        facts = _facts({".bazelrc": rc, **github_job("ubuntu-latest", "bazel build //...")})
        self.assertEqual(_expanded(facts), [("bazel", "--ignore_all_rc_files", "build", "--copt=-Werror", "//...")])

    def test_what_the_options_set_is_the_commands_own(self) -> None:
        workflow = github_job("ubuntu-latest", "bazel test --config=gcc //...")
        with temp_project({**CXX, ".bazelrc": GOOGLETEST_RC, **workflow}) as root:
            self.assertEqual(warnings_as_errors.run(make_context(root)).status, Status.PASS)
        with temp_project(
            {**CXX, ".bazelrc": GOOGLETEST_RC, **github_job("ubuntu-latest", "bazel test //...")}
        ) as root:
            self.assertEqual(warnings_as_errors.run(make_context(root)).status, Status.FAIL)
        facts = _facts({".bazelrc": "build -c opt\n", **github_job("ubuntu-latest", "bazel build //...")})
        [expanded] = (command for command in facts.of(Command) if "--ignore_all_rc_files" in command.argv)
        self.assertEqual(BAZEL.build_types(expanded), {"release"})  # type: ignore[misc]

    def test_the_config_of_the_hosts_os_applies_where_it_is_enabled(self) -> None:
        for runner, expected in (
            ("ubuntu-latest", ("--enable_platform_specific_config", "--cxxopt=-std=c++2a")),
            ("windows-latest", ("--enable_platform_specific_config", "--copt=/WX")),
            ("macos-latest", ("--enable_platform_specific_config",)),
        ):
            with self.subTest(runner=runner):
                facts = _facts({".bazelrc": CATCH2_RC, **github_job(runner, "bazel build //...")})
                self.assertEqual(_expanded(facts), [("bazel", "--ignore_all_rc_files", "build", *expected, "//...")])

    def test_the_config_of_the_hosts_os_applies_only_while_it_is_enabled(self) -> None:
        for disabled in ("build --enable_platform_specific_config=false", "build --noenable_platform_specific_config"):
            with self.subTest(disabled=disabled):
                facts = _facts(
                    {".bazelrc": CATCH2_RC + disabled + "\n", **github_job("windows-latest", "bazel build //...")}
                )
                [expanded] = _expanded(facts)
                self.assertNotIn("--copt=/WX", expanded)

    def test_the_config_of_the_hosts_os_applies_where_the_command_enables_it(self) -> None:
        flag = "--enable_platform_specific_config"
        for runner, option in PLATFORM_OPTIONS.items():
            with self.subTest(runner=runner):
                on_command = _facts({".bazelrc": PLATFORM_RC, **github_job(runner, f"bazel test {flag} //...")})
                self.assertEqual(
                    _expanded(on_command),
                    [("bazel", "--ignore_all_rc_files", "test", "--copt=-Wextra", option, flag, "//...")],
                )
                # Also where a config the command names brings the flag.
                brought = _facts(
                    {
                        ".bazelrc": PLATFORM_RC + "build:ci --enable_platform_specific_config\n",
                        **github_job(runner, "bazel test --config=ci //..."),
                    }
                )
                self.assertEqual(
                    _expanded(brought),
                    [("bazel", "--ignore_all_rc_files", "test", "--copt=-Wextra", option, flag, "//...")],
                )
                # Unchanged without the flag.
                plain = _facts({".bazelrc": PLATFORM_RC, **github_job(runner, "bazel test //...")})
                self.assertEqual(
                    _expanded(plain), [("bazel", "--ignore_all_rc_files", "test", "--copt=-Wextra", "//...")]
                )

    def test_the_command_line_decides_the_hosts_os_config_over_the_rc_file(self) -> None:
        enabled = PLATFORM_RC + "build --enable_platform_specific_config\n"
        for disabled in ("--noenable_platform_specific_config", "--enable_platform_specific_config=false"):
            with self.subTest(disabled=disabled):
                facts = _facts({".bazelrc": enabled, **github_job("windows-latest", f"bazel test {disabled} //...")})
                self.assertEqual(
                    _expanded(facts),
                    [
                        (
                            *("bazel", "--ignore_all_rc_files", "test", "--copt=-Wextra"),
                            *("--enable_platform_specific_config", disabled, "//..."),
                        )
                    ],
                )

    def test_the_last_occurrence_across_the_rc_file_and_the_command_decides_the_hosts_os_config(self) -> None:
        on, off = "--enable_platform_specific_config", "--noenable_platform_specific_config"
        for rc, command, applied in (
            ("", f"{on} {off}", False),
            ("", f"{off} {on}", True),
            ("", f"{on}=true", True),
            ("", f"{on}=false", False),
            (f"build {on}\n", f"{off} {on}", True),
            (f"build {off}\n", on, True),
            (f"build {off}\n", f"{on} {off}", False),
        ):
            with self.subTest(rc=rc, command=command):
                files = {".bazelrc": PLATFORM_RC + rc, **github_job("windows-latest", f"bazel test {command} //...")}
                [expanded] = _expanded(_facts(files))
                self.assertEqual("--copt=/Wwindows" in expanded, applied)

    def test_a_program_argument_does_not_decide_the_hosts_os_config(self) -> None:
        flag = "--enable_platform_specific_config"
        for argument in ("--noenable_platform_specific_config", "--enable_platform_specific_config=false"):
            with self.subTest(argument=argument):
                files = {
                    ".bazelrc": PLATFORM_RC + f"build {flag}\n",
                    **github_job("windows-latest", f"bazel run //tool -- {argument} data"),
                }
                self.assertEqual(
                    _expanded(_facts(files)),
                    [
                        (
                            *("bazel", "--ignore_all_rc_files", "run", "--copt=-Wextra", flag, "--copt=/Wwindows"),
                            *("//tool", "--", argument, "data"),
                        )
                    ],
                )

    def test_the_option_before_the_program_arguments_decides_the_hosts_os_config(self) -> None:
        flag = "--enable_platform_specific_config"
        files = {
            ".bazelrc": PLATFORM_RC + f"build {flag}\n",
            **github_job("windows-latest", "bazel run --noenable_platform_specific_config -- //tool"),
        }
        [expanded] = _expanded(_facts(files))
        self.assertNotIn("--copt=/Wwindows", expanded)

    def test_a_command_in_a_directory_of_the_workspace_reads_the_workspaces_rc_file(self) -> None:
        step = {"run": "bazel build //...", "working-directory": "pkg"}
        workflow = {"jobs": {"build": {"runs-on": "ubuntu-latest", "steps": [step]}}}
        files = {".bazelrc": "build --copt=-Werror\n", "pkg/BUILD.bazel": "", GITHUB_WORKFLOW: json.dumps(workflow)}
        self.assertEqual(
            _expanded(_facts(files)), [("bazel", "--ignore_all_rc_files", "build", "--copt=-Werror", "//...")]
        )

    def test_imports_in_the_workspace_are_followed(self) -> None:
        files = {
            ".bazelrc": "import %workspace%/tools/ci.bazelrc\ntry-import %workspace%/user.bazelrc\n",
            "tools/ci.bazelrc": "build --copt=-Werror \\\n  --copt=-Wall\nbuild --copt=-Wextra \\",
            **github_job("ubuntu-latest", "bazel build //..."),
        }
        self.assertEqual(
            _expanded(_facts(files)),
            [("bazel", "--ignore_all_rc_files", "build", "--copt=-Werror", "--copt=-Wall", "--copt=-Wextra", "//...")],
        )

    def test_an_rc_file_the_command_names_is_read_after_the_workspaces(self) -> None:
        files = {".bazelrc": "build --copt=-Wall\n", "ci/ci.bazelrc": "build --copt=-Werror\n"}
        facts = _facts({**files, **github_job("ubuntu-latest", "bazel --bazelrc=ci/ci.bazelrc build //...")})
        self.assertEqual(
            _expanded(facts),
            [
                (
                    "bazel",
                    "--bazelrc=ci/ci.bazelrc",
                    "--ignore_all_rc_files",
                    "build",
                    "--copt=-Wall",
                    "--copt=-Werror",
                    "//...",
                )
            ],
        )

    def test_nothing_is_expanded_without_options_or_where_rc_files_are_ignored(self) -> None:
        ignoring = ("bazel", "--ignore_all_rc_files", "build", "//...")
        for files, expected in (
            (github_job("ubuntu-latest", "bazel build //..."), []),
            # Only a config the command is not given, and startup options.
            (
                {
                    ".bazelrc": "build:other --copt=-Wall\nstartup --batch\n",
                    **github_job("ubuntu-latest", "bazel build //..."),
                },
                [],
            ),
            # The command's own, not expanded again.
            ({".bazelrc": "build --copt=-Wall\n", **github_job("ubuntu-latest", " ".join(ignoring))}, [ignoring]),
        ):
            with self.subTest(files=files):
                self.assertEqual(_expanded(_facts(files)), expected)

    def test_configs_that_bring_each_other_end(self) -> None:
        rc = "build:a --config=b --copt=-Wall\nbuild:b --config=a --copt=-Werror\n"
        facts = _facts({".bazelrc": rc, **github_job("ubuntu-latest", "bazel build --config=a //...")})
        self.assertEqual(
            _expanded(facts), [("bazel", "--ignore_all_rc_files", "build", "--copt=-Werror", "--copt=-Wall", "//...")]
        )
