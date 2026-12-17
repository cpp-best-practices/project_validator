"""Multi-language code security scanners: CodeQL, GitLab SAST, semgrep and DevSkim, each with the languages it reads."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from fnmatch import fnmatchcase
from functools import cache
from typing import Any

from project_validator import policy_tables
from project_validator.core import Context
from project_validator.facts import ActionStep, CiTriggers, Command, Facts, Origin, resolved
from project_validator.facts.arguments import starts_with
from project_validator.facts.expansion import Action, CommandExpander, Expansion, Script, action_repository
from project_validator.facts.security import scanned, scanner
from project_validator.facts.shell import split_words
from project_validator.facts.tools import CODE_SCANNING, Claim, Condition, Only, Run, Tool, any_of, starts, with_option

# The marker command a GitLab template include runs as (see `project_validator.ci.gitlab`).
GITLAB_TEMPLATE = "gitlab-template"


_SAST_TEMPLATE = re.compile(r"(?:^|/)SAST(?:\.latest)?\.gitlab-ci\.yml")


# Why a scanner's run cannot fail CI (docs/rules.md section 1): it only reports.
_GITLAB_REPORTS = "it only reports: blocking a merge on its findings needs GitLab's approval policies"
_EXITS_ZERO = "it exits 0 whatever it finds"
_UNCHECKED_UPLOAD = "it only uploads SARIF, from no pull request run, so nothing checks its alerts"


def _gitlab_sast(command: Command, _facts: Facts) -> Run | None:
    """GitLab's SAST template, e.g. `Security/SAST.gitlab-ci.yml`: report-only."""
    argv = resolved(command)
    if argv[:1] == (GITLAB_TEMPLATE,) and any(map(_SAST_TEMPLATE.search, argv)):
        return scanned(advisory=_GITLAB_REPORTS)
    return None


def _analyze_uploads(step: ActionStep, table: Mapping[str, Any]) -> bool:
    return step.uses.partition("@")[0].lower() == table["analyze"] and (
        str(step.inputs.get("upload", "always")).strip().lower() not in table["analyze_keeps"]
    )


def _uploads(job: str, facts: Facts) -> bool:
    """Whether `job` uploads SARIF to GitHub code scanning (policy/code_scanning.toml)."""
    table = policy_tables.load("code_scanning")
    steps = facts.where(ActionStep, job=job)
    commands = tuple(tuple(command) for command in table["commands"])
    return any(
        step.uses.partition("@")[0].lower() in table["actions"] or _analyze_uploads(step, table) for step in steps
    ) or any(starts_with(resolved(command), *commands) is not None for command in facts.where(Command, job=job))


def _checked(job: str, facts: Facts) -> bool:
    """Whether `job`'s workflow runs on the events GitHub's code-scanning check reports on."""
    events = frozenset(policy_tables.load("code_scanning")["checked_events"])
    workflow = job.partition(":")[0]
    return any(found.origin.path == workflow and events & set(found.events) for found in facts.of(CiTriggers))


def reported(command: Command, facts: Facts) -> str:
    """Why a scanner run exiting 0 on findings cannot gate: weaker where a pull request's code-scanning check reads
    its SARIF, report-only otherwise (docs/rules.md section 1)."""
    if not _uploads(command.job, facts):
        return _EXITS_ZERO
    return CODE_SCANNING if _checked(command.job, facts) else _UNCHECKED_UPLOAD


def scans_reported(matches: Condition, *, gates: Condition = lambda _command: False) -> Claim:
    """A scanner claim: a full gate where `gates`, else judged by where its SARIF goes."""

    def claim(command: Command, facts: Facts) -> Run | None:
        if not matches(command):
            return None
        return scanned(advisory="" if gates(command) else reported(command, facts))

    return claim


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


def _named_languages(job: str, facts: Facts) -> list[str]:
    """The names the `languages` input of `job`'s CodeQL `init` step gives, split as the action splits them."""
    init = policy_tables.load("codeql_languages")["init"]
    steps = (step for step in facts.where(ActionStep, job=job) if action_repository(step.uses) == init)
    return [name for step in steps for word in step.inputs.get("languages", "").split(",") if (name := word.strip())]


def _codeql_scans(command: Command, facts: Facts) -> Run | None:
    """A CodeQL analysis, of the languages its job's `init` step names (policy/codeql_languages.toml; upstream
    #733); with none named the action detects them. A name the files do not settle leaves the others unknown."""
    run = scans_reported(starts(("codeql", "database", "analyze")))(command, facts)
    if run is None or not (names := _named_languages(command.job, facts)):
        return run
    known: Mapping[str, list[str]] = policy_tables.load("codeql_languages")["names"]
    read = frozenset(language for name in names for language in known.get(name.lower(), ()))
    listed = f"`languages: {', '.join(names)}`"
    if any("${{" in name for name in names):
        why = f"which languages it analyses is not known: its init step names {listed}"
        return replace(run, only=Only(read, why, unknown=True))
    return replace(run, only=Only(read, f"its init step names only {listed}"))


def _codeql(read: frozenset[str]) -> Tool:
    return scanner(name="CodeQL", languages=read, how="", scans=_codeql_scans)


def _gitlab(read: frozenset[str]) -> Tool:
    return scanner(name="GitLab SAST", languages=read, how="", scans=_gitlab_sast)


def _semgrep(read: frozenset[str]) -> Tool:
    return scanner(
        name="semgrep",
        languages=read,
        how="semgrep ci",
        scans=scans_reported(
            starts(("semgrep", "ci"), ("semgrep", "scan"), ("semgrep", "--config")),
            gates=any_of(starts(("semgrep", "ci")), with_option("--error")),
        ),
    )


def _devskim(read: frozenset[str]) -> Tool:
    """DevSkim: exits 0 on findings, so it is judged by where its SARIF goes; recognised, never suggested."""
    return scanner(name="DevSkim", languages=read, how="", scans=scans_reported(starts(("devskim", "analyze"))))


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
