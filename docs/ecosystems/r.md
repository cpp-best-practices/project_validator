# R

Learn more: [R](https://www.r-project.org/).

Recognised by `.R` sources and a `DESCRIPTION` with a `Package:` field. CI's R code is read from `Rscript -e "…"` (or `R
-e`), a step with `shell: Rscript {0}`, and r-lib/actions (`check-r-package` runs rcmdcheck).

## `tests-run`

testthat (`tests/testthat/test-*.R`), tinytest (`inst/tinytest/test_*.R`) or test scripts (`tests/*.R`), run by `R CMD
check`, `rcmdcheck::rcmdcheck()`, `r-lib/actions/check-r-package`, `devtools::test()`, `devtools::check()`,
`testthat::test_local()` or `tinytest::test_package()`. R CMD check compiles `src/`, so its tests count for that C, C++
or Fortran too (#276).

## `coverage`

covr (lines): `covr::package_coverage()`, `codecov()`, `coveralls()`, `report()` or `to_cobertura()`.

## `platform-matrix`

The toolchains are R versions: r-lib/actions/setup-r's `r-version`, or a rocker or `r-base` image.

## `compiler-warnings`

`lintr::lint_package()` failing on a lint: `LINTR_ERROR_ON_LINT=true` or `error_on_lint = TRUE`. The `lintr` pre-commit
hook fails by itself.

## `warnings-as-errors`

`rcmdcheck::rcmdcheck(error_on = "warning")` (or `"note"`), the default of `r-lib/actions/check-r-package`. `R CMD
check` alone fails only on an ERROR.

## `code-formatting`

`air format --check .`. styler (`styler::style_pkg()`, or the `style-files` hook) rewrites.

## `static-analysis`

lintr; linters in `.lintr`.

## `copy-paste-detection`

jscpd with a `threshold`.

## `function-limits`

lizard.

## `dependency-management`

`DESCRIPTION`'s `Imports`, `Depends` and `LinkingTo`. A project whose `.Rprofile` activates renv commits `renv.lock`.

## `license`

`License:` in `DESCRIPTION` (`GPL-3`, `MIT + file LICENSE`, ... read as SPDX). Without a license file it warns.

## `committed-artifacts`

`.Rhistory`, `.RData`, `.Rproj.user/` and `*.Rcheck/`.

## `vcs-ignore`

All four of the above.

## Not judged

`hardening`, `compiler-extensions`, `ci-build-types`, `type-checking`; security scanning, dependency audit, fuzzing and
mutation testing (no known tool).
