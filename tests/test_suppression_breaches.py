"""An inline suppression that names no rule it could name, or gives no reason, fails the check of the tool it silences
(docs/rules.md section 7), naming file and line; only where CI runs that tool."""

from __future__ import annotations

import unittest

from project_validator.checks.compiler_warnings import compiler_warnings
from project_validator.checks.static_analysis import static_analysis
from project_validator.core import Check, Result, Status
from tests.support import github_job, make_context, temp_project

PYTHON = {"pyproject.toml": "[project]\nname = 'app'\n"}
RUFF = github_job("ubuntu-latest", "ruff check .")
RUST = {"Cargo.toml": "[package]\nname = 'app'\nversion = '0.1.0'\n"}
CLIPPY = github_job("ubuntu-latest", "cargo clippy -- -D warnings")


def _run(check: Check, files: dict[str, str]) -> Result:
    with temp_project(files) as root:
        return check.run(make_context(root))


class PythonTests(unittest.TestCase):
    def test_a_noqa_naming_no_rule_or_giving_no_reason_fails(self) -> None:
        for line, why in (("x = 1  # noqa\n", "names no rule"), ("x = 1  # noqa: E501\n", "gives no reason")):
            with self.subTest(line=line):
                result = _run(static_analysis, {**PYTHON, **RUFF, "app.py": f"import os\n{line}"})
                self.assertEqual(result.status, Status.FAIL, result)
                self.assertIn(f"app.py:2: a ruff check suppression {why}", result.details)

    def test_a_reason_on_the_line_or_the_line_above_allows_it(self) -> None:
        for text in ("x = 1  # noqa: E501 - a long URL\n", "# The URL can't be split.\nx = 1  # noqa: E501\n"):
            with self.subTest(text=text):
                self.assertEqual(_run(static_analysis, {**PYTHON, **RUFF, "app.py": text}).status, Status.PASS)

    def test_it_counts_only_where_ci_runs_the_tool(self) -> None:
        files = {**PYTHON, **github_job("ubuntu-latest", "pylint app.py"), "app.py": "x = 1  # noqa\n"}
        self.assertEqual(_run(static_analysis, files).status, Status.PASS)


class RustTests(unittest.TestCase):
    def test_a_clippy_allow_breaches_static_analysis_and_a_rustc_allow_compiler_warnings(self) -> None:
        source = "#[allow(clippy::too_many_arguments)]\nfn f() {}\n#[allow(dead_code)]\nfn g() {}\n"
        files = {**RUST, **CLIPPY, "src/lib.rs": source}
        analysis = _run(static_analysis, files)
        self.assertIn("src/lib.rs:1: a clippy suppression gives no reason", analysis.details, analysis)
        warnings = _run(compiler_warnings, files)
        self.assertIn("src/lib.rs:3: a rustc suppression gives no reason", warnings.details, warnings)

    def test_rust_s_own_reason_or_a_comment_above_allows_it(self) -> None:
        source = (
            '#[allow(clippy::too_many_arguments, reason = "the C signature is fixed")]\nfn f() {}\n'
            "// The FFI header fixes this signature.\n#[allow(clippy::too_many_arguments)]\nfn g() {}\n"
            "#[allow(clippy::too_many_arguments)] fn h() {}\n"
        )
        result = _run(static_analysis, {**RUST, **CLIPPY, "src/lib.rs": source})
        self.assertEqual(
            [d for d in result.details if "src/lib.rs" in str(d)],
            ["src/lib.rs:6: a clippy suppression gives no reason"],
        )


class DenoTests(unittest.TestCase):
    def test_a_deno_lint_ignore_without_a_reason_fails(self) -> None:
        """bewcloud, cliffy: `// deno-lint-ignore require-await` names the rule but not why."""
        files = {"deno.json": "{}\n", **github_job("ubuntu-latest", "deno lint"), "main.ts": ""}
        files["main.ts"] = "// deno-lint-ignore require-await\nexport async function f() {}\n"
        result = _run(static_analysis, files)
        self.assertIn("main.ts:1: a deno lint suppression gives no reason", result.details, result)
        files["main.ts"] = (
            "// deno-lint-ignore require-await -- the interface needs a promise\nexport async function f() {}\n"
        )
        self.assertNotIn("main.ts:1: a deno lint suppression gives no reason", _run(static_analysis, files).details)


if __name__ == "__main__":
    unittest.main()
