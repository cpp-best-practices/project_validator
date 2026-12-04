# Zig

Learn more: [Zig](https://ziglang.org/).

Recognised by `.zig` sources and `build.zig` (with `build.zig.zon`, the dependency manifest). `.zig-cache`
(`zig-cache` before Zig 0.13) and `zig-out` beside `build.zig` are build trees.

Zig has no warnings (an unused variable is an error), so `compiler-warnings` and `warnings-as-errors` are skipped.

## `tests-run`

`test "…" {` blocks in `.zig` files, or `build.zig` run steps with checks (`addCheck`, `expectExitCode`), run by
`zig build test`, `zig build` of a step depending on it (zigup's `ci`), or `zig test src/main.zig`.

## `coverage`

kcov, counting lines: `zig test src/main.zig --test-cmd kcov --test-cmd kcov-output --test-cmd-bin`, or kcov run on
the binary.

## `platform-matrix`

The toolchains are Zig versions: `version` of mlugg/setup-zig or goto-bus-stop/setup-zig (read only after their own
`uses:` line), korandoru/setup-zig's `zig-version`, a matrix key `zig`, or `zigup`. A job naming none runs
`build.zig.zon`'s `minimum_zig_version`, which mlugg/setup-zig installs when given no `version`.

## `ci-build-types`

The optimize mode (`-Doptimize=ReleaseSafe` to `zig build`, `-O ReleaseSafe` to `zig test`): Debug by default, or
ReleaseSafe, ReleaseFast, ReleaseSmall. CI builds each platform in Debug and a release mode, with and without
sanitizers (`-fsanitize-c`, `-fsanitize-thread`).

## `hardening`

Safety checks (bounds, overflow, null, undefined behaviour) are on in Debug and ReleaseSafe only. Keep them in release
with `-Doptimize=ReleaseSafe` in CI or ReleaseSafe as default in `build.zig`
(`standardOptimizeOption(.{ .preferred_optimize_mode = .ReleaseSafe })`). A build with no `addExecutable` is skipped.

## `fuzz-testing`

`std.testing.fuzz` in a test block (or a `fuzz` step in `build.zig`), run by `zig build test --fuzz` or
`zig build fuzz`.

## `code-formatting`

`zig fmt --check .` in CI; `zig fmt .` rewrites.

## `function-limits`

lizard in CI with a length limit.

## `committed-artifacts`

`.zig-cache/` (or `zig-cache/`) and `zig-out/`.

## `vcs-ignore`

`.zig-cache/` (or `zig-cache/`) and `zig-out/`.

## Not judged

`compiler-warnings` and `warnings-as-errors` (no warnings), `compiler-extensions` (no standard to pick),
`type-checking` (statically typed); no known security scanner, dependency auditor or mutation tool reads Zig;
`dependency-management` (each dependency's `.hash` in `build.zig.zon`) is not judged yet.
