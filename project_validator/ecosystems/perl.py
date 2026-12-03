"""Perl: distributions built with ExtUtils::MakeMaker, Module::Build or Dist::Zilla (and a `cpanfile` of
dependencies), judged by the Perl versions CI runs, by the pragmas every module starts with and by the tools CI runs on
the code: prove, Devel::Cover, perltidy, perlcritic and cpan-audit."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import PurePosixPath
from typing import cast

from project_validator.core import Detail
from project_validator.ecosystems.model import BuildSystem, Ecosystem, toolchain_patterns
from project_validator.facts import Command, Facts, Setting, resolved
from project_validator.facts.analysis import analysed, analyzer
from project_validator.facts.arguments import program, starts_with
from project_validator.facts.audit import audited, auditor
from project_validator.facts.axes import versions_axis
from project_validator.facts.coverage import Granularity, coverage_tool, reported
from project_validator.facts.formatting import Enforcement, flagged, format_tool
from project_validator.facts.licenses import declared_license_reader
from project_validator.facts.outputs import BuildOutput, directories, ignored_at_top_level
from project_validator.facts.practices import (
    Evidence,
    Practice,
    PracticeName,
    Requirement,
    Wording,
    always,
    requirement_reader,
)
from project_validator.facts.roles import role
from project_validator.facts.settings import SettingsReader, file_reader, settings
from project_validator.facts.testing import TestFiles, test_runner, tested, tests_of
from project_validator.facts.tools import Run, defined_by, starts, when
from project_validator.tools.limits import function_length_limiters

PERL = frozenset({"Perl"})

MAKEMAKER = BuildSystem(name="ExtUtils::MakeMaker", files=("Makefile.PL",), languages=PERL)
MODULE_BUILD = BuildSystem(name="Module::Build", files=("Build.PL",), languages=PERL)
DIST_ZILLA = BuildSystem(name="Dist::Zilla", files=("dist.ini",), languages=PERL)
# A cpanfile declares the dependencies (for cpanm, cpm or Carton), with or without a distribution around it.
CPANFILE = BuildSystem(name="cpanfile", files=("cpanfile",), languages=PERL)

# dist.ini's `license` names a Software::License class, from which `dzil build` writes LICENSE.
_SOFTWARE_LICENSES = {
    "Perl_5": "Artistic-1.0-Perl OR GPL-1.0-or-later",
    "Apache_1_1": "Apache-1.1",
    "Apache_2_0": "Apache-2.0",
    "Artistic_1_0": "Artistic-1.0",
    "Artistic_2_0": "Artistic-2.0",
    "BSD": "BSD-3-Clause",
    "FreeBSD": "BSD-2-Clause",
    "MIT": "MIT",
    "GPL_1": "GPL-1.0-only",
    "GPL_2": "GPL-2.0-only",
    "GPL_3": "GPL-3.0-only",
    "AGPL_3": "AGPL-3.0-only",
    "LGPL_2_1": "LGPL-2.1-only",
    "LGPL_3_0": "LGPL-3.0-only",
    "Mozilla_1_1": "MPL-1.1",
    "Mozilla_2_0": "MPL-2.0",
    "CC0_1_0": "CC0-1.0",
    "ISC": "ISC",
    "Unlicense": "Unlicense",
    "Zlib": "Zlib",
}
_DIST_LICENSE = re.compile(r"^license\s*=\s*(?:Software::License::)?(\w+)\s*$", re.MULTILINE)


def _dist_license(text: str) -> str | None:
    """The SPDX expression of the license dist.ini names (`license = Perl_5`)."""
    return _SOFTWARE_LICENSES.get(found[1]) if (found := _DIST_LICENSE.search(text)) else None


DIST_INI_LICENSE = declared_license_reader(
    name="dist.ini license", files=("dist.ini",), languages=PERL, declared=_dist_license
)
DISTRIBUTIONS = frozenset({MAKEMAKER.name, MODULE_BUILD.name, DIST_ZILLA.name})
BUILD_SYSTEMS = DISTRIBUTIONS | {CPANFILE.name}


# --- Tests and coverage ---------------------------------------------------------------------------------------------

# A test module's tests, or a script that prints TAP itself, its plan or a result (exiftool's `print "1..54\n"`,
# upstream #482).
PERL_TEST_FILES = TestFiles(
    name="Test::More, Test2 or plain TAP tests in t/*.t",
    languages=PERL,
    path=re.compile(r"(?:^|/)x?t/.+\.t$"),
    contains=re.compile(
        r"^\s*use\s+Test(?:2|::More|::Most|::Simple)\b|\b(?:ok|is|is_deeply|like|cmp_ok|subtest|done_testing)\s*\("
        r"|\bprint\s+(?:STDOUT\s+)?[\"'](?:1\.\.\d|(?:not\s+)?ok\b)",
        re.MULTILINE,
    ),
)


def _runs_tests(command: Command) -> bool:
    """prove, the build systems' `test` targets, Dist::Zilla's and Minilla's `test`, Test2's yath, or Devel::Cover's
    `cover -test`, which runs the tests instrumented."""
    argv = resolved(command)
    prefixes = (("prove",), ("make", "test"), ("Build", "test"), ("perl", "Build", "test"), ("dzil", "test"))
    if starts_with(argv, *prefixes, ("minil", "test"), ("yath", "test")) is not None:
        return True
    return program(argv) == "cover" and "-test" in argv


# A Module::Build subclass's action that runs the tests first (Perl-Critic's `ACTION_authortest`, which
# `depends_on('test')`), as `./Build authortest` runs it.
ACTIONS = "Module::Build actions"
_ACTION = re.compile(r"^sub\s+ACTION_(\w+)\s*\{(.*?)^\}", re.MULTILINE | re.DOTALL)
_DEPENDS_ON_TEST = re.compile(r"depends_on\(\s*['\"]test['\"]")


def _read_actions(path: str, text: str) -> Iterator[Setting]:
    found = ((name, True) for name, body in _ACTION.findall(text) if _DEPENDS_ON_TEST.search(body))
    return settings(ACTIONS, path, found, heuristic=True)


MODULE_BUILD_ACTIONS = SettingsReader(name=ACTIONS, files=("*.pm",), read=_read_actions)


def _runs_test_action(command: Command, facts: Facts) -> bool:
    argv = resolved(command)
    action = argv[2] if argv[:2] == ("perl", "Build") and len(argv) > 2 else argv[1] if len(argv) > 1 else ""
    built = argv[:1] in (("./Build",), ("Build",)) or argv[:2] == ("perl", "Build")
    return built and any(setting.key == action for setting in facts.where(Setting, tool=ACTIONS))


PROVE = test_runner(
    name="prove",
    languages=PERL,
    how="prove -l t (or make test, ./Build test, dzil test)",
    runs=lambda command, facts: tested() if _runs_tests(command) or _runs_test_action(command, facts) else None,
    tests=tests_of(PERL_TEST_FILES.name),
)

_WITH_DEVEL_COVER = re.compile(r"-MDevel::Cover\b")


def _devel_cover(command: Command, _facts: Facts) -> Run | None:
    """Devel::Cover counts statements, branches and conditions (the bonus): `cover -test` (and `cover -report`), or
    the tests run with `HARNESS_PERL_SWITCHES=-MDevel::Cover`."""
    argv = resolved(command)
    instrumented = _WITH_DEVEL_COVER.search(command.env.get("HARNESS_PERL_SWITCHES", "")) and _runs_tests(command)
    if program(argv) == "cover" or instrumented:
        return reported(Granularity.STATEMENT, Granularity.BRANCH, Granularity.PATH)
    return None


DEVEL_COVER = coverage_tool(
    name="Devel::Cover",
    languages=PERL,
    can={
        Granularity.STATEMENT: "cover -test",
        Granularity.BRANCH: "cover -test",
        Granularity.PATH: "cover -test (condition coverage)",
    },
    measures=_devel_cover,
)


# --- Formatting -----------------------------------------------------------------------------------------------------

PERLTIDY_SETTINGS = file_reader("perltidy", (".perltidyrc", "perltidyrc", ".perltidyrc.toml"))

# perltidy has a default style; `.perltidyrc` holds the project's. tidyall runs it (and perlcritic) over the project.
PERLTIDY = format_tool(
    name="perltidy",
    languages=PERL,
    can={Enforcement.CHECK: "perltidy --assert-tidy (or tidyall --check-only)", Enforcement.APPLY: "perltidy -b"},
    formats=lambda command, facts: (
        flagged(("perltidy",), checks=("--assert-tidy", "-ast"))(command, facts)
        or flagged(("tidyall",), checks=("--check-only", "-c"))(command, facts)
    ),
    style=defined_by(files=(PERLTIDY_SETTINGS.name,)),
)


# --- Pragmas, lints and warnings ------------------------------------------------------------------------------------

MODULES = "Perl modules"
_USE = r"^\s*use\s+"
# Pragmas and frameworks that turn `strict` (and `warnings`) on for the module that uses them.
_STRICT = re.compile(rf"{_USE}strict\b", re.MULTILINE)
_WARNINGS = re.compile(rf"{_USE}warnings\b", re.MULTILINE)
_IMPLIES_BOTH = re.compile(
    rf"{_USE}(?:Moose|Moo|Mouse|Moose::Role|Moo::Role|Mouse::Role|Modern::Perl|common::sense|strictures|Mojo::Base"
    r"|Mojolicious::Lite|Role::Tiny|Test2::V0|Test::Most|Test::Class::Most|Test::Class::Moose|Object::Pad|Dancer2?"
    r"|v5\.(?:3[5-9]|[4-9]\d)|experimental)\b",
    re.MULTILINE,
)
# `use v5.12` and later turn strict on; warnings only from v5.35.
_IMPLIES_STRICT = re.compile(rf"{_USE}v5\.(?:1[2-9]|[2-9]\d)\b", re.MULTILINE)


# Directories of modules that are not the product's: Dist::Zilla's test distributions (corpus/) and bundled build
# code (inc/).
_NOT_THE_PRODUCTS = frozenset({"corpus", "inc"})


# A module that imports strict and warnings into its user (Dist::Zilla::Pragmas), and the modules a module uses.
_IMPORTS_BOTH = (re.compile(r"\bstrict->import\b"), re.compile(r"\bwarnings->import\b"))
_PACKAGE = re.compile(r"^\s*package\s+([\w:]+)", re.MULTILINE)
_USED = re.compile(rf"{_USE}([A-Z][\w:]*)", re.MULTILINE)
BUNDLE, USES = "bundle", "uses"


def _read_modules(path: str, text: str) -> Iterator[Setting]:
    """Whether a module (or script) of the product starts with `use strict` and `use warnings`, or something that
    implies them, the modules it uses, and the package it is when it imports both into its user (a pragma bundle);
    not a test module, nor one under corpus/ or inc/."""
    if PurePosixPath(path).parts[0] in _NOT_THE_PRODUCTS or role(path) == "test":
        return iter(())
    both = _IMPLIES_BOTH.search(text) is not None
    strict = both or _STRICT.search(text) is not None or _IMPLIES_STRICT.search(text) is not None
    warnings = both or _WARNINGS.search(text) is not None
    found: list[tuple[str, object]] = [("strict", strict), ("warnings", warnings)]
    if used := tuple(_USED.findall(text)):
        found.append((USES, used))
    if all(pattern.search(text) for pattern in _IMPORTS_BOTH) and (package := _PACKAGE.search(text)):
        found.append((BUNDLE, package[1]))
    return settings(MODULES, path, found)


PERL_MODULES = SettingsReader(name=MODULES, files=("*.pm", "*.pl", "*.psgi"), read=_read_modules)


def _pragmas(facts: Facts) -> tuple[set[str], list[str]]:
    """The modules read, and those that do not use strict and warnings, themselves or through a pragma bundle of the
    project's, each with the pragmas it lacks (`lib/X.pm (use warnings)`)."""
    found = facts.where(Setting, tool=MODULES)
    bundles = {setting.value for setting in found if setting.key == BUNDLE}
    bundled = {
        setting.path
        for setting in found
        if setting.key == USES and bundles & set(cast("tuple[str, ...]", setting.value))
    }
    pragmas = [setting for setting in found if setting.key in ("strict", "warnings")]
    lax: dict[str, list[str]] = {}
    for setting in pragmas:
        if not setting.value and setting.path not in bundled:
            lax.setdefault(setting.path, []).append(f"use {setting.key}")
    return {setting.path for setting in pragmas}, [
        Detail(f"{path} ({', '.join(lax[path])})", file=path) for path in sorted(lax)
    ]


