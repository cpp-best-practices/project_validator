# LaTeX

Learn more: [LaTeX](https://www.latex-project.org/).

Recognised by a `.tex` declaring `\documentclass`, a `.latexmkrc`, or l3build's `build.lua` naming its `module`. Then
`.tex`, `.sty`, `.cls`, `.dtx`, `.ltx`, `.bib` and l3build's `.lvt`, `.pvt` and `.tlg` files count.

## `tests-run`

CI compiles the documents: `latexmk`, `pdflatex`, `xelatex`, `lualatex`, `tectonic`, or `xu-cheng/latex-action`.
Packages: l3build tests (`.lvt`, `.pvt`) run by `l3build check`; they test the package's Lua too (#276).

## `compiler-warnings`

chktex (`.chktexrc`) or lacheck.

## `static-analysis`

chktex or lacheck.

## `copy-paste-detection`

jscpd with a `threshold`.

## `code-formatting`

`latexindent --check` (`-k`); `latexindent.yaml` or `localSettings.yaml`.

## `vcs-ignore`

`*.aux`, `*.log`, `*.out`, `*.toc`, `*.fls`, `*.fdb_latexmk` and `*.synctex.gz`.

## `committed-artifacts`

Auxiliary files, latexmk records and SyncTeX data. Built PDFs are allowed.

## Not judged

`warnings-as-errors` (no switch), `platform-matrix` (TeX Live versions rarely vary), `coverage`.
