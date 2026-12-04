# Rust

Learn more: [Rust](https://www.rust-lang.org/).

Recognised by `.rs` sources and Cargo (`Cargo.toml`).

## `tests-run`

`#[test]` functions (and `#[tokio::test]`, `#[wasm_bindgen_test]`) run by `cargo test`, nextest, llvm-cov, tarpaulin or
`wasm-pack test`. A `cargo test` filter no test name matches (`cargo test no_such_test`) runs no test.
`PyO3/maturin-action` (`maturin build`) runs no tests. A crate depending on PyO3, with no Rust tests, is tested by the
Python tests that import its module (its `[lib]` name, else its package's).

## `fuzz-testing`

cargo-fuzz and AFL.rs targets (files that call `fuzz_target!` or `afl::fuzz!`), run in CI by `cargo fuzz run <target>`
(with or without a `+toolchain`) or `cargo afl fuzz`. proptest and quickcheck tests alone warn: they are property-based
tests.

## `coverage`

cargo-llvm-cov, cargo-tarpaulin or grcov with `--branch`. MC/DC coverage (`cargo llvm-cov --mcdc`, or
`-Zcoverage-options=mcdc` in RUSTFLAGS) is a bonus. A threshold of 0 (`cargo llvm-cov --fail-under-lines 0`) gates
nothing, and the result names it.

## `platform-matrix`

The toolchains are Rust toolchains; a job naming none uses the channel `rust-toolchain.toml` (or `rust-toolchain`) pins,
else the runner's default.

## `ci-build-types`

Every OS/toolchain combination builds the debug and release profiles, each with and without sanitizers.

## `sanitizers`

Tests under Miri (`cargo +nightly miri test`) or a nightly sanitizer (`RUSTFLAGS=-Zsanitizer=address`) in CI.

## `compiler-warnings`

`cargo clippy` with `-D warnings` and `clippy::pedantic` (toolchain or global options before clippy are fine:
`cargo +nightly --config ci.toml clippy`). `-D warnings` in `RUSTDOCFLAGS` does not count. A later flag undoing an
earlier one (`-W clippy::pedantic -A clippy::pedantic`, `-D warnings -A warnings`) counts as not enforced, and the
result names both.

## `warnings-as-errors`

`RUSTFLAGS="-D warnings"`, `cargo clippy -- -D warnings`, `[lints.rust] warnings = "deny"` or `#![deny(warnings)]`.
`cargo clippy -- -D warnings -A warnings` counts as not enforced.

## `hardening`

`overflow-checks` in release builds.

## `mutation-testing`

cargo-mutants (`cargo mutants`; settings in `.cargo/mutants.toml`). `cargo mutants --in-diff changes.diff` counts as
running on the changes only.

## `code-formatting`

rustfmt: `cargo fmt --check` (with any toolchain, `cargo +nightly fmt -- --check`), `rustfmt --check`, or the
`actions-rust-lang/rustfmt` action. CI enforcement alone passes; settings in `rustfmt.toml` or `.rustfmt.toml`.

## `function-limits`

lizard in CI with a length limit.

## `static-analysis`

`cargo clippy` (any toolchain) or a clippy action; lints configured in `clippy.toml` or Cargo.toml's `[lints.clippy]`.

## `security-scanning`

`unsafe_code` forbidden crate-wide (in `[lints.rust]`, a crate attribute, Cargo's `rustflags` or the command line)
where CI builds. CodeQL, GitLab SAST or semgrep count too.

## `dependency-management`

A binary crate (`src/main.rs`, `src/bin/`, or a `[[bin]]` target) commits `Cargo.lock`; a library need not. A
workspace's `Cargo.lock` locks every member.

## `dependency-audit`

cargo audit (or `rustsec/audit-check`, `actions-rust-lang/audit`), or `cargo deny check` with its advisories check (or
`EmbarkStudios/cargo-deny-action`).

## `license`

`[package] license` in `Cargo.toml`.

## `committed-artifacts`

A top-level `target/`.

## `vcs-ignore`

`/target`.
