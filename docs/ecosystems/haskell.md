# Haskell

Learn more: [Haskell](https://www.haskell.org/).

Recognised by `.hs`, `.lhs`, `.hs-boot` and `.hsc` sources, and by Cabal (`*.cabal`, `cabal.project`), Stack
(`stack.yaml`) and hpack (`package.yaml`). Each package in `packages:` of a `cabal.project` or `stack.yaml` is a unit.

GHC options are read from `ghc-options` (`.cabal` components with their `common` stanzas, hpack, Stack, a
`cabal.project`'s `package` and `program-options` stanzas) and CI command lines (`--ghc-options=-Werror`). Options under
`if` count conditionally.

## `tests-run`

`test-suite` sections (hpack `tests:`) run by `cabal test`, `stack test` or `stack build --test`; or shelltestrunner
`*.test` files run by `shelltest`.

## `coverage`

HPC (expressions and boolean outcomes, which is branch coverage): `cabal test --enable-coverage`, `stack test
--coverage`, GHC's `-fhpc`, or an HPC report (`hpc`, `hpc-codecov`, `hpc-lcov`).

## `platform-matrix`

The toolchains are GHC versions: haskell-actions/setup's `ghc-version`, a matrix's `ghc`, haskell-ci's `ghc-X.Y.Z`,
`ghcup install ghc`, a `haskell:` image, or a Stack resolver.

## `compiler-warnings`

`-Wall -Wcompat -Widentities -Wredundant-constraints`, or `-Weverything`.

## `warnings-as-errors`

`-Werror` (behind a flag is enough), or `stack build --pedantic`.

## `code-formatting`

ormolu or fourmolu with `--mode check` (or haskell-actions/run-ormolu, run-fourmolu); `fourmolu.yaml`. stylish-haskell
only rewrites.

## `static-analysis`

hlint (or haskell-actions/hlint-run), weeder or stan.

## `copy-paste-detection`

jscpd with a `threshold`.

## `dependency-management`

A package with an executable commits `cabal.project.freeze` or `stack.yaml.lock`; a library need not.

## `dependency-audit`

cabal-audit.

## `license`

A `.cabal` file's `license` (old names are mapped to SPDX: `BSD3` is `BSD-3-Clause`).

## `committed-artifacts`

`dist-newstyle/`, `*.hi`, `*.o`, `*.tix` and `.stack-work/`.

## `vcs-ignore`

`dist-newstyle` (or `dist`) for Cabal, `.stack-work` for Stack.

## Not judged

`hardening`, `type-checking`, `ci-build-types`; function limits, security scanning, fuzzing and mutation testing (no
known tool).
