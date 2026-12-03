"""Tests of C and C++ code that CI runs as programs or scripts of the project's own (upstream #482): Stockfish's
`../tests/signature.sh` (its bench, whose node count is checked against the one the last commit message gives) and
`../tests/perft.sh`, or tmux's `regress/*.sh`, which a makefile runs. A compiled program has no test runner to name:
a run of a script kept with the tests runs its tests.

A command runs a test script when its program, or the script an interpreter it names runs (`sh -x a.sh`, `python3
tests/instrumented.py`), is a file of the project's tests: below a directory the project map names tests, or one
`policy/make.toml` names (tmux's `regress/`). A run through a makefile's recipe is the make command's to tell (see
`project_validator.build_systems.plain_make`).
"""

from __future__ import annotations

import posixpath
from collections.abc import Iterator
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.build_systems.make import MAKEFILES
from project_validator.build_systems.model import C_FAMILY
from project_validator.facts import Command, Facts
from project_validator.facts.expansion import joined
from project_validator.facts.roles import role
from project_validator.facts.testing import test_runner, tested
from project_validator.facts.tools import Definition, Run, owner

_TESTS = policy_tables.load("make")["tests"]
# The interpreters a script is run with, and the directories of tests the project map does not name so.
INTERPRETERS = frozenset(_TESTS["interpreters"])
TEST_DIRECTORIES = frozenset(_TESTS["directories"])
# An interpreter's options after which what follows is no script: a module (`python3 -m pytest`), a command string.
_NO_SCRIPT = frozenset({"-m", "-c", "-e"})


def of_tests(path: str, *, directory: bool = False) -> bool:
    """Whether `path` is in the project's tests: the map says so, or a directory above it is one `TEST_DIRECTORIES`
    names."""
    parts = PurePosixPath(path).parts if directory else PurePosixPath(path).parts[:-1]
    return role(path, directory=directory) == "test" or any(part.lower() in TEST_DIRECTORIES for part in parts)


def script(command: Command) -> str | None:
    """The file a command runs, relative to the project: its program when given by its path (`./tests/run`), or the
    script the interpreter it names runs (`sh a.sh`); None for a program found on the PATH, or an interpreter given
    no script."""
    words = command.words
    if not words:
        return None
    program = words[0]
    if posixpath.basename(program) not in INTERPRETERS:
        return posixpath.normpath(joined(command.directory, program)) if "/" in program else None
    for word in words[1:]:
        if word in _NO_SCRIPT:
            return None
        if not word.startswith("-"):
            return posixpath.normpath(joined(command.directory, word))
    return None


def test_script(command: Command, facts: Facts) -> str | None:
    """The project's test script a command runs (see `of_tests`), one of those a glob names (`sh *.sh`); None when it
    runs none."""
    from project_validator.facts.structure import SourceFile  # structure reads the profiles, which use this

    if (path := script(command)) is None:
        return None
    files = (source.path for source in facts.of(SourceFile))
    return next((found for found in files if fnmatchcase(found, path) and of_tests(found)), None)


def _from_makefile(command: Command) -> bool:
    return posixpath.basename(command.origin.path) in MAKEFILES


def _test_script_run(command: Command, facts: Facts) -> Run | None:
    """A test script CI runs (not through a makefile's recipe, which the make command says for)."""
    return tested() if not _from_makefile(command) and test_script(command, facts) else None


def _run_scripts(facts: Facts) -> Iterator[str]:
    """The test scripts CI runs; and, for one kept outside the unit whose code it runs on (Stockfish's tests/, run in
    src/, where its makefile builds the engine), that unit's build file, which builds what the script tests."""
    from project_validator.facts.structure import BuildFile, Unit  # structure reads the profiles, which use this

    units = [unit.directory for unit in facts.of(Unit)] or ["."]
    builds = {posixpath.dirname(build.origin.path) or ".": build.origin.path for build in facts.of(BuildFile)}
    for command in facts.of(Command):
        if _from_makefile(command) or (path := test_script(command, facts)) is None:
            continue
        yield path
        tested = owner(command.directory or ".", units)
        if owner(path, units) != tested and tested in builds:
            yield builds[tested]


TEST_SCRIPTS = test_runner(
    name="a test script",
    languages=C_FAMILY,
    how="",
    runs=_test_script_run,
    tests=Definition(found=_run_scripts, describe="scripts kept with the tests (tests/*.sh) that CI runs"),
)


__all__ = ["INTERPRETERS", "TEST_DIRECTORIES", "TEST_SCRIPTS", "of_tests", "script", "test_script"]
