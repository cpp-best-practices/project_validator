# Documentation site

Learn more: [Docusaurus](https://docusaurus.io/), [Hugo](https://gohugo.io/), [Jekyll](https://jekyllrb.com/),
[Markdown documentation](https://commonmark.org/), [MkDocs](https://www.mkdocs.org/),
[Sphinx](https://www.sphinx-doc.org/), [VitePress](https://vitepress.dev/),
[mdBook](https://rust-lang.github.io/mdBook/).

A format ecosystem of eight formats, one per generator and plain Markdown documentation, recognised by content: MkDocs
(`mkdocs.yml`), Sphinx (a `conf.py` that sets Sphinx up), Docusaurus (`docusaurus.config.js`, `.ts`, `.mjs`, `.cjs`),
mdBook (`book.toml`), Hugo (`hugo.toml`, `.yaml`, `.json`), Jekyll (a `_config.yml` beside `_posts/`, `_layouts/` or
`_includes/`, or that names its theme) and VitePress (`.vitepress/config.ts`, `.mts`, `.js`, `.mjs`, in the site's
directory). Prose itself, the Markdown in every repository, makes no documentation site. The site's configuration is
YAML, TOML, Python or JavaScript, judged by its own profile as well.

An eighth format is plain Markdown documentation: a `docs/`, `doc/` or `documentation/` directory at the root that
holds Markdown (`.md`, `.markdown`) no generator renders (none is configured at the root or in it). It is judged as a
site's prose is: its links checked (`link-check`) and its prose linted (`static-analysis`: markdownlint, vale). Nothing
builds it, so `tests-run`, `warnings-as-errors` and the build's outputs do not apply. A README and CONTRIBUTING at the
root are no documentation of this kind.

A CI job works with the ecosystem when it runs a generator (`mkdocs`, `sphinx-build`, `docusaurus`, `mdbook`, `hugo`,
`jekyll`, `vitepress`), a prose linter, a link checker (lychee, markdown-link-check, mdbook-linkcheck, linkinator,
muffet, htmltest, htmlproofer, linkchecker), or one of the `actions-hugo`, `actions-mdbook`, `mkdocs-deploy-gh-pages`,
`jekyll-build-pages`, `sphinx-notes/pages`, `markdownlint-cli2-action`, `vale-action`, `lychee-action` or
`github-action-markdown-link-check` actions.

## `tests-run`

CI builds the site: `mkdocs build` (or `mkdocs gh-deploy`, `mhausenblas/mkdocs-deploy-gh-pages`), `sphinx-build`
(or `python -m sphinx`, `sphinx-notes/pages`), `docusaurus build` (through `npm run build`), `mdbook build` or
`mdbook test`, `hugo` or `hugo build`, `jekyll build` (through `bundle exec`, or `actions/jekyll-build-pages`),
`vitepress build` (through a package script). The generator's configuration file is what defines the site. Read the
Docs builds the site its `.readthedocs.yaml` describes on every push: its `build: commands:`, or `mkdocs build`, or
`sphinx-build` (with `-W` or `--strict` where `fail_on_warning: true`, which counts for `warnings-as-errors`), with
the commands of each step's `build: jobs:`; a `build: jobs: build: html:` of its own replaces Read the Docs' HTML build.

## `warnings-as-errors`

The build fails on a warning: `mkdocs build --strict`, `sphinx-build -W` (`--fail-on-warning`), `onBrokenLinks: 'throw'`
in `docusaurus.config`, `hugo --panicOnWarning`, `jekyll build --strict_front_matter`. mdBook and VitePress have no such
switch, so the check does not apply to them.

## `static-analysis`

The prose is linted: markdownlint (`markdownlint-cli2`, `markdownlint` or `npm exec markdownlint-cli`, or
`DavidAnson/markdownlint-cli2-action`; settings in `.markdownlint.yaml`, `.markdownlint.json` or
`.markdownlint-cli2.*`) or vale (`vale`, or `errata-ai/vale-action`; `.vale.ini`, which it needs); a Sphinx site's
reStructuredText by sphinx-lint. codespell and aspell, checking the spelling, count where a site runs them.

## `link-check`

CI checks the site's links and fails on a broken one: lychee on the sources (`lychee --no-progress 'docs/**/*.md'`,
or `lycheeverse/lychee-action`, which fails the job unless `fail: false`; `lychee --dump` only lists the links),
Sphinx's `linkcheck` builder (`sphinx-build -b linkcheck`, `-M linkcheck`; `make linkcheck` is taken to run it),
markdown-link-check (or `gaurav-nelson/github-action-markdown-link-check`), mdBook's `mdbook build` with an
`[output.linkcheck]` table in `book.toml` (or `mdbook-linkcheck` itself), MkDocs' `mkdocs build` with `htmlproofer` in
`mkdocs.yml`'s plugins, linkinator or muffet on the served site, htmltest or HTMLProofer on the built one, LinkChecker.
A job a schedule runs counts as much as one a push runs: links rot without a change to the repository. Warns when CI
checks nothing. Docusaurus's `onBrokenLinks: 'throw'` fails the build on a broken internal link only, which
`warnings-as-errors` already asks.

## `vcs-ignore`

The built site is ignored: `site/` (MkDocs), `_build/` (Sphinx), `build/` and `.docusaurus/` (Docusaurus), `book/`
(mdBook), `public/` (Hugo), `_site/` and `.jekyll-cache/` (Jekyll), `.vitepress/dist/` and `.vitepress/cache/`
(VitePress). A Sphinx site whose `conf.py` is in a `source/` directory (sphinx-quickstart's separate layout) builds
into the `build/` beside it instead.

## `committed-artifacts`

A built site is a build output, never committed.

## Not judged

`compiler-warnings` is a compiled language's; the prose linters are `static-analysis`. The other checks have no tool
for a site and are skipped.
