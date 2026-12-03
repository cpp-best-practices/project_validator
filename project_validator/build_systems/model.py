"""What every build system is: the files it is recognised by, the languages it builds, its build trees, the build
types its commands build and the workspace members it declares. A build system is defined once (with Make, CMake and
Meson here; the others in the profile of the only language they build) and named by the ecosystems that use it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from project_validator.facts import Command

C_FAMILY = frozenset({"C", "C++"})


@dataclass(frozen=True, slots=True, kw_only=True)
class BuildSystem:
    """A build system recognised by its build files, in any directory.

    Each of `files` is a file name (`CMakeLists.txt`), a glob pattern for one (`*.csproj`), or a glob pattern ending
    in `/` for a directory (`*.xcodeproj/`), which is recognised by the files inside it.
    The languages it builds are `languages`, plus those `declared_languages` reads from one of its build files, given
    the file's path and text.
    A directory for which `is_build_tree` is true holds its build output and is never inspected.
    `build_types` reads the build types (`debug`, `release`) a command of the build system builds, and
    `configured_build_types` those its build files decide.
    `members` reads, from a build file, the directories (globs relative to it) of the workspace it declares; each
    member is a unit of the project of its own (see `project_validator.facts.structure.Unit`).
    `compiler_evidence` gives the words of one of its commands that show the compiler it builds with.
    `standalone` tells, from its text, whether one of its build files below another of its build files is a project
    of its own (a nested Package.swift, a package.json with a name; see `standalone_package`), a unit of the project
    with the role its directory tells; None: a nested build file is part of the one above it (a CMake
    subdirectory, a Maven module).
    `path_dependencies` reads, from a build file, the directories (relative to it) of the packages it depends on by
    path (Cargo's `path = "../x"`): what a unit of tests tests (see `project_validator.facts.structure.Unit`).
    `generates` names the build files of other build systems it writes beside its own (erlang.mk's `rebar.config`,
    for Hex): those are its artifacts, not a build system of the project.
    `recognised` tells, from a file's path and text, whether a file named as one of `files` is a build file of it at
    all (a makefile that compiles C, not one that only runs other tools); None: every such file is.
    A build file of a `deferring` build system below another build system's build file is part of that one's unit,
    never a unit of its own (the makefile of a CMake project's tests/ or docs/).
    """

    name: str
    files: tuple[str, ...]
    languages: frozenset[str] = frozenset()
    declared_languages: Callable[[str, str], frozenset[str]] | None = None
    is_build_tree: Callable[[Path], bool] | None = None
    build_types: Callable[[Command], frozenset[str]] | None = None
    # The build types a command builds that its build files decide (Cargo's custom profiles, which inherit `release`),
    # given a reader of the project's files (None for a file it does not have).
    configured_build_types: Callable[[Command, Callable[[str], str | None]], frozenset[str]] | None = None
    members: Callable[[str], tuple[str, ...]] | None = None
    compiler_evidence: Callable[[tuple[str, ...]], tuple[str, ...]] | None = None
    standalone: Callable[[str], bool] | None = None
    path_dependencies: Callable[[str], tuple[str, ...]] | None = None
    generates: tuple[str, ...] = ()
    recognised: Callable[[str, str], bool] | None = None
    deferring: bool = False


def standalone_package(_text: str) -> bool:
    """Every build file of a build system whose nested build files are projects of their own (a nested Mix project
    is a package of its own, whatever it says)."""
    return True


__all__ = ["C_FAMILY", "BuildSystem", "standalone_package"]
