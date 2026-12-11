# Zig

Learn more: [Zig](https://ziglang.org/).

Recognised by `.zig` sources and `build.zig` (with `build.zig.zon`).

## `tests-run`

`test "…" {` blocks, or `build.zig` run steps with checks (`addCheck`, `expectExitCode`), run by `zig build test`, `zig
build` of a step depending on it, or `zig test src/main.zig`.

## `coverage`

kcov (lines): `zig test src/main.zig --test-cmd kcov --test-cmd kcov-output --test-cmd-bin`, or kcov run on the binary.

## `platform-matrix`

The toolchains are Zig versions: `version` of mlugg/setup-zig or goto-bus-stop/setup-zig, korandoru/setup-zig's
`zig-version`, a matrix key `zig`, or `zigup`. A job naming none runs `build.zig.zon`'s `minimum_zig_version`.

## `ci-build-types`

The optimize mode (`-Doptimize=` to `zig build`, `-O` to `zig test`): Debug, the default, and a release mode
(ReleaseSafe, ReleaseFast, ReleaseSmall). Sanitizers: `-fsanitize-c`, `-fsanitize-thread`.

## `hardening`

Safety checks stay on in release: `-Doptimize=ReleaseSafe` in CI, or ReleaseSafe preferred in `build.zig`
(`standardOptimizeOption(.{ .preferred_optimize_mode = .ReleaseSafe })`). A build with no `addExecutable` is skipped.

## `fuzz-testing`

`std.testing.fuzz` in a test block (or a `fuzz` step in `build.zig`), run by `zig build test --fuzz` or `zig build
fuzz`. A `.zig-cache` restored by `actions/cache` keeps its corpus; without it, WARN.

## `code-formatting`

`zig fmt --check .`.

## `function-limits`

lizard.

## `committed-artifacts`

`.zig-cache/` (or `zig-cache/`) and `zig-out/`.

## `vcs-ignore`

`.zig-cache/` (or `zig-cache/`) and `zig-out/`.

## Not judged

`compiler-warnings` and `warnings-as-errors` (Zig has no warnings), `compiler-extensions`, `type-checking`; security
scanning, dependency audit and mutation testing (no known tool); `dependency-management` (not judged yet).
