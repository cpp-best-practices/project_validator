"""CodeQL's autobuild is read as the build its documented order picks, for the compiled languages its job analyses
(upstream #747); it builds nothing for interpreted languages."""

from __future__ import annotations

import json
import unittest

from project_validator.facts import Command, Unknown
from tests.support import GITHUB_WORKFLOW, github_steps, project_facts

STEPS = (
    "uses: github/codeql-action/init@v3",
    "uses: github/codeql-action/autobuild@v3",
    "uses: github/codeql-action/analyze@v3",
)


def _found(files: dict[str, str]) -> tuple[set[tuple[str, ...]], list[Unknown]]:
    facts = project_facts({**github_steps(*STEPS), **files})
    autobuild = [unknown for unknown in facts.of(Unknown) if "autobuild" in unknown.subject]
    return {command.argv for command in facts.of(Command)}, autobuild


def _naming(languages: str, matrix: list[str] | None = None) -> dict[str, str]:
    """A workflow whose CodeQL `init` step names `languages`, in a job with `matrix` as its `language` values."""
    init = {"uses": "github/codeql-action/init@v3", "with": {"languages": languages}}
    steps = [init, *({"uses": step.removeprefix("uses: ")} for step in STEPS[1:])]
    job: dict[str, object] = {"runs-on": "ubuntu-latest", "steps": steps}
    if matrix is not None:
        job["strategy"] = {"matrix": {"language": matrix}}
    return {GITHUB_WORKFLOW: json.dumps({"jobs": {"build": job}})}


# compiler-explorer: a TypeScript project with C examples, whose makefile runs its tests.
MIXED = {"Makefile": "all:\n\tnpm test\n", "app.ts": "export const one = 1;\n", "x.c": "", "pom.xml": "<project/>\n"}
MAKE, MAVEN, DOTNET = ("make",), ("mvn", "clean", "package", "-DskipTests"), ("dotnet", "build")
AUTOBUILD = "codeql-autobuild"


class AutobuildTests(unittest.TestCase):
    def test_it_runs_the_first_build_of_the_documented_order(self) -> None:
        cases = {
            "redis: make": ({"Makefile": "all:\n\tcc -c x.c\n", "x.c": ""}, ("make",)),
            "CMake": ({"CMakeLists.txt": "project(p C)\n", "x.c": ""}, ("cmake", "-S", ".", "-B", "_codeql_build")),
            "a build script wins": (
                {"build.sh": "#!/bin/sh\nmake\n", "Makefile": "all:\n", "x.c": ""},
                ("./build.sh",),
            ),
            "Maven": ({"pom.xml": "<project/>\n", "App.java": ""}, MAVEN),
        }
        for name, (files, expected) in cases.items():
            with self.subTest(name):
                argvs, unknowns = _found(files)
                self.assertIn(expected, argvs)
                self.assertEqual(unknowns, [])

    def test_it_builds_nothing_for_interpreted_languages(self) -> None:
        """celery, rich: a Python project's autobuild runs nothing and hides nothing."""
        argvs, unknowns = _found({"pyproject.toml": "[project]\nname = 'app'\n", "app.py": ""})
        self.assertFalse([argv for argv in argvs if argv and argv[0] in ("make", "cmake", "mvn", "dotnet")])
        self.assertEqual(unknowns, [])

    def test_it_builds_only_the_compiled_languages_its_init_step_names(self) -> None:
        cases = {
            "javascript": set(),
            "python": set(),
            "cpp": {MAKE},
            "C-CPP": {MAKE},
            "java-kotlin": {MAVEN},
            "javascript, java ,cpp": {MAKE, MAVEN},
            "no-such-language": set(),
            "csharp": set(),
        }
        for languages, expected in cases.items():
            with self.subTest(languages=languages):
                argvs, unknowns = _found({**MIXED, **_naming(languages)})
                self.assertEqual(argvs & {MAKE, MAVEN, DOTNET}, expected)
                self.assertEqual(unknowns, [])
        self.assertEqual(_found({**MIXED, "app.sln": "", **_naming("csharp")})[0] & {MAKE, MAVEN, DOTNET}, {DOTNET})

    def test_a_matrix_gives_each_job_its_language(self) -> None:
        facts = project_facts({**MIXED, **_naming("${{ matrix.language }}", ["javascript", "cpp"])})
        ran = {(command.job.rpartition(":")[2], command.argv) for command in facts.of(Command)}
        self.assertLessEqual({("build[0]", (AUTOBUILD, "javascript")), ("build[1]", (AUTOBUILD, "cpp"))}, ran)
        self.assertEqual({job for job, argv in ran if argv == MAKE}, {"build[1]"})
        self.assertFalse([unknown for unknown in facts.of(Unknown) if "autobuild" in unknown.subject])

    def test_with_no_language_named_it_builds_those_the_project_has(self) -> None:
        typescript = {"Makefile": "all:\n\tnpm test\n", "app.ts": "export const one = 1;\n"}
        for name, files in {"none named": github_steps(*STEPS), "a blank name": _naming(" , ")}.items():
            with self.subTest(name):
                self.assertNotIn(MAKE, _found({**typescript, **files})[0])
                self.assertEqual(_found({**MIXED, **files})[0] & {MAKE, MAVEN}, {MAKE})
        self.assertIn(MAKE, _found({**typescript, "x.c": "", **github_steps(*STEPS[1:])})[0])

    def test_the_names_are_those_of_its_own_job_s_last_init_step_before_it(self) -> None:
        def init(languages: str) -> dict[str, object]:
            return {"uses": "github/codeql-action/init@v3", "with": {"languages": languages}}

        autobuild: dict[str, object] = {"uses": "github/codeql-action/autobuild@v3"}
        cases: dict[str, tuple[dict[str, list[dict[str, object]]], set[tuple[str, ...]]]] = {
            "the last before it": ({"build": [init("cpp"), init("java"), autobuild]}, {MAVEN}),
            "not one after it": ({"build": [init("java"), autobuild, init("cpp")]}, {MAVEN}),
            "not another job's": ({"first": [init("java")], "second": [autobuild]}, {MAKE}),
        }
        for name, (jobs, expected) in cases.items():
            with self.subTest(name):
                workflow = {"jobs": {job: {"runs-on": "ubuntu-latest", "steps": steps} for job, steps in jobs.items()}}
                files = {**MIXED, GITHUB_WORKFLOW: json.dumps(workflow)}
                self.assertEqual(_found(files)[0] & {MAKE, MAVEN}, expected)

    def test_a_language_an_expression_names_leaves_the_build_unknown(self) -> None:
        argvs, unknowns = _found({**MIXED, **_naming("${{ inputs.language }}, cpp")})
        self.assertFalse(argvs & {MAKE, MAVEN})
        [unknown] = unknowns
        reason = "which languages it builds is not known: its init step names `languages: ${{ inputs.language }}, cpp`"
        self.assertEqual((unknown.subject, unknown.reason, unknown.hides), ("CodeQL's autobuild", reason, "commands"))


if __name__ == "__main__":
    unittest.main()
