"""Rust's tools: what runs its tests, measures coverage, formats, analyses, scans and audits, and the
settings each reads (see `project_validator.facts.tools`)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import PurePosixPath

from project_validator.ecosystems.rust import RUST_LANGUAGE, cargo_argv
from project_validator.facts import Command, Fact, Facts, Setting, resolved
from project_validator.facts.analysis import analysed, analyzer
from project_validator.facts.arguments import has_option, starts_with
from project_validator.facts.audit import audited, auditor
from project_validator.facts.coverage import Granularity, coverage_tool, measured, reported
from project_validator.facts.expansion import Action
from project_validator.facts.formatting import Enforcement, flagged, format_tool, formatted
from project_validator.facts.security import scanned, scanner
from project_validator.facts.settings import SettingsReader, matched_settings, settings, toml_settings
from project_validator.facts.shell import split_words
from project_validator.facts.suppressions import GLOBAL, Disabler, Marker
from project_validator.facts.testing import TestFiles, test_runner, tested, tests_of
from project_validator.facts.tools import Run, defined_by, either, starts, when
from project_validator.tools.audits import multi_ecosystem_audits
from project_validator.tools.limits import function_length_limiters
from project_validator.tools.scanners import multi_language_scanners

RUSTFMT_SETTINGS = SettingsReader(
    name="rustfmt",
    files=("rustfmt.toml", ".rustfmt.toml"),
    read=lambda path, text: toml_settings("rustfmt", path, text),
)


def _cargo_fmt(command: Command, facts: Facts) -> Run | None:
    """`cargo fmt --check` (`cargo +nightly fmt --all -- --check`) checks; `cargo fmt` applies."""
    argv = tuple(word for word in resolved(command) if not word.startswith("+"))
    if not starts_with(argv, ("cargo", "fmt")):
        return None
    return formatted(command, facts, checks="--check" in argv)


RUSTFMT = format_tool(
    name="rustfmt",
    languages=RUST_LANGUAGE,
    can={Enforcement.CHECK: "cargo fmt --check", Enforcement.APPLY: "cargo fmt"},
    formats=either(_cargo_fmt, flagged(("rustfmt",), checks=("--check",))),
    style=defined_by(files=("rustfmt",)),
    reads=("rustfmt",),
)


RUSTFMT_ACTION = Action(name="actions-rust-lang/rustfmt", runs=lambda _inputs: (("cargo", "fmt", "--check"),))


def _cargo(command: Command, name: str) -> tuple[str, ...] | None:
    """The arguments after `cargo [+toolchain] name`, when the command runs that cargo subcommand."""
    argv = tuple(word for word in resolved(command) if not word.startswith("+"))
    return argv[1:] if argv[:2] == ("cargo", name) else None


def _cargo_llvm_cov(command: Command, _: Facts) -> Run | None:
    if (argv := _cargo(command, "llvm-cov")) is None:
        return None
    branch = has_option(argv, "--branch")
    gated = (
        LINE if has_option(argv, "--fail-under-lines") else None,
        REGION if has_option(argv, "--fail-under-regions") else None,
    )
    return reported(LINE, REGION, BRANCH if branch else None, PATH if has_option(argv, "--mcdc") else None, gated=gated)


def _cargo_tarpaulin(command: Command, _: Facts) -> Run | None:
    if (argv := _cargo(command, "tarpaulin")) is None:
        return None
    return reported(LINE, BRANCH if has_option(argv, "--branch", "-b") else None)


def _grcov(command: Command, _: Facts) -> Run | None:
    argv = resolved(command)
    if not starts_with(argv, ("grcov",)):
        return None
    return reported(LINE, BRANCH if has_option(argv, "--branch") else None)


_MCDC = re.compile(r"-Z\s*coverage-options=\S*mcdc")


def _rustc_mcdc(command: Command, _: Facts) -> Run | None:
    """rustc's MC/DC instrumentation, on a command line or in RUSTFLAGS."""
    words = (" ".join(resolved(command)), command.env.get("RUSTFLAGS", ""))
    return measured(PATH) if any(_MCDC.search(word) for word in words) else None


