# Julia

Learn more: [Julia](https://julialang.org/).

Recognised by `.jl` sources and a Pkg `Project.toml` (or `JuliaProject.toml`). CI's Julia is read from `julia -e '…'`, a
step with `shell: julia {0}`, and julia-actions (`julia-runtest` is `Pkg.test()` with coverage). A command Julia code
runs (``run(`npm run test`)``), or the program of a JLL package it uses (`biome_jll.biome()`), counts as the job's.

## `tests-run`

`@test` and `@testset` under `test/`, run by `Pkg.test()`, `julia-actions/julia-runtest` or `julia test/runtests.jl`.

## `coverage`

Lines (the finest Julia has): `julia --code-coverage` (julia-runtest's default), `Pkg.test(coverage = true)`, or
Coverage.jl (`julia-actions/julia-processcoverage`).

## `platform-matrix`

The toolchains are Julia versions: julia-actions/setup-julia's `version`, a matrix key `julia-version` or `julia`, a
`julia:` image, or `juliaup add`.

## `compiler-warnings`

Aqua.jl: `Aqua.test_all(YourPackage)` in the tests.

## `warnings-as-errors`

`--depwarn=error`, or julia-runtest's `depwarn: error`.

## `type-checking`

JET.jl: the tests call `JET.test_package(YourPackage)` (or `report_package`) and CI runs them.

## `code-formatting`

JuliaFormatter's `format(".")` failing on changes (`format(".") || exit(1)`, as `julia-actions/julia-format` does);
`.JuliaFormatter.toml`. Or Runic: `runic --check .` (or `fredrikekre/runic-action`).

## `copy-paste-detection`

PMD CPD (`pmd cpd`) or jscpd with a `threshold`.

## `security-scanning`

semgrep failing on findings.

## `dependency-management`

A package bounds each `[deps]` entry in `[compat]`; an environment (a `Project.toml` naming no package) commits
`Manifest.toml`.

## `committed-artifacts`

`*.jl.cov`, `*.jl.*.cov` and `*.jl.mem`.

## `vcs-ignore`

`*.jl.cov` (or `*.jl.*.cov`) and `*.jl.mem`.

## Not judged

`hardening`, `compiler-extensions`, `ci-build-types`; static analysis beyond Aqua and JET, dependency audit, function
limits, fuzzing and mutation testing (no known tool).
