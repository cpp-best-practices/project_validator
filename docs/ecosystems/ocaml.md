# OCaml

Learn more: [OCaml](https://ocaml.org/).

Recognised by `.ml` and `.mli` sources (and, in an OCaml project, ocamllex `.mll`, Menhir `.mly`, Eliom modules, cram
tests `.t` and odoc `.mld`), dune (`dune-project`, `dune` files, `dune-workspace`) and opam (`*.opam`, or an `opam`
file). `_build` beside `dune-project` and a local switch `_opam` are never read. `opam exec -- dune build` runs dune.

dune's default `dev` profile compiles with a strict warning set (`:standard`, i.e. `-w @1..3@5..28@30..39…
-strict-sequence -strict-formats`) as errors; `release` (`--profile release`, `--release`, or `-p`) turns both off.
This is read from the dune commands CI runs and the dune files' `(flags …)` fields (outside `(release …)`).

## `tests-run`

`test` and `tests` stanzas, a library's `inline_tests` (ppx_expect, ppx_inline_test), `cram` tests and `runtest` alias
rules (`(alias (name runtest) …)`, `(rule (alias runtest) …)`), run by `dune test`, `dune runtest` or
`dune build @runtest` (also a directory's alias).

## `coverage`

bisect_ppx (branch points): `dune test --instrument-with bisect_ppx` (or `BISECT_ENABLE=yes`), or
`bisect-ppx-report`.

## `platform-matrix`

The toolchains are OCaml compiler versions: ocaml/setup-ocaml's `ocaml-compiler` (`5.2`, `4.14.x`,
`ocaml-base-compiler.5.2.0`), an `ocaml/opam:<distro>-ocaml-<version>` image, or `opam switch create`.

## `compiler-warnings`

CI builds and tests in the dev profile and no `(flags …)` field drops `:standard` or adds `-w -a`; or a compiler
command line passes `-w +a`.

## `warnings-as-errors`

The same, unless a `(flags …)` field adds `-warn-error -a`; or a command line passes `-warn-error +a`. CI building only
with `--profile release` or `-p` fails.

## `code-formatting`

ocamlformat: `dune build @fmt` (not with `--auto-promote` or as `dune fmt`, which rewrite) or `ocamlformat --check`.
Requires a `.ocamlformat` naming the version. `disable = true` in the applicable `.ocamlformat` (or at the root)
checks nothing, and the result says so.

## `security-scanning`

semgrep; CodeQL and GitLab SAST do not read OCaml.

## `committed-artifacts`

`_build/`, compiled files (`*.cmi`, `*.cmo`, `*.cmx`, `*.cma`, `*.cmxa`, `*.cmxs`, `*.cmt`) and `_opam/`.

## `vcs-ignore`

`_build/` and `_opam/`.

## Not judged

`type-checking` (statically typed), `hardening` (memory-safe), `ci-build-types` (dune profiles are warning settings),
`dependency-management` and `dependency-audit` (no auditor reads opam files; `opam lock` is rarely used), and static
analysis, function limits, fuzz and mutation testing (no known tool).
