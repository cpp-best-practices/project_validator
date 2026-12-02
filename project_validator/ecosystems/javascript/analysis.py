"""JavaScript and TypeScript's static analyzers (eslint, xo, standard, biome, oxlint, deno lint) and type checkers
(tsc, deno check), with the configuration that defines their rules and strictness."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Callable, Iterator
from pathlib import PurePosixPath

from project_validator.ecosystems.javascript import (
    DENO_CONFIG_FILES,
    ESLINT_CONFIG_FILES,
    JAVASCRIPT,
    JS_LANGUAGES,
    PACKAGE_JSON,
    TYPESCRIPT,
)
from project_validator.ecosystems.json_schema import is_json_schema
from project_validator.facts import Command, Facts, Setting, resolved
from project_validator.facts.analysis import Strictness, analysed, analyzer, type_checked, type_checker
from project_validator.facts.arguments import option_values
from project_validator.facts.expansion import joined
from project_validator.facts.formatting import Enforcement, flagged, format_tool
from project_validator.facts.limits import Rule, limiter, unlimited
from project_validator.facts.security import scanned, scanner
from project_validator.facts.settings import SettingsReader, file_reader, json_settings, matched_settings
from project_validator.facts.suppressions import GLOBAL, Disabler, Marker
from project_validator.facts.tools import ANCHORED, Run, Scoping, combined, defined_by, starts
from project_validator.includes import Chain, follow
from project_validator.limits import TSCONFIG_EXTENDS
from project_validator.tools.limits import function_length_limiters
from project_validator.tools.scanners import multi_language_scanners

ESLINT_FILES = file_reader("eslint", ESLINT_CONFIG_FILES)
OXLINT_FILES = file_reader("oxlint", (".oxlintrc.json",))
TSCONFIG_FILES = ("tsconfig.json", "jsconfig.json")
# A JSON Schema so named (SchemaStore's schemas of tsconfig files) is no configuration.
TYPESCRIPT_SETTINGS = SettingsReader(
    name="TypeScript",
    files=(*TSCONFIG_FILES, "tsconfig.*.json"),
    read=lambda path, text: () if is_json_schema(text) else json_settings("TypeScript", path, text, comments=True),
)
TYPESCRIPT_SCOPE = Scoping(
    tools=("tsc",), settings="TypeScript", excludes=("exclude",), includes=("include", "files"), how=ANCHORED
)
DENO_SETTINGS = SettingsReader(
    name="Deno", files=DENO_CONFIG_FILES, read=lambda path, text: json_settings("Deno", path, text, comments=True)
)
# Published bases that turn on strict: @tsconfig/strictest (and more), @tsconfig's recommended and runtime bases,
# @sindresorhus/tsconfig, @vue/tsconfig and @total-typescript/tsconfig.
_STRICTEST = re.compile(
    r"@tsconfig/(?:strictest|recommended|node[\w-]*|bun|deno|svelte)\b|@sindresorhus/tsconfig\b|@vue/tsconfig\b"
    r"|@total-typescript/tsconfig\b"
)


def _analyses(runs: Callable[[Command], bool]) -> Callable[[Command, Facts], Run | None]:
    return lambda command, _facts: analysed() if runs(command) else None


ESLINT = analyzer(
    name="eslint",
    languages=JS_LANGUAGES,
    how="eslint",
    analyses=_analyses(starts(("eslint",), ("next", "lint"))),
    rules=defined_by(files=("eslint",)),
)
# xo runs ESLint with its own configuration (package.json's `xo` key, or none: its defaults).
XO = analyzer(
    name="xo",
    languages=JS_LANGUAGES,
    how="xo",
    analyses=_analyses(starts(("xo",))),
    rules=defined_by(),
)
# standard runs ESLint with its own rules, formatting rules among them, and no configuration (koa, upstream #486): it
# fails on what it finds, and `--fix` rewrites the code instead. It reads JavaScript only (ts-standard is another tool).
_JAVASCRIPT_ONLY = frozenset({JAVASCRIPT})
STANDARD = combined(
    format_tool(
        name="standard",
        languages=_JAVASCRIPT_ONLY,
        can={Enforcement.CHECK: "standard", Enforcement.APPLY: "standard --fix"},
        formats=flagged(("standard",), applies=("--fix",)),
        style=defined_by(),
    ),
    analyzer(
        name="standard",
        languages=_JAVASCRIPT_ONLY,
        how="standard",
        analyses=_analyses(starts(("standard",))),
        rules=defined_by(),
    ),
)
OXLINT = analyzer(
    name="oxlint",
    languages=JS_LANGUAGES,
    how="oxlint",
    analyses=_analyses(starts(("oxlint",))),
    rules=defined_by(files=("oxlint",)),
)
DENO_LINT = analyzer(
    name="deno lint",
    languages=JS_LANGUAGES,
    how="deno lint",
    analyses=_analyses(starts(("deno", "lint"))),
    rules=defined_by(settings=("Deno",)),
    reads=("Deno",),
)
# biome formats and lints: `biome lint` lints, `biome check` and `biome ci` do both.
BIOME = combined(
    format_tool(
        name="biome",
        languages=JS_LANGUAGES,
        can={Enforcement.CHECK: "biome ci", Enforcement.APPLY: "biome format --write"},
        formats=flagged(
            ("biome", "format"),
            ("biome", "check"),
            ("biome", "ci"),
            applies=("--write", "--apply", "--fix", "--apply-unsafe"),
        ),
        style=defined_by(files=("biome",)),
    ),
    analyzer(
        name="biome",
        languages=JS_LANGUAGES,
        how="biome lint",
        analyses=_analyses(starts(("biome", "lint"), ("biome", "check"), ("biome", "ci"))),
        rules=defined_by(files=("biome",)),
    ),
)


def _strict(setting: Setting) -> bool:
    """Whether a TypeScript setting turns on strict checking: `"strict": true`, or extending a strict published base."""
    if setting.key == "extends":
        return any(_STRICTEST.search(str(base)) for base in _bases(setting.value))
    return setting.key == "compilerOptions.strict" and setting.value is True


def _bases(value: object) -> tuple[object, ...]:
    return value if isinstance(value, tuple) else (value,)


def _tsconfig(command: Command) -> str:
    """The configuration tsc reads: the one `-p`/`--project` names (a file, or a directory holding tsconfig.json), or
    the tsconfig.json where it runs."""
    named = option_values(resolved(command), "-p", "--project", "-b", "--build")
    path = joined(command.directory, named[0]) if named else joined(command.directory, "tsconfig.json")
    return path if path.endswith(".json") else joined(path, "tsconfig.json")


def _strict_settings(path: str, facts: Facts, chain: Chain | None = None) -> list[Setting]:
    """The settings of the configuration `path`, and of the local ones it extends, that make tsc strict. A base past
    the limit, or one extended again on the way, is not read; a run has no way yet to say so."""
    chain = chain or Chain.start(path)
    own = facts.settings("TypeScript", paths=[path])
    found = [setting for setting in own if _strict(setting)]
    for setting in own:
        bases = _bases(setting.value) if setting.key == "extends" else ()
        for base in (str(base) for base in bases if str(base).startswith(".")):
            extended = posixpath.normpath(joined(str(PurePosixPath(path).parent), base))
            reached = follow(chain, extended if extended.endswith(".json") else f"{extended}.json", TSCONFIG_EXTENDS)
            if isinstance(reached, Chain):
                found += _strict_settings(reached.paths[-1], facts, reached)
    return found


def _tsc(command: Command, facts: Facts) -> Run | None:
    if not starts(("tsc",), ("vue-tsc",))(command):
        return None
    strict = _strict_settings(_tsconfig(command), facts)
    return type_checked(strict=bool(strict), read=strict)


def _deno_check(command: Command, facts: Facts) -> Run | None:
    """`deno check`, or `deno test`, which type checks the code it runs; Deno is strict unless told not to."""
    if not starts(("deno", "check"), ("deno", "test"))(command):
        return None
    lax = facts.setting("Deno", "compilerOptions.strict")
    return type_checked(strict=lax is None or lax.value is not False, read=[lax] if lax else ())


TSC = type_checker(
    name="tsc",
    languages=frozenset({TYPESCRIPT}),
    can={
        Strictness.CHECKS: "tsc --noEmit",
        Strictness.STRICT: '"strict": true in the compilerOptions of tsconfig.json',
    },
    checks=_tsc,
    configuration=defined_by(settings=("TypeScript",)),
    reads=("TypeScript",),
)
DENO_CHECK = type_checker(
    name="deno check",
    languages=frozenset({TYPESCRIPT}),
    can={Strictness.CHECKS: "deno check", Strictness.STRICT: "deno check (strict by default)"},
    checks=_deno_check,
    configuration=defined_by(settings=("Deno",)),
    reads=("Deno",),
)

# The eslint rules other practices ask for, matched where eslint reads its configuration, which is code:
# eslint-plugin-security (or Microsoft's SDL rules), and max-lines-per-function, whose options are "off", 0, or
# anything else (a severity, or a severity and its limit).
_SECURITY_PLUGIN = re.compile(r"\beslint-plugin-security\b|@microsoft/eslint-plugin-sdl\b|\bplugin:security/")
_MAX_LINES_PER_FUNCTION = re.compile(
    r"""["']?max-lines-per-function["']?\s*:(?!\s*\[?\s*(?:["']off["']|0\b))""", re.IGNORECASE
)
# Its limit: the number after the severity, or the `max` of the options object there.
_MAX_LINES_LIMIT = re.compile(
    r"""["']?max-lines-per-function["']?\s*:\s*\[\s*(?:["']\w+["']|\d)\s*,\s*(?:\{[^}]*?\bmax["']?\s*:\s*)?(\d+)""",
    re.IGNORECASE,
)
ESLINT_RULES = SettingsReader(
    name="eslint rules",
    files=(*ESLINT_CONFIG_FILES, PACKAGE_JSON),
    read=lambda path, text: matched_settings(
        "eslint",
        path,
        text,
        {
            "security plugin": (_SECURITY_PLUGIN, True),
            "max-lines-per-function": (_MAX_LINES_PER_FUNCTION, True),
            "max-lines-per-function.max": (_MAX_LINES_LIMIT, None),
        },
    ),
)


