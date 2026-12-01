# Rust

Learn more: [Rust](https://www.rust-lang.org/).

Recognised by `.rs` sources and Cargo (`Cargo.toml`).

## `tests-run`

`#[test]` functions (and `#[tokio::test]`, `#[wasm_bindgen_test]`) run by `cargo test`, nextest, llvm-cov, tarpaulin
or `wasm-pack test`. A `cargo test` filter that no test's name holds (`cargo test no_such_test`) selects no test: the
run is no test run. `PyO3/maturin-action` builds wheels with `maturin build`: it runs no tests, and is no unread action.
A crate that depends on PyO3 builds a Python module (its `[lib]` name, else its package's): with no Rust tests of its
own, it is tested by the Python tests that import that module (ast-grep's crates/pyo3, by pytest).

## `fuzz-testing`

cargo-fuzz and AFL.rs targets (files that call `fuzz_target!` or `afl::fuzz!`), run by a CI step `cargo fuzz run
<target>` (with or without a `+toolchain`) or `cargo afl fuzz`. proptest and quickcheck tests alone warn: they are
property-based tests, not fuzz targets.

## `coverage`

cargo-llvm-cov, cargo-tarpaulin or grcov with `--branch`. MC/DC coverage (`cargo llvm-cov --mcdc`, or
`-Zcoverage-options=mcdc` in RUSTFLAGS) is a bonus. A threshold of 0 (`cargo llvm-cov --fail-under-lines 0`) fails no
run: the coverage is reported, not gated, and the result names the threshold.

## `platform-matrix`

The toolchains are Rust toolchains; a job that names none runs the channel `rust-toolchain.toml` (or `rust-toolchain`)
pins, else the runner's default.

## `ci-build-types`

Every OS/toolchain combination builds the debug and release profiles, each with and without sanitizers.

## `sanitizers`

CI runs the tests under Miri (`cargo +nightly miri test`), which finds undefined behaviour, or builds with a nightly
sanitizer (`RUSTFLAGS=-Zsanitizer=address`). Fails when neither runs.

## `compiler-warnings`

`cargo clippy`, `-D warnings` and `clippy::pedantic`, with any toolchain or global options before clippy
(`cargo +nightly --config ci.toml clippy`). `-D warnings` in `RUSTDOCFLAGS` denies rustdoc's lints only and does not
count. clippy reads the last level a lint is given: a later flag that undoes an earlier one (`-W clippy::pedantic -A
clippy::pedantic`, `-D warnings -A warnings`) leaves the earlier in place but not enforced, and the result names both;
`-A clippy::pedantic` alone does not turn pedantic on.

## `warnings-as-errors`

Warnings are denied somewhere the build or CI reads it: `RUSTFLAGS="-D warnings"`, `cargo clippy -- -D warnings`,
`[lints.rust] warnings = "deny"` or `#![deny(warnings)]`. `cargo clippy -- -D warnings -A warnings` allows the
warnings it denied: in place but not enforced.

## `hardening`

`overflow-checks` in release builds.

## `mutation-testing`

cargo-mutants (`cargo mutants`; settings in `.cargo/mutants.toml`). `cargo mutants --in-diff changes.diff` counts as
running on the changes only.

## `code-formatting`

rustfmt: `cargo fmt --check` (with any toolchain, `cargo +nightly fmt -- --check`), `rustfmt --check`, or the
`actions-rust-lang/rustfmt` action. It has a default style, so CI enforcement alone passes; its style can be set in
`rustfmt.toml` or `.rustfmt.toml`, which applies to the crates at and below it.

## `function-limits`

lizard runs in CI with a length limit.

## `static-analysis`

`cargo clippy` (with any toolchain), or a clippy action; its lints configured in `clippy.toml` or the
`[lints.clippy]` table of Cargo.toml.

## `security-scanning`

`unsafe_code` forbidden crate-wide (in `[lints.rust]`, a crate attribute, Cargo's `rustflags` or the command line) where
cargo builds. In CI, where the tool runs (a setting alone, which nothing CI runs reads, does not count); CodeQL, GitLab
SAST or semgrep count too.

## `dependency-management`

A binary crate (`src/main.rs`, `src/bin/`, or a `[[bin]]` target) commits `Cargo.lock`; a library need not. Each crate
declares its own dependencies (`[workspace.dependencies]` only sets the versions members use), and a workspace's
`Cargo.lock` locks every member.

## `dependency-audit`

cargo audit (or `rustsec/audit-check`, `actions-rust-lang/audit`), or `cargo deny check` with its advisories check
(or `EmbarkStudios/cargo-deny-action`).

## `license`

`[package] license` in `Cargo.toml`.

## `committed-artifacts`

A top-level `target/`.

## `vcs-ignore`

`/target`.
