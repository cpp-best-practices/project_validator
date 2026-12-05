# Typst

Learn more: [Typst](https://typst.app/).

Recognised by `.typ` sources.

## `tests-run`

CI compiles the documents: `typst compile main.typ`, or tytanic's `tt run` (each `tests/**/test.typ` against its
reference).

## `code-formatting`

`typstyle --check` or `typstfmt --check`.

## Not judged

`compiler-warnings` and `static-analysis` (no lint beyond the compiler), `vcs-ignore` (compiling leaves only the PDF)
and `coverage`.
