"""Test runs that select no test (upstream #477): a skip flag (`mvn test -DskipTests`, `go test -run '^$'`), or a
filter that no test's name matches (`phpunit --filter NoSuchTest`), runs no test. The run is no test run, and the
coverage it measures is of nothing: each is an inert run, which names the setting. A filter the validator can't read,
or one a test's name may match, leaves the run as it is, and is no unknown."""

from __future__ import annotations

import json
import unittest

from project_validator.checks.coverage import coverage
from project_validator.checks.tests_run import tests_run
from project_validator.core import Result, Status
from project_validator.facts.tools import InertRun, ToolRun
from tests.support import GITHUB_WORKFLOW, make_context, temp_project

_POM = "<project><modelVersion>4.0.0</modelVersion><artifactId>shop</artifactId></project>\n"
JAVA = {
    "pom.xml": _POM,
    "src/main/java/shop/Shop.java": "package shop; class Shop {}\n",
    "src/test/java/shop/ShopTest.java": "package shop;\nimport org.junit.jupiter.api.Test;\n"
    "class ShopTest { @Test void buys() {} }\n",
}
GRADLE = {"build.gradle": "plugins { id 'java' }\n", **{path: text for path, text in JAVA.items() if path != "pom.xml"}}
GO = {
    "go.mod": "module shop\n",
    "main.go": "package main\n",
    "main_test.go": 'package main\nimport "testing"\nfunc TestShop(t *testing.T) {}\n',
}
PHP = {
    "composer.json": '{"name": "shop/shop", "require-dev": {"phpunit/phpunit": "^10"}}',
    "phpunit.xml": "<phpunit/>",
    "src/Shop.php": "<?php\nclass Shop {}\n",
    "tests/ShopTest.php": "<?php\nclass ShopTest extends TestCase { public function testBuys() {} }\n",
}
RUST = {
    "Cargo.toml": "[package]\nname = 'shop'\nversion = '0.1.0'\n",
    "src/lib.rs": "#[cfg(test)]\nmod tests {\n    #[test]\n    fn buys() {}\n}\n",
}
DOTNET = {
    "Shop.csproj": '<Project Sdk="Microsoft.NET.Sdk"></Project>',
    "Shop.cs": "class Shop {}\n",
    "tests/Shop.Tests.csproj": '<Project Sdk="Microsoft.NET.Sdk"><ItemGroup>'
    '<PackageReference Include="xunit" /></ItemGroup></Project>',
    "tests/ShopTests.cs": "public class ShopTests { [Fact] public void Buys() {} }\n",
}
PYTHON = {
    "pyproject.toml": "[project]\nname = 'shop'\n",
    "src/shop.py": "x = 1\n",
    "tests/test_shop.py": "def test_buys():\n    pass\n",
}


def _workflow(line: str) -> dict[str, str]:
    job = {"runs-on": "ubuntu-latest", "steps": [{"run": line}]}
    return {GITHUB_WORKFLOW: json.dumps({"on": "push", "jobs": {"test": job}})}


def _runs(files: dict[str, str], line: str) -> tuple[set[str], set[tuple[str, str]]]:
    with temp_project({**files, **_workflow(line)}) as root:
        facts = make_context(root).facts
    return {run.tool for run in facts.of(ToolRun)}, {(run.tool, run.reason) for run in facts.of(InertRun)}


def _tests_run(files: dict[str, str], line: str) -> Result:
    with temp_project({**files, **_workflow(line)}) as root:
        return tests_run.run(make_context(root))


