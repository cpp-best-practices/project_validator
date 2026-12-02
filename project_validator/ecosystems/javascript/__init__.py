"""JavaScript: packaged with package.json (npm, pnpm, yarn, bun) or deno.json, judged by the Node.js, Deno and Bun
versions CI runs.

TypeScript is a separate language and ecosystem (`project_validator.ecosystems.typescript`) built on JavaScript's
platform: it shares this profile's build systems, runtimes and tools (their `JS_LANGUAGES` are both), and only
TypeScript is asked for type checking, its defining gate. JavaScript tool configuration (`eslint.config.js`) in a
TypeScript project is configuration, not JavaScript code.

Much of a JavaScript project's tooling runs through the scripts of its package.json (`npm run lint`), so the scripts
CI runs count as CI configuration wherever a rule reads more than CI configuration.
"""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator import yaml_support
from project_validator.core import Context, Project
from project_validator.ecosystems.model import (
    OWN_ACTION,
    OWN_ACTION_DEFINITION,
    VERSION_FILE_CONTENTS,
    BuildSystem,
    Ecosystem,
    subcommands,
    toolchain_patterns,
)
from project_validator.evidence import json_value
from project_validator.facts import Command, Fact, Facts, Origin, Unknown, resolved
from project_validator.facts.arguments import has_option, option_values, positional, program, starts_with
from project_validator.facts.audit import audited, auditor
from project_validator.facts.axes import versions_axis
from project_validator.facts.coverage import Granularity, coverage_tool, gated_by, measured, reported
from project_validator.facts.dependencies import Dependencies, PackageManager, lockfile_reader, manifest_reader
from project_validator.facts.exit_status import POSIX
from project_validator.facts.expansion import (
    CommandExpander,
    Expansion,
    Launched,
    Script,
    found_at,
    joined,
    launcher,
)
from project_validator.facts.formatting import Enforcement, flagged, format_tool
from project_validator.facts.history import package_version_reader
from project_validator.facts.licenses import declared_license_reader
from project_validator.facts.outputs import BuildOutput, directories, ignored_at_top_level
from project_validator.facts.practices import Practice, PracticeName, Requirement, Wording, always, met, required
from project_validator.facts.settings import (
    Read,
    SettingsReader,
    file_reader,
    json_settings,
    matched_settings,
    plain,
    settings,
    unreadable,
)
from project_validator.facts.testing import TestFiles, test_runner, tested, tests_of
from project_validator.facts.tools import Claim, Run, Tool, all_of, defined_by, known_tools, starts, when, with_option
from project_validator.facts.versions import declared_version_reader, pinned_file
from project_validator.text import pattern, strip_json_comments
from project_validator.tools.audits import multi_ecosystem_audits
from project_validator.tools.prettier import prettier_tool

JAVASCRIPT = "JavaScript"
TYPESCRIPT = "TypeScript"
PACKAGE_JSON = "package.json"
PNPM_WORKSPACE = "pnpm-workspace.yaml"
DENO_CONFIG_FILES = ("deno.json", "deno.jsonc")
# A package.json that names what it provides is a JavaScript package, even before any source is found.
ENTRY_POINTS = ("main", "module", "exports", "bin")


def _manifest(text: str) -> dict[str, object]:
    """A package.json's fields; none when it is not a JSON object."""
    try:
        manifest = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return manifest if isinstance(manifest, dict) else {}


