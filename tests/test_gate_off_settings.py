"""Settings that switch a gate off, the leftovers of upstream #477 (and #481's NoWarn beside AnalysisMode):

- a .NET setting met in a settings file is in place but not enforced when a setting in scope cancels it
  (`<RunAnalyzers>false</RunAnalyzers>` beside `<AnalysisMode>All</AnalysisMode>`, `<NoWarn>nullable</NoWarn>` beside
  `<Nullable>enable</Nullable>`), naming the setting;
- `pylint --disable=all` (or `disable = all` in its settings), with nothing enabled again, checks nothing;
- a limit past any real value read from Checkstyle's, PHPMD's, eslint's and jscpd's settings can fail nothing;
- an eslint that its ignores leave nothing to check meets nothing: not compiler-warnings, not function-limits by its
  max-lines-per-function rule, and `--ignore-pattern '**/*'` leaves it no file too."""

from __future__ import annotations

import unittest

from project_validator.checks.copy_paste_detection import copy_paste_detection
from project_validator.checks.function_limits import function_limits
from project_validator.checks.static_analysis import static_analysis
from project_validator.core import Result, Status
from tests.support import checked_with_steps, checks_named, said


def _result(name: str, files: dict[str, str], line: str) -> Result:
    return checked_with_steps(checks_named(name)[0], files, line)


_PROPS = "<Project><PropertyGroup>{more}</PropertyGroup></Project>"
_CSPROJ = (
    '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net8.0</TargetFramework>{more}</PropertyGroup>'
    "</Project>"
)
_WARNINGS = (
    "<AnalysisMode>All</AnalysisMode><EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild><Nullable>enable</Nullable>"
)


def _dotnet(props: str = "", project: str = "", other: str | None = None) -> dict[str, str]:
    files = {
        "Directory.Build.props": _PROPS.format(more=props),
        "src/Logging/Logging.csproj": _CSPROJ.format(more=project),
        "src/Logging/Logger.cs": "namespace Logging; public class Logger {}\n",
    }
    if other is not None:
        files["src/Web/Web.csproj"] = _CSPROJ.format(more=other)
        files["src/Web/Program.cs"] = "namespace Web; public class Program {}\n"
    return files


class CancelledSettingsTests(unittest.TestCase):
    """satrapu: `<AnalysisMode>All</AnalysisMode>` credited beside `<RunAnalyzers>false</RunAnalyzers>`."""

    def _warnings(self, files: dict[str, str]) -> Result:
        return _result("compiler-warnings", files, "dotnet build")

    def test_the_analyzer_settings_are_met_without_what_cancels_them(self) -> None:
        self.assertEqual(self._warnings(_dotnet(_WARNINGS)).status, Status.PASS)

    def test_analyzers_turned_off_leave_analysis_mode_in_place_but_not_enforced(self) -> None:
        result = self._warnings(_dotnet(f"{_WARNINGS}<RunAnalyzers>false</RunAnalyzers>"))
        self.assertEqual(result.status, Status.WARN, result)
        self.assertIn("AnalysisMode Recommended or All runs in CI but cannot fail it", said(result), result)
        self.assertIn("EnforceCodeStyleInBuild runs in CI but cannot fail it", said(result), result)
        self.assertIn("Directory.Build.props sets RunAnalyzers = false", said(result), result)

    def test_the_net_analyzers_turned_off_cancel_analysis_mode_alone(self) -> None:
        result = self._warnings(_dotnet(f"{_WARNINGS}<EnableNETAnalyzers>false</EnableNETAnalyzers>"))
        self.assertEqual(result.status, Status.WARN, result)
        self.assertIn("AnalysisMode Recommended or All runs in CI but cannot fail it", said(result), result)
        self.assertNotIn("EnforceCodeStyleInBuild runs in CI", said(result), result)

    def test_nowarn_nullable_cancels_nullable(self) -> None:
        """#481: NoWarn names diagnostics by ID; `nullable` is the C# compiler's name for all of its nullable ones."""
        result = self._warnings(_dotnet(f"{_WARNINGS}<NoWarn>$(NoWarn);nullable</NoWarn>"))
        self.assertEqual(result.status, Status.WARN, result)
        self.assertIn("Nullable enable runs in CI but cannot fail it", said(result), result)
        self.assertIn("NoWarn = $(NoWarn);nullable", said(result), result)
        listed = self._warnings(_dotnet(f"{_WARNINGS}<NoWarn>$(NoWarn);CA1000;CS8618</NoWarn>"))
        self.assertEqual(listed.status, Status.PASS, listed)

    def test_a_setting_cancels_what_is_met_in_its_scope(self) -> None:
        """A project's own file, or a Directory.Build.props above it; for a Directory.Build.props, every project
        below it must be covered."""
        off = "<RunAnalyzers>false</RunAnalyzers>"
        self.assertEqual(self._warnings(_dotnet(off, project=_WARNINGS)).status, Status.WARN)
        self.assertEqual(self._warnings(_dotnet(_WARNINGS, project=off)).status, Status.WARN)
        self.assertEqual(self._warnings(_dotnet(_WARNINGS, project=off, other="")).status, Status.PASS)
        self.assertEqual(self._warnings(_dotnet(_WARNINGS, project=off, other=off)).status, Status.WARN)


