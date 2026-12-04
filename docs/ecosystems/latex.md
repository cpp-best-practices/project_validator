# LaTeX

Learn more: [LaTeX](https://www.latex-project.org/).

Recognised by a `.tex` declaring `\documentclass`, a `.latexmkrc`, or l3build's `build.lua` naming its `module`. Then
`.tex`, `.sty`, `.cls`, `.dtx`, `.ltx`, `.bib`, and l3build's `.lvt`, `.pvt` and `.tlg` files count. A CI job uses
LaTeX when it runs latexmk, a TeX engine, chktex, latexindent, bibtex, biber or l3build, or installs TeX Live with
`xu-cheng/latex-action` or `TeX-Live/setup-texlive-action`.

## `tests-run`

CI compiles the documents: `latexmk`, `pdflatex`, `xelatex`, `lualatex`, `tectonic`, or `xu-cheng/latex-action` (its
`root_file`). Packages: l3build's `.lvt` and `.pvt` tests run by `l3build check` (or `texlua l3build.lua check`),
failing when a log differs from its `.tlg`; they also test the package's Lua (`l3build-*.lua`, upstream #276).

## `compiler-warnings`

chktex (or lacheck) over the documents in CI; settings in `.chktexrc`.

## `static-analysis`

chktex or lacheck.

## `code-formatting`

`latexindent --check` (`-k`); `latexindent -w` rewrites. Settings in `latexindent.yaml` or `localSettings.yaml`.

## `vcs-ignore`

`*.aux`, `*.log`, `*.out`, `*.toc`, `*.fls`, `*.fdb_latexmk` and `*.synctex.gz`.

## `committed-artifacts`

Auxiliary files, latexmk records and SyncTeX data. Built PDFs are allowed (figures may be PDFs).

## Not judged

`warnings-as-errors` (no switch), `platform-matrix` (TeX Live versions rarely vary), `coverage` (meaningless for a
document); other checks have no LaTeX tool.
