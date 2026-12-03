# Fixing findings

A route from a report to a fixed project, each step naming the page that says more.

## 1. Start from the next steps

Every report (the console, the HTML report, the Markdown summary, the project reports' pages) lists the **next
steps**: each gate not yet in place, with the points filling it is worth, the most first. Take them in that order: the
score counts quality gates, so the first steps are those that add the most ([the score](score.md)). **Where points
are lost** says the same by cause (gates that fail, answers that are unknown, tools that read only part of the code),
with what corrects each.

## 2. Read what the check asks

Each check's name links to [the Checks page](checks.md), which says, for that check, when it passes, why it matters,
how the score counts it, and what each ecosystem accepts for it. `python -m project_validator --explain CHECK` prints
the same in a terminal. Each language links to its ecosystem's page, at what that check accepts for it: the tools, the
settings, and how CI must run them (the [ecosystem pages](ecosystems/), and the generated
[support matrix](https://cpp-best-practices.github.io/project_validator/docs/support-matrix.html)).

## 3. Find where it was found

A result says what it found in each place (each language in each unit), and its details name the files and lines they
point at; the HTML report and the Markdown link each one to the file on the web when the project's remote is known.
The HTML report's facts browser shows everything the validator read, so a check's answer can be traced to the CI job,
command or setting it came from.

## 4. Put the gate in place in CI

Most gates ask that CI runs a tool, so that it guards every change: a tool that runs only on a developer's machine, or
one whose failure cannot fail CI (`|| true`, `continue-on-error`), counts for half at most. After the change, run the
validator again; `--compare BEFORE.json` says what moved since an earlier `--format json --score` run
([options](usage.md#options)).

## When the report is wrong about the project

- **Code that is not the product** (scripts, examples, docs): name it with `--auxiliary` (by role, language or
  directory), or name the product with `--primary`. It is still judged, but its failures are warnings.
- **An unknown answer** (`ERROR`) means the validator could not read something that decides it: a CI provider read
  heuristically, a matrix computed by an expression, a reusable workflow in another repository (`--fetch-remote` reads
  those). It is a gap in the validator, not a finding about the project: `--allow-unknown` judges by what could be
  read, and an issue on the validator lets it be fixed.
- **A tool the validator does not know**: a [plugin](plugins.md) can teach it, and an issue can add it for everyone.
