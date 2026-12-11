"""Rust's practices: the settings it asks for, and their wording (see `project_validator.facts.practices`)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import PurePosixPath

from project_validator.core import Context
from project_validator.ecosystems.rust import CARGO_OPTIONS, RUST_LANGUAGE
from project_validator.ecosystems.rust.lints import MANIFEST, lint_inheritors, workspace_lint_tables
from project_validator.facts import Fact, Facts, Setting
from project_validator.facts.build import BuildTarget
from project_validator.facts.practices import Practice, PracticeName, Wording, always, required, requirement_reader
from project_validator.facts.scopes import Reached, package_reader, reached_below
from project_validator.facts.tools import owner
from project_validator.text import Pattern

CARGO_CONFIG_FILES = (".cargo/config.toml", ".cargo/config")


def _setting(name: str, regex: str) -> Pattern:
    return Pattern(name, re.compile(regex, re.MULTILINE))


RUST_LINTS = (
    # cargo's toolchain and global options may come before the subcommand (`cargo --config ci.toml clippy`).
    _setting("cargo clippy", rf"\bcargo\s+(?:{CARGO_OPTIONS}\s+)*clippy\b"),
    # Not on a line that sets RUSTDOCFLAGS, which denies rustdoc's lints only.
    _setting(
        "-D warnings",
        r"""^(?:(?!RUSTDOCFLAGS)[^\n])*?(?:-D[\s"',]*warnings\b|--deny[=\s]+warnings\b)"""
        r"""|\bdeny\s*\(\s*warnings\s*\)|^\s*warnings\s*=\s*["']deny["']""",
    ),
    # `-D clippy::pedantic` and `-Dclippy::pedantic` alike; not `-A clippy::pedantic`, which allows them (#477).
    _setting(
        "clippy::pedantic",
        r"(?<!-A )(?<!--allow )(?<!--allow=)(?:\b|(?<=-[DWF]))clippy::pedantic\b|^\s*pedantic\s*=",
    ),
)


RUST_LINT_SETTINGS_FILES = (*CARGO_CONFIG_FILES, "Cargo.toml", "lib.rs", "main.rs")


_RUST_LINTS = tuple(required(lint) for lint in RUST_LINTS)


def _own_lints(path: str, text: str) -> str:
    """A file's text without `[workspace.lints]`, which counts only in the crates that inherit it (#589)."""
    return workspace_lint_tables(text)[0] if PurePosixPath(path).name == MANIFEST else text


_read_inherited = requirement_reader("Rust lint settings", (), _RUST_LINTS).read


def _inherited_warning_settings(context: Context) -> Iterator[Fact]:
    for crate, workspace in lint_inheritors(context):
        tables = workspace_lint_tables(context.project.read_text(workspace))[1]
        yield from _read_inherited(crate, tables)


RUST_WARNING_SETTINGS = replace(
    requirement_reader("Rust lint settings", RUST_LINT_SETTINGS_FILES, _RUST_LINTS, code=_own_lints),
    read_project=_inherited_warning_settings,
)


CARGO_PACKAGES = package_reader("Cargo", (MANIFEST,), re.compile(r"^\s*\[package\]", re.MULTILINE))


def _reached(setting: Setting, facts: Facts, *, below: bool) -> Reached:
    """The packages a setting reaches: Cargo configuration's, every package below it; a manifest's or crate root's,
    its own package, or with `below` (a workspace's profiles) also those under it."""
    folder = PurePosixPath(setting.path).parent
    if folder.name == ".cargo":
        return reached_below("Cargo", facts, str(folder.parent), below=True)
    packages = tuple(target.directory for target in facts.where(BuildTarget, build_system="Cargo"))
    return reached_below("Cargo", facts, owner(str(folder), packages), below=below)


def _lints_reach(setting: Setting, facts: Facts) -> Reached:
    """`[lints]` and a crate root's `#![deny(...)]` reach their own package (#589)."""
    return _reached(setting, facts, below=False)


def _profile_reach(setting: Setting, facts: Facts) -> Reached:
    """A manifest's `[profile]` reaches its workspace: the packages at and below it."""
    return _reached(setting, facts, below=True)


WARNINGS = Practice(
    name=PracticeName.WARNINGS,
    languages=RUST_LANGUAGE,
    requirements=always(*_RUST_LINTS),
    reads=(RUST_WARNING_SETTINGS.name,),
    scope=_lints_reach,
    words=Wording(
        kind="Rust lint settings",
        separator=" ",
        hint='run cargo clippy, deny warnings (-D warnings or [lints.rust] warnings = "deny") and enable '
        "clippy::pedantic",
    ),
)


# Denying warnings anywhere the build reads it (RUSTFLAGS, clippy arguments, [lints.rust], `#![deny(warnings)]`).
WARNINGS_AS_ERRORS = Practice(
    name=PracticeName.WARNINGS_AS_ERRORS,
    languages=RUST_LANGUAGE,
    requirements=always(_RUST_LINTS[1]),
    reads=(RUST_WARNING_SETTINGS.name,),
    scope=_lints_reach,
    words=Wording(
        kind="warnings as errors",
        searched="CI configuration, Cargo.toml, .cargo/config.toml or the crate roots",
        hint='deny warnings: RUSTFLAGS="-D warnings" in CI, cargo clippy -- -D warnings, or [lints.rust] '
        'warnings = "deny"',
    ),
)


# Release builds omit overflow checks unless the profile enables them.
_OVERFLOW_CHECKS = required(
    _setting(
        "release overflow-checks",
        r"^\[profile\.release\][^\[]*^\s*overflow-checks\s*=\s*true\b"
        r"""|-C[\s"',]*overflow-checks(?:=(?:on|yes|y|true))?(?![\w=-])""",
    )
)


RUST_HARDENING_SETTINGS = requirement_reader("Rust build settings", RUST_LINT_SETTINGS_FILES, (_OVERFLOW_CHECKS,))


HARDENING = Practice(
    name=PracticeName.HARDENING,
    languages=RUST_LANGUAGE,
    requirements=always(_OVERFLOW_CHECKS),
    reads=(RUST_HARDENING_SETTINGS.name,),
    scope=_profile_reach,
    words=Wording(
        kind="hardening options",
        hint="set overflow-checks = true in [profile.release] of Cargo.toml",
    ),
)


# Miri checks the tests for undefined behaviour; nightly's -Zsanitizer builds with a sanitizer.
_MIRI = required(_setting("cargo miri test", r"\bcargo\s+(?:\+\S+\s+)?miri\s+(?:test|run|nextest)\b"), in_files=False)
_SANITIZER = required(_setting("-Zsanitizer", r"-Z\s*sanitizer=\w+"), in_files=False)

SANITIZERS = Practice(
    name=PracticeName.SANITIZERS,
    languages=RUST_LANGUAGE,
    requirements=always(_MIRI, _SANITIZER),
    any_one=True,
    words=Wording(
        kind="sanitizers",
        hint="run cargo +nightly miri test, or build with RUSTFLAGS=-Zsanitizer=address on nightly, in CI",
        passed="sanitizers run in CI: {found}",
        failed="no sanitizer runs in CI; run cargo +nightly miri test or build with -Zsanitizer=address",
        question="whether a sanitizer runs in CI",
    ),
)
