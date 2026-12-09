"""CodeQL's autobuild is read as the build its documented order picks; it builds nothing for interpreted languages."""

from __future__ import annotations

import unittest

from project_validator.facts import Command, Unknown
from tests.support import github_steps, project_facts

STEPS = (
    "uses: github/codeql-action/init@v3",
    "uses: github/codeql-action/autobuild@v3",
    "uses: github/codeql-action/analyze@v3",
)


def _found(files: dict[str, str]) -> tuple[set[tuple[str, ...]], list[Unknown]]:
    facts = project_facts({**files, **github_steps(*STEPS)})
    autobuild = [unknown for unknown in facts.of(Unknown) if "autobuild" in unknown.subject]
    return {command.argv for command in facts.of(Command)}, autobuild


class AutobuildTests(unittest.TestCase):
    def test_it_runs_the_first_build_of_the_documented_order(self) -> None:
        cases = {
            "redis: make": ({"Makefile": "all:\n\tcc -c x.c\n", "x.c": ""}, ("make",)),
            "CMake": ({"CMakeLists.txt": "project(p C)\n", "x.c": ""}, ("cmake", "-S", ".", "-B", "_codeql_build")),
            "a build script wins": ({"build.sh": "#!/bin/sh\nmake\n", "Makefile": "all:\n"}, ("./build.sh",)),
            "Maven": ({"pom.xml": "<project/>\n"}, ("mvn", "clean", "package", "-DskipTests")),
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


if __name__ == "__main__":
    unittest.main()
