# Architecture

project_validator reads what it can about a project into a database of facts, answers questions about the project
from those facts, and judges the answers by a policy. Knowing how to read a build system, a tool or a CI configuration
is kept apart from deciding what a well-run project needs.

```text
files ──► readers/extractors ──► facts ──► questions ──► answers ──► policy ──► checks ──► score ──► views
```

## The rules that keep the layers apart

- **Files are read, never run.** Build files, CI configuration and scripts are parsed and evaluated as their tools
  would evaluate them; the project's code never runs (only `--build`, opt-in, configures and builds it).
- **Readers are hand-written.** Each format's parser is ours (CMake, Meson, shell, GitHub expressions, ...); Python's
  own `ast` is used for Python-syntax files. No tree-sitter.
- **Unknown is not "no".** What could not be read is a fact too, and an answer that depends on it is `unknown`, which a
  policy turns into an `ERROR`: a gap in the validator, not a finding about the project. `--allow-unknown` judges by
  what could be read instead.
- **Policy values live in data.** Weights, lists of keys, thresholds and inert actions are TOML files in
  `project_validator/policy/`, never constants in code. A project cannot override them.
- **Checks name no language or tool.** A check is a question and a policy. Languages and tools live in profiles and
  shared tool modules, and are found, never listed (`tests/test_architecture.py` enforces the imports).
- **Policies read answers**, never files or facts.

## The run

Paths are under `project_validator/`.

1. **Discovery** (`plugins.py`): checks (`checks/`), CI providers (`ci/`), ecosystems (`ecosystems/`) and a
   `--plugin-dir`'s modules are found, not listed.
2. **Extraction**, once (`extraction.py`): every extractor runs in its stage. An extractor that raises fails the run.
3. **Checks** (`runner.py`, `judging.py`): each check asks its question per ecosystem and unit and judges the
   answers; one that applies to none of the project's languages is skipped.
4. **Score** (`score.py`, `losses.py`) and **views** (`views/`, `cli.py`), all rendered from one `Analysis`.

`--facts`, `--answers` and `--map` print the layers below the checks.

## Extractors

An extractor reads one kind of thing and records facts. Adding a language, build system, tool or CI provider means
adding extractors; nothing else changes.

| Kind | Reads |
| --- | --- |
| CI provider (`ci/`) | jobs (one per matrix combination), their OS, toolchains and environment, the commands each step runs |
| Command expander (`facts/expansion.py`) | what a command runs in turn: package scripts, make targets, pre-commit hooks, shell scripts, launchers (`npx`, `uv run`) |
| Build system (`build_systems/`) | languages built, settings and the builds they apply to, build types, test runners |
| Tool (`facts/tools.py`, `tools/`) | a tool's runs and configuration: what it measures or enforces, for which files |
| Settings reader (`facts/settings.py`) | one tool's settings, from its default files and those CI commands name |
| Structure (`facts/structure.py`) | source files by language, data formats, units and roles |

Extractors run in fixed stages, each one's facts ready for the next. Components (tools, settings readers, expanders,
questions, practices) are module-level values found by kind (`components.py`).

## Facts

A fact is a typed, immutable record (`facts/`) with a subject, a scope (languages, files, CI jobs), its origin (the
chain of file, job, step and command it came through) and its confidence. Commands are split into arguments and
claimed by program and subcommand (`facts/arguments.py`), never by searching a line for a flag.

