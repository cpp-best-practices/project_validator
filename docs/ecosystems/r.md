# R

Learn more: [R](https://www.r-project.org/).

Recognised by `.R` sources (and, in an R project, `.r`; R Markdown, Quarto, Sweave, Rd and RStudio project files
belong to the ecosystem with no language of their own) and a `DESCRIPTION` with a `Package:` field.
`<package>.Rcheck` directories are never read.

CI runs R code via `Rscript -e "covr::codecov()"` (or `R -e`), a step with `shell: Rscript {0}`, or r-lib/actions
(`check-r-package` runs rcmdcheck with its inputs).

## `tests-run`

testthat (`test_that()` in `tests/testthat/test-*.R`), tinytest (`inst/tinytest/test_*.R`) or test scripts
(`tests/*.R`), run by `R CMD check`, `rcmdcheck::rcmdcheck()`, `r-lib/actions/check-r-package`, `devtools::test()`,
`devtools::check()`, `testthat::test_local()` and kin, or `tinytest::test_package()`. R CMD check compiles `src/`, so
its tests count for that C, C++ or Fortran too (upstream #276).

## `coverage`

Line coverage by covr: `covr::package_coverage()`, `covr::codecov()`, `covr::coveralls()`, `covr::report()` or
`covr::to_cobertura()`.

## `platform-matrix`

The toolchains are R versions: r-lib/actions/setup-r's `r-version` (`release`, `devel`, `oldrel-1`, or a version), or
a rocker (`rocker/r-ver:4.4.1`, `rocker/tidyverse`, `rocker/verse`) or `r-base` image.

## `compiler-warnings`

`lintr::lint_package()` in CI, failing on a lint: `LINTR_ERROR_ON_LINT=true` or `error_on_lint = TRUE`. The `lintr`
pre-commit hook fails by itself.

## `warnings-as-errors`

`rcmdcheck::rcmdcheck(error_on = "warning")` (or `"note"`), the default of `r-lib/actions/check-r-package`.
`R CMD check` alone fails only on an ERROR.

## `code-formatting`

air: `air format --check .` (`air format .` rewrites; `air.toml` optional). styler (`styler::style_pkg()`, or the
`style-files` pre-commit hook) counts only where the job then fails on `git diff --exit-code` or commits the changes.

## `static-analysis`

lintr, with linters from `.lintr` (defaults otherwise).

## `function-limits`

lizard in CI with a length limit.

## `dependency-management`

`DESCRIPTION`'s `Imports`, `Depends` (beyond R) and `LinkingTo`. A project whose `.Rprofile` activates renv commits
`renv.lock`.

## `license`

`License:` in `DESCRIPTION` (`GPL-3`, `GPL (>= 2)`, `MIT + file LICENSE`, read as `GPL-3.0-only`,
`GPL-2.0-or-later`, `MIT`). Without a license file it warns: commit the license text.

## `committed-artifacts`

`.Rhistory`, `.RData`, `.Rproj.user/` and `*.Rcheck/`.

## `vcs-ignore`

Each of `.Rhistory`, `.RData`, `.Rproj.user/` and `*.Rcheck/`.

## Not judged

`hardening`, `compiler-extensions`, `ci-build-types` and `type-checking` (R is interpreted); security scanning,
dependency audit, fuzz and mutation testing (no known tool).
