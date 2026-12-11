"""Multi-language code security scanners: CodeQL, GitLab SAST, semgrep and DevSkim, each with the languages it reads."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from fnmatch import fnmatchcase
from functools import cache

from project_validator import policy_tables
from project_validator.core import Context
from project_validator.facts import Command, Facts, Origin, resolved
from project_validator.facts.expansion import Action, CommandExpander, Expansion, Script
from project_validator.facts.security import scanned, scanner
from project_validator.facts.shell import split_words
from project_validator.facts.tools import Run, Tool, starts, when

# The marker command a GitLab template include runs as (see `project_validator.ci.gitlab`).
GITLAB_TEMPLATE = "gitlab-template"


_SAST_TEMPLATE = re.compile(r"(?:^|/)SAST(?:\.latest)?\.gitlab-ci\.yml")


def _gitlab_sast(command: Command, _facts: Facts) -> Run | None:
    """GitLab's SAST template, e.g. `Security/SAST.gitlab-ci.yml`."""
    argv = resolved(command)
    return scanned() if argv[:1] == (GITLAB_TEMPLATE,) and any(map(_SAST_TEMPLATE.search, argv)) else None


# The languages each scanner reads, among those with a profile here. GitLab SAST adds sobelow's Elixir.
CODEQL_LANGUAGES = frozenset(
    {"C", "C++", "C#", "Go", "Java", "Kotlin", "JavaScript", "TypeScript", "Python", "Ruby", "Rust", "Swift"}
)
GITLAB_SAST_LANGUAGES = CODEQL_LANGUAGES | {"PHP", "Scala", "Elixir", "Objective-C"}
SEMGREP_LANGUAGES = GITLAB_SAST_LANGUAGES | {"Lua", "Julia", "OCaml", "Clojure", "Dart"}
DEVSKIM_LANGUAGES = frozenset(
    {
        "C",
        "C++",
        "C#",
        "Go",
        "Java",
        "JavaScript",
        "TypeScript",
        "Objective-C",
        "PHP",
        "Python",
        "Ruby",
        "Rust",
        "Swift",
    }
)


def _codeql(read: frozenset[str]) -> Tool:
    return scanner(
        name="CodeQL",
        languages=read,
        how="CodeQL (github/codeql-action)",
        scans=when(starts(("codeql", "database", "analyze")), scanned),
    )


def _gitlab(read: frozenset[str]) -> Tool:
    return scanner(
        name="GitLab SAST", languages=read, how="GitLab SAST (Security/SAST.gitlab-ci.yml)", scans=_gitlab_sast
    )


def _semgrep(read: frozenset[str]) -> Tool:
    return scanner(
        name="semgrep",
        languages=read,
        how="semgrep ci",
        scans=when(starts(("semgrep", "ci"), ("semgrep", "scan"), ("semgrep", "--config")), scanned),
    )


def _devskim(read: frozenset[str]) -> Tool:
    """DevSkim: an advisory scanner (upstream #224) that only uploads SARIF; recognised, never suggested."""
    return scanner(
        name="DevSkim",
        languages=read,
        how="",
        scans=when(
            starts(("devskim", "analyze")), lambda: scanned(advisory="it only uploads SARIF: no finding fails CI")
        ),
    )


_SCANNERS: tuple[tuple[frozenset[str], Callable[[frozenset[str]], Tool]], ...] = (
    (CODEQL_LANGUAGES, _codeql),
    (GITLAB_SAST_LANGUAGES, _gitlab),
    (SEMGREP_LANGUAGES, _semgrep),
    (DEVSKIM_LANGUAGES, _devskim),
)


def multi_language_scanners(languages: frozenset[str]) -> tuple[Tool, ...]:
    """The scanners that read any of `languages`, each limited to those it reads."""
    return tuple(make(read) for reads, make in _SCANNERS if (read := languages & reads))


DEVSKIM_ACTION = Action(name="microsoft/DevSkim-Action", runs=lambda _inputs: (("devskim", "analyze"),))
CODEQL_ACTION = Action(name="github/codeql-action/analyze", runs=lambda _inputs: (("codeql", "database", "analyze"),))
# CodeQL's autobuild: a placeholder command the expander below reads as the build it would pick (docs/rules.md).
_AUTOBUILD = "codeql-autobuild"
CODEQL_AUTOBUILD_ACTION = Action(name="github/codeql-action/autobuild", runs=lambda _inputs: ((_AUTOBUILD,),))


@cache
def _autobuild_families() -> tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...]:
    """Each language family's builds, in order: (file or "", glob or "", command)."""
    return tuple(
        (
            family["language"],
            tuple((build.get("file", ""), build.get("glob", ""), build["run"]) for build in family["builds"]),
        )
        for family in policy_tables.load("codeql_autobuild")["families"]
    )


def _autobuild(command: Command, context: Context) -> Iterable[Expansion] | None:
    """The build CodeQL's autobuild picks for each compiled language family with a build at the root; none for a
    project of interpreted languages."""
    if command.argv != (_AUTOBUILD,):
        return None
    root = tuple(path for path in context.project.files() if "/" not in path)
    runs: dict[str, None] = {}
    for _, builds in _autobuild_families():
        for file, glob, run in builds:
            if (file and context.project.exists(file)) or (glob and any(fnmatchcase(path, glob) for path in root)):
                runs[run] = None
                break
    origin = Origin(path=command.origin.path, at=command.origin.at)
    return tuple(Script(text=run, origin=origin, directory=command.directory, inline=True) for run in runs)


CODEQL_AUTOBUILD = CommandExpander(name="CodeQL autobuild", expand=_autobuild)
SEMGREP_ACTIONS = tuple(
    Action(name=name, runs=lambda inputs: (("semgrep", "ci", *split_words(inputs.get("config", ""))),))
    for name in ("returntocorp/semgrep-action", "semgrep/semgrep-action")
)
