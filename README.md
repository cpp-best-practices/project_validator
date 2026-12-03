# project_validator

[![ci](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml/badge.svg)](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/cpp-best-practices/project_validator/graph/badge.svg)](https://codecov.io/gh/cpp-best-practices/project_validator)

A tool to validate a project's build, CI and tooling against best practices.

It recognises a project's languages and build systems, and judges each language by its own
ecosystem's tools: a C++ project needs branch coverage from gcovr or llvm-cov, a Python project from coverage.py, a
Rust project from cargo-llvm-cov. [The ecosystem pages](docs/ecosystems) have a page for each supported ecosystem, saying
how it is recognised and what each check accepts for it; `project_validator --list` shows which checks apply to which
ecosystems, and `--format markdown` lays a project's results out as a grid of checks against ecosystems, each
cell naming the tools that ran. The grid for project_validator itself is in the job summary of every
[CI run](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml?query=branch%3Amain).
Checks that do not apply to any of the project's languages are reported as `SKIP`. A project using several languages
is judged for each of them and gets the worst result. In a project of no recognised language, only the checks that
apply to every project run.
More ecosystems can be added with plugins (see [Writing a plugin](docs/plugins.md)).
This README, the pages under docs/ and the generated support matrix are also published as a site at
[cpp-best-practices.github.io/project_validator](https://cpp-best-practices.github.io/project_validator/),
built from `main` by CI on every push; each page says which commit it reflects.

The validator itself is pure Python and has no build step; it only inspects
(and, with `--build`, configures and builds) the project it is pointed at.

To try it without installing anything, [run it in your
browser](https://cpp-best-practices.github.io/project_validator/app/): pick a project's folder, or name a public GitHub
repository (`owner/name@ref`, linkable as `app/?repo=owner/name@ref`), and the validator runs there, under
[Pyodide](https://pyodide.org), and shows its HTML report. A folder never leaves your computer; a repository is read at
the commit its ref names (two GitHub API requests a run: 60 an hour without a token, so the page takes an optional
one). The source-control host's settings are not asked (as with `--offline`), and nothing is built. The page is `web/`,
published with the site; `project_validator.web.report` is what it calls.

## Installing

```sh
pipx install project_validator          # or: python3 -m pip install project_validator
pipx install "project_validator[all]"   # with the console report (rich) and the TUI (textual)
project_validator path/to/project
```

The command, the package and the repository share one name, `project_validator`. The command's old spelling,
`project-validator`, still runs for one release and says it is deprecated. `project_validator --version` prints the
version. To run from a checkout instead, nothing needs installing: see [Requirements](docs/usage.md#requirements).

## Quick start

From a checkout, or with the package installed, point it at a project:

```sh
python3 -m project_validator path/to/project                  # the report, in the terminal
python3 -m project_validator --html report.html path/to/project  # the HTML report, one file
python3 -m project_validator --explain coverage                # what a check asks, and why
```

It needs Python 3.12+, PyYAML and pathspec ([Requirements](docs/usage.md#requirements)). Exit codes: `0` everything
passed, `1` a check failed or raised an error, `2` usage error.

## Documentation

- **Using it:** [Usage](docs/usage.md): the commands, what each view shows, every option and the JSON outputs.
- **Reading a report:** [Fixing findings](docs/fixing.md), from a report's next steps to a fixed project;
  [the Checks page](docs/checks.md), what each check looks for, why, and what each ecosystem accepts;
  [the score](docs/score.md); [the ecosystem pages](docs/ecosystems).
- **The project reports:** [project_reports/README.md](project_reports/README.md), nightly reports on open-source
  projects that opted in, and how to add yours.
- **Extending it:** [Writing a plugin](docs/plugins.md): checks, CI providers and ecosystems.
- **Working on it:** [CONTRIBUTING.md](CONTRIBUTING.md): the tests, the quality gates, releasing and the dependency
  policy; [the architecture](docs/architecture.md) and [its history](docs/history.md).

## Stability

The validator is at 0.x: what it judges improves with every release, so results change. What a 0.x release promises:

- **The command line:** flags may be added; a flag is renamed or removed only after a release in which it still works
  and says it is deprecated (as `project-validator`, the command's old name, does now). The exit codes stay `0`, `1`
  and `2`.
- **The JSON outputs:** a format may change, but when it does its `version` is bumped and the change is in
  [CHANGELOG.md](CHANGELOG.md), so a consumer can tell. Each format has a JSON Schema (Draft 2020-12) in
  [`project_validator/schemas`](project_validator/schemas), named after it (`results.schema.json`) and shipped with
  the package, with enums for the statuses, tiers and loss causes. The tests validate every output against its
  schema and pin each schema beside its format's version, and CI fails a breaking change to a schema whose version
  did not move.
- **The score:** `score.version` is bumped whenever the same results would score differently (as weighting each
  language by its size, #331, will).
