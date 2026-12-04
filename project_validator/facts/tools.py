"""Tools and their runs: every practice's tools (coverage, linters, formatters, analyzers, auditors) in one model.

A `Tool` records its whole upstream capability: the languages it handles, and for each aspect of a project it can
provide (`coverage`, later `lint`, `format`, `audit`), the levels it can provide with how to ask for each. It claims
the commands that run it, and reads nothing but the facts: a claimed command becomes a `ToolRun` fact with the
aspects that run provides, joined with the settings it read (see `project_validator.facts.settings`). A setting
counts only when CI runs the tool that reads it. Questions read the runs of an aspect; none has its own tool type.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.components import component_cache, known
from project_validator.core import Detail
from project_validator.facts import NOTHING, Command, ConfigurationFile, Fact, Facts, Origin, Setting, Unknown, resolved
from project_validator.facts.arguments import COMPILERS, given_options, has_option, option_values, program, starts_with
from project_validator.facts.file_lists import Listed, listed, substituted
from project_validator.facts.shell import ShellSyntaxError

type Levels = frozenset[str]


@dataclass(frozen=True, slots=True, kw_only=True)
class Run:
    """What one run of a tool provides (aspect -> levels), and the settings files it read to decide. The run covers
    the code of its working directory (see `ToolRun.covers`)."""

    provides: Mapping[str, Levels]
    read: tuple[str, ...] = ()
    # Decided from text that is not parsed (a compiler flag somewhere in a CMake file) rather than read.
    heuristic: bool = False
    # Why the run cannot fail the pipeline whatever it finds, when the tool only reports (scan-build without
    # --status-bugs, Coverity Scan): an advisory analyser (upstream #282; see `ToolRun.advisory`).
    advisory: str = ""
    # Why the command checks nothing with the tool, when it can't (a Maven goal of a plugin no POM declares): no run,
    # but an `InertRun` (upstream #476).
    inert: str = ""
    # Why a threshold the run is given gates nothing, when one does (`--fail-under=0`): it is in place, but not
    # enforced, so the run takes nothing to the rung it would gate (upstream #477; see `facts.coverage.floors`).
    ungated: str = ""


type Claim = Callable[[Command, Facts], Run | None]


def either(*claims: Claim) -> Claim:
    """The run the first of `claims` that claims a command says it is."""

    def claims_any(command: Command, facts: Facts) -> Run | None:
        return next((run for claim in claims if (run := claim(command, facts)) is not None), None)

    return claims_any


# How the reason of an inert run starts when the tool's own settings leave it nothing to check (see `by_settings`).
BY_SETTINGS = "its settings "


def by_settings(why: str) -> bool:
    """Whether an inert run's reason is the tool's own settings leaving it nothing to check: CI runs the tool, and the
    finding says so (upstream #477)."""
    return why.startswith(BY_SETTINGS)


def unless_off(claim: Claim, off: Callable[[Command, Facts], str]) -> Claim:
    """`claim`, whose run checks nothing (`Run.inert`) when `off` says why the settings the command reads turn every
    rule of the tool off (`.ocamlformat`'s `disable = true`, golangci-lint's `linters: default: none`: upstream
    #477)."""

    def claims(command: Command, facts: Facts) -> Run | None:
        run = claim(command, facts)
        why = off(command, facts) if run is not None else ""
        return replace(run, inert=why) if run is not None and why else run

    return claims


def setting_off(tool: str, key: str, off: object) -> Callable[[Command, Facts], str]:
    """Why the settings of `tool` turn it off (see `unless_off`): its `key` is `off` in a settings file it reads where
    the command runs, or at the project's root (`disable = true`); else ""."""

    def why(command: Command, facts: Facts) -> str:
        for setting in settings_read(tool, command, facts):
            if setting.key == key and str(setting.value).lower() == str(off).lower():
                return Detail.at(f"{BY_SETTINGS}turn it off: {setting.path} {key} = {setting.value}", setting.origin)
        return ""

    return why


def settings_read(tool: str, command: Command, facts: Facts) -> tuple[Setting, ...]:
    """The settings of `tool` in the files it reads where `command` runs, or at the project's root."""
    paths = {".", str(PurePosixPath(command.directory or "."))}
    return tuple(setting for setting in facts.settings(tool) if str(PurePosixPath(setting.path).parent) in paths)


@dataclass(frozen=True, slots=True, kw_only=True)
class Definition:
    """Where a project defines how a tool provides an aspect (its formatting style, its rules): `found` returns the
    files that define it. A tool with a `default` provides the aspect without one."""

    found: Callable[[Facts], Iterable[str]]
    default: bool = True
    # What defines it, for findings (`Test functions in *_test.go files`).
    describe: str = ""
    # The kinds of file that define it, when `describe` joins several (a runner's test kinds), so that what several
    # tools share is said once.
    kinds: tuple[str, ...] = ()
    # Whether what a unit of tests (a separate test project, `tests/App.Tests`) defines counts for every unit.
    from_test_units: bool = False
    # What looks like a definition but defines nothing (a CTest test that runs `true`), as (file, what it is): it
    # does not count, and the finding says why (upstream #480).
    placeholders: Callable[[Facts], Iterable[tuple[str, str]]] = lambda _facts: ()


def defined_by(
    *,
    files: Iterable[str] = (),
    named: Iterable[str] = (),
    settings: Iterable[str] = (),
    default: bool = True,
) -> Definition:
    """Defined by the files the settings readers `files` read (a `.clang-format`, whatever it holds), by any read file
    `named` so (`ty.toml`, even empty), or by the files that hold settings of the tools `settings` (`[tool.ruff]` in
    `pyproject.toml`)."""
    readers, names, tools = frozenset(files), frozenset(named), frozenset(settings)

    def found(facts: Facts) -> Iterator[str]:
        for fact in facts.of(ConfigurationFile):
            if fact.reader in readers or PurePosixPath(fact.path).name in names:
                yield fact.path
        yield from (setting.path for setting in facts.of(Setting) if setting.tool in tools)

    return Definition(found=found, default=default)


@dataclass(frozen=True, slots=True, kw_only=True)
class Tool:
    """A tool: the languages it handles; `can`, each aspect it can provide with each level and how to ask for it;
    `claims`, which reads a command that runs it (None for a command that does not); `reads`, the tools whose
    settings it reads, whose unreadable settings make its answers unknown; `definitions`, where the project
    defines how it provides an aspect; and `required`, the aspects it is needed for even when others run."""

    name: str
    languages: frozenset[str]
    can: Mapping[str, Mapping[str, str]]
    claims: Claim
    reads: tuple[str, ...] = ()
    definitions: Mapping[str, Definition] = NOTHING
    # The aspects for which the tool is required alongside the others: it finds what they do not (clang-tidy and
    # cppcheck).
    required: frozenset[str] = frozenset()

    def defined(self, aspect: str, facts: Facts) -> tuple[str, ...]:
        """The files that define how the tool provides `aspect`."""
        definition = self.definitions.get(aspect)
        return () if definition is None else tuple(dict.fromkeys(definition.found(facts)))

    def needs_definition(self, aspect: str) -> bool:
        definition = self.definitions.get(aspect)
        return definition is not None and not definition.default


@dataclass(frozen=True, slots=True, kw_only=True)
class ToolRun(Fact):
    """A tool CI runs, in one job: what it provides there, for which languages and in which directories."""

    job: str
    tool: str
    languages: frozenset[str]
    provides: Mapping[str, Levels] = NOTHING
    # Directories relative to the project ("." for its root) whose code the run covers.
    scope: tuple[str, ...] = (".",)
    read: tuple[str, ...] = ()
    via: tuple[Origin, ...] = ()
    heuristic: bool = False
    # Why the run cannot fail the pipeline, when it cannot (see `Command.advisory`): it provides nothing as a gate.
    advisory: str = ""
    # The project paths (folders, files, globs) its command names, which it alone reaches; none: all of its scope.
    paths: tuple[str, ...] = ()
    # Why what it reaches is not known, when it is not (its files are a variable, or a listing that is not followed):
    # see `questions.reach`.
    unread: str = ""
    # What the tool's own settings exclude, and include alone (see `Scoping`): (the settings file's directory, the
    # pattern, how it matches: `GLOB`, `ANCHORED` or `REGEX`).
    excluded: tuple[tuple[str, str, str], ...] = ()
    included: tuple[tuple[str, str, str], ...] = ()
    # Why a threshold it is given gates nothing (see `Run.ungated`).
    ungated: str = ""

    def reaches(self, path: str) -> bool:
        """Whether the run reaches the project file `path`, by the paths its command names and its settings."""
        named = not self.paths or any(within(path, found) or globbed(path, found) for found in self.paths)
        if not named or any(_matches(path, *found) for found in self.excluded):
            return False
        return not self.included or any(_matches(path, *found) for found in self.included)

    def covers(self, unit: str, units: Iterable[str] = (".",)) -> bool:
        """Whether the run covers the code of `unit`, one of the project's `units`: a run covers the units at or below
        its directory, and the unit its directory belongs to (a run in `src/` of the root unit covers the root unit,
        but a run in a workspace member covers only that member)."""
        units = tuple(units)
        return any(within(unit, scope) or unit == owner(scope, units) for scope in self.scope)


@dataclass(frozen=True, slots=True, kw_only=True)
class InertRun(Fact):
    """A command that names a tool CI runs but checks no code with it (`bats --version`, `mypy --help`): no
    run of the tool, so it provides nothing; a check the tool could meet says it runs and why it checks nothing
    (upstream #476)."""

    job: str
    tool: str
    languages: frozenset[str]
    reason: str


@functools.cache
def pathed() -> frozenset[str]:
    """The aspects a run provides for the files it is given: formatting and analysing them, so that the paths it names
    are the code it checks."""
    from project_validator.facts.analysis import ANALYSIS, TYPE_CHECK
    from project_validator.facts.formatting import FORMAT

    return frozenset({FORMAT, ANALYSIS, TYPE_CHECK})


@functools.cache
def tested() -> frozenset[str]:
    """The aspects a run of tests provides (the tests, and the coverage they measure), whose paths are what it runs:
    the repository's, or what CI makes before it (upstream #476)."""
    from project_validator.facts.coverage import COVERAGE
    from project_validator.facts.testing import TEST

    return frozenset({TEST, COVERAGE})


def _own_program(tool: Tool, command: Command) -> bool:
    """Whether `command` runs `tool` as its own program (`ruff check`, `shellcheck`), so that what it is given are
    paths: what a build tool or a launcher is given (`sbt Test/scalafmtCheck`, `dune build @lib/fmt`) are its tasks."""
    return program(resolved(command)).lower() == tool.name.split()[0].lower()


def _missed(tool: Tool, command: Command, run: Run, named: Listed) -> str:
    """Why a run of an aspect of the files it is given (see `pathed`) checks nothing: every path it names holds none
    of its languages' files; else "". Only a tool run as its own program is judged (see `_own_program`)."""
    if named.paths or named.unread or not named.missed or not set(run.provides) <= pathed():
        return ""
    if not _own_program(tool, command):
        return ""
    return f"no file of the project's code is among the paths it names: {', '.join(named.missed)}"


def _unmade(tool: Tool, command: Command, run: Run, sources: _Sources) -> str | Unknown:
    """Why a run of tests (see `tested`) checks nothing: no path its test runner reads is in the repository or made by
    an earlier step of its job (see `_Sources.unmade`); unknown when that can't be known; else "". The runner may be
    run through a launcher (`python -m pytest`), and the run may be another tool's that rides on it (pytest-cov's
    coverage on `pytest --cov`): it checks what the runner runs (upstream #575)."""
    if not set(run.provides) <= tested():
        return ""
    return sources.unmade(command, tool)


@functools.cache
def _inert_options() -> tuple[Mapping[str, str], tuple[tuple[tuple[str, ...], Mapping[str, str]], ...]]:
    """The options that stop any tool, and those that stop one program, each with why (policy/inert_commands.toml)."""
    table = policy_tables.load("inert_commands")
    return table["options"], tuple((tuple(found["program"]), found["options"]) for found in table["programs"])


def advisory_of(command: Command) -> str:
    """Why `command` can't fail CI, whatever it finds (its exit status thrown away: `Command.advisory`; or a flag of its
    program's that never fails, `--exit-zero`: policy/inert_commands.toml), else "": it runs, but enforces nothing
    (upstream #477, #479). Every check that credits a command reads it so."""
    if command.advisory:
        return command.advisory
    argv = resolved(command)
    for found in policy_tables.load("inert_commands")["never_fails"]:
        if starts_with(argv, tuple(found["program"])) is not None:
            flags = set(given_options(argv))
            if never := next((str(option) for option in found["options"] if option in flags), None):
                return never
    return ""


# A setting a word of a command gives: the positions of its words, as written, the setting, and its state.
type _Given = tuple[tuple[int, ...], str, str, str]


def undone(command: Command) -> tuple[frozenset[int], str]:
    """The positions of the words of `command` (as run) that set what a later word sets otherwise (`-D warnings`
    before `-A warnings`: policy/inert_commands.toml's `later_flag_wins`), and why; the tool reads the later one, so
    the earlier is in place but not enforced (upstream #477). None, and "", when nothing is undone."""
    argv = resolved(command)
    for found in policy_tables.load("inert_commands")["later_flag_wins"]:
        if starts_with(argv, tuple(found["program"])) is not None:
            return _undoing(tuple(_settings_given(argv, found.get("levels", {}), found.get("flags", {}))))
    return frozenset(), ""


def _undoing(given: tuple[_Given, ...]) -> tuple[frozenset[int], str]:
    """The positions of the settings in `given` that a later one sets otherwise, and why (see `undone`)."""
    positions: set[int] = set()
    why: list[str] = []
    for index, (at, written, setting, state) in enumerate(given):
        later = next((found for found in given[index + 1 :] if found[2] == setting and found[3] != state), None)
        if later is not None:
            positions.update(at)
            why.append(f"{later[1]}, later on its line, undoes {written}")
    return frozenset(positions), "; ".join(why)


def _settings_given(
    argv: tuple[str, ...], levels: Mapping[str, str], flags: Mapping[str, list[str]]
) -> Iterator[_Given]:
    """Each setting a word of `argv` (with its value, for a level) sets (see `undone`)."""
    for at, word in enumerate(argv):
        name, equals, value = word.partition("=")
        if word in flags:
            yield (at,), word, flags[word][0], flags[word][1]
        elif word in levels and at + 1 < len(argv):
            yield (at, at + 1), f"{word} {argv[at + 1]}", argv[at + 1], levels[word]
        elif equals and name in levels:
            yield (at,), word, value, levels[name]
        elif not word.startswith("--") and word[:2] in levels and len(word) > 2:
            yield (at,), word, word[2:], levels[word[:2]]


def runs_nothing(command: Command) -> bool:
    """Whether `command` only prints its words, or does nothing with them (`echo jscpd`: see
    policy/inert_commands.toml), so that a tool it names is not run."""
    table = policy_tables.load("inert_commands")
    return program(resolved(command)) in {*table["programs_that_do_nothing"], *table["programs_that_only_fail"]}


def _inert(command: Command) -> str:
    """Why `command` checks no code (see policy/inert_commands.toml), else "": one of its options before `--` (after
    which the words are the program's own arguments) only prints something about the tool, or lists what it would
    do."""
    words = command.words
    before = words[: words.index("--")] if "--" in words else words
    every, programs = _inert_options()
    found = dict(every)
    for program_, options in programs:
        if starts_with(resolved(command), program_) is not None:
            found.update(options)
    return next((found[word] for word in before if word in found), "") or _every_rule_off(resolved(command))


def _every_rule_off(argv: tuple[str, ...]) -> str:
    """Why a command checks nothing because its options turn every rule of its program off (`pylint --disable=all`:
    policy/inert_commands.toml's `every_rule_off`) and none turns some on again, else ""."""
    for found in policy_tables.load("inert_commands")["every_rule_off"]:
        if starts_with(argv, tuple(found["program"])) is None or has_option(argv, *found["unless"]):
            continue
        values = option_values(argv, *found["options"])
        if off := next((value for value in values if found["value"] in value.split(",")), None):
            return f"{found['why']} ({found['options'][0]}={off})"
    return ""


# How a tool's settings pattern matches a path (see `Scoping`): a glob that matches the path, a folder above it, or,
# alone, any one of their names (ruff's `exclude = ["build"]` excludes every build/); a glob anchored where the settings
# file is (tsconfig's `"exclude": ["types/"]` excludes ./types alone); a regular expression (mypy's `exclude`); a
# regular expression of a folder above the path (golangci-lint's `issues.exclude-dirs = ["^legacy$"]`).
GLOB, ANCHORED, REGEX, FOLDER_REGEX = "glob", "anchored", "regex", "folder regex"


def globbed(path: str, pattern: str) -> bool:
    """Whether a glob matches `path`, as a shell's globstar does: `**/` matches no folder as well as any number
    (`src/**/*.py` matches `src/app.py`), which `fnmatch` alone does not."""
    return fnmatchcase(path, pattern) or ("**/" in pattern and fnmatchcase(path, pattern.replace("**/", "")))


def _matches(path: str, base: str, pattern: str, how: str) -> bool:
    """Whether a tool's settings pattern, read from a file in `base`, matches the project file `path` (see `GLOB`)."""
    if base not in (".", "") and not within(path, base):
        return False
    relative = str(PurePosixPath(path).relative_to(base)) if base not in (".", "") else path
    if how == REGEX:
        return re.search(pattern, relative) is not None
    parts = PurePosixPath(relative).parts
    prefixes = ["/".join(parts[: end + 1]) for end in range(len(parts))]
    if how == FOLDER_REGEX:
        return any(re.search(pattern, folder) for folder in prefixes[:-1])
    pattern = pattern.removeprefix("./").rstrip("/")
    if pattern in ("", "."):
        return True  # the settings file's own folder: all of it (tsconfig's `"include": ["."]`)
    names = parts if how == GLOB else ()
    return any(globbed(found, pattern) for found in (*prefixes, *names))


@dataclass(frozen=True, slots=True, kw_only=True)
class Scoping:
    """Where a tool's own settings say it looks (upstream #333): the keys of the `settings` (a settings reader's name)
    that exclude paths from the runs of `tools`, and that name the only paths they check, relative to the settings file;
    `how` they match (see `GLOB`)."""

    tools: tuple[str, ...]
    settings: str
    excludes: tuple[str, ...] = ()
    includes: tuple[str, ...] = ()
    how: str = GLOB
    # The options of a command that runs one of `tools` whose values exclude paths, relative to where it runs (ruff's
    # `--exclude`), as the settings' do.
    options: tuple[str, ...] = ()


def _patterns(value: object, *, regex: bool) -> tuple[str, ...]:
    """A setting's patterns: a list, or a string (a comma-separated list, but for one regular expression)."""
    if isinstance(value, str):
        return (value,) if regex else tuple(part.strip() for part in value.split(",") if part.strip())
    return tuple(str(item) for item in value) if isinstance(value, tuple | list) else ()


type _Patterns = tuple[tuple[str, str, str], ...]


@dataclass(frozen=True, slots=True)
class _Scope:
    """What the settings of a tool exclude from its runs, and include alone (see `Scoping`), and the settings that
    say so, as `path key: patterns`."""

    excluded: _Patterns = ()
    included: _Patterns = ()
    said: tuple[str, ...] = ()


def _scoped(tool: str, facts: Facts) -> _Scope:
    """What the settings of `tool` exclude from its runs, and include alone (see `Scoping`)."""
    excluded: list[tuple[str, str, str]] = []
    included: list[tuple[str, str, str]] = []
    said: list[str] = []
    for scoping in known(Scoping):
        if tool not in scoping.tools:
            continue
        for setting in facts.where(Setting, tool=scoping.settings):
            base = str(PurePosixPath(setting.path).parent)
            patterns = _patterns(setting.value, regex=scoping.how == REGEX)
            found = [(base, pattern, scoping.how) for pattern in patterns]
            if setting.key in scoping.excludes:
                excluded += found
            elif setting.key in scoping.includes:
                included += found
            else:
                continue
            said += [Detail.at(f"{setting.path} {setting.key}: {', '.join(patterns)}", setting.origin)] if found else []
    return _Scope(tuple(excluded), tuple(included), tuple(said))


def _excluded_by_options(tool: str, command: Command) -> _Scope:
    """What the options of `command` exclude from its run of `tool` (see `Scoping.options`)."""
    base = command.directory or "."
    excluded: list[tuple[str, str, str]] = []
    said: list[str] = []
    for scoping in known(Scoping):
        if tool in scoping.tools and scoping.options:
            for option in scoping.options:
                for value in option_values(resolved(command), option):
                    patterns = _patterns(value, regex=scoping.how == REGEX)
                    excluded += [(base, pattern, scoping.how) for pattern in patterns]
                    said += [f"{option} {value}"]
    return _Scope(tuple(excluded), (), tuple(said))


def owner(directory: str, units: Iterable[str]) -> str:
    """The unit (among `units`) that `directory` belongs to: the deepest one that contains it ("." when none does).
    Asked for every run and unit of a monorepo, so the answer is kept per directory and set of units."""
    return _owner(directory, units if isinstance(units, tuple) else tuple(units))


@functools.lru_cache(maxsize=65536)
def _owner(directory: str, units: tuple[str, ...]) -> str:
    return max(
        (unit for unit in units if within(directory, unit)), key=lambda unit: (unit != ".", len(unit)), default="."
    )


def within(path: str, directory: str) -> bool:
    """Whether `path` is `directory` or below it (both relative to the project, "." for its root, as the facts write
    them: normalised, `/`-separated)."""
    return directory == "." or path == directory or path.startswith(directory.rstrip("/") + "/")


type Condition = Callable[[Command], bool]


def starts(*prefixes: tuple[str, ...]) -> Condition:
    """Whether a command, as run, starts with one of `prefixes`: a program (by name, `./vendor/bin/phpunit` is
    `phpunit`) and the subcommands after it (`("cargo", "audit")`)."""
    return lambda command: starts_with(resolved(command), *prefixes) is not None


def with_option(*names: str) -> Condition:
    """Whether a command, as run, gives one of the options `names`, alone or with a value (`--coverage=lcov`)."""
    return lambda command: has_option(resolved(command), *names)


def all_of(*conditions: Condition) -> Condition:
    return lambda command: all(condition(command) for condition in conditions)


def any_of(*conditions: Condition) -> Condition:
    return lambda command: any(condition(command) for condition in conditions)


def when(matches: Condition, run: Callable[[], Run]) -> Claim:
    """A claim of the commands `matches` accepts, each of them `run`."""
    return lambda command, _facts: run() if matches(command) else None


def handling(aspect: str) -> Callable[[], frozenset[str]]:
    """The languages the tools now known handle for `aspect` (plugins add tools, so it is asked when needed)."""
    return component_cache(lambda: frozenset().union(*(tool.languages for tool in tools_for(aspect))))


@component_cache
def tools_for(aspect: str) -> tuple[Tool, ...]:
    """The tools now known that can provide `aspect`."""
    return tuple(tool for tool in known_tools() if aspect in tool.can)


def combined(*tools: Tool) -> Tool:
    """One tool with every aspect of `tools`, which spell the same program for different practices (RuboCop formats
    and lints): a command runs it when one of them claims it, providing what each claims."""

    def claims(command: Command, facts: Facts) -> Run | None:
        runs = [run for tool in tools if (run := tool.claims(command, facts)) is not None]
        if not runs:
            return None
        return Run(
            provides={aspect: levels for run in runs for aspect, levels in run.provides.items()},
            read=tuple(dict.fromkeys(path for run in runs for path in run.read)),
            heuristic=any(run.heuristic for run in runs),
        )

    return Tool(
        name=tools[0].name,
        languages=frozenset().union(*(tool.languages for tool in tools)),
        can={aspect: levels for tool in tools for aspect, levels in tool.can.items()},
        claims=claims,
        reads=tuple(dict.fromkeys(name for tool in tools for name in tool.reads)),
        definitions={aspect: found for tool in tools for aspect, found in tool.definitions.items()},
        required=frozenset().union(*(tool.required for tool in tools)),
    )


def known_tools() -> tuple[Tool, ...]:
    """Every tool defined by a module of the shared build systems, the shared tools or a profile."""
    return known(Tool)


def _scope(command: Command) -> tuple[str, ...]:
    """The directories whose code a run covers: where it runs; the whole project where a variable names the directory
    (its build tree, most often); none outside the project."""
    directory = command.directory or "."
    if directory.startswith("$"):
        return (".",)
    if directory.startswith(("/", "..")):
        return ()  # outside the project: it covers none of the project's code
    return (str(PurePosixPath(directory.removeprefix("./") or ".")),)


# Programs whose first word is a subcommand, never a path (policy/command_lines.toml).
_SUBCOMMANDS = frozenset(policy_tables.load("command_lines")["programs_with_subcommands"])

# The characters that make a path a glob.
_GLOB = re.compile(r"[*?\[]")

# What writes a file in a command line: a redirection, tee or touch.
_WRITES = re.compile(r"(?:>>?|\btee\s+(?:-a\s+)?|\btouch\s+)\s*([^\s;&|<>]+)")


# A launcher's input that is not known (xargs reading from a file, or from no command on its line).
_UNFED = Listed(unread="what its input lists")


# A variable, an expression or a command substitution still in a word once CI's own values are substituted (`$FILES`,
# `${FILES}`, `${{ inputs.files }}`, `$(git ls-files)`), not a `$` that is text (the end of a regular expression).
_VARIABLE = re.compile(r"\$[\w{(]|^`")


def _first_word(argv: tuple[str, ...]) -> int:
    """Where the words that may name paths start: after the program, and its subcommand for a program that has one
    (`ruff --config ruff.toml check`: after `check`)."""
    if program(argv) not in _SUBCOMMANDS:
        return 1
    options = 1
    while options < len(argv) and argv[options].startswith("-"):
        options += 1 if "=" in argv[options] else 2
    return min(options + 1, len(argv))


def _variable(word: str) -> bool:
    """Whether a word is still a variable (see `_VARIABLE`)."""
    return _VARIABLE.search(word) is not None


@functools.cache
def _path_options() -> Mapping[str, frozenset[str]]:
    """The options that give each program the files it checks (policy/command_lines.toml)."""
    table = policy_tables.load("command_lines")["path_options"]
    return {found["program"]: frozenset(found["options"]) for found in table}


@functools.cache
def _valued_options() -> Mapping[str, frozenset[str]]:
    """The options of each program that take a value (policy/inert_commands.toml's `valued_options`)."""
    table = policy_tables.load("inert_commands")["valued_options"]
    return {name: frozenset(options) for name, options in table.items()}


def option_value(argv: tuple[str, ...], before: str) -> bool:
    """Whether the word after `before` in `argv` is the value of the option `before` (upstream #574): an option of
    `argv`'s program that takes one (or a prefix of one, for a program that takes prefixes), or, for a program the
    table does not list, any option written without `=`."""
    if not before.startswith("-") or "=" in before:
        return False
    name = program(argv)
    options = _valued_options().get(name)
    if options is None or before in options:
        return True
    # An unambiguous prefix of a long option is that option, where the program's parser says so.
    abbreviates = name in policy_tables.load("inert_commands")["abbreviated_options"]["programs"]
    return abbreviates and before.startswith("--") and any(found.startswith(before) for found in options)


def _given(argv: tuple[str, ...], start: int) -> Iterator[tuple[str, str]]:
    """The words of `argv` from `start` that may name paths, each with the word before it; the value of an option that
    gives a program the files it checks (policy/command_lines.toml) is its paths, split at commas, and no option's
    value."""
    options = _path_options().get(program(argv), frozenset())
    for before, word in zip(argv[start - 1 :], argv[start:], strict=False):
        name, equals, value = word.partition("=")
        if before in options or (equals and name in options):
            yield from (("", part) for part in (value if equals else word).split(",") if part)
        else:
            yield before, word


def _listing(valued: bool, word: str, directory: str) -> tuple[Listed, ...]:
    """What a word that is still a variable gives a command (see `_variable`): what its command substitution lists,
    or files that are not known; nothing when it is an option (`--ignore=$WARNINGS`), or the value of the option
    before it (`valued`: `--config $FILE`)."""
    if word.startswith("-") or valued:
        return ()
    return (substituted(word, directory) or Listed(unread=f"`{word}`"),)


def _with_listings(found: list[str], listings: list[Listed]) -> Listed:
    """The paths a command names, `found`, with what its `listings` give it: unknown when one is, all of its scope
    when one lists every file."""
    excluded: list[str] = []
    for listing in listings:
        if listing.unread:
            return Listed(unread=listing.unread)
        if not listing.paths:
            return Listed(excluded=listing.excluded)
        found = [*found, *listing.paths]
        excluded.extend(listing.excluded)
    return Listed(paths=tuple(dict.fromkeys(found)), excluded=tuple(excluded))


# Whether a path a run of tests reads is there when it runs (see `_Sources.unmade`).
_THERE, _MISSING, _UNKNOWN = "there", "missing", "unknown"


class _Tracked:
    """The repository's files (see `facts.repository.RepositoryFiles`) and folders; not `known` when the facts don't say
    which files the repository holds."""

    def __init__(self, facts: Facts) -> None:
        from project_validator.facts.repository import RepositoryFiles

        found = facts.of(RepositoryFiles)
        self.known = bool(found)
        self.files = found[0].paths if found else frozenset()
        self.folders = frozenset(str(parent) for path in self.files for parent in PurePosixPath(path).parents)

    def holds(self, path: str) -> bool:
        """Whether `path` is a file or a folder of the repository, or a glob that matches one of its files."""
        if path in self.files or path in self.folders:
            return True
        return bool(_GLOB.search(path)) and any(globbed(found, path) for found in self.files)


@functools.cache
def _test_run_paths() -> tuple[tuple[tuple[str, ...], int, int | None], ...]:
    """Each test or coverage runner whose positional arguments are the paths it reads, with how many of them it writes,
    and how many after those it reads, None for all (policy/inert_commands.toml's `test_run_paths`)."""
    table = policy_tables.load("inert_commands")["test_run_paths"]
    return tuple((tuple(found["program"]), found.get("writes", 0), found.get("reads")) for found in table)


def _launches(launcher: Command, command: Command) -> bool:
    """Whether `launcher` runs `command` in turn as a launcher does, in its own words (see `facts.expansion.launcher`):
    `command` is placed where `launcher` is, and was run by it."""
    return (
        launcher is not command
        and launcher.origin == command.origin
        and launcher.origin in command.via[len(launcher.via) :]
    )


def _read_paths(argv: tuple[str, ...]) -> Iterator[str]:
    """The words of a run of tests that may be paths it reads: the positional arguments before `--` of a runner that
    reads paths (see `_test_run_paths`), but an option's value, and but those it writes or does not read; none for
    another runner."""
    words = argv[: argv.index("--")] if "--" in argv else argv
    runner = next((found for found in _test_run_paths() if starts_with(words, found[0])), None)
    if runner is None:
        return
    _, writes, reads = runner
    at = 0
    for before, word in _given(words, _first_word(words)):
        if word.startswith("-") or option_value(words, before):
            continue
        if reads is not None and at >= writes + reads:
            return
        if at >= writes:
            yield word
        at += 1


def _builds(command: Command) -> bool:
    """Whether `command` is a build, which writes what it makes without naming it (policy/inert_commands.toml's
    `builds`)."""
    builds = policy_tables.load("inert_commands")["builds"]
    return starts_with(resolved(command), *(tuple(found) for found in builds)) is not None


def _named_paths(command: Command) -> Iterator[str]:
    """The paths a command may make, from where it runs: the words it is given, an option's value (`--out=build`,
    `-Bbuild`), and what it writes (see `_WRITES`); never a word that is still a variable."""
    directory = command.directory or "."
    for word in (*resolved(command)[1:], *_WRITES.findall(command.line)):
        _, equals, value = word.partition("=")
        found = value if equals else word[2:] if word.startswith("-") and not word.startswith("--") else word
        if found and not found.startswith("-") and not _variable(found):
            yield _joined(directory, found)


class _Sources:
    """The project's source files, the suffixes of each language's, and the files each job's commands write."""

    def __init__(self, facts: Facts) -> None:
        from project_validator.facts.structure import BuildFile, SourceFile

        found = facts.of(SourceFile)
        self.builds = frozenset(build.origin.path for build in facts.of(BuildFile))
        self.paths = frozenset(source.path for source in found)
        self.of_path = {source.path: source.language for source in found}
        self.directories = frozenset(str(parent) for path in self.paths for parent in PurePosixPath(path).parents)
        self.languages = {PurePosixPath(source.path).suffix: source.language for source in found if source.language}
        self.written: dict[str, set[str]] = {}
        self.jobs: dict[str, list[Command]] = {}
        for command in facts.of(Command):
            self.written.setdefault(command.job, set()).update(_WRITES.findall(command.line))
            self.jobs.setdefault(command.job, []).append(command)
        self.tracked = _Tracked(facts)

    def runner(self, command: Command) -> Command:
        """The command that `command` runs in the end through launchers (`coverage run -m pytest tests/` runs `pytest
        tests/`, `uv run python -m pytest` runs `pytest`: see `facts.expansion.launcher`); `command` itself when it
        launches none. A coverage tool riding on a test run checks what the runner is given (upstream #575)."""
        launched = (found for found in self.jobs.get(command.job, []) if _launches(command, found))
        return max(launched, key=lambda found: len(found.via), default=command)

    def _runner_paths(self, command: Command) -> Iterator[str]:
        """The words that may name paths a run of tests reads: its runner's (see `runner`), and the runner's program
        itself where a launcher runs it (`kcov out/ build/run_tests` runs `build/run_tests`)."""
        runner = self.runner(command)
        argv = resolved(runner)
        if runner is not command and argv:
            yield argv[0]
        yield from _read_paths(argv)

    def named(self, command: Command, languages: frozenset[str]) -> Listed:
        """The project paths a command names, from where it runs (upstream #333): the folders and files of `languages`
        it is given that the project's sources are in, the globs that match some, and what a listing command gives it
        (`facts.file_lists`: xargs's input, `find -exec`'s files, `$(git ls-files '*.sh')`). None, so all of its scope,
        when one is its own folder (`.`), or a file of another language (sblint's `shop.asd` names the system it
        lints). What it reaches is not known (`unread`) when a path is still a variable, or a listing is not followed.
        A variable right after an option (`--config $FILE`) is taken as the option's value. The paths it names that
        hold none of `languages`' files are `missed` (see `_missing`)."""
        directory = command.directory or "."
        found: list[str] = []
        missed: list[str] = []
        argv = resolved(command)
        start = _first_word(argv)
        listings = [] if command.fed is None else [listed(command.fed, directory) if command.fed else _UNFED]
        for before, word in _given(argv, start):
            valued = option_value(argv, before)
            if _variable(word):
                listings.extend(_listing(valued, word, directory))
                continue
            # Go's `./...` (and `./cmd/...`) is a folder and everything below it.
            path = _joined(directory, word.removesuffix("/...").rstrip("/") or ".")
            if path in self.builds and self.of_path.get(path) not in languages:
                return Listed()
            if self._holds(path, languages):
                found.append(path)
            elif word not in self.written.get(command.job, ()) and self._missing(valued, word, path, languages):
                missed.append(word)  # a file the job writes is there when it runs (see `foreign`)
        return replace(_with_listings(found, listings), missed=tuple(missed))

    def _holds(self, path: str, languages: frozenset[str]) -> bool:
        """Whether `path` is a file of `languages`', a folder of the project's sources, or a glob that matches some."""
        if path in self.paths:
            return self.of_path.get(path) in languages
        return path in self.directories or bool(_GLOB.search(path) and self.matches(path))

    def _missing(self, valued: bool, word: str, path: str, languages: frozenset[str]) -> bool:
        """Whether a word a command is given, that is no file or folder of `languages`' (see `named`), is a path that
        holds none of their files: a file of the project's in another language, or what looks like a path (a `/` in
        it, or a file's suffix: `LICENSE.md`) and isn't one of theirs. Not an option, nor what may be the value of
        the option before it (`valued`, see `option_value`), unless it has a suffix of theirs (`--output-file
        reports/out.txt` is a value; `--check missing.py` is not); a word without either (`app`) may be a module or a
        target, so it says nothing."""
        if languages.isdisjoint(self.languages.values()):
            return False  # no source file of theirs is recorded (a docs site's Markdown): what holds them is not known
        suffix = PurePosixPath(word).suffix
        ours = bool(suffix) and self.languages.get(suffix) in languages
        if word.startswith("-") or "://" in word or (valued and not ours):
            return False
        return path in self.paths or "/" in word or bool(suffix)

    def unmade(self, command: Command, tool: Tool) -> str | Unknown:
        """Why a run of tests checks nothing: no path it reads (see `_read_paths`) is in the repository or made by an
        earlier step of its job, and one at least is a path; unknown when one may be, but whether it is there is not
        known (a glob no file of the repository matches); else "" (upstream #476). A word that is still a variable
        (`"$@"`, `$TESTS`) is not judged: a run given only such words is kept as it is."""
        if not self.tracked.known:
            return ""
        found = [(word, state) for word in self._runner_paths(command) if (state := self._there(command, word))]
        if not found or any(state == _THERE for _, state in found):
            return ""
        if unknown := [word for word, state in found if state == _UNKNOWN]:
            reason = f"whether a path it names is there when it runs is not known: {', '.join(unknown)}"
            return Unknown(
                origin=command.origin,
                subject=f"the {tool.name} run",
                reason=reason,
                hides="settings",
                tools=(tool.name,),
            )
        named = ", ".join(word for word, _ in found)
        return f"no path it names is in the repository or made by an earlier step of its job: {named}"

    def _there(self, command: Command, word: str) -> str:
        """Whether a word a run of tests reads is a path that is there when it runs (`_THERE`), one that is not
        (`_MISSING`), or one whose existence can't be known (`_UNKNOWN`); "" for a word that is not judged: a variable
        (or one in a folder that is), a bare word that may be a test's name, a path outside the project."""
        # A variable that is not resolved is not judged (the maintainer's call on upstream #476): its run is kept.
        if _variable(word) or (command.directory or "").startswith("$"):
            return ""
        if word.startswith("/") or "://" in word:
            return _MISSING if word == "/dev/null" else ""
        # pytest's `tests/test_app.py::test_x` names a test in a file; Go's `./...` is a folder and below.
        path = _joined(command.directory or ".", word.partition("::")[0].removesuffix("/...").rstrip("/") or ".")
        if path.startswith(("/", "..")):
            return ""
        if self.tracked.holds(path) or self._made_before(command, path):
            return _THERE
        # A word with neither a folder nor a suffix (`app`, `[],`) may be a test's name, or text that is no path.
        if "/" not in word and not PurePosixPath(word).suffix:
            return ""
        return _UNKNOWN if _GLOB.search(path) else _MISSING

    def _made_before(self, command: Command, path: str) -> bool:
        """Whether an earlier step of the command's job makes `path`: it names the path, a folder it is in, or a path in
        it (`mkdir -p build`, `cmake -B build`, `g++ -o build/tests`), or it is a build, which may make any path but
        what builds read (see `_builds`)."""
        job = self.jobs.get(command.job, [])
        before = job[: next((at for at, found in enumerate(job) if found is command), len(job))]
        # A launcher that runs the command (`python -m pytest gone/` runs `pytest gone/`) makes nothing it names.
        earlier = [found for found in before if not _launches(found, command)]
        if any(_builds(found) for found in earlier) and not self._read_by_builds(path):
            return True
        made = (found for before in earlier for found in _named_paths(before) if not self.tracked.holds(found))
        return any(within(path, found) or within(found, path) for found in made)

    def _read_by_builds(self, path: str) -> bool:
        """Whether `path` is a source file of the project's languages, or a build file, by its suffix: what a build
        reads, never what it makes (see `_builds`)."""
        suffix = PurePosixPath(path).suffix
        return bool(suffix) and (suffix in self.languages or any(build.endswith(suffix) for build in self.builds))

    def unreached(self, run: ToolRun, said: Iterable[str]) -> str:
        """Why `run` reaches no file of its languages in its scope, when what its settings (or what runs it) exclude,
        or alone include, leaves it none (upstream #477: `.prettierignore` holding `*`): the settings `said`; else ""
        (and "" when its scope holds none of their files)."""
        held, reached = self._reached(run)
        return f"{BY_SETTINGS}leave it no file to check: {'; '.join(said)}" if held and not reached else ""

    def missed_languages(self, run: ToolRun) -> frozenset[str]:
        """The languages of `run` whose files its scope holds, none of which it reaches, when what its settings (or
        what runs it) exclude, or alone include, leaves it some file: a linter MegaLinter runs over its descriptor's
        files (`CPP_CLANG_FORMAT`, the C++ ones) checks no C file (upstream #565)."""
        held, reached = self._reached(run)
        return frozenset(held - reached) if reached else frozenset()

    def _reached(self, run: ToolRun) -> tuple[set[str], set[str]]:
        """The languages of `run` whose files its scope holds, and those it reaches a file of, when what its settings
        (or what runs it) exclude, or alone include, selects its files; nothing when nothing does."""
        held: set[str] = set()
        reached: set[str] = set()
        if not (run.excluded or run.included):
            return held, reached
        for path, language in self.of_path.items():
            if language in run.languages and language not in reached and any(within(path, s) for s in run.scope):
                held.add(language)
                if run.reaches(path):
                    reached.add(language)
        return held, reached

    def matches(self, pattern: str) -> bool:
        return any(globbed(path, pattern) for path in self.paths)

    def foreign(self, command: Command, languages: frozenset[str]) -> bool:
        """Whether the command names source files of `languages`, all of them written by the job and none the
        project's: a tool run on a file CI wrote (`ormolu -m check test.hs`, to try a release) covers none of the
        project's code."""
        named = [
            word
            for word in resolved(command)[1:]
            if not word.startswith("-") and self.languages.get(PurePosixPath(word).suffix) in languages
        ]
        directory = command.directory or "."
        written = self.written.get(command.job, set())
        return bool(named) and all(word in written and _joined(directory, word) not in self.paths for word in named)


def _joined(directory: str, path: str) -> str:
    return str(PurePosixPath(directory) / path.removeprefix("./")).removeprefix("./")


def _claimed(tool: Tool, command: Command, facts: Facts) -> Run | Unknown | None:
    """The run of `tool` that `command` is, if any; unknown when a command line it reads does not split into words."""
    try:
        return tool.claims(command, facts)
    except ShellSyntaxError as error:
        reason = f"a command line it reads does not split into words: {error}"
        return Unknown(
            origin=command.origin, subject=f"the {tool.name} run", reason=reason, hides="settings", tools=(tool.name,)
        )


def _required(tool: Tool, command: Command) -> Unknown:
    """Whether a command runs `tool`, when it runs only under a requirement the checkout does not settle."""
    reason = f"{command.line!r} runs only if {command.requires}"
    return Unknown(
        origin=command.origin, subject=f"the {tool.name} run", reason=reason, hides="settings", tools=(tool.name,)
    )


def checks_nothing(command: Command, facts: Facts) -> str:
    """Why `command` checks no code whatever program it runs, else "" (upstream #576): an option that only prints
    something (`cmake -Werror --version`: see `_inert`), or a C or C++ compiler given only inputs that are not there
    when it runs (`g++ -Werror /dev/null`, a file neither in the repository nor made by an earlier step of its job).
    What it says (its compiler flags) is in place nowhere."""
    if why := _inert(command):
        return why
    argv = resolved(command)
    if not argv or not COMPILERS.match(argv[0]):
        return ""
    sources = facts.shared("sources", lambda: _Sources(facts))
    inputs = _compiler_inputs(argv)
    states = [state for word in inputs if (state := sources._there(command, word))]
    if not states or any(state != _MISSING for state in states):
        return ""
    return f"no input it compiles is in the repository or made by an earlier step of its job: {', '.join(inputs)}"


def _compiler_inputs(argv: tuple[str, ...]) -> tuple[str, ...]:
    """The words a C or C++ compiler's command line gives it as inputs: those that are no option, nor the value of one
    of its options that take the next word (policy/inert_commands.toml's `compiler_valued_options`)."""
    valued = frozenset(policy_tables.load("inert_commands")["compiler_valued_options"]["options"])
    inputs: list[str] = []
    words = iter(argv[1:])
    for word in words:
        if word in valued:
            next(words, None)
        elif not word.startswith("-") and not (word.startswith("/") and len(word) > 1 and word[1:2].isupper()):
            inputs.append(word)
    return tuple(inputs)


def tool_runs(facts: Facts, tools: Iterable[Tool]) -> Iterator[ToolRun | InertRun | Unknown]:
    """The run of each tool among `tools` that each command of `facts` is; unknown when a command line the tool reads
    (in its settings) does not split into words; inert when the command checks no code (see `InertRun`)."""
    from project_validator.facts.testing import NoTestSelected

    tools = tuple(tools)
    sources = _Sources(facts)
    scopes = functools.cache(lambda name: _scoped(name, facts))
    selects = {(found.origin, found.job, found.words): found for found in facts.of(NoTestSelected)}
    for command in facts.of(Command):
        if runs_nothing(command):
            continue  # a tool it names is not run, whatever claims the words it prints
        inert = _inert(command)
        nothing = selects.get((command.origin, command.job, command.words))
        for tool in tools:
            run = _claimed(tool, command, facts)
            if isinstance(run, Unknown):
                yield run
            elif run is not None and any(run.provides.values()):
                why = inert or (nothing.reason if nothing and set(run.provides) <= nothing.aspects else "")
                yield from _judged(tool, command, run, why, sources, scopes(tool.name))


def _judged(
    tool: Tool, command: Command, run: Run, inert: str, sources: _Sources, scoped: _Scope
) -> tuple[ToolRun | InertRun | Unknown, ...]:
    """The run of `tool` that `command` is; inert when the command checks no code (`inert` says why when its options
    do: see `InertRun`), its own settings exclude every file it would check, or no path a run of tests reads is there
    (see `_unmade`), and for the languages of which they leave it no file (see `_narrowed`); unknown when it runs only
    under a requirement the checkout does not settle, or whether a path a run of tests reads is there is not known."""
    missed = inert or run.inert or _missed(tool, command, run, sources.named(command, tool.languages))
    if isinstance(why := missed or _unmade(tool, command, run, sources), Unknown):
        return (why,)
    if why:
        return (InertRun(origin=command.origin, job=command.job, tool=tool.name, languages=tool.languages, reason=why),)
    if command.requires:
        return (_required(tool, command),)
    options = _excluded_by_options(tool.name, command)
    found = _tool_run(tool, command, run, sources, replace(scoped, excluded=(*scoped.excluded, *options.excluded)))
    selected = _selected_by(command)
    said = (*scoped.said, *options.said, *selected)
    if why := sources.unreached(found, said):
        return (InertRun(origin=command.origin, job=command.job, tool=tool.name, languages=tool.languages, reason=why),)
    return _narrowed(found, sources.missed_languages(found), said)


def _selected_by(command: Command) -> tuple[str, ...]:
    """What what runs `command` says of the files it gives it (a pre-commit hook's `files:` and `exclude:`, the file
    types of a linter MegaLinter runs), as the patterns it selects them by and excludes them by."""
    said = (("selects", command.included), ("excludes", command.excluded))
    return tuple(
        f"what runs it {verb}: {', '.join(found[1] for found in patterns)}" for verb, patterns in said if patterns
    )


def _narrowed(found: ToolRun, missed: frozenset[str], said: Iterable[str]) -> tuple[ToolRun | InertRun, ...]:
    """A run that reaches files of only some of its languages runs for those alone: of each of the others, it checks
    nothing, as what selects its files says (upstream #565)."""
    if not missed:
        return (found,)
    why = f"{BY_SETTINGS}leave it no file of {', '.join(sorted(missed))} to check: {'; '.join(said)}"
    narrowed = replace(found, languages=found.languages - missed)
    return narrowed, InertRun(origin=found.origin, job=found.job, tool=found.tool, languages=missed, reason=why)


def _tool_run(tool: Tool, command: Command, run: Run, sources: _Sources, scoped: _Scope) -> ToolRun:
    """The run of `tool` that `command` is: what it provides, where, and what it reaches there."""
    named = sources.named(command, tool.languages)
    excluded, included = scoped.excluded, scoped.included
    return ToolRun(
        origin=command.origin,
        job=command.job,
        tool=tool.name,
        languages=tool.languages,
        provides={aspect: levels for aspect, levels in run.provides.items() if levels},
        scope=() if sources.foreign(command, tool.languages) else _scope(command),
        read=run.read,
        via=command.via,
        heuristic=run.heuristic or (command.directory or "").startswith("$"),
        advisory=advisory_of(command) or run.advisory,
        ungated=run.ungated,
        paths=named.paths,
        unread=named.unread,
        excluded=(*excluded, *command.excluded, *((".", pattern, ANCHORED) for pattern in named.excluded)),
        # Files what runs it gives it alone (a pre-commit hook's `files:`) are named on its command line, which tools
        # take over the files their own settings name.
        included=command.included or included,
    )


def provided(aspect: str, *levels: str | None, read: Iterable[Setting | str] = (), heuristic: bool = False) -> Run:
    """A run that provides the `levels` of `aspect` that are not None, from the settings (or files) `read`; it is
    heuristic when one of those settings is."""
    read = tuple(read)
    paths = (found.path if isinstance(found, Setting) else found for found in read)
    guessed = any(isinstance(found, Setting) and found.heuristic for found in read)
    return Run(
        provides={aspect: frozenset(level for level in levels if level is not None)},
        read=tuple(dict.fromkeys(paths)),
        heuristic=heuristic or guessed,
    )


__all__ = [
    "ANCHORED",
    "BY_SETTINGS",
    "GLOB",
    "REGEX",
    "Claim",
    "Condition",
    "Definition",
    "InertRun",
    "Levels",
    "Run",
    "Scoping",
    "Tool",
    "ToolRun",
    "advisory_of",
    "all_of",
    "any_of",
    "by_settings",
    "combined",
    "defined_by",
    "either",
    "handling",
    "known_tools",
    "owner",
    "provided",
    "runs_nothing",
    "setting_off",
    "settings_read",
    "starts",
    "tool_runs",
    "tools_for",
    "undone",
    "unless_off",
    "when",
    "with_option",
    "within",
]
