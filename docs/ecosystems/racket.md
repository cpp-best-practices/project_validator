# Racket

Learn more: [Racket](https://racket-lang.org/).

Recognised by `.rkt` sources and a package's `info.rkt`; `.rktl`, `.scrbl` and `.rktd` files belong to a Racket project.

## `tests-run`

rackunit tests (in `(module+ test …)` or a module requiring rackunit), run by `raco test`, `raco cover` or
`jackfirth/racket-package-ci-action`.

## `coverage`

`raco cover` (expressions).

## `platform-matrix`

The toolchains are Racket versions and variants: Bogdanp/setup-racket's `version` and `variant` (`CS`, `BC`), a matrix
key `racket-version` or `racket`, or a `racket/racket` image. A version's default variant (CS from 8.0, BC before) adds
no toolchain: `8.14` and `8.14 CS` are one.

## `code-formatting`

`raco fmt -i`, which rewrites: the job must then fail on the change or commit it. Without `-i` it only prints.

## `static-analysis`

Resyntax (`racket -l- resyntax/cli analyze`, `raco resyntax analyze` or `fix`). It never fails the build, so it warns;
no known Racket linter can pass. Running none fails.

## `license`

`license` in `info.rkt`, an SPDX expression (`(define license '(Apache-2.0 OR MIT))`).

## `committed-artifacts`

`compiled/` directories.

## `vcs-ignore`

`compiled/`.

## Not judged

`compiler-warnings`, `warnings-as-errors`, `type-checking`; security scanning, dependency audit, function limits,
fuzzing and mutation testing (no known tool); `dependency-management` (no lock file).
