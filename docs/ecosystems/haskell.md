# Haskell

Learn more: [Haskell](https://www.haskell.org/).

Recognised by `.hs`, `.lhs`, `.hs-boot` and `.hsc` sources (and, in a Haskell project, Alex, Happy and c2hs files),
and by Cabal (`*.cabal`, `cabal.project`), Stack (`stack.yaml`) and hpack (a `package.yaml` with hpack's keys).
Packages listed in `packages:` of a `cabal.project` or `stack.yaml` are units of their own.

GHC options are read from each component's `ghc-options` in a `.cabal` file (with imported `common` stanzas; options
under `if`/`else` count conditionally, e.g. "when flag(pedantic)"), hpack's `ghc-options`, a `cabal.project`'s
`package` and `program-options` stanzas, Stack's `ghc-options`, and CI command lines (`--ghc-options=-Werror`).

## `tests-run`

`cabal test` (or `stack test`, `stack build --test`) with `test-suite` sections in `.cabal` files (or `tests:` in
`package.yaml`); or shelltestrunner `*.test` files (`$ cmd` … `>= 0`, or the older `$$$`/`>>>` forms) run by
`shelltest` (also through `stack exec --`). Example packages' test suites count only when CI runs a test runner in
their directory.

## `coverage`

HPC (expressions and boolean decision outcomes, i.e. branch coverage): `cabal test --enable-coverage`,
`stack test --coverage`, GHC's `-fhpc`, or HPC reports (`hpc`, `hpc-codecov`, `hpc-lcov`).

## `platform-matrix`

The toolchains are GHC versions: haskell-actions/setup's `ghc-version`, a matrix's `ghc`, haskell-ci's `ghc-X.Y.Z`,
`ghcup install ghc`, a `haskell:` image, or a Stack resolver.

## `compiler-warnings`

`-Wall -Wcompat -Widentities -Wredundant-constraints` (or `-Weverything`; `-fwarn-identities` is the old spelling), in
`ghc-options` or on a CI command line.

## `warnings-as-errors`

`-Werror` in `ghc-options` (behind a flag is enough) or on a CI command line, or `stack build --pedantic`.

## `code-formatting`

ormolu or fourmolu checking (`--mode check`, or haskell-actions/run-ormolu and run-fourmolu); fourmolu's settings are
in `fourmolu.yaml`. stylish-haskell only rewrites files.

## `static-analysis`

hlint (or haskell-actions/hlint-run), weeder or stan.

## `dependency-management`

Cabal (`build-depends`) and Stack (a `resolver`). A package with an executable commits `cabal.project.freeze` or
`stack.yaml.lock`; a library need not.

## `dependency-audit`

cabal-audit.

## `license`

A `.cabal` file's `license` field (pre-2.2 `cabal-version` names are mapped to SPDX: `BSD3` is `BSD-3-Clause`).

## `committed-artifacts`

`dist-newstyle/`, `*.hi`, `*.o`, HPC's `*.tix`, and Stack's `.stack-work/`.

## `vcs-ignore`

`dist-newstyle` (or `dist`) for Cabal, `.stack-work` for Stack.

## Not judged

`hardening` (memory-safe), `type-checking` (statically typed), `ci-build-types` (no debug or release configurations);
no known function length limiter, security scanner, fuzzer or mutation tool measures Haskell.