# (the project, the step that selects no test, the test runner, why)
CASES = (
    (JAVA, "./mvnw test -DskipTests", "mvn test or gradle test", "it skips the tests (-DskipTests)"),
    (
        JAVA,
        "mvn -B verify -Dmaven.test.skip=true",
        "mvn test or gradle test",
        "it skips the tests (-Dmaven.test.skip=true)",
    ),
    (GRADLE, "./gradlew build -x test", "mvn test or gradle test", "it skips the tests (-x=test)"),
    (GO, "go test -run '^$' ./...", "go test", "it selects no test (-run=^$)"),
    (
        PHP,
        "vendor/bin/phpunit --filter NoSuchTest",
        "phpunit, pest or composer test",
        "no test's name matches --filter NoSuchTest",
    ),
    (RUST, "cargo test no_such_test", "cargo test", "no test's name matches no_such_test"),
    (DOTNET, "dotnet test --filter NoSuchTest", "dotnet test", "no test's name matches --filter NoSuchTest"),
    (PYTHON, "pytest -k no_such_test", "pytest", "no test's name matches -k no_such_test"),
)


class TestsThatSelectNothingTests(unittest.TestCase):
    def test_a_run_that_selects_no_test_is_no_test_run(self) -> None:
        for files, line, runner, why in CASES:
            with self.subTest(line=line):
                runs, inert = _runs(files, line)
                self.assertNotIn(runner, runs)
                self.assertIn((runner, why), inert)

    def test_the_finding_names_the_setting(self) -> None:
        for files, line, runner, why in CASES:
            with self.subTest(line=line):
                result = _tests_run(files, line)
                self.assertNotEqual(result.status, Status.PASS, result)
                self.assertIn(f"{runner} runs in CI but checks nothing ({why})", result.details, result)

    def test_the_same_run_without_the_setting_runs_the_tests(self) -> None:
        for files, line in (
            (JAVA, "./mvnw test"),
            (GRADLE, "./gradlew build"),
            (GO, "go test ./..."),
            (PHP, "vendor/bin/phpunit"),
            (RUST, "cargo test"),
            (DOTNET, "dotnet test"),
            (PYTHON, "pytest"),
        ):
            with self.subTest(line=line):
                self.assertEqual(_tests_run(files, line).status, Status.PASS)

    def test_a_filter_a_test_s_name_matches_runs_that_test(self) -> None:
        for files, line in (
            (PHP, "vendor/bin/phpunit --filter testBuys"),
            (PHP, "vendor/bin/phpunit --filter shoptest"),
            (RUST, "cargo test buys"),
            (RUST, "cargo test -p shop tests"),
            (DOTNET, "dotnet test --filter Buys"),
            (DOTNET, "dotnet test --filter FullyQualifiedName~ShopTests"),
            (PYTHON, "pytest -k buys"),
            (GO, "go test -run TestShop ./..."),
        ):
            with self.subTest(line=line):
                self.assertEqual(_tests_run(files, line).status, Status.PASS)

    def test_a_filter_the_validator_can_t_read_is_credited_and_is_no_unknown(self) -> None:
        for files, line in (
            (PYTHON, "pytest -k 'not slow'"),
            (PHP, "vendor/bin/phpunit --filter '/::testBuy.*/'"),
            (DOTNET, "dotnet test --filter 'Category!=Slow'"),
            (RUST, "cargo test shop::tests::buys"),
            (GO, "go test -run 'Test.*/sub' ./..."),
        ):
            with self.subTest(line=line):
                self.assertEqual(_tests_run(files, line).status, Status.PASS)

    def test_the_coverage_such_a_run_measures_goes_too(self) -> None:
        """whoops: `phpunit --filter NoSuchTest --path-coverage` earned path coverage."""
        line = "vendor/bin/phpunit --filter NoSuchTest --path-coverage --coverage-clover clover.xml"
        runs, inert = _runs(PHP, line)
        self.assertEqual(runs, set())
        self.assertIn(("PHPUnit", "no test's name matches --filter NoSuchTest"), inert)
        with temp_project({**PHP, **_workflow(line)}) as root:
            self.assertNotEqual(coverage.run(make_context(root)).status, Status.PASS)

    def test_a_filter_through_a_launcher_selects_for_the_coverage_run_too(self) -> None:
        runs, inert = _runs(PYTHON, "coverage run --branch -m pytest -k no_such_test")
        self.assertEqual(runs, set())
        self.assertIn(("coverage.py", "no test's name matches -k no_such_test"), inert)


if __name__ == "__main__":
    unittest.main()
