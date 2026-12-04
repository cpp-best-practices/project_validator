# Documentation site

Learn more: [Docusaurus](https://docusaurus.io/), [Hugo](https://gohugo.io/), [Jekyll](https://jekyllrb.com/),
[Markdown documentation](https://commonmark.org/), [MkDocs](https://www.mkdocs.org/),
[Sphinx](https://www.sphinx-doc.org/), [VitePress](https://vitepress.dev/),
[mdBook](https://rust-lang.github.io/mdBook/).

Eight formats, recognised by content: MkDocs (`mkdocs.yml`), Sphinx (a `conf.py` that sets Sphinx up), Docusaurus
(`docusaurus.config.js`, `.ts`, `.mjs`, `.cjs`), mdBook (`book.toml`), Hugo (`hugo.toml`, `.yaml`, `.json`), Jekyll (a
`_config.yml` beside `_posts/`, `_layouts/` or `_includes/`, or naming its theme), VitePress (`.vitepress/config.ts`,
`.mts`, `.js`, `.mjs`) and plain Markdown documentation. The site's configuration is also judged by its own profile
(YAML, TOML, Python or JavaScript).

Plain Markdown documentation is a root `docs/`, `doc/` or `documentation/` directory holding Markdown (`.md`,
`.markdown`) that no generator renders. Only `link-check` and `static-analysis` apply to it. A root README and
CONTRIBUTING do not count.

A CI job works with the ecosystem when it runs a generator (`mkdocs`, `sphinx-build`, `docusaurus`, `mdbook`, `hugo`,
`jekyll`, `vitepress`), a prose linter, a link checker (lychee, markdown-link-check, mdbook-linkcheck, linkinator,
muffet, htmltest, htmlproofer, linkchecker), or one of the `actions-hugo`, `actions-mdbook`, `mkdocs-deploy-gh-pages`,
`jekyll-build-pages`, `sphinx-notes/pages`, `markdownlint-cli2-action`, `vale-action`, `lychee-action` or
`github-action-markdown-link-check` actions.

## `tests-run`

CI builds the site: `mkdocs build` (or `mkdocs gh-deploy`, `mhausenblas/mkdocs-deploy-gh-pages`), `sphinx-build` (or
`python -m sphinx`, `sphinx-notes/pages`), `docusaurus build` (via `npm run build`), `mdbook build` or `mdbook test`,
`hugo` or `hugo build`, `jekyll build` (via `bundle exec`, or `actions/jekyll-build-pages`), `vitepress build` (via a
package script). Read the Docs counts as building on every push what `.readthedocs.yaml` describes: its
`build: commands:`, or `mkdocs build` or `sphinx-build` plus each step's `build: jobs:` commands; a
`build: jobs: build: html:` replaces the default HTML build. `fail_on_warning: true` there counts for
`warnings-as-errors`.

## `warnings-as-errors`

`mkdocs build --strict`, `sphinx-build -W` (`--fail-on-warning`), `onBrokenLinks: 'throw'` in `docusaurus.config`,
`hugo --panicOnWarning`, `jekyll build --strict_front_matter`. Does not apply to mdBook and VitePress.

## `static-analysis`

markdownlint (`markdownlint-cli2`, `markdownlint` or `npm exec markdownlint-cli`, or
`DavidAnson/markdownlint-cli2-action`; settings in `.markdownlint.yaml`, `.markdownlint.json` or
`.markdownlint-cli2.*`) or vale (`vale`, or `errata-ai/vale-action`; needs `.vale.ini`); sphinx-lint for a Sphinx
site's reStructuredText. codespell and aspell count too.

## `link-check`

CI fails on a broken link: lychee on the sources (`lychee --no-progress 'docs/**/*.md'`, or `lycheeverse/lychee-action`
unless `fail: false`; `lychee --dump` only lists), Sphinx's `linkcheck` builder (`sphinx-build -b linkcheck`,
`-M linkcheck`, `make linkcheck`), markdown-link-check (or `gaurav-nelson/github-action-markdown-link-check`),
`mdbook build` with an `[output.linkcheck]` table in `book.toml` (or `mdbook-linkcheck`), `mkdocs build` with
`htmlproofer` in `mkdocs.yml`'s plugins, linkinator or muffet on the served site, htmltest or HTMLProofer on the built
one, LinkChecker. A scheduled job counts. Warns when CI checks nothing. Docusaurus's `onBrokenLinks: 'throw'` checks
internal links only and counts for `warnings-as-errors`.

## `vcs-ignore`

The built site: `site/` (MkDocs), `_build/` (Sphinx; `build/` when `conf.py` is in a `source/` directory), `build/` and
`.docusaurus/` (Docusaurus), `book/` (mdBook), `public/` (Hugo), `_site/` and `.jekyll-cache/` (Jekyll),
`.vitepress/dist/` and `.vitepress/cache/` (VitePress).

## `committed-artifacts`

A built site is never committed.

## Not judged

The other checks have no tool for a site and are skipped.