def _every_module(facts: Facts, _compiler: str | None) -> Iterator[Evidence]:
    """Every module read uses strict and warnings: one that does not fails all of them."""
    paths, lax = _pragmas(facts)
    if paths and not lax:
        yield Evidence(f"{len(paths)} module(s), every one")


STRICT_AND_WARNINGS = Requirement(
    name="use strict and use warnings in every module",
    found=_every_module,
    lacking=lambda facts: _pragmas(facts)[1],
)
PERLCRITIC = Requirement(
    name="perlcritic",
    runs=re.compile(r"(?<![\w:])perlcritic\b"),
    pattern=re.compile(rf"{_USE}Test::Perl::Critic\b", re.MULTILINE),
)
FATAL_WARNINGS = Requirement(
    name="use warnings FATAL => 'all'", pattern=re.compile(rf"{_USE}warnings\s+FATAL\s*=>\s*['\"]all", re.MULTILINE)
)
TEST_WARNINGS = Requirement(
    name="Test::Warnings in the tests",
    pattern=re.compile(rf"{_USE}Test::(?:Warnings|NoWarnings|FailWarnings)\b", re.MULTILINE),
)
# A test class under t/lib that uses Test::Warnings fails every test that loads it on a warning (perl-code-tidyall).
PERL_PRAGMAS = requirement_reader("Perl pragmas", ("*.pm", "*.pl", "*.psgi"), (FATAL_WARNINGS, TEST_WARNINGS))
PERL_TEST_SETTINGS = requirement_reader("Perl tests", ("*.t",), (PERLCRITIC, TEST_WARNINGS))