def _eslint_security(command: Command, facts: Facts) -> Run | None:
    if not starts(("eslint",), ("next", "lint"))(command):
        return None
    read = facts.where(Setting, tool="eslint", key="security plugin")
    return scanned(read=read) if read else None


SECURITY_SCANNERS = (
    scanner(
        name="eslint-plugin-security",
        languages=JS_LANGUAGES,
        how="eslint with eslint-plugin-security",
        scans=_eslint_security,
        reads=("eslint rules",),
    ),
    *multi_language_scanners(JS_LANGUAGES),
)
MAX_LINES_PER_FUNCTION = limiter(
    name="eslint's max-lines-per-function",
    languages=JS_LANGUAGES,
    how="eslint with max-lines-per-function on",
    runs=ESLINT.claims,
    rule=Rule(
        describe="max-lines-per-function on in the eslint configuration",
        enabled=lambda facts: facts.where(Setting, tool="eslint", key="max-lines-per-function"),
        unlimited=unlimited("eslint", {"max-lines-per-function.max": None}),
    ),
    reads=("eslint rules",),
)
FUNCTION_LENGTH_LIMITERS = (MAX_LINES_PER_FUNCTION, *function_length_limiters(JS_LANGUAGES))

# The flags `strict` turns on, which tsconfig may turn off one by one: each lets bugs through.
STRICT_FLAGS = (
    *("noImplicitAny", "strictNullChecks", "strictFunctionTypes", "strictBindCallApply"),
    *("strictPropertyInitialization", "noImplicitThis", "alwaysStrict", "useUnknownInCatchVariables"),
)


def _tsc_disabled(setting: Setting) -> Iterator[tuple[str, str]]:
    """A strict flag tsconfig turns off (`"strictNullChecks": false`)."""
    name = setting.key.removeprefix("compilerOptions.")
    if setting.key.startswith("compilerOptions.") and name in STRICT_FLAGS and setting.value is False:
        yield name, GLOBAL


TSC_DISABLED = Disabler(tool="tsc", settings="TypeScript", disabled=_tsc_disabled)
ESLINT_DISABLE = Marker(
    tool="eslint",
    languages=JS_LANGUAGES,
    pattern=re.compile(
        r"eslint-disable(?:-next-line|-line)?\b(?P<codes>[ \t]+[\w@/,\t -]+?)?(?:\s--(?P<reason>[^\n*]*))?(?:\*/|$)",
        re.MULTILINE,
    ),
    blanket=re.compile(r"/\*\s*eslint-disable\s*\*/"),
)
TS_IGNORE = Marker(
    tool="tsc",
    languages=frozenset({TYPESCRIPT}),
    pattern=re.compile(r"@ts-(?:ignore|expect-error)(?P<codes>)(?P<reason>[^\n]*)"),
    blanket=re.compile(r"@ts-nocheck"),
)
