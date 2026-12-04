# project_validator

[![ci](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml/badge.svg)](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/cpp-best-practices/project_validator/graph/badge.svg)](https://codecov.io/gh/cpp-best-practices/project_validator)

project_validator reads a project's build, CI and tool configuration and says which quality gates are in place, which
are missing, and what to do next, judging each language by its own ecosystem's tools.

Its goals:

- **Strict.** Few projects score well at first; the bar is real engineering practice.
- **Meaningful and actionable.** Every point lost names what to do next.
- **Hard to game.** A tool counts only if CI runs it on the product's code and it can fail the build; rules turned
  off, suppressions and exclusions subtract.
- **Judges only the files presented.** It never runs the project's code (unless `--build`) and needs no token or
  network to judge.
- **Keeps LLMs (and people) in check.** Comparing the scores of two commits shows what a change weakened.
- **Every language counts.** Each language in the repository is judged, weighted by its share of the product.
- **For humans too.** Terminal, TUI and HTML views.

## Installing

```sh
pipx install project_validator          # or: python3 -m pip install project_validator
pipx install "project_validator[all]"   # with the console report (rich) and the TUI (textual)
```

From a checkout nothing needs installing beyond Python 3.12+, PyYAML and pathspec: see
[Requirements](docs/usage.md#requirements). Or [run it in your
browser](https://cpp-best-practices.github.io/project_validator/app/) on a local folder or a public GitHub repository.

## Running

```sh
project_validator path/to/project                    # the report, in the terminal
project_validator --html report.html path/to/project # the HTML report, one file
project_validator --explain coverage                 # what a check asks, and why
```

From a checkout, use `python3 -m project_validator`.

## Reading the result

Each check passes, warns, fails, errors (something that decides it could not be read) or is skipped (it does not apply
to the project's languages). The score is the share of the quality gates that apply and are in place: 100% means all
of them. The report lists where points are lost and the next steps, most valuable first. Exit codes: `0` all
passed, `1` a check failed or errored, `2` usage error.

## Documentation

The docs are also published at
[cpp-best-practices.github.io/project_validator](https://cpp-best-practices.github.io/project_validator/).

- [Usage](docs/usage.md): options, views and JSON outputs.
- [Fixing findings](docs/fixing.md), [the Checks page](docs/checks.md), [the score](docs/score.md) and
  [the ecosystem pages](docs/ecosystems).
- [Project reports](project_reports/README.md): nightly reports on opted-in open-source projects.
- [Writing a plugin](docs/plugins.md), [the architecture](docs/architecture.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Stability

At 0.x, results change with every release. A flag is removed only after a release in which it still works and says it
is deprecated (as the old command name `project-validator` does now). Each JSON output has a `version` and a schema in
[`project_validator/schemas`](project_validator/schemas); a format change bumps its version and is in
[CHANGELOG.md](CHANGELOG.md). The score's `version` changes whenever the same results would score differently.
