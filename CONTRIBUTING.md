# Contributing

How to work on the validator itself: run its tests and quality gates, release it, and what it may depend on. To
add a check or an ecosystem without changing the validator, write a [plugin](docs/plugins.md); a built-in ecosystem is
added the same way (its profile, fixtures and page: see [Adding an ecosystem](docs/plugins.md#adding-an-ecosystem)).
Each change to `project_validator/` comes with a [changelog fragment](changelog.d/README.md).

## Development

[docs/architecture.md](docs/architecture.md) describes how the validator is put together;
[docs/history.md](docs/history.md) what each step of its rearchitecture changed.

```sh
python3 -W error -m unittest
```

CI runs the same tests with pytest, on every core and in a random order (`pip install --require-hashes -r
.github/requirements/test.txt`, then `python -m pytest -n auto -p randomly`). Each test starts from the state
collection left (`tests/conftest.py` clears the package's caches and puts back the conditions diagram), and a test
that still depends on what ran before it fails in some orders. The run's header names its order (`Using
--randomly-seed=<n>`): `--randomly-seed=<n>` repeats it, `--randomly-seed=last` repeats the previous run's, and `-p
no:randomly` runs the tests in the order they are written.
A test bounds the work it guards by counting it (`tests.support.calls`), never by timing it.

The project validates itself; CI runs the same command:

```sh
python3 -m project_validator --strict --exclude tests/fixtures .
```

CI also appends `--format markdown` output to the job summary, a grid of every check against the ecosystems in the
project: open the latest [CI run on
main](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml?query=branch%3Amain) to see it.

Each quality gate is its own CI job, so a pull request shows which one failed.
To run them locally:

| CI job | Command |
| --- | --- |
| `lint` | `ruff check .`; on a pull request, `python -m tests.changelog check origin/main` too: a change to `project_validator/` adds a [changelog fragment](changelog.d/README.md), unless the pull request is labelled `no-changelog` |
| `formatting` | `ruff format --check --diff .` |
| `typing` | `mypy` |
| `copy-paste-detection` | `npx --yes jscpd@4.3.0` (settings in `.jscpd.json`) |
| `function-limits` | `lizard --length 30 --warnings_only project_validator tests` |
| `mutation testing` | `mapfile -t p < <(python tests/changed_mutants.py origin/main...HEAD) && mutmut run "${p[@]}"`: the mutants of the functions a pull request changes (settings in `[tool.mutmut]`; with no patterns, `mutmut run` would mutate everything); `mutmut results` lists survivors. mutmut copies the tree into `mutants/`, which the self-referential tests need to be a git repository: `git -C mutants init && git -C mutants add -A` after a first run. CI caches the verdicts between runs (`python tests/mutation_cache.py save\|restore DIR`, which keeps a verdict only while its function and the tests covering it are unchanged), and a push to `main` collects the map of tests to functions a new pull request starts from. A weekly run (`mutation-full.yml`) mutates the whole package in eight shards (`python tests/changed_mutants.py --shard 3/8`), each continuing from its own cache, and lists the survivors that are new. Under `pytest -x`, as mutmut runs it, a test stops at its first failing subtest (`tests/conftest.py`) |
| `javascript` | `npm ci`, then `npm run format`, `npm run lint`, `npm run typecheck` and `npm test`: the JavaScript of the browser page (`web/`) and of the HTML report (`project_validator/views/assets`), with the tools `package.json` pins (prettier, ESLint with eslint-plugin-security and warnings failing it, tsc checking the scripts from their JSDoc, `node --test` in jsdom under c8, failing below every line and branch covered). The report tests render reports with the package of this checkout (`$PYTHON`, else `python3`) |
| `browsers` | `npx playwright install chromium firefox webkit && npm run test:browsers`: the page and the report in each browser engine (Playwright), Pyodide and GitHub stood in for |
| `stryker` | `npm run mutate`: the JavaScript's mutants (StrykerJS, `stryker.config.json`), incremental from `reports/stryker-incremental.json`, which CI caches between runs |
| `fuzzing (repository input)` | `npm run fuzz`: what the page makes of a visitor's repository input (Jazzer.js) |
| `npm audit` | `npm audit`: the JavaScript tools `package-lock.json` pins (none ships) |
| `pages` | `python tests/build_site.py _site` (needs `Markdown`): the documentation site, written to `_site/`; CI publishes it to GitHub Pages from `main` and only builds it on a pull request that changes the builder or its workflow |
| `corpus` | `python -m corpus record out/head` then `python -m corpus diff out/base out/head`: the [project corpus](corpus/README.md), real repositories pinned to a commit, validated and compared between two versions of the validator (CI compares a pull request with its base branch); about 9 GB of shallow checkouts, cached in `~/.cache/project_validator/corpus` |
| `fuzzing` | `python tests/fuzz/fuzz_<parser>.py fuzz-corpus tests/fuzz/corpus/<parser> -max_total_time=60` for each of the six parsers (atheris), in its own workflow (`fuzzing.yml`, ten minutes a target weekly). Each target's corpus is cached between runs under a key of the target and the modules it imports (`python tests/fuzz/fingerprint.py <parser>`), and pruned with `-merge=1` before it is saved; the committed seeds are always read. The unit tests replay the seeds and the crash inputs of fixed crashes ([`tests/fuzz/crashes/`](tests/fuzz/crashes/README.md)) on every OS. Locally, write new corpus entries to a temp directory first: `python tests/fuzz/fuzz_<parser>.py "$(mktemp -d)" tests/fuzz/corpus/<parser> -max_total_time=60` |

Branch coverage is measured with [coverage.py](https://coverage.readthedocs.io/)
(configured in `pyproject.toml`, which fails the report below 95%):

```sh
python3 -m pip install "coverage>=7.10"
coverage run --branch -m unittest
coverage report
```

CI uploads the coverage report to [Codecov](https://codecov.io/gh/cpp-best-practices/project_validator)
and fails if branch coverage drops below the threshold.

## Releasing

1. Set the new version in `project_validator/__init__.py` (`__version__`, the one source of the version).
2. Run `python -m tests.changelog assemble <version>`: it appends the bullets of the
   [changelog fragments](changelog.d/README.md) to the version's section of [CHANGELOG.md](CHANGELOG.md)
   (`## <version>`), in the order of their file names, making the section if there is none, and deletes the
   fragments. Review the section, and merge it with the version.
3. Push the tag `v<version>`. The release workflow (`.github/workflows/release.yml`) checks that the tag, the version
   and the changelog agree (and that no fragment is left in `changelog.d/`), builds the sdist and the wheel, installs
   the wheel in a clean environment and runs it, publishes to PyPI with trusted publishing (its `pypi` environment can
   require approval), and makes the GitHub release with the changelog section as its notes.

## Dependency policy

The validator is meant to run anywhere a project can be built,
with as little setup as possible. To keep it that way:

- **The standard library comes first.** If something can reasonably be
  done with the Python standard library, do it that way.
- **External dependencies are allowed, but must be carefully weighed.**
  A PR that adds one must explain:
  - what problem it solves that the standard library can't reasonably solve
  - how mature it is, how well it's maintained, and its license
  - its transitive dependencies (fewer is better; pure-Python is preferred)
  - whether it can be **optional**, with the validator degrading gracefully
    (and saying so in its output) when it's missing
- **Required dependencies** are listed in `pyproject.toml` with a lower bound
  and justified in this section. **Optional dependencies** go in an
  `[project.optional-dependencies]` extra.
- Plugins (checks) must not add dependencies that the rest of the validator
  doesn't already have.
- **The JavaScript tools are for development only.** `package.json` pins the tools that check the browser page's
  and the report's scripts; nothing of npm ships in the package or the page.

### Current dependencies

| Dependency | Kind | Why |
| --- | --- | --- |
| [PyYAML](https://pyyaml.org/) `>=6.0` | required | The standard library has no YAML parser, and CI configuration is YAML. PyYAML is mature, MIT licensed, has no dependencies, and is packaged by every major distro (`python3-yaml` on Ubuntu). It is required rather than optional because scanning CI files as text cannot tell which compiler runs on which OS, nor apply a matrix's `include`/`exclude`, so it over-counts platform combinations and can pass `platform-matrix` for a project that should fail. Without PyYAML the validator exits with an error that says how to install it. |
| [pathspec](https://github.com/cpburnz/python-pathspec) `>=0.12` | required | Matches `.gitignore` entries as git does (`vcs-ignore` asks whether an entry ignores each build output). git's rules (wildmatch, `**` matching zero or more directories, character classes such as `[!a]`, anchoring, directory-only entries) are subtle: a hand-written matcher got eight of them wrong. pathspec is the de facto Python implementation (black, yamllint and others use it), MPL-2.0 licensed (file-level copyleft, compatible with depending on it), pure Python with no dependencies, actively maintained, and packaged by every major distro (`python3-pathspec` on Ubuntu 24.04 is 0.12). It is required rather than optional because a wrong answer here passes or fails `vcs-ignore` wrongly, and a fallback would keep the hand-written matcher and its bugs. Without pathspec the validator exits with an error that says how to install it. |
| [rich](https://github.com/Textualize/rich) `>=13.0` | optional (`pretty`, `tui` and `all` extras) | The console report: colour, tables, progress while the project is read. MIT licensed and widely used. Without it the validator prints plain text and says so. |
| [textual](https://github.com/Textualize/textual) `>=1.0` | optional (`tui` and `all` extras) | The TUI (`--tui`), built on rich by its authors. MIT licensed. Without it `--tui` says how to install it. |
| [coverage.py](https://coverage.readthedocs.io/) `>=7.10` | development only (`coverage` extra) | Measures the branch coverage of the test suite; the standard library's `trace` module does not measure branches. coverage.py is the de facto Python coverage tool, Apache 2.0 licensed and has no required dependencies. The validator itself never imports it. |
| [ruff](https://docs.astral.sh/ruff/), [mypy](https://mypy-lang.org/), [lizard](https://github.com/terryyin/lizard), [jscpd](https://github.com/kucherenko/jscpd), [mutmut](https://mutmut.readthedocs.io/), [pytest](https://docs.pytest.org/) (with [pytest-timeout](https://github.com/pytest-dev/pytest-timeout), which fails a test past ten minutes), [atheris](https://github.com/google/atheris) | CI only | The lint, typing, function-limits and copy-paste-detection quality gates, the mutation-testing gate (mutmut needs pytest to run the suite) and atheris, the fuzz-testing gate. They are installed by their CI jobs and are never imported by the validator. |

PyYAML and pathspec are the only required dependencies.

The tools CI installs are locked with hashes: each `.github/requirements/<job>.in` names a job's tools,
and `<job>.txt` pins them and everything they depend on, by version and hash. CI installs them with
`--require-hashes`, so a tampered package fails the install. Dependabot updates both files; to change
a tool by hand, edit its `.in` file and recompile the lock with pip-tools:

```sh
cd .github/requirements
pip-compile --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url --output-file=<job>.txt <job>.in
```
