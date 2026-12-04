# Contributing

How the validator is built: [docs/architecture.md](docs/architecture.md).

**Keep all text succinct: docs, comments, docstrings, changelog fragments, issues and PRs. Say the essential once.**

## Tests and gates

```sh
python3 -W error -m unittest                                 # the tests
python3 -m project_validator --strict --exclude tests/fixtures . # the validator on itself
```

CI runs the tests with pytest in a random order (`pip install --require-hashes -r .github/requirements/test.txt`,
then `python -m pytest -n auto -p randomly`); `--randomly-seed=<n>` repeats an order. Each quality gate is its own CI
job:

| CI job | Command |
| --- | --- |
| `lint` | `ruff check .`, and on a pull request `python -m tests.changelog check origin/main` |
| `formatting` | `ruff format --check --diff .` |
| `typing` | `mypy` |
| `copy-paste-detection` | `npx --yes jscpd@4.3.0` |
| `function-limits` | `lizard --length 30 --warnings_only project_validator tests` |
| coverage | `coverage run --branch -m unittest && coverage report` (fails below 95% branch coverage) |
| `mutation testing` | `mapfile -t p < <(python tests/changed_mutants.py origin/main...HEAD) && mutmut run "${p[@]}"`: the functions a pull request changes |
| `javascript` | `npm ci`, then `npm run format`, `npm run lint`, `npm run typecheck`, `npm test` (`web/` and `views/assets`) |
| `browsers` | `npx playwright install chromium firefox webkit && npm run test:browsers` |
| `stryker` | `npm run mutate` |
| `fuzzing` | `python tests/fuzz/fuzz_<parser>.py "$(mktemp -d)" tests/fuzz/corpus/<parser> -max_total_time=60`, and `npm run fuzz` |
| `pages` | `python tests/build_site.py _site` (needs `Markdown`) |
| `corpus` | `python -m corpus record out/head` then `python -m corpus diff out/base out/head` ([the corpus](corpus/README.md)) |

mutmut copies the tree to `mutants/`; after a first run, `git -C mutants init && git -C mutants add -A` lets the tests
that read git pass there. A test bounds the work it guards by counting it (`tests.support.calls`),
never by timing it.

## Adding a check or an ecosystem

See [Adding a check](docs/architecture.md#adding-a-check) and
[Adding an ecosystem](docs/plugins.md#adding-an-ecosystem). A new check needs a row on
[the Checks page](docs/checks.md); a new ecosystem starts with `python -m project_validator.scaffold`.

## Changelog fragments

A pull request that changes `project_validator/` adds one bullet as `changelog.d/<slug>.md`, or carries the
`no-changelog` label; see [changelog.d/README.md](changelog.d/README.md).

## Releasing

1. Set `__version__` in `project_validator/__init__.py`.
2. Run `python -m tests.changelog assemble <version>`: it moves the fragments into the version's section of
   [CHANGELOG.md](CHANGELOG.md). Review it and merge.
3. Push the tag `v<version>`. The release workflow checks the tag, version and changelog agree, builds and tests the
   wheel, publishes to PyPI and makes the GitHub release.

## Dependency policy

The standard library comes first, so the validator runs anywhere. A pull request that adds a dependency explains why
the standard library can't do it, the dependency's maturity, licence and transitive dependencies, and whether it can be
optional (saying so when missing).

| Dependency | Kind | Why |
| --- | --- | --- |
| [PyYAML](https://pyyaml.org/) `>=6.0` | required | CI configuration is YAML; scanning it as text miscounts matrices |
| [pathspec](https://github.com/cpburnz/python-pathspec) `>=0.12` | required | matches `.gitignore` entries exactly as git does |
| [rich](https://github.com/Textualize/rich) `>=13.0` | optional (`pretty`, `tui`, `all`) | the console report |
| [textual](https://github.com/Textualize/textual) `>=1.0` | optional (`tui`, `all`) | the TUI |
| coverage.py, ruff, mypy, lizard, jscpd, mutmut, pytest, atheris, the npm tools | development and CI only | the quality gates; never imported by the validator |

CI's tools are locked with hashes: each `.github/requirements/<job>.in` names a job's tools and `<job>.txt` pins them.
To change one, edit the `.in` file and run, in `.github/requirements`:

```sh
pip-compile --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url --output-file=<job>.txt <job>.in
```
