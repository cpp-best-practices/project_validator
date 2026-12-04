# Julia

Learn more: [Julia](https://julialang.org/).

Recognised by `.jl` sources and a Pkg `Project.toml` (or `JuliaProject.toml`) naming a package or dependencies.

CI runs Julia as `julia -e 'using Pkg; Pkg.test()'`, as a step with `shell: julia --color=yes {0}`, or through
julia-actions, each read as the julia command it runs (`julia-runtest` is `Pkg.test()` with coverage and its
`depwarn`).

## `tests-run`

`@test` and `@testset` in `test/runtests.jl` (or another file under `test/`), run by `Pkg.test()`,
`julia-actions/julia-runtest` or `julia test/runtests.jl`.

## `coverage`

Line coverage (the finest Julia has): `julia --code-coverage` (julia-runtest's default), `Pkg.test(coverage = true)`,
or Coverage.jl processing `.cov` files (`julia-actions/julia-processcoverage`).

## `platform-matrix`

The toolchains are Julia versions: julia-actions/setup-julia's `version` (`1`, `1.10`, `lts`, `pre`, `nightly`), a
matrix key `julia-version` or `julia`, a `julia:` image, or `juliaup add`.

## `compiler-warnings`

Aqua.jl stands in for compiler warnings: `Aqua.test_all(YourPackage)` in `test/runtests.jl`.

## `warnings-as-errors`

`--depwarn=error` on the julia command line, or julia-runtest's `depwarn: error`.

## `type-checking`

JET.jl: the tests call `JET.test_package(YourPackage)` (or `report_package`) and CI runs them.

## `code-formatting`

JuliaFormatter's `format(".")` with the script failing on changes (`format(".") || exit(1)`, as
`julia-actions/julia-format` does, or `git diff --exit-code` after it); `.JuliaFormatter.toml` may pick another
format. Or Runic: `runic --check .` (or `fredrikekre/runic-action`); `runic --inplace .` only rewrites.
`.JuliaFormatter.toml`'s `ignore = ["*"]` leaves nothing to check, and the result says so.

A command Julia code runs (``run(`npm run test`)``), or a JLL package's program run from code using it (`using
biome_jll`, then a backtick command running `biome_jll.biome()`), counts as a command of the job for every profile.

## `security-scanning`

semgrep (CodeQL and GitLab SAST do not read Julia).

## `dependency-management`

A package bounds each `[deps]` entry in `[compat]`; an environment (a `Project.toml` without a package name) commits
`Manifest.toml` instead.

## `committed-artifacts`

`--code-coverage` output (`*.jl.cov`, `*.jl.*.cov`) and `--track-allocation` output (`*.jl.mem`).

## `vcs-ignore`

`*.jl.cov` (or `*.jl.*.cov`) and `*.jl.mem`. `Manifest.toml` is left to `dependency-management`.

## Not judged

`hardening`, `compiler-extensions`, `ci-build-types` (memory-safe); no known static analyzer besides Aqua and JET,
dependency auditor, function length limiter (lizard does not parse Julia), fuzzer or mutation tool reads Julia.