PYTHON = {"pyproject.toml": "[project]\nname = 'sampleproject'\n", "src/sample/__init__.py": "x = 1\n"}


class EveryRuleOffTests(unittest.TestCase):
    """pypa/sampleproject: `pylint --disable=all`, without `--exit-zero`."""

    def test_pylint_with_every_message_disabled_checks_nothing(self) -> None:
        for line in ("pylint --disable=all src", "pylint --disable all src", "pylint -d all,C src"):
            with self.subTest(line=line):
                result = checked_with_steps(static_analysis, PYTHON, line)
                self.assertNotEqual(result.status, Status.PASS, result)
                self.assertIn("pylint runs in CI but checks nothing (it turns every message off", said(result), result)

    def test_pylint_with_some_messages_enabled_again_checks_them(self) -> None:
        for line in ("pylint src", "pylint --disable=all --enable=E src", "pylint --disable=C src"):
            with self.subTest(line=line):
                self.assertEqual(checked_with_steps(static_analysis, PYTHON, line).status, Status.PASS)

    def test_pylint_settings_that_disable_every_message_leave_it_nothing_to_check(self) -> None:
        files = {**PYTHON, ".pylintrc": "[MESSAGES CONTROL]\ndisable=all\n"}
        result = checked_with_steps(static_analysis, files, "pylint src")
        self.assertNotEqual(result.status, Status.PASS, result)
        self.assertIn("CI runs pylint, but its settings leave it nothing to check", said(result), result)
        self.assertIn(".pylintrc", said(result), result)
        again = {**PYTHON, ".pylintrc": "[MESSAGES CONTROL]\ndisable=all\nenable=E\n"}
        self.assertEqual(checked_with_steps(static_analysis, again, "pylint src").status, Status.PASS)


JAVA = {
    "pom.xml": "<project><modelVersion>4.0.0</modelVersion><groupId>a</groupId><artifactId>shop</artifactId>"
    "<version>1</version></project>",
    "src/main/java/Shop.java": "class Shop {}\n",
}
PHP = {"composer.json": '{"name": "a/shop"}', "src/Shop.php": "<?php class Shop {}\n"}
JS = {"package.json": '{"name": "shop"}', "lib/shop.js": "module.exports = 1\n"}
_CHECKSTYLE = (
    '<module name="Checker"><module name="TreeWalker"><module name="MethodLength">'
    '<property name="max" value="{limit}"/></module></module></module>'
)
_PHPMD = (
    '<ruleset><rule ref="rulesets/codesize.xml/ExcessiveMethodLength"><properties>'
    '<property name="minimum" value="{limit}"/></properties></rule></ruleset>'
)

# (the project with a limit no function reaches, with a real one, the step, the setting named)
LIMITS = (
    (
        {**JAVA, "config/checkstyle/checkstyle.xml": _CHECKSTYLE.format(limit=100000)},
        {**JAVA, "config/checkstyle/checkstyle.xml": _CHECKSTYLE.format(limit=60)},
        "mvn checkstyle:check",
        "MethodLength.max: 100000",
    ),
    (
        {**PHP, "phpmd.xml": _PHPMD.format(limit=100000)},
        {**PHP, "phpmd.xml": _PHPMD.format(limit=100)},
        "vendor/bin/phpmd src text phpmd.xml",
        "ExcessiveMethodLength.minimum: 100000",
    ),
    (
        {**JS, "eslint.config.js": 'export default [{ rules: { "max-lines-per-function": ["error", 100000] } }];\n'},
        {**JS, "eslint.config.js": 'export default [{ rules: { "max-lines-per-function": ["error", 40] } }];\n'},
        "npx eslint .",
        "max-lines-per-function.max: 100000",
    ),
    (
        {**JS, "eslint.config.js": 'export default [{ rules: { "max-lines-per-function": [2, { max: 100000 }] } }];\n'},
        {**JS, "eslint.config.js": 'export default [{ rules: { "max-lines-per-function": [2, { max: 40 }] } }];\n'},
        "npx eslint .",
        "max-lines-per-function.max: 100000",
    ),
)