LINE, REGION, BRANCH, PATH = Granularity.LINE, Granularity.REGION, Granularity.BRANCH, Granularity.PATH


CARGO_LLVM_COV = coverage_tool(
    name="cargo-llvm-cov",
    languages=RUST_LANGUAGE,
    can={
        LINE: "cargo llvm-cov",
        REGION: "cargo llvm-cov",
        BRANCH: "cargo llvm-cov --branch",
        PATH: "cargo llvm-cov --mcdc",
    },
    measures=_cargo_llvm_cov,
)


CARGO_TARPAULIN = coverage_tool(
    name="cargo-tarpaulin",
    languages=RUST_LANGUAGE,
    can={LINE: "cargo tarpaulin", BRANCH: "cargo tarpaulin --branch"},
    measures=_cargo_tarpaulin,
)


GRCOV = coverage_tool(
    name="grcov", languages=RUST_LANGUAGE, can={LINE: "grcov", BRANCH: "grcov --branch"}, measures=_grcov
)


RUSTC_MCDC = coverage_tool(
    name="rustc MC/DC",
    languages=RUST_LANGUAGE,
    can={PATH: "RUSTFLAGS=-Zcoverage-options=mcdc"},
    measures=_rustc_mcdc,
)


# `#[test]`, an async runtime's (`#[tokio::test]`), and wasm-bindgen's, run on WebAssembly (`#[wasm_bindgen_test]`).
RUST_TEST_FILES = TestFiles(
    name="#[test] functions",
    languages=RUST_LANGUAGE,
    path=re.compile(r"\.rs$"),
    contains=re.compile(r"#\[(?:\w+::)*(?:wasm_bindgen_)?test\b"),
)


def _cargo_test(command: Command, _facts: Facts) -> Run | None:
    """`cargo test`, and the cargo tools that run the tests: nextest, llvm-cov and tarpaulin (any toolchain); and
    `wasm-pack test`, which runs them on WebAssembly (ast-grep's crates/wasm: upstream #482)."""
    argv = tuple(word for word in resolved(command) if not word.startswith("+"))
    runs = starts_with(argv, ("cargo", "test"), ("cargo", "nextest"), ("cargo", "llvm-cov"), ("cargo", "tarpaulin"))
    runs = runs or starts_with(argv, ("wasm-pack", "test"))
    return tested() if runs else None


CARGO_TEST = test_runner(
    name="cargo test", languages=RUST_LANGUAGE, how="cargo test", runs=_cargo_test, tests=tests_of(RUST_TEST_FILES.name)
)


# Forbidding unsafe code crate-wide makes the compiler reject the code whose memory safety it cannot check: in the
# manifest's lints table, as a crate attribute, or on the command line.
_FORBIDS_UNSAFE = re.compile(r"#!\[\s*(?:forbid|deny)\s*\([^)]*\bunsafe_code\b")


_UNSAFE_FLAG = re.compile(r"""-[FD][\s"',]*unsafe_code\b|--(?:forbid|deny)[=\s]+unsafe_code\b""")


_FORBIDDEN = frozenset({"forbid", "deny"})


def _flags(value: object) -> str:
    return " ".join(map(str, value if isinstance(value, tuple) else (value,)))


def _cargo_configuration(path: str, text: str) -> Iterator[Fact]:
    """The rustflags of Cargo's configuration, when they forbid unsafe code."""
    for fact in toml_settings("Rust lints", path, text, "build"):
        if not isinstance(fact, Setting):
            yield fact
        elif fact.key == "rustflags" and _UNSAFE_FLAG.search(_flags(fact.value)):
            yield from settings("Rust lints", path, (("unsafe_code", "forbid"),))