WARNINGS = Practice(
    name=PracticeName.WARNINGS,
    languages=PERL,
    requirements=always(STRICT_AND_WARNINGS, PERLCRITIC),
    reads=(MODULES, PERL_TEST_SETTINGS.name),
    words=Wording(
        kind="Perl pragmas and lints",
        searched="the modules, the tests and CI configuration",
        hint="start every module with use strict and use warnings (or a module that implies them: Moose, Moo, "
        "Modern::Perl, use v5.36) and run perlcritic in CI (or Test::Perl::Critic in the tests)",
    ),
)
WARNINGS_AS_ERRORS = Practice(
    name=PracticeName.WARNINGS_AS_ERRORS,
    languages=PERL,
    requirements=always(FATAL_WARNINGS, TEST_WARNINGS),
    any_one=True,
    reads=(PERL_PRAGMAS.name, PERL_TEST_SETTINGS.name),
    words=Wording(
        kind="warnings as errors",
        searched="the modules and the tests",
        hint="use warnings FATAL => 'all' in the modules, or use Test::Warnings (or Test::NoWarnings) in the tests, "
        "which fail on a warning",
    ),
)


def _runs_perlcritic(command: Command, facts: Facts) -> bool:
    """perlcritic or tidyall, or prove running a test that uses Test::Perl::Critic (an author test in xt/)."""
    if starts(("perlcritic",), ("tidyall",))(command):
        return True
    argv = resolved(command)
    if program(argv) != "prove":
        return False
    directories = [word.rstrip("/") for word in argv[1:] if not word.startswith("-")] or ["t"]
    critics = facts.where(Setting, tool=PERL_TEST_SETTINGS.name, key=PERLCRITIC.name)
    return any(PurePosixPath(setting.path).parts[0] in directories for setting in critics)


