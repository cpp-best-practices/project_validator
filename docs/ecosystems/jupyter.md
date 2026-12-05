# Jupyter

Learn more: [Jupyter](https://jupyter.org/).

A format, recognised by `.ipynb` notebooks. In a Python project, both ecosystems apply.

## `data-wellformed`

Every notebook is JSON with an integer `nbformat` and a list of `cells`.

## `tests-run`

The notebooks run: `pytest --nbmake` (or `--nbval`, `--nbval-lax`), `jupyter nbconvert --execute`, `jupyter execute`, or
papermill.

## `code-formatting`

`ruff format --check`, `nbqa black --check` or `nbqa ruff format --check`.

## `static-analysis`

`ruff check`, or nbQA running ruff, flake8, pylint or mypy.

## `vcs-ignore`

`.ipynb_checkpoints/`.

## `committed-artifacts`

`.ipynb_checkpoints/`.

## Not judged

Committed outputs (nbstripout; #56).
