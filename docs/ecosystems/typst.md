# Typst

Learn more: [Typst](https://typst.app/).

Recognised by `.typ` sources. A CI job uses Typst when it runs `typst`, typstyle or typstfmt, or installs it with
`typst-community/setup-typst`.

## `tests-run`

CI compiles the documents: `typst compile main.typ`, or tytanic's `tt run`, which compiles each `tests/**/test.typ`
against its reference.

## `code-formatting`

typstyle (`--check`; or `-i`, as typstyle-rs/typstyle-action does, followed by `git diff --exit-code`) or typstfmt
(`--check`).

## Not judged

`compiler-warnings` and `static-analysis` (no lint beyond the compiler), `vcs-ignore` (compiling leaves only the PDF)
and `coverage`. Checks with no Typst tool are skipped.