- **A setting counts only where CI runs the tool that reads it.**
- **What could not be read** is an `Unknown` that says what it may hide (`jobs`, a job's `commands`, `matrix` values,
  or named tools' `settings`), so a question counts only the unknowns that matter to it.
- **Build conditions.** A `Condition` (`facts/conditions.py`) is a set of builds (compiler, platform, configuration,
  language) held as a decision diagram. CMake, Meson and Autotools are evaluated along every branch, so a flag under
  `if(MSVC)` applies to MSVC builds only.
- **Units and roles.** A unit is the outermost directory with a build system's files, or a workspace member. Every
  file has a role (`product`, `test`, `example`, `docs`, `tooling`, `benchmark`, `template`, `vendored`), told by its
  directories (`facts/roles.py`). Every non-vendored source is the product's unless `--auxiliary` or `--primary` says
  otherwise (`facts/auxiliary.py`).
- **Conditional and inert runs.** A command that only runs under a secret or repository variable is unknown, not a
  run. A command that checks nothing (`--version`, a test filter matching no test, every rule turned off) is an
  `InertRun`, and one whose failure cannot fail CI (`|| true`, `--exit-zero`) is advisory. The tables are
  `policy/inert_commands.toml` and `policy/placeholders.toml`.
- **Reach.** A run records the paths it is given and the paths its settings exclude, so a question can say what share
  of the product's lines it reaches (`questions/reach.py`).
- **Suppressions.** Rules a configuration turns off (`Disabled`) and suppression comments in the code
  (`Suppressions`) are recorded for the score's strength (`facts/suppressions.py`).

## Questions

A question (`questions/`) answers one thing per language (or format) in each unit: "what coverage does CI report for
Python?". Answers are the stable, machine-readable interface (`--answers`); checks depend on questions, never on
extractors. Each answer is:

- **yes**, with the facts that show it;
- **no**;
- **unknown**, with what was not read;
- **impossible**: no known tool provides it for the language (Go's coverage tools measure no branches).

"Impossible" follows from what the known tools declare they can do, so a new language picks up every tool that already
reads its files. Tool-based questions share one shape (`ToolAnswer`, `questions/tooling.py`).

## Policy

A policy (`policy/*.py`, one per practice) maps answers to statuses. Every result that does not pass carries a hint,
fitted to the project's own files and tools (`hints.py`, `policy/hints.toml`). The tables (`policy/*.toml`) are found by
`policy_tables.py`; each opens with a comment saying what it holds, and a test checks each against its code. The
scored tables' digest is pinned beside `SCORE_VERSION`, so changing one needs a new score version.

## Checks and results

A check (`checks/`) names its question and policy (`answered_check`). `judging.py` asks the question of each ecosystem
the project uses, judges each answer, and merges the results, keeping each place (one ecosystem in one unit) so the
JSON and the Markdown grid need no re-judging. `--strict` adjusts the policy, not the questions.

### Ids and locations

Every view addresses a check, a place and a next step by the same stable id, built only in
`project_validator/addresses.py` (upstream #550), so a link from one output finds its target in another.

| What | Built by | Id | Example |
| --- | --- | --- | --- |
| a check | `check_id(check)` | `check-<check>` | `check-coverage` |
| a place | `place_id(check, ecosystem, unit)` | `check-<check>--<ecosystem>--<unit>` | `check-coverage--cpp--root` |
| a place of the whole project | `place_id(check, ecosystem, "")` | `check-<check>--<ecosystem>` | `check-license--project` |
| a next step | `step_id(check, ecosystem, unit)` | `step-<check>--<ecosystem>--<unit>` | `step-coverage--csharp--root` |
| a language's view | `language_id(language)` | `language-<language>` | `language-cpp` |

Each part is a `key(name)`: lower case, `+` as `p`, `#` as `sharp`, a leading `.` as `dot`, and any other run of
characters but letters, digits and `_` as one `-`, so `--` only separates parts. The root unit is `root`; the whole
project's own gates are `project`.

A detail (`core.Detail`) carries the `file` and `line` it is about, given by the code that writes it
(`Detail.at(text, fact.origin)`), never parsed from its text. Both are null for a detail about no one file.

## Score and views

`score.py` weighs each place as a slot ([the score](score.md)). The views (`views/`) share their wording through
`views/common.py`; "About the project" (`about/`) shows facts that are never judged. No view tells anything by colour
alone. [Usage](usage.md#what-you-see) says what each view shows.

## Adding a check

Add a module to `checks/` whose check (`answered_check`) names a question (`questions/`) and a policy (`policy/`,
tables in `policy/*.toml`). Add its row to [the Checks page](checks.md), its entry to `explanations.WHY`,
fixtures that pass and fail it, and a changelog fragment.

## Adding an ecosystem

`python -m project_validator.scaffold <name> <Label> <suffix>...` writes a profile (`ecosystems/<name>`), its test
layout, its `well_configured_<name>` and `bare_<name>` fixtures and its page (`docs/ecosystems/<name>.md`). Fill in
the profile's recognition, tools, settings readers and practices; `tests/test_ecosystem_contract.py` checks that the
well-configured fixture passes every check that applies, and the ecosystem needs a corpus project. A component lives
with the only language that uses it until a second needs it, then moves to a shared module. See
[Adding an ecosystem](plugins.md#adding-an-ecosystem).

## Tests that keep this true

- Snapshots (`tests/snapshots`) hold each fixture's results, answers and facts exactly.
- Adding a language edits no shared list and changes no other fixture's results.
- CI records [the corpus](../corpus/README.md) of real repositories for a pull request's head and base and shows the
  difference.