def _strings(value: object) -> Iterator[str]:
    """The strings in a package.json value (an entry point: a path, or a map of conditions to paths)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for found in value.values():
            yield from _strings(found)


def _declared_by_package(_path: str, text: str) -> frozenset[str]:
    """package.json is everywhere, as the tooling of projects in other languages; only a package's entry points (or
    JavaScript sources, recognised by their suffixes) make a project a JavaScript one. A package whose entry points
    are all a native addon (`ast-grep-napi.darwin-arm64.node`, one per platform) holds no JavaScript (upstream
    #483)."""
    manifest = _manifest(text)
    entries = [found for key in ENTRY_POINTS if key in manifest for found in _strings(manifest[key])]
    is_package = any(key in manifest for key in ENTRY_POINTS) and not (
        entries and all(e.endswith(".node") for e in entries)
    )
    return frozenset({JAVASCRIPT}) if is_package else frozenset()


def _named_package(text: str) -> bool:
    """Whether a package.json below another is a package of its own: one with a name, not one that only marks its
    directory's modules (`{"type": "module"}` in `dist/`)."""
    return "name" in _manifest(text)


def _pnpm_packages(text: str) -> tuple[str, ...]:
    """The packages a pnpm-workspace.yaml declares (`packages:`, globs; `!` before one leaves it out)."""
    try:
        declared = yaml_support.load(text)
    except yaml_support.YamlError:
        return ()
    packages = declared.get("packages") if isinstance(declared, dict) else None
    return tuple(str(pattern) for pattern in packages) if isinstance(packages, list) else ()


def _declared_workspace(text: str) -> tuple[str, ...]:
    """The workspace members a package.json or a pnpm-workspace.yaml declares, each a unit of its own."""
    return _workspaces(text) or _pnpm_packages(text)


def _path_dependencies(text: str) -> tuple[str, ...]:
    """The directories of the packages a package.json depends on by path (`file:../x`, `link:../x`)."""
    manifest = _manifest(text)
    tables = (manifest.get(kind) for kind in ("dependencies", "devDependencies", "peerDependencies"))
    specs = (spec for table in tables if isinstance(table, dict) for spec in table.values() if isinstance(spec, str))
    return tuple(dict.fromkeys(spec.partition(":")[2] for spec in specs if spec.startswith(("file:", "link:"))))


def _workspaces(text: str) -> tuple[str, ...]:
    """The workspaces a package.json declares (npm, yarn and bun: `workspaces`, as a list or under `packages`)."""
    found = _manifest(text).get("workspaces")
    if isinstance(found, dict):
        found = found.get("packages")
    return tuple(str(member) for member in found) if isinstance(found, list) else ()


NPM = BuildSystem(
    name="npm",
    files=(PACKAGE_JSON, PNPM_WORKSPACE),
    declared_languages=_declared_by_package,
    members=_declared_workspace,
    standalone=_named_package,
    path_dependencies=_path_dependencies,
)
DENO = BuildSystem(name="Deno", files=DENO_CONFIG_FILES, languages=frozenset({TYPESCRIPT}))


def _json_strings(value: object) -> dict[str, str]:
    return {key: item for key, item in value.items() if isinstance(item, str)} if isinstance(value, dict) else {}


# `npm test`, `npm run lint`, `pnpm lint`, `yarn run lint`, `bun run lint`, `deno task lint`.
RUNS_SCRIPT = re.compile(
    r"\bnpm\s+(?:run(?:-script)?\s+(?P<npm>[\w:.-]+)|(?P<npm_lifecycle>test|t|start)\b)"
    r"|\b(?:pnpm|yarn)\s+(?:run\s+)?(?P<pnpm>[\w:.-]+)"
    r"|\bbun\s+run\s+(?P<bun>[\w:.-]+)"
    r"|\bdeno\s+task\s+(?P<deno>[\w:.-]+)"
)
NPM_LIFECYCLE_ALIASES = {"t": "test"}


# How a command names the package script it runs: the scripts npm runs by name, and the commands each package
# manager has besides `run` (which it does not take for script names).
_NPM_SCRIPT_COMMANDS = {
    "test": "test",
    "t": "test",
    "tst": "test",
    "start": "start",
    "stop": "stop",
    "restart": "restart",
}
_NPM_RUN = frozenset({"run", "run-script", "rum", "urn"})
_OWN_COMMANDS = {
    "pnpm": frozenset({"install", "i", "add", "remove", "update", "exec", "dlx", "audit", "outdated", "list", "why"}),
    "yarn": frozenset({"install", "add", "remove", "upgrade", "up", "exec", "dlx", "audit", "npm", "workspaces"}),
    "bun": frozenset({"install", "i", "add", "remove", "update", "x", "test", "build", "pm", "audit", "outdated"}),
    "nub": frozenset({"install", "i", "add", "remove", "update", "exec", "x"}),
}
_DIRECTORY_OPTIONS = frozenset({"--prefix", "--cwd", "-C", "--dir"})


@dataclass(frozen=True, slots=True)
class _ScriptRun:
    name: str
    directory: str | None
    # Named with `run` (or npm's own `test`), so it must exist; pnpm, yarn and bun run a binary of a name that is not
    # a script.
    explicit: bool


# Options that select workspace packages, with the value they take.
_SELECTION_OPTIONS = frozenset({"--filter", "-F", "--workspace", "-w"})


def _script_named(argv: tuple[str, ...]) -> _ScriptRun | None:
    words, options = positional(argv, _DIRECTORY_OPTIONS | _SELECTION_OPTIONS)
    if not words:
        return None
    directory = next((value for name, value in options.items() if value and name in _DIRECTORY_OPTIONS), None)
    program, first = argv[0], words[0]
    if first in _NPM_RUN:
        return _ScriptRun(words[1], directory, explicit=True) if len(words) > 1 else None
    if program == "npm":
        return (
            _ScriptRun(_NPM_SCRIPT_COMMANDS[first], directory, explicit=True) if first in _NPM_SCRIPT_COMMANDS else None
        )
    return None if first in _OWN_COMMANDS[program] else _ScriptRun(first, directory, explicit=False)


def workspace_members(context: Context, directory: str | None) -> list[str]:
    """The directories of the workspace packages the package.json (or pnpm-workspace.yaml) in `directory` declares."""
    patterns = (
        list(_workspaces(context.project.read_text(path)))
        if context.project.exists(path := joined(directory, PACKAGE_JSON))
        else []
    )
    if context.project.exists(pnpm := joined(directory, PNPM_WORKSPACE)):
        patterns += _pnpm_packages(context.project.read_text(pnpm))
    globs = [joined(directory, pattern.rstrip("/")) for pattern in patterns if not pattern.startswith("!")]
    manifests = (path for path in context.project.files() if path.endswith(f"/{PACKAGE_JSON}"))
    members = (str(PurePosixPath(path).parent) for path in manifests)
    return sorted({member for member in members if any(fnmatchcase(member, glob) for glob in globs)})


# Options that run a script in every workspace package (or the ones a filter names, all of which are taken).
_WORKSPACE_FLAGS = frozenset({"-r", "--recursive", "--filter", "-F", "--workspaces", "-ws", "--workspace", "-w"})


def _selected(command: Command, context: Context, members: list[str]) -> list[str]:
    """The workspace packages a command's `--filter` or `--workspace` options name, each by its name or directory;
    every package when one names none exactly (a pattern, `./packages/a...`, or no such option)."""
    selections = option_values(command.argv, *_SELECTION_OPTIONS)
    by_selection = {
        **{posixpath.normpath(member): member for member in members},
        **{name: member for member in members if isinstance(name := _package_name(context, member), str)},
    }
    chosen = [by_selection.get(posixpath.normpath(value) if "/" in value else value) for value in selections]
    if not chosen or None in chosen:
        return members
    return [member for member in members if member in chosen]


def _package_name(context: Context, member: str) -> object:
    return json_value(context, joined(member, PACKAGE_JSON), "name")


# pnpm runs every script whose name a `/regular expression/` matches (`pnpm run "/^build:.*/"`).
_SCRIPT_PATTERN = re.compile(r"/(.+)/")


def _matching(program: str, name: str, scripts: Mapping[str, str]) -> list[str]:
    """The scripts that `name` runs, of a package's `scripts`: that one, or for pnpm those its regular expression
    matches (re.error: it does not compile)."""
    expression = _SCRIPT_PATTERN.fullmatch(name) if program == "pnpm" else None
    if expression is None:
        return [name] if name in scripts else []
    pattern = re.compile(expression[1])
    return [script for script in scripts if pattern.search(script)]


def _in_workspaces(command: Command, context: Context, name: str) -> list[Expansion]:
    """The script `name` of each workspace package that has it, of those its options select."""
    found: list[Expansion] = []
    for member in _selected(command, context, workspace_members(context, command.directory)):
        path = joined(member, PACKAGE_JSON)
        scripts = _json_strings(json_value(context, path, "scripts"))
        for script in _matching(command.argv[0], name, scripts):
            origin = Origin(path=path, at=("scripts", script))
            found.append(Script(text=scripts[script], origin=origin, directory=member, shell=POSIX))
    return found


def _package_scripts(command: Command, context: Context) -> Iterator[Expansion] | None:
    """`npm test`, `npm run lint`, `pnpm lint`, `yarn run lint`, `bun run lint`: the package.json scripts they run,
    with npm's and yarn's pre and post scripts around them; with `-r`, `--filter` or `--workspaces`, the scripts of
    the workspace packages."""
    if not command.argv or command.argv[0] not in ("npm", *_OWN_COMMANDS) or not (run := _script_named(command.argv)):
        return None
    try:
        if any(word.partition("=")[0] in _WORKSPACE_FLAGS for word in command.argv[1:]):
            return iter(_in_workspaces(command, context, run.name))
        path = joined(run.directory or command.directory, PACKAGE_JSON)
        scripts = _json_strings(json_value(context, path, "scripts"))
        matching = _matching(command.argv[0], run.name, scripts)
    except re.error as error:
        reason = f"{run.name} is not a regular expression: {error}"
        return iter((Unknown(origin=command.origin, subject=f"the script {run.name}", reason=reason),))
    if not matching:
        return _no_script(command, run, path)
    prefixes = ("pre", "", "post") if command.argv[0] in ("npm", "yarn") else ("",)
    names = [f"{prefix}{script}" for script in matching for prefix in prefixes]
    return (
        # A package manager runs a script with `sh -c`.
        Script(text=scripts[name], origin=Origin(path=path, at=("scripts", name)), directory=run.directory, shell=POSIX)
        for name in names
        if name in scripts
    )


def _no_script(command: Command, run: _ScriptRun, path: str) -> Iterator[Expansion] | None:
    """What a command runs that names no script of the package.json at `path`: a file (bun's), a binary (one not
    named with `run`), or no script, which is unknown."""
    if command.argv[0] == "bun" and run.name.endswith(SOURCE_SUFFIXES):
        return None  # `bun run benchmark.ts` runs the file (upstream #486)
    if not run.explicit:
        return _binary(command, run)
    return iter((Unknown(origin=command.origin, subject=f"the script {run.name}", reason=f"{path} has none"),))


def _binary(command: Command, run: _ScriptRun) -> Iterator[Expansion] | None:
    """`yarn c8 yarn test`, where the package has no script c8: the c8 binary it runs, as `yarn exec c8 yarn test`
    does (prettier, upstream #188)."""
    if run.name not in command.argv:
        return None
    return iter((Launched(argv=command.argv[command.argv.index(run.name) :]),))


PACKAGE_SCRIPTS = CommandExpander(name="package.json scripts", expand=_package_scripts)
# The programs a package script runs that are the shell's, or the package managers' and Node's own: none is a
# dependency's binary.
_SHELL_PROGRAMS = frozenset(
    {"node", "npm", "npx", "yarn", "pnpm", "bun", "deno", "sh", "bash", "echo", "cd", "rm", "cp", "mv", "mkdir", "cat"}
    | {"test", "[", "true", "false", "exit", "export", "set", "env", "git", "ln", "touch", "sleep", "printf", "exec"}
)
# A dependency installed from a source the validator does not read: a git repository, a URL, or GitHub's shorthand.
_UNREAD_SOURCE = re.compile(r"^(?:git(?:\+[a-z]+)?:|https?:|github:|gitlab:|bitbucket:|[\w.-]+/[\w.-]+(?:#.*)?$)")


def _unread_program(command: Command, context: Context) -> Iterator[Expansion] | None:
    """A package script's program that no tool the validator knows is, in a package with a dependency installed from
    git or a URL, which may provide it: what it runs is unknown, for the package's languages only (OAI's `test`
    script runs `oai-spec-test`, from a git dependency, upstream #273). A program named for a registry dependency is
    that dependency's binary."""
    if not command.origin.path.endswith(PACKAGE_JSON) or command.origin.at[:1] != ("scripts",):
        return None
    argv = resolved(command)
    if not argv or "/" in argv[0] or argv[0] in _SHELL_PROGRAMS:
        return None
    specs = {
        name: spec
        for field in DEPENDENCY_FIELDS
        for name, spec in _json_strings(json_value(context, command.origin.path, field)).items()
    }
    unread = [name for name, spec in specs.items() if _UNREAD_SOURCE.match(spec)]
    if not unread or (argv[0] in specs and argv[0] not in unread):
        return None
    if any(tool.claims(command, Facts()) for tool in known_tools()):
        return None
    reason = (
        f"no tool the validator knows is it, and it may come from {unread[0]} ({specs[unread[0]]}), which is not read"
    )
    return iter(
        (Unknown(origin=command.origin, subject=f"the program {argv[0]}", reason=reason, languages=JS_LANGUAGES),)
    )


UNREAD_PROGRAMS = CommandExpander(name="package script programs from unread dependencies", expand=_unread_program)
# Monorepo task runners, which run a script in each workspace package that has it.
_TASK_RUNNERS = frozenset({"turbo", "lerna", "nx"})
_TASK_OPTIONS = frozenset({"-t", "--target", "--targets", "--filter", "--scope", "--projects", "-p", "--parallel"})


def _tasks(runner: str, words: list[str], options: dict[str, str]) -> list[str]:
    """The tasks a task runner runs: `turbo run a b` (or `turbo a b`), `lerna run a`, `nx run-many -t a,b`."""
    if runner == "nx":
        targets = options.get("-t") or options.get("--target") or options.get("--targets") or ""
        return [task for task in targets.split(",") if task] if words[:1] in (["run-many"], ["affected"]) else []
    if words[:1] == ["run"]:
        return words[1:]
    return words if runner == "turbo" else []


def _workspace_tasks(command: Command, context: Context) -> list[Expansion] | None:
    """Each workspace package's script for each task a monorepo task runner runs."""
    argv = resolved(command)
    if (runner := program(argv)) not in _TASK_RUNNERS:
        return None
    words, options = positional(argv, _TASK_OPTIONS)
    return [found for task in _tasks(runner, words, options) for found in _in_workspaces(command, context, task)]


WORKSPACE_TASKS = CommandExpander(name="workspace task runners", expand=_workspace_tasks)


def _task(value: object) -> str | None:
    if isinstance(value, dict):
        value = value.get("command")
    return value if isinstance(value, str) else None


_DENO_TASK_OPTIONS = frozenset({"--cwd", "--config", "-c", "--filter", "-f"})


def _deno_tasks(command: Command, context: Context) -> Iterator[Expansion] | None:
    """`deno task lint`, `deno task --cwd sub --config deno.json build`: the task in deno.json (or deno.jsonc), of
    the directory `--cwd` names, or the file `--config` names there; the task runs in that directory."""
    if command.argv[:2] != ("deno", "task"):
        return None
    words, options = positional(command.argv[1:], _DENO_TASK_OPTIONS)
    if not words:
        return None
    name, directory = words[0], joined(command.directory, options.get("--cwd") or ".")
    named = options.get("--config") or options.get("-c")
    path = found_at(context, directory, [named] if named else DENO_CONFIG_FILES)
    if path is None or (text := _task(json_value(context, path, "tasks", name, comments=True))) is None:
        return iter((Unknown(origin=command.origin, subject=f"the task {name}", reason="no deno.json defines it"),))
    return iter((Script(text=text, origin=Origin(path=path, at=("tasks", name)), directory=directory),))


DENO_TASKS = CommandExpander(name="deno.json tasks", expand=_deno_tasks)


JS_LANGUAGES = frozenset({JAVASCRIPT, TYPESCRIPT})
PRETTIER_CONFIG_FILES = tuple(
    f"{stem}{suffix}"
    for stem, suffixes in (
        (".prettierrc", ("", ".json", ".json5", ".yaml", ".yml", ".toml", ".js", ".cjs", ".mjs", ".ts")),
        ("prettier.config", (".js", ".cjs", ".mjs", ".ts", ".cts", ".mts")),
    )
    for suffix in suffixes
)


def _read_prettier_key(path: str, text: str) -> Iterator[Fact]:
    """The `prettier` key of package.json: its options, or the name of a shared configuration."""
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        yield unreadable("prettier", path, error)
        return
    if isinstance(document, dict) and "prettier" in document:
        yield from settings("prettier", path, (("prettier", plain(document["prettier"])),))


PRETTIER_FILES = file_reader("prettier", PRETTIER_CONFIG_FILES)
PRETTIER_IN_PACKAGE_JSON = SettingsReader(name="package.json prettier", files=(PACKAGE_JSON,), read=_read_prettier_key)
BIOME_FILES = file_reader("biome", ("biome.json", "biome.jsonc"))
DPRINT_FILES = file_reader("dprint", ("dprint.json", ".dprint.json"))
OXFMT_FILES = file_reader("oxfmt", (".oxfmtrc.json", ".oxfmtrc.jsonc"))

# Every one of them has a default style, so a configuration file is not needed.
PRETTIER = prettier_tool(JS_LANGUAGES)
DENO_FMT = format_tool(
    name="deno fmt",
    languages=JS_LANGUAGES,
    can={Enforcement.CHECK: "deno fmt --check", Enforcement.APPLY: "deno fmt"},
    formats=flagged(("deno", "fmt"), checks=("--check",)),
    style=defined_by(),
)
OXFMT = format_tool(
    name="oxfmt",
    languages=JS_LANGUAGES,
    can={Enforcement.CHECK: "oxfmt --check", Enforcement.APPLY: "oxfmt"},
    formats=flagged(("oxfmt",), checks=("--check", "--list-different")),
    style=defined_by(files=("oxfmt",)),
)
DPRINT = format_tool(
    name="dprint",
    languages=JS_LANGUAGES,
    can={Enforcement.CHECK: "dprint check", Enforcement.APPLY: "dprint fmt"},
    formats=flagged(("dprint", "check"), ("dprint", "fmt"), checks=("check",)),
    style=defined_by(files=("dprint",)),
)

JS_SUFFIXES = (".js", ".mjs", ".cjs", ".jsx")
TS_SUFFIXES = (".ts", ".mts", ".cts", ".tsx")
SOURCE_SUFFIXES = (*JS_SUFFIXES, *TS_SUFFIXES)
# app.test.ts, app.spec.js, app_test.ts (Deno), any source in a __tests__ directory (Jest), or in a top-level test/
# (mocha's and node's default: express, got).
JS_TEST_FILES = TestFiles(
    name="*.test.*, *.spec.*, __tests__/ or test/ files",
    languages=JS_LANGUAGES,
    path=re.compile(r"(?:^|/)(?:[^/]*(?:[._]test|\.spec)\.[^/]+|__tests__/.+)$|^tests?/[^/]+\.[cm]?[jt]sx?$"),
)
# QUnit's CLI runs its tests in node (underscore's `qunit test/`, upstream #482).
_JS_RUNNERS = frozenset({"jest", "vitest", "mocha", "ava", "borp", "qunit"})
# A runner's entry point that node runs (Jest's documented ESM invocation, `node ./node_modules/jest/bin/jest.js`).
_RUNNER_ENTRY = re.compile(r"(?:^|/)(?:jest/bin/jest|vitest/vitest|mocha/bin/_?mocha|ava/entrypoints/cli)\.[cm]?js$")


def _node_runs_tests(argv: tuple[str, ...]) -> bool:
    """`node --test`, node running a runner's entry point, or node running the test directory (`node test`)."""
    words = [word for word in argv[1:] if not word.startswith("-")]
    return "--test" in argv or any(_RUNNER_ENTRY.search(word) for word in words) or words[:1] in (["test"], ["test/"])


def _js_tests(command: Command, _facts: Facts) -> Run | None:
    """jest, vitest, mocha, ava, borp, qunit, `playwright test`, `node --test`, `deno test`, `bun test` or Vite+'s `vp
    test`, its vitest (koel, upstream #482)."""
    argv = resolved(command)
    name = program(argv)
    runs = (
        name in _JS_RUNNERS
        or starts_with(argv, ("playwright", "test"), ("deno", "test"), ("bun", "test"), ("vp", "test"))
        or (name == "node" and _node_runs_tests(argv))
    )
    return tested() if runs else None


JS_TESTS = test_runner(
    name="a JavaScript test runner",
    languages=JS_LANGUAGES,
    how="jest, vitest, mocha, node --test, deno test, bun test or playwright (or npm test)",
    runs=_js_tests,
    tests=tests_of(JS_TEST_FILES.name),
)


JEST_CONFIG_FILES = tuple(f"jest.config.{suffix}" for suffix in ("js", "cjs", "mjs", "ts", "mts", "cts", "json"))
VITEST_CONFIG_FILES = tuple(
    f"{tool}.config.{suffix}" for tool in ("vitest", "vite") for suffix in ("js", "cjs", "mjs", "ts", "mts", "cts")
)
_JEST_COLLECTS = re.compile(r"[\"']?collectCoverage[\"']?\s*:\s*true\b")
_VITEST_ENABLES = re.compile(r"\bcoverage\s*:\s*\{[^}]*\benabled\s*:\s*true\b")
# Vitest fails a run under `coverage.thresholds` (`thresholds: { branches: 90 }`, or `100: true` for every one); a
# threshold of 0, or `100: false`, fails no run (upstream #477).
_THRESHOLDS_OFF = "coverage.thresholds off"
_ZERO = r"0+(?:\.0*)?\s*[,}]"
_VITEST_THRESHOLDS = {
    **{
        f"coverage.thresholds.{name}": (
            re.compile(rf"\bthresholds\s*:\s*\{{[^}}]*\b(?:{name}\s*:(?!\s*{_ZERO})|100\s*:\s*true\b)"),
            True,
        )
        for name in ("branches", "lines")
    },
    _THRESHOLDS_OFF: (
        re.compile(
            rf"\bthresholds\s*:\s*\{{[^}}]*\b(?:(?:branches|lines|statements|functions)\s*:\s*{_ZERO}|100\s*:\s*false\b)"
        ),
        True,
    ),
}
BOTH = (Granularity.LINE, Granularity.BRANCH)


def _named_config(name: str) -> Callable[[Command], list[str]]:
    """The configuration file a command of the runner `name` names (`--config`), relative to the project."""

    def named(command: Command) -> list[str]:
        argv = resolved(command)
        return (
            [joined(command.directory, path) for path in option_values(argv, "--config", "-c")]
            if program(argv) == name
            else []
        )

    return named


def _runner_settings(
    tool: str, key: str, pattern: re.Pattern[str], more: Mapping[str, tuple[re.Pattern[str], bool]] | None = None
) -> Read:
    """A runner's settings: a JSON configuration (or package.json's `jest`) as written, code matched by `pattern`
    (and the `more` patterns of other keys)."""

    def read(path: str, text: str) -> Iterable[Fact]:
        if path.endswith(PACKAGE_JSON):
            return json_settings(tool, path, text, "jest")
        if path.endswith(".json"):
            return json_settings(tool, path, text)
        return matched_settings(tool, path, text, {key: (pattern, True), **(more or {})})

    return read


JEST_SETTINGS = SettingsReader(
    name="Jest",
    files=(*JEST_CONFIG_FILES, PACKAGE_JSON),
    read=_runner_settings("Jest", "collectCoverage", _JEST_COLLECTS),
    named_by=_named_config("jest"),
)
VITEST_SETTINGS = SettingsReader(
    name="Vitest",
    files=VITEST_CONFIG_FILES,
    read=_runner_settings("Vitest", "coverage.enabled", _VITEST_ENABLES, _VITEST_THRESHOLDS),
    named_by=_named_config("vitest"),
)


def _asks_for_coverage(argv: tuple[str, ...], *flags: str) -> bool:
    return any(word in flags or word in (f"{flag}=true" for flag in flags) for word in argv)


def _test_runner(name: str, tool: str, flags: tuple[str, ...], files: tuple[str, ...], key: str) -> Claim:
    """A test runner that reports coverage when one of `flags` asks it to, or when the configuration it reads (the
    file it is given, else the first of `files`; for Jest, else package.json's `jest`) turns `key` on."""

    def measures(command: Command, facts: Facts) -> Run | None:
        argv = resolved(command)
        if program(argv) != name:
            return None
        candidates = _named_config(name)(command) or [joined(command.directory, file) for file in files]
        configuration = facts.first_file(tool, candidates) or joined(command.directory, PACKAGE_JSON)
        setting = facts.setting(tool, key, paths=[configuration])
        if not _asks_for_coverage(argv, *flags) and (setting is None or setting.value is not True):
            return None
        gated = _thresholds(facts, tool, configuration)
        off = facts.setting(tool, _THRESHOLDS_OFF, paths=[configuration])
        ungated = f"coverage.thresholds of 0 or off in {off.path}" if off is not None else ""
        return reported(*BOTH, gated=gated, read=[setting] if setting is not None else [], ungated=ungated)

    return measures


def _thresholds(facts: Facts, tool: str, configuration: str) -> tuple[Granularity, ...]:
    """The granularities the runner's configuration fails a run under (Vitest's `coverage.thresholds`)."""
    found = {
        granularity
        for granularity, key in ((Granularity.BRANCH, "branches"), (Granularity.LINE, "lines"))
        if (setting := facts.setting(tool, f"coverage.thresholds.{key}", paths=[configuration])) is not None
        and setting.value is True
    }
    return tuple(sorted(found, key=lambda granularity: granularity.rank))


def _instrumenter(name: str) -> Claim:
    """c8 or nyc, which run a command and report its coverage; `--check-coverage` fails under the thresholds given
    (`--lines`, `--branches`; lines by default)."""

    def measures(command: Command, _: Facts) -> Run | None:
        argv = resolved(command)
        if program(argv) != name:
            return None
        if not has_option(argv, "--check-coverage"):
            return reported(*BOTH)
        if not has_option(argv, "--lines", "--branches"):
            return reported(*BOTH, gated=(Granularity.LINE,))
        gated, ungated = gated_by(argv, {"--lines": Granularity.LINE, "--branches": Granularity.BRANCH})
        return reported(*BOTH, gated=gated, ungated=ungated)

    return measures


def _deno(command: Command, _: Facts) -> Run | None:
    """`deno test --coverage` collects; `deno coverage` reports the collection."""
    argv = resolved(command)
    asked = any(word.partition("=")[0] == "--coverage" for word in argv)
    return measured(*BOTH) if starts_with(argv, ("deno", "test")) and asked else None


_node = when(all_of(starts(("node",)), with_option("--experimental-test-coverage")), lambda: reported(*BOTH))
# Bun's test runner counts lines (and functions), not branches.
_bun = when(all_of(starts(("bun", "test")), with_option("--coverage")), lambda: reported(Granularity.LINE))


def _reports_branches(name: str, how: str, measures: Claim, reads: tuple[str, ...] = ()) -> Tool:
    return coverage_tool(
        name=name,
        languages=JS_LANGUAGES,
        can={Granularity.LINE: how, Granularity.BRANCH: how},
        measures=measures,
        reads=reads,
    )


# Istanbul (nyc, Jest, Vitest's istanbul provider) and V8 coverage (c8, Vitest, Node.js, Deno) both count branches.
C8 = _reports_branches("c8", "c8", _instrumenter("c8"))
NYC = _reports_branches("nyc", "nyc", _instrumenter("nyc"))
JEST = _reports_branches(
    "Jest",
    "jest --coverage",
    _test_runner("jest", "Jest", ("--coverage", "--collectCoverage"), JEST_CONFIG_FILES, "collectCoverage"),
    reads=("Jest",),
)
VITEST = _reports_branches(
    "Vitest",
    "vitest --coverage",
    _test_runner("vitest", "Vitest", ("--coverage", "--coverage.enabled"), VITEST_CONFIG_FILES, "coverage.enabled"),
    reads=("Vitest",),
)
DENO_TEST = _reports_branches("deno test", "deno test --coverage", _deno)
NODE_TEST = _reports_branches("node --test", "node --test --experimental-test-coverage", _node)
BUN_TEST = coverage_tool(
    name="bun test", languages=JS_LANGUAGES, can={Granularity.LINE: "bun test --coverage"}, measures=_bun
)
# The commands that run a package's binary (`npx c8`).
PACKAGE_RUNNERS = launcher(
    "package runners",
    (
        ("npx",),
        ("pnpx",),
        ("bunx",),
        ("npm", "exec"),
        ("pnpm", "exec"),
        ("pnpm", "dlx"),
        ("yarn", "exec"),
        ("yarn", "dlx"),
        ("bun", "x"),
    ),
    with_values=frozenset({"-p", "--package", "-c", "--call"}),
)

ESLINT_CONFIG_FILES = (
    *(f"eslint.config.{suffix}" for suffix in ("js", "mjs", "cjs", "ts", "mts", "cts")),
    *(f".eslintrc{suffix}" for suffix in ("", ".js", ".cjs", ".json", ".yaml", ".yml")),
)
RUNS_ESLINT = r"(?<![\w-])eslint(?![\w-])(?!\.config)"
RUNS_BIOME_LINT = r"\bbiome\s+(?:lint|check|ci)\b"
RUNS_DENO_LINT = r"\bdeno\s+lint\b"
RUNS_OXLINT = r"(?<![\w-])oxlint(?![\w-])"
# standard is a word too: only the program, after the variables a command is given (upstream #486). The practice is
# JavaScript's and TypeScript's alike, though standard reads JavaScript alone.
RUNS_STANDARD = r"^(?:\S+=\S*\s+)*(?:\S*/)?standard(?![\w-])"

LINTERS = (
    pattern("eslint", RUNS_ESLINT),
    pattern("biome lint", RUNS_BIOME_LINT),
    pattern("deno lint", RUNS_DENO_LINT),
    pattern("oxlint", RUNS_OXLINT),
    pattern("standard", RUNS_STANDARD),
)


def _linters_required(facts: Facts, _compiler: str | None) -> tuple[Requirement, ...]:
    """One linter is enough: the ones that run, or eslint when none does."""
    linters = tuple(
        required(linter, in_files=False, tools=(tool,)) for linter, tool in zip(LINTERS, _LINTER_TOOLS, strict=True)
    )
    running = tuple(linter for linter in linters if met(WARNINGS, linter, facts, None))
    return running or linters[:1]


# The tools that run each of LINTERS.
_LINTER_TOOLS = ("eslint", "biome", "deno lint", "oxlint", "standard")


# JavaScript has no compiler warnings; its linters report what other compilers warn about.
# JavaScript has no compiler warnings; its linters report what other compilers warn about.
WARNINGS = Practice(
    name=PracticeName.WARNINGS,
    languages=JS_LANGUAGES,
    requirements=_linters_required,
    words=Wording(
        kind="JavaScript linters",
        hint="run eslint (or biome lint, deno lint or oxlint) in CI",
    ),
)

WARNINGS_AS_ERRORS = Practice(
    name=PracticeName.WARNINGS_AS_ERRORS,
    languages=JS_LANGUAGES,
    requirements=always(
        required(pattern("eslint --max-warnings 0", rf"{RUNS_ESLINT}[^\n]*\s--max-warnings[=\s]+0\b"), in_files=False),
        required(pattern("biome ci", r"\bbiome\s+ci\b|\bbiome\b[^\n]*\s--error-on-warnings\b"), in_files=False),
        # deno lint fails on any finding.
        required(pattern("deno lint", RUNS_DENO_LINT), in_files=False),
        required(pattern("oxlint --deny-warnings", rf"{RUNS_OXLINT}[^\n]*\s--deny-warnings\b"), in_files=False),
    ),
    any_one=True,
    words=Wording(
        kind="warnings as errors",
        searched="CI configuration or the package scripts it runs",
        hint="run eslint with --max-warnings 0 (or biome ci, deno lint or oxlint --deny-warnings), so that a lint "
        "warning fails CI",
    ),
)


def _npm_audit(command: Command, _facts: Facts) -> Run | None:
    """`npm audit`; `npm audit signatures` checks provenance, not vulnerabilities."""
    argv = resolved(command)
    return audited() if starts(("npm", "audit"))(command) and argv[2:3] != ("signatures",) else None


AUDITORS = (
    auditor(name="npm audit", languages=JS_LANGUAGES, how="npm audit", audits=_npm_audit),
    *(
        auditor(
            name=" ".join(prefix), languages=JS_LANGUAGES, how=" ".join(prefix), audits=when(starts(prefix), audited)
        )
        for prefix in (("pnpm", "audit"), ("yarn", "npm", "audit"), ("bun", "audit"))
    ),
    # yarn classic's own audit.
    auditor(
        name="yarn audit", languages=JS_LANGUAGES, how="yarn audit", audits=when(starts(("yarn", "audit")), audited)
    ),
    *multi_ecosystem_audits(JS_LANGUAGES),
)

LOCKFILES = (
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "deno.lock",
)
DEPENDENCY_FIELDS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")


JS_PACKAGES = "npm packages"


def _package_json_declares(_path: str, text: str) -> bool:
    manifest = json.loads(text)
    return isinstance(manifest, dict) and any(manifest.get(field) for field in DEPENDENCY_FIELDS)


def _deno_declares(_path: str, text: str) -> bool:
    config = json.loads(strip_json_comments(text))
    return isinstance(config, dict) and bool(config.get("imports"))


# A dependency on one of the project's own packages, in a workspace or beside it.
_OWN = ("workspace:", "file:", "link:", "portal:")


def _package_json_dependencies(_path: str, text: str) -> Dependencies:
    """package.json's dependencies (peer and optional ones too), and its devDependencies for its development."""
    manifest = json.loads(text)

    def named(*fields: str) -> list[str]:
        tables = [manifest.get(field) for field in fields] if isinstance(manifest, dict) else []
        return [
            name
            for table in tables
            if isinstance(table, dict)
            for name, version in table.items()
            if not (isinstance(version, str) and version.startswith(_OWN))
        ]

    return named("dependencies", "peerDependencies", "optionalDependencies"), named("devDependencies")


PACKAGE_JSON_DEPENDENCIES = manifest_reader(
    name="package.json dependencies",
    manager=JS_PACKAGES,
    files=(PACKAGE_JSON,),
    declares=_package_json_declares,
    lists=_package_json_dependencies,
)
DENO_DEPENDENCIES = manifest_reader(
    name="Deno imports", manager=JS_PACKAGES, files=DENO_CONFIG_FILES, declares=_deno_declares
)
JS_LOCKFILES = lockfile_reader(manager=JS_PACKAGES, files=LOCKFILES)
# A package's lockfile is not published, so even a library commits one: its CI and contributors then install the
# dependencies it was tested with.
JS_PACKAGE_MANAGER = PackageManager(
    name=JS_PACKAGES,
    languages=JS_LANGUAGES,
    lock_hint="commit the package manager's lockfile (package-lock.json, pnpm-lock.yaml, yarn.lock, bun.lock or "
    "deno.lock) and install from it in CI (npm ci, pnpm install --frozen-lockfile, yarn install --immutable)",
)


def _package_license(text: str) -> str | None:
    manifest = json.loads(text)
    license_ = manifest.get("license") if isinstance(manifest, dict) else None
    return license_ if isinstance(license_, str) else None


PACKAGE_JSON_LICENSE = declared_license_reader(
    name="package.json license", files=(PACKAGE_JSON,), languages=JS_LANGUAGES, declared=_package_license
)


def _engines(text: str) -> Iterator[tuple[str, bool]]:
    """package.json's `engines`: the runtimes (Node.js, Deno, Bun) and the range of each the package supports."""
    manifest = json.loads(text)
    engines = manifest.get("engines") if isinstance(manifest, dict) else None
    if isinstance(engines, dict):
        found = ((name, value) for name, value in engines.items() if name in _RUNTIMES and isinstance(value, str))
        yield from ((f"{name} {value}", False) for name, value in found)


_RUNTIMES = ("node", "deno", "bun")


def _package_version(text: str) -> Iterator[tuple[str, bool]]:
    manifest = json.loads(text)
    version = manifest.get("version") if isinstance(manifest, dict) else None
    if isinstance(version, str):
        yield version, False


def _published_name(text: str) -> Iterator[tuple[str, bool]]:
    """The name a package.json publishes its package under: none for a `private` one."""
    manifest = json.loads(text)
    if isinstance(manifest, dict) and isinstance(name := manifest.get("name"), str) and not manifest.get("private"):
        yield name, False


PACKAGE_JSON_VERSION = package_version_reader(
    name="package.json version", files=(PACKAGE_JSON,), declares=_package_version, named=_published_name
)
ENGINES = declared_version_reader(
    name="package.json engines", files=(PACKAGE_JSON,), language=JAVASCRIPT, declares=_engines
)
NODE_VERSION_FILE = declared_version_reader(
    name=".nvmrc", files=(".nvmrc", ".node-version"), language=JAVASCRIPT, declares=pinned_file
)

NODE_MODULES = BuildOutput(
    languages=JS_LANGUAGES,
    name="node_modules",
    globs=ignored_at_top_level("node_modules"),
    paths=directories("node_modules"),
    hint="consider ignoring node_modules/ (and coverage/ and dist/)",
    # dist/ is left out: a GitHub Action written in JavaScript must commit its bundle.
    artifacts=("node_modules/", "/coverage/", "*.tsbuildinfo"),
)

_VERSION = r"(\d+(?:\.(?:\d+|x))*"
_TOOL_VERSION = re.compile(r"^\s*(?:nodejs|node)\s+v?([\d.]+)", re.MULTILINE)
_BARE_VERSION = re.compile(r"^\s*v?(\d+(?:\.\d+)*)\s*$")


def _setup_node(inputs: Mapping[str, str]) -> str | None:
    """setup-node's `node-version`, else the version its `node-version-file` names (`.tool-versions`' nodejs line,
    or an `.nvmrc`/`.node-version` that holds only a version)."""
    if version := inputs.get("node-version"):
        return version
    text = inputs.get(f"node-version-file{VERSION_FILE_CONTENTS}", "")
    found = _TOOL_VERSION.search(text) or _BARE_VERSION.match(text)
    return found[1] if found else None


# A JavaScript action's runtime: `runs:` then, indented below it, `using: node24`. Each line of the block before it is
# matched one way only (a blank first, then the rest), or a long composite action takes exponential time to reject.
_ACTION_RUNTIME = re.compile(r"^runs:[ \t]*\n(?:[ \t][^\n]*\n)*?[ \t]+using:[ \t]*[\"']?node(\d+)\b", re.MULTILINE)


def _own_action(inputs: Mapping[str, str]) -> str | None:
    """A step `uses: ./` runs the repository's own action on the Node its `runs.using` names (actions/checkout's
    self-test jobs run node24): none for a composite or Docker action."""
    found = _ACTION_RUNTIME.search(inputs.get(OWN_ACTION_DEFINITION, ""))
    return found[1] if found else None


def _pnpm_runtime(inputs: Mapping[str, str]) -> str | None:
    """pnpm/setup's `runtime: node@<version>`."""
    runtime, _, version = inputs.get("runtime", "").partition("@")
    return version or None if runtime == "node" else None


RUNTIME_VERSIONS = (
    re.compile(rf"\bnode-version\W+{_VERSION}|lts/[\w*-]+|latest|current|node)"),
    re.compile(r"\bnode:(\d+(?:\.\d+)*)"),
    re.compile(rf"\bdeno-version\W+v?{_VERSION}|canary|lts|rc)"),
    re.compile(r"\bdenoland/deno:(?:\w+-)?(\d+(?:\.\d+)*)"),
    re.compile(rf"\bbun-version\W+{_VERSION}|latest|canary)"),
    re.compile(r"\boven/bun:(\d+(?:\.\d+)*)"),
)

# The tool configuration written in JavaScript, which a TypeScript project's tools read: configuration, not sources.
TOOL_CONFIGURATION = (
    "*.config.js",
    "*.config.mjs",
    "*.config.cjs",
    ".*rc.js",
    ".*rc.cjs",
    ".*rc.mjs",
    "gulpfile.js",
    "Gruntfile.js",
    "Jakefile.js",
)


_DEPENDENCY_FIELDS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")


def _test_script(name: str) -> bool:
    return name == "test" or name.startswith(("test:", "test-"))


def _scripts_ci_runs(facts: Facts) -> dict[str, set[str]]:
    """The package.json scripts CI runs, directly or through one another (each script's own commands are CI's), by
    the manifest that defines them."""
    found: dict[str, set[str]] = {}
    for command in facts.of(Command):
        # A package.json runs only its scripts, each at ("scripts", name).
        if PurePosixPath(command.origin.path).name == PACKAGE_JSON:
            found.setdefault(command.origin.path, set()).update(map(str, command.origin.at[1:2]))
    return found


def _dependencies(document: Mapping[str, object]) -> set[str]:
    """The names of the packages a package.json depends on, in any of its kinds of dependency."""
    return {name for field in _DEPENDENCY_FIELDS if isinstance(found := document.get(field), Mapping) for name in found}


def _ci_test_packages(project: Project, facts: Facts) -> dict[str, tuple[str, ...]]:
    """The private workspace packages that no other package depends on and that CI runs only by their test scripts
    (zod's packages/integration, upstream #374): packages that exist to test the others, each with the workspace
    packages it depends on, which it tests."""
    from project_validator.facts.structure import Unit  # structure reads the profiles

    manifests: dict[str, Mapping[str, object]] = {}
    for unit in facts.of(Unit):
        path = joined(unit.directory, PACKAGE_JSON)
        if unit.directory != "." and project.exists(path):
            try:
                document = json.loads(project.read_text(path))
            except ValueError:
                continue
            if isinstance(document, Mapping):
                manifests[unit.directory] = document
    depended = set().union(*map(_dependencies, manifests.values()))
    named = {
        name: directory for directory, document in manifests.items() if isinstance(name := document.get("name"), str)
    }
    run = _scripts_ci_runs(facts)
    return {
        directory: tuple(sorted(named[name] for name in _dependencies(document) if name in named))
        for directory, document in manifests.items()
        if document.get("private") is True and document.get("name") not in depended
        if (scripts := run.get(joined(directory, PACKAGE_JSON))) and all(map(_test_script, scripts))
    }


def ecmascript_ecosystem(language: str, link: str, suffixes: tuple[str, ...]) -> Ecosystem:
    """The ecosystem of JavaScript or TypeScript (`language`, whose page is `link`, recognised by its `suffixes`):
    separate languages, which share package.json, Deno, their runtimes and their tools (this profile's components)."""
    return Ecosystem(
        label=language,
        links={language: link},
        languages=frozenset({language}),
        build_systems=(NPM, DENO),
        source_suffixes=dict.fromkeys(suffixes, language),
        family="ECMAScript",
        tool_configuration=TOOL_CONFIGURATION if language == JAVASCRIPT else (),
        ci_test_units=_ci_test_packages,
        toolchain=toolchain_patterns(
            "JavaScript runtime",
            more=RUNTIME_VERSIONS,
            # Not npx alone: other ecosystems' CI runs tools such as jscpd with it.
            programs=(
                *subcommands("npm", "ci", "install", "i", "test", "t", "run"),
                *("pnpm", "yarn", "node"),
                *subcommands("deno", "test", "task", "run", "check", "lint", "fmt"),
                *subcommands("bun", "install", "test", "run"),
            ),
            setup=("deno", "bun"),
            steps=(("actions/setup-node", _setup_node), ("pnpm/setup", _pnpm_runtime), (OWN_ACTION, _own_action)),
        ),
    )


JAVASCRIPT_ECOSYSTEM = ecmascript_ecosystem(
    JAVASCRIPT, "https://developer.mozilla.org/en-US/docs/Web/JavaScript", JS_SUFFIXES
)

RUNTIME_AXIS = versions_axis("runtime version", "JavaScript runtime", JS_LANGUAGES)
