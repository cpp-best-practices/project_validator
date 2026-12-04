# Common Lisp

Learn more: [Common Lisp](https://common-lisp.net/).

Recognised by `.lisp` sources and ASDF system definitions (`*.asd`). In a Lisp project, `.cl`, `.lsp` and Roswell
`.ros` scripts belong too. Qlot's `.qlot/` is a build tree.

Lisp code on a CI command line (`sbcl --non-interactive --eval "(asdf:test-system :shop)"`, `ros run --eval …`) is read
as the command's words. 40ants/run-tests stands for the code it is given (`run-tests`) or its `asdf-system`'s
`test-op`, with sb-cover when given a `coveralls-token`.

## `tests-run`

FiveAM, Parachute, Rove, Prove or RT (`rtest:deftest`) tests in the test system's files (`tests/*.lisp`, `t/`,
`testing/`, `*-tests.lisp`), run by `test-op` (`asdf:test-system`), a runner called from Lisp (`rove:run`,
`fiveam:run!`, `rt:do-tests`), `rove shop.asd`, or 40ants/run-tests.

## `coverage`

sb-cover (SBCL, expression and branch coverage): `(require :sb-cover)` on the command line or in a script CI loads
when tests run, or 40ants/run-tests with a `coveralls-token`.

## `platform-matrix`

The toolchains are Lisp implementations as Roswell names them (`sbcl-bin`, `ccl-bin`, `ecl`, `abcl-bin`, optional
`/version`): the `LISP` variable 40ants/setup-lisp reads, `ros install` or `ros use`, a matrix key `lisp`, or a
clfoundation image.

## `compiler-warnings`

sblint in CI (`sblint shop.asd`).

## `warnings-as-errors`

`(setf uiop:*compile-file-warnings-behaviour* :error)` (or `*compile-file-failure-behaviour*`) in CI, the system
definition or a script.

## `static-analysis`

sblint.

## `committed-artifacts`

Compiled files (SBCL `*.fasl`, CCL `*.lx64fsl` and `*.dx64fsl`, ECL and CLISP `*.fas`) and `.qlot/`.

## `vcs-ignore`

`*.fasl` (or the other implementations' compiled files) and `.qlot/`.

## Not judged

`code-formatting` (no standard formatter); no known type checker, security scanner, dependency auditor, fuzzer or
mutation tool; `function-limits` (lizard does not parse Lisp); Qlot's `qlfile.lock` is left to
`dependency-management`; `ci-build-types`, `hardening`, `compiler-extensions` (no build configurations).