PERLCRITIC_SETTINGS = file_reader("perlcritic", (".perlcriticrc", "perlcriticrc"))
PERLCRITIC_ANALYZER = analyzer(
    name="perlcritic",
    languages=PERL,
    how="perlcritic lib t",
    analyses=lambda command, facts: analysed() if _runs_perlcritic(command, facts) else None,
    rules=defined_by(files=(PERLCRITIC_SETTINGS.name,)),
)

CPAN_AUDIT = auditor(
    name="cpan-audit",
    languages=PERL,
    how="cpan-audit deps . (CPAN::Audit)",
    audits=when(starts(("cpan-audit",)), audited),
)

FUNCTION_LENGTH_LIMITERS = function_length_limiters(PERL)


# --- Outputs --------------------------------------------------------------------------------------------------------


def _output(
    name: str, globs: str, paths: tuple[str, ...], hint: str, artifacts: tuple[str, ...], tied: frozenset[str]
) -> BuildOutput:
    return BuildOutput(
        languages=PERL,
        build_systems=tied,
        name=name,
        globs=ignored_at_top_level(globs),
        paths=paths,
        hint=hint,
        artifacts=artifacts,
    )


# Dist::Zilla builds and tests in its build directory (.build/, Name-1.0/): its blib/ and MYMETA files are there.
BLIB = _output(
    "the blib build directory",
    "blib",
    directories("blib"),
    "consider ignoring blib/",
    ("/blib/",),
    frozenset({MAKEMAKER.name, MODULE_BUILD.name}),
)
MYMETA = _output(
    "the MYMETA files",
    r"MYMETA\.\*|MYMETA\.(?:json|yml)",
    ("MYMETA.json", "MYMETA.yml"),
    "consider ignoring MYMETA.*",
    ("MYMETA.json", "MYMETA.yml"),
    frozenset({MAKEMAKER.name, MODULE_BUILD.name}),
)
BUILD_DIRECTORY = _output(
    "Module::Build's _build directory",
    "_build",
    directories("_build"),
    "consider ignoring _build/ (and the Build script)",
    ("/_build/",),
    frozenset({MODULE_BUILD.name}),
)
CARTON_LOCAL = _output(
    "Carton's local directory",
    "local",
    directories("local"),
    "consider ignoring local/ (carton install writes it)",
    ("/local/",),
    frozenset({CPANFILE.name}),
)
# Devel::Cover's database, for distributions (whose outputs hide the language-wide ones) and for plain scripts alike.
COVER_DB, COVER_DB_OF_SCRIPTS = (
    _output(
        "Devel::Cover's database",
        "cover_db",
        directories("cover_db"),
        "consider ignoring cover_db/",
        ("/cover_db/",),
        tied,
    )
    for tied in (BUILD_SYSTEMS, frozenset())
)


