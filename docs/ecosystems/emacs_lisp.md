# Emacs Lisp

Learn more: [Emacs Lisp](https://www.gnu.org/software/emacs/manual/html_node/elisp/).

Recognised by `.el` sources and `Eask`, `Cask` or package.el's `<name>-pkg.el`.

## `tests-run`

ERT (`ert-deftest`) or Buttercup (`describe`/`it`) tests under `test/` (or `*-test.el`), run by `eask test ert` /
`buttercup` / `ert-runner`, `cask exec ert-runner` / `buttercup`, `makem.sh test`, or batch Emacs (`emacs -batch -l
test/shop-test.el -f ert-run-tests-batch-and-exit`).

## `coverage`

undercover.el (lines), set up in the test files (`(undercover "*.el")`) or by `UNDERCOVER_FORCE`.

## `platform-matrix`

The toolchains are Emacs versions: `version` of purcell/setup-emacs or jcs090218/setup-emacs, a matrix key
`emacs-version` or `emacs`, or a `silex/emacs` image.

## `compiler-warnings`

package-lint and checkdoc, both: `eask lint package` and `eask lint checkdoc`, or melpazoid.

## `warnings-as-errors`

`eask compile --strict`, or `byte-compile-error-on-warn` set before `batch-byte-compile`.

## `static-analysis`

package-lint and checkdoc.

## `copy-paste-detection`

jscpd with a `threshold`.

## `committed-artifacts`

`*.elc`, generated `*-autoloads.el`, `.eask/` and `.cask/`.

## `vcs-ignore`

`*.elc` and `*-autoloads.el`, plus `.eask/` (Eask) or `.cask/` (Cask).

## Not judged

`code-formatting` (no standard formatter); type checking, security scanning, dependency audit, fuzzing and mutation
testing (no known tool); `function-limits` (lizard does not parse it); `dependency-management` (no lock file);
`ci-build-types`, `hardening`, `compiler-extensions` (no build configurations).
