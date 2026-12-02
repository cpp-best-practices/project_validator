# Python

Learn more: [Python](https://www.python.org/).

Recognised by `.py` sources, `pyproject.toml` or `setup.py`.

## `tests-run`

`test_*.py` / `*_test.py` files (and `*_tests.py` under a tests directory) run by pytest or unittest (directly, as
`python -m` or `coverage run -m`, or in the tox environments CI runs, named by `-e` or `TOX_ENV`, or the hatch scripts
it runs, `hatch run <env>:<script>`), or by nox, whose sessions are not read. A module of another name whose classes
are `unittest.TestCase`s (microblog's `tests.py`) holds tests too, and the interpreter running a test file as a script
(`python tests.py`) runs them. A pytest `-k` word that no test's name holds (`-k no_such_test`) selects no test: the run
is no test run, and the coverage it measures is of nothing.

A `pyproject.toml` whose packages' code is all outside its directory (Poetry's `packages` with a `from` that leaves it,
or Polylith's `[tool.polylith.bricks]`), in a unit that holds no Python source of its own, holds no code to test: a
Polylith workspace's `projects/*` package the bricks of `components/` and `bases/`, whose tests live with them
(python-polylith). `tests-run` skips such a unit, with no credit and no failure.

## `fuzz-testing`

atheris fuzz targets (files that call `atheris.Setup` or `atheris.Fuzz`), run by a CI step `python <target>.py ...`.
Hypothesis tests alone warn: they are property-based tests, not fuzz targets.

## `coverage`

coverage.py (`coverage run --branch`, or `branch = true` in the configuration it reads: `.coveragerc`, else the first of
setup.cfg, tox.ini and pyproject.toml with coverage settings) or pytest-cov (`--cov --cov-branch`, also from pytest's
`addopts`), run directly, as `python -m`, or through uv, Poetry, Pipenv, PDM, Hatch or pipx. A threshold of 0
(`--fail-under=0`, `--cov-fail-under 0`, `fail_under = 0`) fails no run: the coverage is reported, not gated, and the
result names the threshold.

## `platform-matrix`

The toolchains are Python versions.

## `compiler-warnings`

Warnings are errors: `-W error`, `PYTHONWARNINGS=error`, or pytest `filterwarnings = error`.

## `type-checking`

mypy (or dmypy), pyright or basedpyright, pyrefly, or ty, in CI or a pre-commit hook CI runs. Strict mode is a
bonus: `strict = true` in `[tool.mypy]` or a `[mypy]` section, `mypy --strict`, or pyright's `typeCheckingMode`
`strict` (basedpyright's `all`).

## `mutation-testing`

mutmut (`mutmut run`; settings in `[tool.mutmut]` of pyproject.toml or `[mutmut]` of setup.cfg), cosmic-ray
(`cosmic-ray exec`) or mutatest. `mutmut run` given mutant names (`mutmut run 'pkg.module.*'`) counts as running on the
changes only.

## `code-formatting`

ruff format (`ruff format --check`, `--diff` or `--exit-non-zero-on-format`; settings in `[tool.ruff]` of
pyproject.toml, ruff.toml or .ruff.toml) or black (`--check` or `--diff`; settings in `[tool.black]`), run directly,
through a launcher or tox, as the `psf/black` or `astral-sh/ruff-action` action, or as a pre-commit hook CI runs
(`ruff-format`, `black`). autopep8 (`--exit-code`) and yapf (`--diff`) count the same way. Each has a default
style, so CI enforcement alone passes; `black .` (or `autopep8 -i`, `yapf -i`) alone only rewrites files. ruff's
`--exclude` and `--extend-exclude` on its command line keep it off what they match, as its settings' do; an exclusion
that leaves ruff no file (`ruff check --exclude '*.py'`) makes the run check nothing, and the result names it.

## `function-limits`

lizard runs in CI with a length limit. A limit of 1000 lines or more (`lizard --length 100000`, `policy/thresholds.toml`)
lets every function through: lizard is in place but not enforced, naming the limit.

## `static-analysis`

`ruff check`, pylint or flake8 (also through the `py-actions/flake8` action), in CI or a pre-commit hook CI runs
(pre-commit.ci, or `pre-commit run` in a job).

## `security-scanning`

bandit, or `ruff check` with its `S` rules selected (on its command line or in its settings). In CI, where the tool runs
(a setting alone, which nothing CI runs reads, does not count); CodeQL, GitLab SAST or semgrep count too.

## `dependency-management`

Dependencies declared in `pyproject.toml`, `setup.py` or requirements files are locked by a committed `uv.lock`,
`poetry.lock`, `pdm.lock`, `Pipfile.lock` or `pylock.toml`, or by requirements pinned with `--hash`. Requirements files
in `.github` are CI's own: pinned by hash, they lock what CI installs, but they declare nothing. Those of the docs and
tooling (`docs/requirements.txt`) are theirs, not the product's.

A conda environment (`environment.yml` with a `dependencies` list) declares conda packages, a second package
manager beside pip's. conda-lock's `conda-lock.yml` (or `<name>.conda-lock.yml`) and explicit `conda-<platform>.lock`
specs lock them.

## `dependency-audit`

pip-audit (or `pypa/gh-action-pip-audit`) or `safety scan`.

## `license`

`[project] license` in `pyproject.toml`.

## `committed-artifacts`

`__pycache__/`, `*.py[co]`, `*.egg-info/`, a top-level `dist/` or `build/`.

## `vcs-ignore`

`__pycache__/` or `*.py[cod]`.