def _read_unsafe_code(path: str, text: str) -> Iterator[Fact]:
    """Unsafe code forbidden: in a manifest's lints, a crate attribute, or the rustflags of Cargo's configuration."""
    if PurePosixPath(path).parent.name == ".cargo":
        yield from _cargo_configuration(path, text)
    elif PurePosixPath(path).name == "Cargo.toml":
        for table in (("lints", "rust"), ("workspace", "lints", "rust")):
            found = toml_settings("Rust lints", path, text, *table)
            yield from (fact for fact in found if not isinstance(fact, Setting) or fact.key.startswith("unsafe_code"))
    else:
        yield from matched_settings("Rust lints", path, text, {"unsafe_code": (_FORBIDS_UNSAFE, "forbid")})


RUST_LINT_SETTINGS = SettingsReader(
    name="Rust lints",
    files=("Cargo.toml", "lib.rs", "main.rs", ".cargo/config.toml", ".cargo/config"),
    read=_read_unsafe_code,
)


_CARGO_COMPILES = frozenset({"build", "check", "test", "clippy", "run", "rustc", "nextest", "llvm-cov", "tarpaulin"})


def _unsafe_forbidden(command: Command, facts: Facts) -> Run | None:
    """A cargo build that compiles the crate with unsafe code forbidden, by its settings or flags."""
    argv = cargo_argv(resolved(command))
    if not starts_with(argv, *(("cargo", compiles) for compiles in _CARGO_COMPILES)):
        return None
    if _UNSAFE_FLAG.search(" ".join((*argv, command.env.get("RUSTFLAGS", "")))):
        return scanned()
    read = [setting for setting in facts.settings("Rust lints") if str(setting.value) in _FORBIDDEN]
    return scanned(read=read) if read and _covers_every_crate(read, facts) else None


def _covers_every_crate(forbidding: list[Setting], facts: Facts) -> bool:
    """Whether the settings forbid unsafe code in the whole build: one at the top (the root manifest, Cargo's
    configuration), or one in every crate (ruff's one forbidding member crate does not cover the others)."""
    from project_validator.facts.structure import SourceFile  # structure reads the profiles

    if any(_top_level(setting.path) for setting in forbidding):
        return True
    crate_roots = {
        _crate_of(source.path) for source in facts.of(SourceFile) if PurePosixPath(source.path).name in _ROOTS
    }
    covered = {_crate_of(setting.path) for setting in forbidding}
    return bool(crate_roots) and crate_roots <= covered


_ROOTS = frozenset({"lib.rs", "main.rs"})


def _top_level(path: str) -> bool:
    return path == "Cargo.toml" or PurePosixPath(path).parent.name == ".cargo"


def _crate_of(path: str) -> str:
    """The crate a file belongs to: the directory above its src/ (or its manifest's directory)."""
    parts = PurePosixPath(path).parts
    if "src" in parts:
        return "/".join(parts[: parts.index("src")]) or "."
    return str(PurePosixPath(path).parent)


SECURITY_SCANNERS = (
    scanner(
        name="unsafe_code forbidden",
        languages=RUST_LANGUAGE,
        how='unsafe_code = "forbid" in [lints.rust]',
        scans=_unsafe_forbidden,
        reads=("Rust lints",),
    ),
    *multi_language_scanners(RUST_LANGUAGE),
)


_DENY_CHECKS = frozenset({"advisories", "bans", "licenses", "sources"})


def _cargo_deny(command: Command, _facts: Facts) -> Run | None:
    """`cargo deny check`, which checks advisories unless told to run only its other checks."""
    argv = tuple(word for word in resolved(command) if not word.startswith("+"))
    if not starts_with(argv, ("cargo", "deny"), ("cargo-deny",)) or "check" not in argv:
        return None
    checks = [word for word in argv[argv.index("check") + 1 :] if word in _DENY_CHECKS]
    return audited() if not checks or "advisories" in checks else None


