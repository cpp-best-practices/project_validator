# Jupyter

Learn more: [Jupyter](https://jupyter.org/).

A format, recognised by `.ipynb` notebooks. In a Python project, both ecosystems apply. A CI job works with notebooks
when it runs `jupyter`, `papermill`, `nbqa` or `nbstripout`.

## `data-wellformed`

Every notebook is JSON with an integer `nbformat` and a list of `cells`.

## `tests-run`

The notebooks run: `pytest --nbmake` (or `--nbval`, `--nbval-lax`), `jupyter nbconvert --execute`, `jupyter execute`,
or papermill.

## `code-formatting`

`ruff format --check`, or nbQA running black or ruff (`nbqa black --check`, `nbqa ruff format --check`); ruff settings
from `ruff.toml` or `pyproject.toml`.

## `static-analysis`

`ruff check`, or nbQA running ruff, flake8, pylint or mypy.

## `vcs-ignore`

`.ipynb_checkpoints/`.

## `committed-artifacts`

No checkpoint directories.

## Not judged

Committing notebooks without outputs (nbstripout) is a planned `committed-artifacts` rule (#56). Checks with no
notebook tool are skipped.
