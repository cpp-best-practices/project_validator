# Documentation site

Learn more: [Docusaurus](https://docusaurus.io/), [Hugo](https://gohugo.io/), [Jekyll](https://jekyllrb.com/),
[Markdown documentation](https://commonmark.org/), [MkDocs](https://www.mkdocs.org/),
[Sphinx](https://www.sphinx-doc.org/), [VitePress](https://vitepress.dev/),
[mdBook](https://rust-lang.github.io/mdBook/).

Eight formats, each also judged by its configuration's own profile (YAML, TOML, Python or JavaScript):

| Format | Recognised by | Built by (`tests-run`) | `warnings-as-errors` | Built site (`vcs-ignore`) |
| --- | --- | --- | --- | --- |
| MkDocs | `mkdocs.yml` | `mkdocs build`, `mkdocs gh-deploy`, `mhausenblas/mkdocs-deploy-gh-pages` | `--strict` | `site/` |
| Sphinx | a `conf.py` that sets Sphinx up | `sphinx-build`, `python -m sphinx`, `sphinx-notes/pages` | `-W` (`--fail-on-warning`) | `_build/` (`build/` when `conf.py` is in `source/`) |
| Docusaurus | `docusaurus.config.*` | `docusaurus build` | `onBrokenLinks: 'throw'` | `build/`, `.docusaurus/` |
| mdBook | `book.toml` | `mdbook build`, `mdbook test` | does not apply | `book/` |
| Hugo | `hugo.toml`, `.yaml`, `.json` | `hugo`, `hugo build` | `--panicOnWarning` | `public/` |
| Jekyll | a `_config.yml` beside `_posts/`, `_layouts/` or `_includes/`, or naming its theme | `jekyll build`, `actions/jekyll-build-pages` | `--strict_front_matter` | `_site/`, `.jekyll-cache/` |
| VitePress | `.vitepress/config.*` | `vitepress build` | does not apply | `.vitepress/dist/`, `.vitepress/cache/` |
| Plain Markdown | a root `docs/`, `doc/` or `documentation/` holding Markdown no generator renders | not asked | not asked | not asked |

Only `link-check` and `static-analysis` apply to plain Markdown. A root README and CONTRIBUTING do not count.

## `tests-run`

CI builds the site (table above). Read the Docs counts as building before merge (pull request builds are its default)
what `.readthedocs.yaml` describes (its `build: commands:`, or the default `mkdocs build` or `sphinx-build` with its
`build: jobs:`; a `build: jobs: build: html:` replaces the default build).

## `warnings-as-errors`

The build's strict switch (table above), or Read the Docs' `fail_on_warning: true`.

## `static-analysis`

markdownlint (`markdownlint-cli2`, `markdownlint`, or `DavidAnson/markdownlint-cli2-action`; `.markdownlint.yaml`,
`.markdownlint.json` or `.markdownlint-cli2.*`), vale (or `errata-ai/vale-action`; needs `.vale.ini`), sphinx-lint for
reStructuredText, codespell or aspell.

## `link-check`

One that fails on a broken link: lychee (or `lycheeverse/lychee-action` unless `fail: false`; `--dump` only lists),
`sphinx-build -b linkcheck` (`make linkcheck`), markdown-link-check (or
`gaurav-nelson/github-action-markdown-link-check`), `mdbook build` with `[output.linkcheck]` in `book.toml`, `mkdocs
build` with the `htmlproofer` plugin, linkinator, muffet, htmltest, HTMLProofer or LinkChecker. Docusaurus's
`onBrokenLinks: 'throw'` checks internal links only and does not count.

## `vcs-ignore`

The built site (table above).

## `committed-artifacts`

A built site is never committed.
