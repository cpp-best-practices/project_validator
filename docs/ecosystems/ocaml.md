# OCaml

Learn more: [OCaml](https://ocaml.org/).

Recognised by `.ml` and `.mli` sources, dune (`dune-project`, `dune`, `dune-workspace`) and opam (`*.opam`, `opam`).
`opam exec -- dune build` runs dune.

dune's default `dev` profile compiles with a strict warning set (`:standard`) as errors; `release` (`--profile release`,
`--release`, `-p`) turns both off. This is read from the dune commands CI runs and the dune files' `(flags …)` fields.

## `tests-run`

`test` and `tests` stanzas, `inline_tests`, `cram` tests and `runtest` alias rules, run by `dune test`, `dune runtest`
or `dune build @runtest`.

## `coverage`

bisect_ppx (branch points): `dune test --instrument-with bisect_ppx` (or `BISECT_ENABLE=yes`), or `bisect-ppx-report`.

## `platform-matrix`

The toolchains are OCaml compiler versions: ocaml/setup-ocaml's `ocaml-compiler`, an
`ocaml/opam:<distro>-ocaml-<version>` image, or `opam switch create`.

## `compiler-warnings`

CI builds and tests in the dev profile, and no `(flags …)` field drops `:standard` or adds `-w -a`; or a compiler
command passes `-w +a`.

## `warnings-as-errors`

The same, with no `(flags …)` field adding `-warn-error -a`; or `-warn-error +a` on a command line.

## `code-formatting`

ocamlformat: `dune build @fmt` (without `--auto-promote`; `dune fmt` rewrites) or `ocamlformat --check`, with a
`.ocamlformat` naming the version.

## `copy-paste-detection`

jscpd with a `threshold`.

## `security-scanning`

semgrep failing on findings.

## `committed-artifacts`

`_build/`, `_opam/`, and compiled files (`*.cmi`, `*.cmo`, `*.cmx`, `*.cma`, `*.cmxa`, `*.cmxs`, `*.cmt`).

## `vcs-ignore`

`_build/` and `_opam/`.

## Not judged

`type-checking`, `hardening`, `ci-build-types` (dune profiles are warning settings); `dependency-management` and
`dependency-audit` (no auditor reads opam files); static analysis, function limits, fuzzing and mutation testing (no
known tool).
