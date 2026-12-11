# Common Lisp

Learn more: [Common Lisp](https://common-lisp.net/).

Recognised by `.lisp` sources and ASDF system definitions (`*.asd`); `.cl`, `.lsp` and Roswell `.ros` scripts belong to
a Lisp project. Lisp code on a CI command line (`sbcl --non-interactive --eval "(asdf:test-system :shop)"`) is read.

## `tests-run`

FiveAM, Parachute, Rove, Prove or RT tests in the test system's files (`tests/`, `t/`, `testing/`, `*-tests.lisp`), run
by `asdf:test-system` (`test-op`), a runner called from Lisp (`rove:run`, `fiveam:run!`, `rt:do-tests`), `rove shop.asd`
or 40ants/run-tests.

## `coverage`

sb-cover (expressions and branches): `(require :sb-cover)` on the command line or in a script CI loads when tests run,
or 40ants/run-tests with a `coveralls-token`.

## `platform-matrix`

The toolchains are Lisp implementations as Roswell names them (`sbcl-bin`, `ccl-bin`, `ecl`, `abcl-bin`): the `LISP`
variable 40ants/setup-lisp reads, `ros install` or `ros use`, a matrix key `lisp`, or a clfoundation image.

## `compiler-warnings`

sblint (`sblint shop.asd`).

## `warnings-as-errors`

`(setf uiop:*compile-file-warnings-behaviour* :error)` (or `*compile-file-failure-behaviour*`) in CI, the system
definition or a script.

## `static-analysis`

sblint.

## `copy-paste-detection`

jscpd with a `threshold`.

## `committed-artifacts`

Compiled files (`*.fasl`, `*.lx64fsl`, `*.dx64fsl`, `*.fas`) and Qlot's `.qlot/`.

## `vcs-ignore`

`*.fasl` (or another implementation's compiled files) and `.qlot/`.

## Not judged

`code-formatting` (no standard formatter); type checking, security scanning, dependency audit, fuzzing and mutation
testing (no known tool); `function-limits` (lizard does not parse Lisp); `dependency-management` (Qlot's `qlfile.lock`
is not judged yet); `ci-build-types`, `hardening`, `compiler-extensions` (no build configurations).