class LimitsReadTests(unittest.TestCase):
    def test_a_limit_no_function_reaches_is_in_place_but_not_enforced(self) -> None:
        for files, _, line, named in LIMITS:
            with self.subTest(named=named):
                result = checked_with_steps(function_limits, files, line)
                self.assertEqual(result.status, Status.WARN, result)
                self.assertIn("cannot fail it", said(result), result)
                self.assertIn(named, said(result), result)

    def test_a_real_limit_is_enforced(self) -> None:
        for _, files, line, named in LIMITS:
            with self.subTest(named=named):
                self.assertEqual(checked_with_steps(function_limits, files, line).status, Status.PASS)

    def test_a_jscpd_threshold_or_clone_size_no_project_reaches_cannot_fail(self) -> None:
        """zustand: jscpd fails only when the duplication passes its threshold, and finds only clones of its
        minimum size; policy/thresholds.toml says which are past any real value."""
        for settings, named in (
            ('{"threshold": 100}', "threshold: 100"),
            ('{"minTokens": 100000}', "minTokens: 100000"),
            ('{"minLines": 1000}', "minLines: 1000"),
        ):
            with self.subTest(settings=settings):
                result = checked_with_steps(copy_paste_detection, {**JS, ".jscpd.json": settings}, "npx jscpd .")
                self.assertEqual(result.status, Status.WARN, result)
                self.assertIn("jscpd runs in CI but cannot fail it", said(result), result)
                self.assertIn(named, said(result), result)

    def test_a_real_jscpd_threshold_is_enforced(self) -> None:
        files = {**JS, ".jscpd.json": '{"threshold": 5, "minTokens": 70, "minLines": 10}'}
        self.assertEqual(checked_with_steps(copy_paste_detection, files, "npx jscpd .").status, Status.PASS)


_IGNORE_ALL = 'export default [{ ignores: ["**/*"] }, { rules: { "max-lines-per-function": ["error", 40] } }];\n'


class EslintIgnoringEverythingTests(unittest.TestCase):
    """koa: an eslint whose flat config ignores every file meets nothing it would meet."""

    def test_it_meets_no_practice(self) -> None:
        files = {**JS, "eslint.config.js": _IGNORE_ALL}
        warnings = _result("compiler-warnings", files, "npx eslint .")
        self.assertNotEqual(warnings.status, Status.PASS, warnings)
        self.assertIn("CI runs eslint, but its settings leave it nothing to check", said(warnings), warnings)
        limits = checked_with_steps(function_limits, files, "npx eslint .")
        self.assertNotEqual(limits.status, Status.PASS, limits)
        self.assertIn("its settings leave it no file to check", said(limits), limits)

    def test_the_same_eslint_without_the_ignores_meets_them(self) -> None:
        files = {**JS, "eslint.config.js": _IGNORE_ALL.replace('{ ignores: ["**/*"] }, ', "")}
        self.assertEqual(_result("compiler-warnings", files, "npx eslint .").status, Status.PASS)
        self.assertEqual(checked_with_steps(function_limits, files, "npx eslint .").status, Status.PASS)

    def test_an_ignore_pattern_on_its_command_line_counts_too(self) -> None:
        result = checked_with_steps(static_analysis, JS, "npx eslint --ignore-pattern '**/*' .")
        self.assertNotEqual(result.status, Status.PASS, result)
        self.assertIn("--ignore-pattern **/*", said(result), result)
        part = checked_with_steps(static_analysis, {**JS, "vendor/x.js": ""}, "npx eslint --ignore-pattern vendor .")
        self.assertEqual(part.status, Status.PASS, part)


if __name__ == "__main__":
    unittest.main()
