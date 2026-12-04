# Racket

Learn more: [Racket](https://racket-lang.org/).

Recognised by `.rkt` sources and a package's `info.rkt` (raco pkg). In a Racket project, `.rktl`, Scribble (`.scrbl`)
and `.rktd` files belong too. `compiled/` directories are build trees.

## `tests-run`

rackunit tests (in `(module+ test …)` or a module requiring rackunit), run by `raco test` or `raco cover`.
`jackfirth/racket-package-ci-action` runs `raco test --package`.

## `coverage`

`raco cover` (expression coverage; `-f codecov` or `-f coveralls` uploads it).

## `platform-matrix`

The toolchains are Racket version plus variant: Bogdanp/setup-racket's `version` (`8.14`, `stable`, `current`) and
`variant` (`CS`, `BC`), read only after its own `uses:` line; a matrix key `racket-version` or `racket`; a
`racket/racket` image. The default variant (CS from 8.0, BC before) is not named: `8.14` with `CS` or no variant is
`8.14`; with `BC` it is `8.14 BC`.

## `code-formatting`

`raco fmt -i` with the job failing on `git diff --exit-code` or committing the changes. `raco fmt` without `-i` only
prints.

## `static-analysis`

Resyntax (`racket -l- resyntax/cli analyze`, or `raco resyntax analyze` / `fix`). It never fails the build, so it
warns rather than passes; no known Racket linter can pass. Running none fails.

## `license`

`license` in `info.rkt`, an SPDX expression (`(define license '(Apache-2.0 OR MIT))`).

## `committed-artifacts`

`compiled/` directories (`.zo`, `.dep`).

## `vcs-ignore`

`compiled/`.

## Not judged

`compiler-warnings`, `warnings-as-errors`, `type-checking` (dynamically typed, Typed Racket aside); no known security
scanner, dependency auditor, function length limiter, fuzzer or mutation tool reads Racket; `dependency-management`
(the catalog resolves dependencies without a lock file).