# Rust has no function length limit of its own here (clippy's too_many_lines counts lines, but is off by default).
FUNCTION_LENGTH_LIMITERS = function_length_limiters(RUST_LANGUAGE)


AUDITORS = (
    auditor(
        name="cargo audit",
        languages=RUST_LANGUAGE,
        how="cargo audit",
        audits=when(starts(("cargo", "audit"), ("cargo-audit",)), audited),
    ),
    auditor(name="cargo deny", languages=RUST_LANGUAGE, how="cargo deny check advisories", audits=_cargo_deny),
    *multi_ecosystem_audits(RUST_LANGUAGE),
)


# PyO3/maturin-action runs maturin (`build` unless its `command` input says otherwise) with its `args`: it builds the
# crate's Python wheels.
MATURIN_ACTION = Action(
    name="PyO3/maturin-action",
    runs=lambda inputs: (("maturin", inputs.get("command") or "build", *split_words(inputs.get("args", ""))),),
)

# Release actions that build the crate: katyo/publish-crates publishes it, taiki-e/upload-rust-binary-action builds its
# binary for a release (ast-grep's release.yml).
PUBLISH_CRATES_ACTION = Action(name="katyo/publish-crates", runs=lambda _inputs: (("cargo", "publish"),))
UPLOAD_RUST_BINARY_ACTION = Action(
    name="taiki-e/upload-rust-binary-action", runs=lambda _inputs: (("cargo", "build", "--release"),)
)

CARGO_DENY_ACTION = Action(
    name="EmbarkStudios/cargo-deny-action",
    runs=lambda inputs: (
        ("cargo", "deny", *split_words(inputs.get("arguments", "")), *split_words(inputs.get("command", "check"))),
    ),
)


def _read_lints(path: str, text: str) -> Iterator[Fact]:
    """clippy's settings: clippy.toml, or the `[lints.clippy]` (or `[workspace.lints.clippy]`) table of Cargo.toml."""
    if PurePosixPath(path).name != "Cargo.toml":
        return toml_settings("clippy", path, text)
    return (
        fact
        for table in (("lints", "clippy"), ("workspace", "lints", "clippy"))
        for fact in toml_settings("clippy", path, text, *table)
    )


CLIPPY_SETTINGS = SettingsReader(name="clippy", files=("clippy.toml", ".clippy.toml", "Cargo.toml"), read=_read_lints)


def _clippy(command: Command, _facts: Facts) -> Run | None:
    """`cargo clippy`, with any toolchain and global options (`cargo +nightly --config ci.toml clippy`)."""
    argv = cargo_argv(resolved(command))
    return analysed() if starts_with(argv, ("cargo", "clippy"), ("cargo-clippy",)) else None


CLIPPY = analyzer(
    name="clippy",
    languages=RUST_LANGUAGE,
    how="cargo clippy",
    analyses=_clippy,
    rules=defined_by(settings=("clippy",)),
    reads=("clippy",),
)


def _clippy_disabled(setting: Setting) -> Iterator[tuple[str, str]]:
    """The lints `[lints.clippy]` allows (`name = "allow"`, or a table whose `level` is `"allow"`)."""
    if str(setting.value) == "allow":
        yield setting.key.partition(".")[0], GLOBAL


# Which lints find bugs is policy: policy/diagnostics.toml (upstream #440).
CLIPPY_DISABLED = Disabler(tool="clippy", settings="clippy", disabled=_clippy_disabled)
ALLOW_ATTRIBUTE = Marker(
    tool="clippy",
    languages=RUST_LANGUAGE,
    pattern=re.compile(r"#!?\[allow\((?P<codes>[^)]*)\)\](?P<reason>[^\n]*)"),
    blanket=re.compile(r"#!\[allow\(\s*warnings\s*\)\]"),
    prefix="clippy::",
)
