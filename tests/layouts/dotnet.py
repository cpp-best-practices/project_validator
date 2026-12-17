"""Kinds of .NET project, for tests that run a check in every layout."""

from __future__ import annotations

from tests.layouts.model import ProjectLayout

LAYOUTS = (
    ProjectLayout(
        name="MSBuild C#",
        files={"src/App/App.csproj": "<Project/>\n", "src/App/Program.cs": ""},
        languages=frozenset({"C#"}),
        build_systems=frozenset({"MSBuild"}),
        skipped=frozenset({"dependency-audit"}),
    ),
    ProjectLayout(
        name="MSBuild F#",
        files={"App.fsproj": "<Project/>\n", "Program.fs": ""},
        languages=frozenset({"F#"}),
        build_systems=frozenset({"MSBuild"}),
        # No known tool limits the length of F# functions.
        skipped=frozenset({"dependency-audit", "function-limits"}),
    ),
)
