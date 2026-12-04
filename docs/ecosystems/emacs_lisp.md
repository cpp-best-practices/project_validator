# Emacs Lisp

Learn more: [Emacs Lisp](https://www.gnu.org/software/emacs/manual/html_node/elisp/).

Recognised by `.el` sources and package build files: `Eask`, `Cask`, or package.el's `<name>-pkg.el`. `.eask/` and
`.cask/` are build trees; byte-compiled `.elc` files belong to the ecosystem.

## `tests-run`

ERT (`ert-deftest`) or Buttercup (`describe`/`it`) tests under `test/` (or `*-test.el`), run by `eask test ert`,
`eask test buttercup`, `eask test ert-runner`, `cask exec ert-runner`, `cask exec buttercup`, the runners themselves,
`makem.sh test`, an Eask command running ERT (`eask run command test`), or batch Emacs
(`emacs -batch -l test/shop-test.el -f ert-run-tests-batch-and-exit`).

## `coverage`

undercover.el line coverage, set up in the test files (`(undercover "*.el")`) or on the command line
(`UNDERCOVER_FORCE`).

## `platform-matrix`

The toolchains are Emacs versions: `version` of purcell/setup-emacs or jcs090218/setup-emacs (read only after their own
`uses:` line), a matrix key `emacs-version` or `emacs`, or a `silex/emacs` image.

## `compiler-warnings`

package-lint and checkdoc both in CI: `eask lint package` and `eask lint checkdoc`, or melpazoid (runs both).

## `warnings-as-errors`

`eask compile --strict`, or `byte-compile-error-on-warn` set before `batch-byte-compile` (in CI, the Eask or Cask file,
the Makefile or the sources).

## `static-analysis`

package-lint and checkdoc.

## `committed-artifacts`

`*.elc`, generated `*-autoloads.el`, `.eask/` and `.cask/`.

## `vcs-ignore`

`*.elc` and `*-autoloads.el`, plus `.eask/` (Eask) or `.cask/` (Cask).

## Not judged

`code-formatting` (no standard formatter); no known type checker, security scanner, dependency auditor, fuzzer or
mutation tool; `function-limits` (lizard does not parse it); `dependency-management` (no lock file); `ci-build-types`,
`hardening`, `compiler-extensions` (no build configurations).