# --- Recognition and toolchains -------------------------------------------------------------------------------------

_PERL_VERSION = r"(5\.\d+(?:\.\d+)?|latest)"

PERL_ECOSYSTEM = Ecosystem(
    label="Perl",
    links={"Perl": "https://www.perl.org/"},
    languages=PERL,
    build_systems=(MAKEMAKER, MODULE_BUILD, DIST_ZILLA, CPANFILE),
    source_suffixes={".pm": "Perl"},
    # `.pl` is Prolog's too and `.t` OCaml's cram tests; POD and XS files belong to a distribution without being Perl.
    ambiguous_suffixes={".pl": "Perl", ".t": "Perl", ".psgi": "Perl", ".pod": None, ".xs": None, ".PL": None},
    toolchain=toolchain_patterns(
        "Perl",
        version=_PERL_VERSION,
        inputs=("perl-version",),
        images=("perl",),
        more=(rf"\bperlbrew\s+(?:install|use|switch)\s+(?:perl-)?{_PERL_VERSION}",),
        # Devel::Cover's `cover` is a program of its own: `raco cover` and `go tool cover` are other languages'.
        programs=("perl", "prove", "cpanm", "cpm", "carton", "dzil", "perltidy", "perlcritic", "cover"),
        setup=("perl",),
    ),
)

PERL_VERSIONS = versions_axis("Perl version", "Perl", PERL)
