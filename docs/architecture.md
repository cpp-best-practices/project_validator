# Architecture

project_validator learns as much as it can about a project into a database of facts, answers questions about the
project from those facts, and judges the answers against a policy. Knowing how to read a build system, a tool or a CI
configuration is kept apart from deciding what a well-run project needs.

```text
 project files ──► extractors ──► facts ──► questions ──► answers ──► policy ──► check results
                   (parse)        (database)  (query)     (machine-     (judge)
                                                          readable)
```

This document describes the design as it is. How the code got here, one pull request at a time, is
[docs/history.md](history.md).

## Why

Before this design, each language profile supplied a typed rule to each practice: the regular expressions that
recognised its tools, where to look for them, and what counted as passing. Detection and requirements were mixed in
one object, so adding a language touched about 25 shared files and the snapshot of every other fixture; knowledge
that was not about one language had to live in one (CMake in the C and C++ profile, although it also builds Fortran;
gcov, lizard and the sanitizers copied per profile); and a profile that could not meet a requirement (Go has no
branch coverage) needed a special case in the profile and in the tests.

Now a language is recognition plus extractors. What it cannot do follows from what its tools can do, what is shared
is shared, and a check is a question and a policy that name no language.

## The run

`project_validator <path>`:

1. **Discovery** (`project_validator/plugins.py`): the checks (`project_validator/checks`, one module each) and CI
   providers (`project_validator/ci`) are found in their packages; the built-in ecosystems are registered from the
   profile modules (`project_validator/ecosystems`, one ecosystem per module, found rather than listed); a plugin
   directory's modules add their checks, providers, ecosystems and components the same way.
2. **A context** (`project_validator/core.py`): the project (its files, read with git's view of what is tracked),
   the options (`--strict`, `--allow-unknown`, `--auxiliary`, `--build`, `--exclude`) and the CI files found.
3. **Extraction**, once (`Context.facts`, `project_validator/extraction.py`): every extractor runs in its stage and
   the facts are kept. An extractor that raises is the validator's failure, not the project's: the one
   `ExtractionError` is kept, every check that needs facts reports `not judged` with its cause, the run fails and
   the CLI prints the cause and its traceback once.
4. **The checks** (`project_validator/runner.py`): a check that applies to none of the project's languages or
   formats is skipped; each other check asks its question and judges the answers by its policy. A failure in one
   check is that check's `ERROR`.
5. **Reports** (`project_validator/cli.py`, `grid.py`, `pretty.py`): text, JSON (each result with its places) or
   Markdown with the results laid out by ecosystem and unit. The exit code is 1 when a check fails or errs.

`--facts`, `--answers` and `--map` print the layers below the checks; `--list` and `--support-matrix` print what
the registry knows.

Every JSON output is an envelope, `{"format", "version", <format>: …}`, and each format in `cli.JSON_FORMATS` (the
project reports' `data/latest.json` among them) has a Draft 2020-12 schema in `project_validator/schemas`, whole in
its one file. `tests/test_output_schemas.py` validates the snapshots and fresh outputs against them, checks that
their enums (statuses, tiers, loss causes, answers) are the code's own, and pins each schema's digest beside its
format's version, so a schema changes only with its version. CI's `schemas` job validates fresh outputs with
check-jsonschema and diffs each schema against the base branch's with json-schema-diff.

### Ids and locations

Every view addresses a check, a place and a next step by the same stable id, built by one function each in
`project_validator/addresses.py` and nowhere else (upstream #550). The `results` JSON carries them (`id` on each
result, place and next step, `place` on each slot of the score), the HTML report and the Markdown use them as their
anchors, and the project reports' pages give their rows the same ids, so a link built from one output finds its target
in another.

| What | Built by | Id | Example |
| --- | --- | --- | --- |
| a check | `check_id(check)` | `check-<check>` | `check-coverage` |
| a place | `place_id(check, ecosystem, unit)` | `check-<check>--<ecosystem>--<unit>` | `check-coverage--cpp--root`, `check-coverage--c--libs-core` |
| a place of the whole project | `place_id(check, ecosystem, "")` | `check-<check>--<ecosystem>` | `check-ci-present--python`, `check-license--project` |
| a next step | `step_id(check, ecosystem, unit)` | `step-<check>--<ecosystem>--<unit>` | `step-coverage--csharp--root` |
| a language's or format's view | `language_id(language)` | `language-<language>` | `language-cpp`, `language-csharp` |

Each part is a `key(name)`: lower case, `+` as `p` and `#` as `sharp` (C++ is `cpp`, C# `csharp`, F# `fsharp`), a
leading `.` as `dot` (.NET is `dotnet`), and every other run of characters but letters, digits and `_` as one `-`
(`libs/core` is `libs-core`), so `--` only ever separates the parts. The root unit is `root`; the whole project's
unit leaves its part out; the whole project's own gates, whose ecosystem is "", are `project`. The ecosystems',
languages' and formats' keys are distinct (`tests/test_addresses.py` says so). A matrix cell of the HTML report points
at its place's row in the check's result, which the report's script opens.

A detail is a `core.Detail`: its text, with the file of the project it is about and the line there, given by the code
that writes it (`Detail.at(text, fact.origin)` for what a fact says, `Detail(text, file=path, line=n)` otherwise), never
read from the text. It is its text everywhere else, so the text and console outputs are unchanged; what rewrites a
detail (a label before it, `not read:`, advice in the project's words) keeps its place with `reworded`. The JSON
writes `{"text", "file", "line"}`, and the HTML report and the Markdown link the file at the commit; `file` and `line`
are null for a detail about no one file (advice, a count), and `line` for one about a whole file.

## Layers

### Extractors

An extractor reads one kind of thing it understands and records facts. Extractors are the plugin surface: adding a
language, a build system, a tool or a CI provider means adding extractors, and nothing else changes.

| Kind | Reads | Examples |
| --- | --- | --- |
| CI provider | CI configuration | GitHub Actions, GitLab CI, CircleCI, sourcehut builds, pre-commit.ci: jobs, their OS, toolchains and environment, and the commands each step runs |
| Command expansion | what a command runs in turn | npm, Deno and Composer scripts, Rake tasks, Make recipes, just recipes, pixi and mise tasks, CMake targets, Cake targets, tox environments, nox sessions, pre-commit hooks, the project's own shell scripts, the string `sh -c` runs |
| Build system | build files | CMake, Meson, Bazel, Autotools, Cargo, Gradle, Maven, MSBuild, SwiftPM, Xcode: the languages built, settings and their scope, build types, build trees and outputs, the test runner |
| Toolchain | compiler and interpreter settings | GCC, Clang, MSVC, gfortran, rustc, swiftc, CPython: warning, hardening, sanitizer and coverage instrumentation flags |
| Tool | a tool's invocation and configuration | gcovr, coverage.py, eslint, clang-tidy, lizard, osv-scanner, SwiftLint: what it measures or enforces, and for which files |
| Language | source files | which languages a project uses, by suffix and by content |
| Format | data files | JSON, TOML, YAML, XML: which formats a project's data and configuration are in, and whether each file parses |
| Repository | the files themselves | committed artifacts, ignore rules, licences, security policy, large files |

Extractors run in stages (`project_validator/extraction.py`), each one's facts ready for the next: the project's
structure; its data files; what the repository holds (untracked files, committed build outputs); its test files
(and, with `--build`, what the probes find by building it); CI, with the commands and reusable steps each job runs
and what each command runs in turn; what each job builds with and on; the settings the configuration files hold;
the tools the commands run. A plugin adds components to a stage; it never changes the order.

**Components are found, never listed** (`project_validator/components.py`). A tool, a settings reader, a command
expander, an action, a question, a parser, a practice, a toolchain axis or a build output is a module-level value of
a built-in module (the shared build systems and tools, the questions, the profiles and their modules) or of a plugin
module; `known(kind)` finds every component of a kind, and what is computed from them (the tools of an aspect, the
languages a check judges, the ecosystems it applies to) is computed once, until a plugin or an ecosystem is added
(`component_cache`, `forget`). A component lives with the only language that uses it (Cargo, Composer, Bundler)
until a second language needs it; then a small refactor moves it into a shared module before the second language is
added.

### Facts

A fact is a typed, immutable record (`project_validator/facts`). Every fact has:

- **a subject**: what was found, e.g. "gcovr runs with branch metrics", "`-Werror` is set", "job `linux-gcc13`
  exists".
- **a scope**: the languages, files or targets it covers, and the CI jobs (OS, toolchain, build configuration) it
  is in effect for. Scope is what lets one fact serve several languages: `add_compile_options(-Werror)` in CMake
  covers every language CMake compiles with a GCC-style compiler, Fortran included; `CMAKE_CXX_FLAGS` covers C++
  only.
- **provenance** (`Origin`): how it was found, for results and their details, e.g. `.github/workflows/ci.yml` job
  `test` → step 4 → `npm test` → `package.json` `scripts.test` → `vitest --coverage`.
- **confidence**: read from structured data, or matched by a heuristic.

A setting is in effect only when something CI runs reads it: an eslint configuration that enables
`max-lines-per-function` counts once eslint runs in a CI job, directly or through a script CI runs. Settings and
invocations are joined to decide what is in effect; a setting alone, which nothing CI runs reads, counts for nothing.

What could not be read is recorded too (`Unknown`): a matrix computed by an expression, a reusable workflow in
another repository, a command no extractor understands, a configuration file that does not parse. An unknown says
what it may hide (`Unknown.hides`: whole `jobs`, the `commands` of a job, a job's `matrix` values, or the `settings`
of named tools), so a question counts only the unknowns that may hide what it asks about: an unreadable matrix does
not make coverage unknown, and a broken `phpunit.xml` does not make a Python project's coverage unknown. Absence of a
fact is "no" only where nothing is unknown.

Commands are split into arguments (`Command.argv`, resolved with the variables the job's environment defines), and
extractors claim them by program and subcommand (`project_validator/facts/arguments.py`: `program`, `starts_with`,
`option_values`, `has_option`, `positional`), rather than searching command lines for a flag anywhere on the line.

Facts are dataclasses held in memory (`Facts`), indexed by kind, with `where(kind, **fields)`, `settings(tool,
paths=…)`, `setting(tool, key, paths=…)`, `configured(tool, paths)` and `first_file(reader, paths)`; `Facts.shared`
holds what is made of the facts once. They are exported as JSON by `--facts`.

**Build files are read, not run.** A build file sets options and settings for some builds only: those of one
compiler (`if(MSVC)`), platform, configuration (`$<CONFIG:Debug>`) or language, or behind something only configuring
decides. A `Condition` (`project_validator/facts/conditions.py`) is a set of builds, kept as a reduced, shared
multi-valued decision diagram over those dimensions and the requirements not understood; `CompilerOption` and
`BuildSetting` facts (`project_validator/facts/build.py`) each hold one disjunct of it, as `Applies`. CMake
(`project_validator/build_systems/cmake`) and Meson (`project_validator/build_systems/meson`) are parsed by their
grammars and evaluated as configuring would evaluate them, every branch followed in the builds it holds in; so is
Autotools (`project_validator/build_systems/autotools`): configure.ac's m4 macro calls and shell code, and each
Makefile.am's variables through its Automake conditionals, which hold where configure.ac's `AM_CONDITIONAL` test does
(`test "x$GCC" = xyes` is the GCC-like compilers); each
build system turns its own settings into the compiler options they pass (`implied_options`). A set of values open to
every value not named is written as what it leaves out (`all but msvc`), so a compiler named later changes no other
project's facts.
A diagram can grow exponentially in the requirements it tests when they are named in a bad order (curl's loop over its
optional libraries, each tested with `if(TARGET ...)`, upstream #469), so a build file's evaluation is `bounded`: one
command's operations on conditions add at most `policy/limits.toml`'s `most_nodes` nodes, and past it a condition is a
requirement of its own (`the builds at CMakeLists.txt:2197 (too complex to follow)`), the value kept and the file noted
as read in part (`PartlyRead`). A variable set again on each pass of a loop to the same value is one item, in the builds
of every pass, so its condition does not grow with each pass.

### Structure: languages, formats, units and roles

The structure stage (`project_validator/facts/structure.py`) records every source file with its language (`SourceFile`:
by suffix, or by name where the suffix tells nothing, `Ecosystem.source_names`), every build file with the languages it
builds (`BuildFile`), what content probes found (`ContentLanguages`: a language, or a format whose files are another
format's, like the YAML of a Kubernetes manifest or an Ansible playbook, which goes to the project's and the root unit's
formats), the suffixes no ecosystem accounts for, and the project's units. The project map (`--map`,
`project_validator/project_map.py`) is a view over these facts.

An ecosystem is a **language** or a **format** (`Ecosystem.kind`, `project_validator/ecosystems/model.py`). A format is
a kind of file that is not a program: JSON, YAML, TOML, XML, a Dockerfile, a Kubernetes manifest, a notebook, a schema,
a documentation site's configuration. It has no toolchain, coverage or dependencies; what can be asked of it is hygiene:
its files parse, validate against their schema (`schema-validation`), are formatted, are linted, are scanned, are built
or run where a tool does (a chart's tests, a notebook's execution, a site's build). Everything downstream of recognition
is keyed on a name: a format's `languages` hold its format names, so a tool that handles `"YAML"` makes its check apply
to the format, and a question answers for a format in the units whose files are in it (`Unit.formats`, beside
`Unit.languages`). What is kept apart is the project's languages: `--map` lists `formats` beside `languages`, a format
never makes a C++ project a "YAML project", and skip messages name languages only. A format's files are recognised in
the hidden configuration directories too (`.github`, `.vscode`), where a language's are not: configuration is data. The
first format ecosystem is `data` (`project_validator/ecosystems/data.py`), whose parsers make a `DataFile` fact of every
data file at extraction (`project_validator/facts/wellformed.py`); `data-wellformed` is its question and policy.
A file that does not parse is a template, noted rather than failed, when it holds a build's `@NAME@` placeholders,
when a word of its name after the first says so (`Dockerfile.template`, `values.tpl.yaml`), or when a template block
opens one of its lines (`{% if %}`, `{{ ... }}`): the words and openers are `policy/templates.toml`. A
format whose files are schemas defines a `Declares` (`project_validator/facts/declaration.py`): which files are its
schemas and what each declares (a dialect, an identifier), read once at extraction into `SchemaDeclaration` facts;
`schema-declared` is their question and policy.

A **unit** is the outermost directory with a build system's files (a CMake project's subdirectories and a Maven
project's modules belong to it), or a member of a workspace a build file declares (`BuildSystem.members`: npm, yarn
and bun workspaces, Cargo and uv workspaces, go.work). A unit's languages are those of its own sources (outside the
units below it), and what its build files build unless they only declare a workspace; sources outside every unit
belong to the root unit.

Every source file and unit has a **role** (`project_validator/facts/roles.py`), told by the directories it is in (above
any source root such as `src` or `lib`, so `com/example/App.java` is product code, but for a test directory below one,
`src/test/resources`): `product`, `test`, `example`, `docs`, `tooling`, `benchmark`, `template` (below a `templates`
directory: rendered before it is read, so a data file there is noted, not parsed), or `vendored` (below a vendor
directory anywhere, a minified bundle, or a build tool's generated wrapper: `mvnw`, `gradlew`). A file that holds bytes
no text does (a NUL in its first kilobyte: exiftool's `MPEG.mts` video) is no source, whatever its suffix; a
package.json whose entry points are all a native addon (`*.node`) declares no JavaScript. A unit's build files can say
it is a unit of tests (`Ecosystem.test_units`: a Racket `-test` package), and so can what CI does with it, once its
commands are read (`Ecosystem.ci_test_units`, a stage after the CI jobs): a private npm workspace package that no other
package depends on and that CI runs only by its test scripts (`test`, `test:*`, `test-*`) exists to test the others
(zod's `packages/integration`). A `--filter` or `--workspace` that names packages exactly runs only their scripts; a
pattern runs every package's. A unit's build files can also take all its code from elsewhere in the project
(`Ecosystem.code_elsewhere`: a Polylith project's `pyproject.toml` packages the workspace's bricks, in `components/` and
`bases/`); when the unit's own directory holds no source of a language, a `CodeElsewhere` fact says so, and `tests-run`
skips it: it holds no code to test, and its code's tests are where that code is. The tests question
(`project_validator/questions/testing.py`) keeps fixtures out of the files that define tests, and out of what a unit of
tests lends: a test file below a directory of examples or test data (`examples/`, `tests/fixtures/`:
`fixture_directory`) counts for no unit unless a CI test run is in that directory and reaches the file (`cd examples/app
&& cabal test`). The policy names the fixtures, and skips an example unit whose only tests are fixtures. A unit with no
tests in a language that builds a native module another language imports (a PyO3 crate, a pybind11 module: a
`NativeModule`, or a `Binder`'s manifest) is tested by that language's tests that import the module (`TestedThrough`),
run as CI runs them; a module whose name is not read leaves whether it has tests unknown. A role names
code; it judges none: every source outside vendored directories is the product's, whatever its role, and adds its
language to its unit. `--auxiliary` dials that back (`project_validator/facts/auxiliary.py`): what it names, by role
(`tooling`), by language or ecosystem (`python`, `c++`) or by directory (`scripts/`), is recorded as a fact
(`AuxiliaryCode`) and resolved once per project (`selectors`). Code it names adds no language to its unit; a language
only such code is written in is still judged by every practice, in the units that code is in, but the judging layer
makes its failures warnings that say so and name the dial, and labels them `(auxiliary: tooling)`. The policies know
nothing of it. Vendored code is never judged, named or not. `--primary` names the product's code instead (its languages,
or its directories): every other language's code is auxiliary, named `outside --primary ...`, and formats are judged as
they are.

### CI: jobs, and what each one runs

A CI provider (`CiProvider`, `project_validator/ci`) extracts its jobs (one per matrix combination, with a GitHub
step or job whose condition is false for a combination yielding no facts and known expressions evaluated), the
commands each one runs (parsed to a syntax tree with positions by `project_validator/facts/shell_syntax.py`, from
which `project_validator/facts/shell.py` derives the simple commands; PowerShell's way on Windows steps) with the
step's condition, the reusable steps it uses with their inputs, and what it could not read. A job that calls a
reusable workflow of the same repository runs that workflow's jobs; a local composite action runs its steps in the
calling job; a known action that runs a known command (`psf/black`) is expanded into that command (`Action`), so
tools only ever claim commands. A job whose only work is an action of another repository that the validator neither
models nor reads (without `--fetch-remote`) may run any tool, so what it runs is unknown (upstream #273), unless the
action is known to run none of the project's code: GitHub's own, or one in the curated list of
`project_validator/policy/inert_actions.toml`, grouped by what the actions do (label, merge, release, notify, harden the
runner...). A provider finds its configuration at its own paths; Azure Pipelines, which runs a pipeline at any path
its settings name, also reads a YAML file elsewhere that is clearly a pipeline (`CiProvider.anywhere`: a trigger, a pool
or resources, and a list of stages, jobs or steps), when none is at its own paths (upstream #486).
pre-commit.ci is a provider whose job never builds; GitLab's known security
templates are jobs that run the template as a marker command.
A sourcehut task starts in the home directory its `sources` are cloned into: it runs in the project once it changes
into the project's source (the one the origin remote names), and outside it in another source (upstream #472).

**Defunct CI** (`project_validator/ci/defunct.py`) is left out before the jobs are read, and counts against the
project once, in `ci-current`. A configuration is defunct when the README shows its provider's badge only from a host
that shut down, when it asks for what its provider no longer runs (`CiProvider.retired`: a Travis CI `dist` the
service has discontinued, or macOS; the list is `policy/retired_ci.toml`), or when the history shows it left years
behind another provider's. A shallow checkout has no history, so the file's own evidence is what settles most. A
provider that ended its free builds (`CiProvider.unproven`: Travis CI) runs a configuration only where something shows
it does, a live badge or a history that keeps it current; with nothing either way, whether it runs is unknown, an error
unless `--allow-unknown`, and the configuration is judged as live (upstream #488).

**Conditional commands** (upstream #361): a command records what it needs, to run, that the checkout does not settle
(`Command.requires`). A GitHub condition left unknown either rests on the run alone (the event, the branch, a dispatch's
inputs, earlier steps' and jobs' outputs, a computed matrix: `requirement` in `ci/github_expressions.py`), and holds in
the runs CI makes, or on configuration the checkout does not show (a secret, a repository variable, `hashFiles()`),
which the command requires. A disjunct that rests on the run alone holds in some runs, whatever the others rest on; an
input a caller computes, or a variable set to an expression, rests on what that expression tests. An `env.X` the
workflow does not set is empty, as GitHub's is, unless an earlier step may have set it: one whose script writes it to
`$GITHUB_ENV` only sometimes, or an action that is not GitHub's own (which may write any). GitLab's `rules:` and
`only:`/`except:` (`ci/gitlab_rules.py`) are settled the same way: its predefined `CI_*` variables, `changes:` and
`exists:` say which run it is, a variable the pipeline sets decides, and any other may be set by the project's settings,
so a condition on it is required. A makefile is read in a GitHub job's environment, which is all the job sets
(`whole_environment`): a variable neither it nor the makefile sets is empty, `?=` and make's defaults hold, CI is true,
and only the runner's own variables (`GITHUB_*`, `RUNNER_*`, `HOME`, `OS`) still decide nothing; under a service whose
settings may add variables, a conditional on one is required. What a command runs in turn requires what it does, and
what the conditionals it is read under still require. A tool run by a command that requires something is unknown
(`hides="settings"` for that tool), never a run.

**Command expansion** (`project_validator/facts/expansion.py`): a `CommandExpander` says what a command runs in turn
(package.json scripts and Deno tasks, Composer scripts, Rake tasks, Make, CMake and Cake targets, just recipes, pixi
and mise tasks, tox environments, nox sessions (noxfile.py read with Python's own parser, never run), pre-commit hooks,
the project's own shell scripts, the string `sh -c '…'` runs, workspace-wide script runs, and the tools Vite+'s `vp`
runs), and the commands found are expanded again, each with `via`, the chain that led to it. `bun run file.ts` runs a
file, not a script (upstream #486). A recipe whose program is named in a directory a variable holds
(`$(HOME)/go/bin/stuffbin`) still names its program, as in a shell script. Where no makefile is in the checkout but
a Makefile.am is, make runs the makefile configure writes from it: its rules are read from the Makefile.am, and
Automake's own targets (`all`, `check`, `install`, `distcheck`: `policy/automake.toml`) are the project's build and
tests, which the make command stands for. Launchers and wrappers (`bundle exec`, `npx`, `python -m`, `uv run`, `go
tool`, `sudo`, `env`, `xvfb-run` and the `coactions/setup-xvfb` action, vmactions' BSD virtual machines, `timeout`;
`project_validator/tools/wrappers.py`; and `docker run`/`podman run`, whose command runs in a container:
`project_validator/tools/unread_runners.py`) yield the command they run as a `Launched` command of its own. `cd` changes
where the rest of a script runs; in a directory the project does not contain, a command is expanded only by what reads
none of the project's files (launchers and a shell's command string: `CommandExpander.anywhere`), and covers none of the
project's code; a directory a variable names is unknown, and a tool run there covers the whole project, heuristically. A
container's command runs where its launcher does, as if the project were mounted there, but a directory it moves to by
an absolute path is the container's (`IN_CONTAINER`), whose runs are held so too: what it holds is not known, and may be
the project, copied into its image (pi-hole's bats runs in `/etc/.pihole/test` of an image built from the checkout,
upstream #482). A script's variables are put in place where every assignment that reaches the command is known
(`project_validator/facts/shell_values.py`): its syntax tree is followed along every path (both branches of an `if`,
each arm of a `case`, a loop's body any number of times, a function's body where it is called, nothing after an `exit`),
and a variable holds the values of the assignments that reach it: text, other known variables, or what the command that
runs the script gives it. Anything else that may set it (a command substitution, `read`, `eval`, a sourced file, an
array) leaves it unknown; `"$@"` is what the script file was run with (SwiftFormat's `./format.sh --lint`), until a
`shift` or `set`, and outside its functions. A function's body is followed where it is called, once for each set of
values, a few at most; past them, what it assigns is not known. A command that names a variable of several values
(pi-hole's `"${RUNTIME}" run`, docker or podman) is a command for each, up to `policy/limits.toml`'s `most_values`.

**What a job builds with** is a fact (`Job`, `project_validator/facts/jobs.py`, from `ci.job_facts`): its OS, its
compilers (or the runner's default), its toolchains and versions, its build configurations, and the ecosystems it
builds with, and the service containers it runs beside itself (a database its tests use).
A job that runs no command and only uses placeholder or inert actions (`dessant/lock-threads`) builds nothing, and is
no such fact (upstream #489). A job's evidence is what
it runs: commands (with the variables its environment defines), image, environment, and action inputs whose values
are known; step names and conditions are not evidence. Whether a job
uses a toolchain, or builds with an ecosystem, is read from the commands it runs, by program and subcommand
(`ToolchainPatterns.programs`, `Ecosystem.ci_programs`: `raco cover` is Racket's, `cover` alone Perl's); versions
and compilers are matched in the evidence as text, matrix values first (`project_validator/platforms.py`).

### Tools

There is one tool model (`Tool`, `project_validator/facts/tools.py`). A tool records the languages it handles and, per
*aspect* it can provide (`coverage`, `format`, `analysis`, `type-check`, `test`, `audit`, `security`, `schema`,
`examples`, `compatibility`, `links`, `migrations`, `function-length`, `fuzz`, `mutation`), the levels it can provide
and how to ask for each (`can`). It claims commands (`claims(command, facts)`: `starts`, `when`, `flagged`,
`with_option`, `all_of`, `any_of` spell the common claims) and reads only facts. A claimed command is a `ToolRun`: job,
tool, languages, the aspects and levels that run provides, the settings files it read, and its scope (its working
directory); only the tools of the project's own languages and formats are asked, so a shared tool's run is recorded for
the project, not for every language the tool serves. A tool that serves several practices (ruff formats and lints) is
one tool with several aspects (`combined`); each tool handles only its own languages (ktlint formats Kotlin, not Java).
`Tool.required` marks an analyzer that must run alongside the others. A command that names a tool but checks no code
with it is no run but an `InertRun` (upstream #476): it provides nothing, and a check the tool could meet says it runs
and checks nothing, and why. That is a command with an option that only prints about the tool or lists what it would do
(`policy/inert_commands.toml`); a run of an aspect of the files it is given (`facts.tools.pathed`) whose named paths
all hold none of its languages' files (`Listed.missed`); and a run its claim says can't happen (`Run.inert`: a Maven
goal of a plugin no POM declares, `jvm.undeclared`; a Mix task of a package mix.exs doesn't list,
`beam.needs_package`). A run of tests, or of a coverage tool on them (pytest-cov on `pytest --cov`), checks the paths
its test runner is given, through the launchers that run it (`python -m pytest`, `coverage run -m pytest`, `uv run
pytest`: `facts.expansion.launcher`), which make none of them (upstream #575). A command that selects no test
(upstream #477) is no run of its test runner, nor of the coverage
tools that measure it (`NoTestSelected`, a stage before the tool runs, `facts/testing.py`): a skip flag (`mvn test
-DskipTests`, `go test -run '^$'`: `inert_commands.toml`'s `selects_no_test`), or a test filter of one word that no
source file of the project's languages holds, in any case (`phpunit --filter NoSuchTest`, `cargo test no_such_test`:
`test_filters`). A filter it can't read that way (`-k 'not slow'`) may select any test: the run is taken as it is,
and no unknown is made of it. A command that only prints its words (`echo`, `printf`: `runs_nothing`) is claimed by no tool,
and is left out of the texts practices match (`ci_texts`), as is one that checks no code whatever it runs
(`checks_nothing`, upstream #576): an option that only prints (`cmake -Werror --version`), or a C or C++ compile line
whose inputs are all `/dev/null` or files that are not there when it runs (`g++ -Werror /dev/null`), so its compiler
flags meet nothing. Whether a command can fail CI is one fact read the same way by
every check that credits it (`advisory_of`, upstream #479): its exit status thrown away (`Command.advisory`: `|| true`,
a pipe without pipefail; a substitution's commands share the reason of the command they are part of, and an assignment
alone, `X=$(detekt-cli …)`, has its substitution's status, upstream #471), or a flag of its
program's that never fails (`--exit-zero`, `--soft-fail`: `policy/inert_commands.toml`'s `never_fails`). Tool runs keep
it as `ToolRun.advisory`; practices match the commands that can fail (`ci_texts`) and say what only the others meet
(`advisory_texts`, `advised`), as the name-based checks do (`advised_names`); each is "in place but not enforced"
through `judging.not_enforced`. A flag a later flag on the same command undoes is not enforced either (upstream #477):
the tool reads the last level of a lint, or state of a setting (`undone`: `cargo clippy -- -D warnings -A warnings`,
`dart analyze --fatal-infos --no-fatal-infos`; the pairs per tool are `inert_commands.toml`'s `later_flag_wins`).
`ci_texts` leaves the undone words out, and `advisory_texts` holds the whole command, so what only the undone flag
meets is advised, naming both flags (`practices.not_enforced`). MSBuild properties that turn every analyzer off
(`inert_commands.toml`'s `msbuild_analyzers_off`: `RunAnalyzers` false), in every C# project or a `Directory.Build.props`
above it, make the analyzer runs inert by settings (`dotnet.analyzers_off`).

A placeholder earns nothing either (upstream #480): a file that is there but does nothing is told from one that works,
and the finding says why it does not count. A Dependabot file with no `updates` entries, an ignore file of only
comments (`EmptyIgnoreFile`), a license file that only names its license (`LicenseFile.declaration`: an SPDX line or
`MIT`, without the text another license file may hold), a pin whose SHA repeats a pattern (`0000…`), CI whose every
step is a no-op (`echo`, `true`, `actions/checkout`, or none, with nothing unread) and a CTest test that cannot fail
(`add_test(… COMMAND true)`, a `Definition`'s `placeholders`) count as none. The no-op steps and test commands are a
policy table, `placeholders.toml`; how a security policy's email address is written out
(`security [at] example [dot] com`) is another, `security_contacts.toml`. A Dependabot entry that is there counts
only for what it updates, in its directories (upstream #581, #623): which updater updates each package manager's
dependencies and each kind of reference CI and pre-commit reuse (`facts.updates.Reused`, `StepReference`), by which of
its names, is `dependency_updates.toml`.

A run also records the project paths its command names (`ToolRun.paths`, upstream #333): the folders and files of its
languages it is given, and the globs that match some; none, when it names none, or it names a file of another language
(sblint's `shop.asd` names the system it lints); a subcommand (`deno fmt`) is no path. Files a listing command gives it
are read as the globs it lists (`facts/file_lists.py`): `git ls-files` and `find` (its `-name` tests, and the paths
`-not -path` leaves out), through xargs (`Command.fed`, the command piped into it), `find -exec` (a launcher, so the
command it runs is a run too) or a command substitution (`$(git ls-files '*.sh')`). When a path is still a variable
(`$CHANGED_FILES`), or a listing is not followed (`git diff --name-only`, `find -newer`), what the run reaches is not
known (`ToolRun.unread`); a variable right after an option (`--config $FILE`) is taken as the option's value, unless
the option is the one that gives the program its files (detekt's `--input a,b`, whose value is its comma-separated
paths: `policy/command_lines.toml`, upstream #471).
For the aspects a run provides for the paths it is given (formatting, analysis, type checking), a passing answer says
how much of its unit's product lines of the language the runs reach (`questions/reach.py`): auxiliary code, build files
written in the language (`Package.swift`) and tools' configuration (`vitest.config.ts`) take nothing off. A result that
passes on part of the code is filled by that share in the score, and names the folders no run reaches. Code that only
runs of unknown reach could reach is neither reached nor missed: the result is an error unless `--allow-unknown`, which
takes it as reached and names the folders whose reach is not known. Source files record their lines for this
(`SourceFile.lines`). The score weighs by the same product lines: each language's slots by its share of its unit's
(`score.sizes`), and each unit's slots by its share of the whole project's (`score.unit_sizes`), each share at least
the floor in `score.toml`.

A tool's own settings scope its runs too (`Scoping`, beside each settings reader): the keys that exclude paths (ruff's
`exclude` and `extend-exclude`, mypy's `exclude` regular expressions, tsconfig's `exclude`, golangci-lint's path and
folder exclusions, ESLint's `.eslintignore`, `ignorePatterns` and a flat config's global ignores) and those that name
the only paths it checks (mypy's `files`, tsconfig's `include` and `files`), relative to the settings file (a name
alone matches at any depth for ruff and in an ignore file, as they read it, and only where the settings file is for
tsconfig and mypy's `files`) (`ToolRun.excluded`, `ToolRun.included`, `ToolRun.reaches`). What runs a command can
select its files as well: a pre-commit hook's `exclude:` and `files:` (and the configuration's) travel with the
commands it runs (`Command.excluded`, `Command.included`), and the files a hook is given replace those the tool's own
settings name, as files on a command line do. Excluding auxiliary code takes nothing off, as above; nor does excluding
what an outside generator wrote, which its first lines say (`SourceFile.generator`: protoc, gRPC, SWIG, bison, flex,
re2c, moc, uic, Cython, Thrift, FlatBuffers, Cap'n Proto, gperf). Code a generator of the project's own wrote is
product code: excluding it lowers the share. The Detected view shows the same reach folder by folder: for each language
a tool formats or analyses in a unit, each folder of its product code and the tools that reach all of it, part of it,
none of it, or what is not known (`questions.reach.folders`, `views.common.reach_lines`). A command's own options can
exclude too (`Scoping.options`: ruff's `--exclude`); and a run whose exclusions leave it no file of its languages in
its scope (`.prettierignore` holding `*`, RuboCop's `AllCops: Exclude: ['**/*']`, JuliaFormatter's `ignore = ["*"]`:
upstream #477) is no run but an `InertRun` that names the settings (`_Sources.unreached`). So is a run whose settings
turn every rule off (`unless_off`, `setting_off`: `.ocamlformat`'s `disable = true`, golangci-lint's `linters:
default: none` with no linter enabled, SwiftLint's `only_rules: []`, a `.luarc.json`'s `diagnostics.enable: false`),
or whose options suppress every finding (`cppcheck --suppress='*'`, in `inert_commands.toml`). Where the tool's own
settings are why (`by_settings`), the result says so first: "CI runs RuboCop, but its settings leave it nothing to
check", not that CI does not run it (`judging.not_enforced`). The ignore files that
follow .gitignore (`.eslintignore`, `.prettierignore`) share one reader (`tools/ignore_files.py`). copy-paste-detection,
which finds its tools by name, reads jscpd's `.jscpd.json`: an `ignore` of every path is jscpd checking nothing.

What a project turns off in its tools is recorded too (`facts/suppressions.py`, upstream #295), for the score to weigh
a tool's strength by: each diagnostic a tool's configuration disables (`Disabled`, read by a `Disabler` beside each
settings reader: clang-tidy's `-check` globs, ruff's and flake8's ignores and per-file ignores, pylint's `disable`,
mypy's `disable_error_code` and `ignore_errors`, tsconfig's strict flags turned off, clippy's allowed lints, and the
compiler warnings a CI command line turns off), with its kind (blanket, key or stylistic), its scope (global or per
file) and whether a comment on its line, or the line above, says why; and the suppressions written in the product's
code, counted per file and tool (`Suppressions`, found by a `Marker`: `NOLINT`, `cppcheck-suppress`, `#pragma ...
diagnostic ignored`, `# noqa`, `# type: ignore`, `# pylint: disable`, `eslint-disable`, `@ts-ignore`, `#[allow]`,
`//nolint`, `# rubocop:disable`, `@phpstan-ignore`, `@SuppressWarnings`), with how many say why: any text or link
after one justifies it.

A **settings reader** (`SettingsReader`, `project_validator/facts/settings.py`) reads one tool's settings from the
files it reads by default and from the configuration files CI commands name; each file read is a
`ConfigurationFile` fact, each setting a `Setting`, flagged `heuristic` when matched in code. Readers find files by
name only outside vendored directories; a file a command names is read wherever it is. Where a tool's behaviour is
defined (`Tool.definitions`, a `Definition` per aspect: the files that define its style or its checks, or what a
build system registers for a test runner, such as CTest's tests or the executables CMake builds from test sources)
applies to the units at or below its directory.

Build-wired tools are claims on the build: CMake's `CMAKE_<LANG>_CLANG_TIDY`, JVM analyzers bound to a build's
verification, .NET analyzer packages, SwiftLint's build tool plugin, a restore with `NuGetAuditMode`. Probes
(`Probe`) run the project's own tools when asked (`--build`): the C and C++ profiles build the project and count what
ctest lists.

Shared tools (`project_validator/tools`) serve every language whose files they read: gcov, gcovr, lcov and llvm-cov
for what GCC and Clang compile; lizard; osv-scanner, trivy and snyk; CodeQL, semgrep and GitLab SAST; the secret
scanners; pre-commit; the version control systems' ignore files. Each profile makes them its own for its languages
(`multi_ecosystem_audits(languages)`, `function_length_limiters(languages)`), so a language that has nothing to audit
is not judged. The scanners and auditors know the languages they read (`CODEQL_LANGUAGES`, `OSV_SCANNER_LANGUAGES`,
…), so a profile gets only the tools that read one of its languages, for those languages: CodeQL for C#, not F#;
semgrep but no CodeQL for Lua; nothing for Erlang's rebar.lock.

### Practices

Practices that ask for settings rather than tools (`compiler-warnings`, `warnings-as-errors`, `hardening`,
`cxx-extensions`) are `Practice` components (`project_validator/facts/practices.py`) in the profile that knows the
language: the `Requirement`s it asks for, all of them or any one, each met by a CI command or reusable step, a run
of a tool, the profile's settings files, or facts such as the `CompilerOption`s that apply to a compiler; and, apart,
its `Wording` (what the settings are called, how to set them). Compiler flags are requirements built once
(`project_validator/facts/flags.py`: `warning_requirements`, `errors_requirements`, `flag_requirements`), with the
flag vocabulary of the C and C++ compilers a shared tool (`project_validator/tools/toolchains.py`); C and C++ are
judged for each compiler CI builds with, by the flags that apply to it. What varies between a language's CI jobs
besides the OS is a `ToolchainAxis` component (`project_validator/facts/axes.py`): compilers for C and C++, toolchain
versions for the others. An axis may apply to only some of a language's projects (`ToolchainAxis.applies`): JavaScript
that runs in the browser has the browser engines its tests run in as its axis, whatever the OS
(`project_validator/ecosystems/javascript/browsers.py`), and other JavaScript its runtime versions.

### Questions

A question (`Question`, `project_validator/questions`) is a query over the facts that answers one thing about the
project, per language (or format), in each unit of the project that has the language: "what coverage is reported
for Python?", "are warnings errors for C++?", "which OS/toolchain/configuration combinations does CI build?"
Questions are the stable, machine-readable interface (`--answers`); checks and other consumers depend on them, never
on extractors. A question says which kinds of ecosystem it is about (`Question.kinds`), so a format is not asked
about coverage; where a format is asked (tests, formatting, analysis, security, audit, outputs, schema validation),
`--answers` lists its answer only where some tool could give one, so the YAML every project holds adds no lines.

An answer is one of:

- **yes**, with the facts that show it;
- **no**;
- **unknown**, with the reason (an unreadable matrix, a remote workflow);
- **impossible**: no known tool can provide it for the language. Go's tools measure statements, not branches; Swift's
  measure regions; nothing measures F# function length.

"Impossible" follows from what the known tools can do: tools declare their capability by facts that do not name our
languages (the file suffixes lizard parses, the lockfiles osv-scanner reads, the languages CodeQL analyses), so a new
language picks up every tool that already supports it. The same capabilities give the suggestions in results: "tools
known to report branch coverage for Rust: cargo-llvm-cov, grcov".

What every question needs is in `project_validator/questions/__init__.py`, once: the units of a language
(`units_of`), the runs of an aspect in a unit (`runs_of`: a run covers the units at or below its working directory,
and the unit that directory belongs to), the unknowns that matter to some tools (`unknowns_for`), and the shape of
an answer per language with its units (`LanguageAnswers`, `per_unit`, `language_wide`). Every tool-based practice
answers with one `ToolAnswer` (`questions/tooling.py`: the known tools, the tools CI runs with the levels they
provide, the files that define each, the unknowns); its question is `aspect_answers(aspect, level)`. The others have
a question module of their own (coverage, practices, platforms, dependencies, outputs, license, pinning, secrets,
ci-lint, wellformed, declaration).

### Policy

A policy (`project_validator/policy`, one module per practice) maps answers to statuses. For coverage: branch
coverage is required (or the finest granularity possible for the language, when branch coverage is impossible), and
path or MC/DC coverage is a bonus; a run takes a granularity to one of three rungs (`Rung`: measured, reported where
the numbers can be seen, gated by a threshold CI fails under), measuring it passes and the next rung is suggested.
A threshold past any real value is no threshold (upstream #477; the limits are `thresholds.toml`'s): a coverage floor
of 0 (`--fail-under=0`, Vitest's thresholds turned off) gates nothing, so the run is reported but not gated, and says
why (`Run.ungated`, `facts.coverage.floors`, `gated_by`); a function length limit of 1000 lines or more (lizard's
`--length 100000`, a `Rule`'s settings: `facts.limits.unlimited`, which knows a rule's defaults, such as funlen's 40
statements) lets every function through, so the limiter's run is advisory, "in place but not enforced".
Checks are thin (`project_validator/checks`): a check names its question and its
policy (`answered_check`), and `--strict` and `--warnings-as-errors` adjust the policy, not the questions. The policy
is built in; it is a separate layer so that it can be made configurable later without touching extraction. Hints
come from the tools (`can`), not from profiles. Every result that does not pass says what to do in a detail of its own
(a next step's hint, `hints.hint`; a test holds every fixture's next steps to it); the run then fits that advice to the
project (`hints.fitted`, by `policy/hints.toml`): a placeholder for a file the project chooses (`<your .asd file>`)
becomes its one file that fits, a phrase becomes its own tool's (Eldev rather than Eask), and the setting of a build
system it does not use is left out, so that a hint never names an invented file or a build system it lacks.

The judgement calls that are tables rather than logic are TOML files in `project_validator/policy/` (upstream #440),
loaded by `project_validator/policy_tables.py`, which finds them there rather than listing them (upstream #540): each
file opens with a comment that says what it holds, and its other comments say why each entry is there. A test checks
each file against the code that uses it. A project can't override them: that would let it change its own score. The
scored files' digest is recorded beside `SCORE_VERSION`, so changing one without a new score version fails the tests.

An **unknown** answer is a gap in the validator's tooling (configuration it cannot read, such as a CI provider it
only scans heuristically, or a matrix computed by an expression), not a finding about the project. So it is an
`ERROR`, which fails the run and names what was not read, unless the user passes `--allow-unknown`; then the answer
is judged by what could be read, as a no. Where what was not read is a remote workflow or action, its first advice is
to read it (`--fetch-remote`), which may already do what the policy would have the project add (upstream #487). What
settles an answer before a policy judges it (no known tool, or an unknown that is not allowed) is said once
(`skipped_or_unknown`), as is a policy that only advises (`policy/tooling.advised`).

### Judging and results

`project_validator/judging.py` makes a question and a policy into a check: the question is asked of each ecosystem
the project uses, the policy judges each answer, and the results are labelled by ecosystem, language and unit and
merged (`combined`); the same result for every ecosystem is said once. A folded result keeps the places it was folded
from (`Result.places`: one ecosystem in one unit, with the tools that ran, and whether the code was named
auxiliary), so `--format json` reports them and `--format markdown` lays the results out as a grid without
re-judging. CI appends that grid for this repository to the job summary of each
[run](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml?query=branch%3Amain).

A tool-based check records its aspect (`Check.aspect`), so the support matrix (`--support-matrix`) can name, for
each check and ecosystem, the tools the registry knows; a check's languages are always asked of its components
(`Check.languages_from`), never copied, so a plugin's tool for a new language makes the check apply to it. The
support matrix is not committed (a generated file would be, against `committed-artifacts`, and every new ecosystem
changes it): the `pages` workflow renders it, the README and the pages under docs/ to HTML (`tests/build_site.py`)
and publishes them to GitHub Pages from `main` on every push.

### Views

Every output renders one `Analysis` (`project_validator/analysis.py`): the project, the structure, the facts, each
check's report, the score, the extraction stages with how long each took and what it found, the code in each role,
and the git checkout the project is in. `analyse` extracts the facts first, then runs the checks, and tells the
context's observers what it does (`Progress`: a stage or a check, starting or done), so the console and the TUI can
show it while it works. The views are in `project_validator/views`: plain text, the console (rich), the HTML report
(one self-contained file, its stylesheet and scripts in `views/assets`, shared with the documentation site and the
project reports) and the TUI (textual, imported only when installed). What they share, how a place is named, how the
checks are grouped by category, what was detected in words, is in `views/common.py`, so that every view says the same
thing. Why each check matters, and its category, is in `project_validator/explanations.py`, which `--explain` prints.
What each view shows a reader is said once, in [What you see](usage.md#what-you-see); how the reports and the
language views came to be laid out is in [the reporting design](design/2026-11-19-reporting-and-languages.md).

No view tells anything by colour alone
([#467](https://github.com/cpp-best-practices/project_validator/issues/467)): a status is its symbol and its word, a
console bar without colour is drawn in █ and ░, and an HTML matrix cell carries its result as its label. The themes'
text colours reach 4.5:1 on their backgrounds (`tests/test_contrast.py`, WCAG's formulas, no dependency), and the
browser tests run axe-core (`tests/web/accessibility.spec.mjs`) on the browser page, the report in both themes and the
documentation site.

What is shown without being judged ([#412](https://github.com/cpp-best-practices/project_validator/issues/412)) is in
`project_validator/about`: each group is a function of the facts that yields `Detail`s (a group, a subject, the text,
the same as data), so the "About the project" section is reproducible offline and never counts towards a result or the
score. The first group, Versions, sets the versions each language declares (`DeclaredVersion` facts, read by each
profile's `declared_version_reader`, and the C and C++ standards a build sets) beside the toolchains its platform answer
finds CI testing. Size counts each language's lines by role (`SourceFile.lines`, and the generator its first lines
name); Dependencies counts each package manager's direct dependencies, by name across its manifests (`Declared.direct`
and `Declared.development`, where a manifest's reader lists them), and lists its manifests and lockfiles and the
vendored code; Licences sets the
license files beside the manifests' declarations, counts the sources' SPDX headers (`SourceFile.license`), and lists
vendored code's license files, which a reader of vendored code alone records apart (`VendoredLicenseFile`) so that the
license check never sees them. History and Releases read the checkout's git (`History`, `Tag` and `PackageVersion`
facts, in the history stage), counting every window back from the last commit so that a checkout always says the same
thing; a shallow clone's age and authors are not guessed. Tools lists the tool runs by aspect, each with the exact
versions it is pinned at (`PinnedTool` facts from pre-commit's `rev:`, requirements and package.json, and CI's install
commands and actions' `version` inputs); CI sets the events GitHub workflows run on (`CiTriggers`) beside the jobs, their
OSes and their runners' architectures (`CiJob.arch`); Publishing finds the steps that publish a release, by
the actions and commands `about/publishing.py` lists for each destination; Documents reads the project documents
(`ProjectDocument`) and the documentation-site formats. An item may become a check once the corpus shows where to draw
its line.

The last two groups show what was asked online, so they are not reproducible offline, and offline they show nothing.
Host reads what `host_details` asked of the source-control host with the settings, through `hosting.host_facts`, its
token and its client, which asks each URL once in a run (the settings and the details share the repository's answer):
of GitHub, one GraphQL query (open issues and pull requests, the stale ones by a search, the issues closed and pull
requests merged in the window, the latest release, and the check suites and combined status of the default branch's
latest commit) and three REST calls (open Dependabot and code scanning alerts, a page of 100 at most, and private
vulnerability reporting). Each item the token cannot read is a `HostUnread` saying why; the other hosts' details are
not read yet. Services reads what `services` asked, only with `--ask-services`: the OpenSSF Scorecard API, and each
registry of `policy/online.toml` for the package the top manifests name (`PackageName`, read beside `PackageVersion`).
No token is sent to them.

### Worked example: branch coverage in this repository

1. The GitHub Actions extractor records the job `coverage` and its command
   `["coverage", "run", "--branch", "-m", "unittest"]`.
2. The coverage.py extractor claims `coverage run` and records that coverage.py runs in that job, measuring lines
   and branches, for Python.
3. Without `--branch`, the same extractor reads the configuration coverage.py would read (`.coveragerc`, else the
   first of `setup.cfg`, `tox.ini` and `pyproject.toml` with coverage settings) for `branch = true`: the setting
   joins the run, and counts for nothing without one.
4. The coverage question answers for Python: lines yes, branches yes, paths impossible.
5. The coverage policy requires branches: PASS, with no path coverage suggestion, because none is possible.

## Profiles

A profile (`project_validator/ecosystems/<module>`) is everything the validator knows about one ecosystem: recognition
(its build systems with the files they are recognised by, its source suffixes, a content probe, how CI names its
toolchain's versions and the programs that show a job uses it), and its components, found rather than listed. A profile
of more than a few hundred lines is a package laid out as the scaffold writes one: `__init__.py` recognises the
ecosystem (build systems, toolchain, package managers, outputs), `tools.py` holds its tools and their settings readers,
`practices.py` its practices. A profile's fixtures (`tests/fixtures/well_configured_<module>`, `bare_<module>`), test
layouts (`tests/layouts/<module>.py`) and documentation page (`docs/ecosystems/<module>.md`) are named after its module,
and the ecosystem contract (`tests/test_ecosystem_contract.py`) checks that each profile has them and that its
well-configured fixture passes every check that applies to it. Each ecosystem links the official page, or a Wikipedia
entry, of each of its languages or formats (`Ecosystem.links`), which its documentation page and the HTML report link
to. `python -m project_validator.scaffold` starts one with everything the contract asks for.

Separate languages that share their build systems and tools are separate profiles of one **family**
(`Ecosystem.family`): C and C++ (what they share is the `project_validator/c_family` package, each judged by its own
flags: `CMAKE_CXX_FLAGS` does not count for C), JavaScript and TypeScript (TypeScript uses the JavaScript profile's
platform and tools, and adds type checking). A build file that declares a language of a family (CMake's default
`project()` languages, package.json's `main`) adds it only where no source of the family says otherwise; a header
claimed by several of a family (`.h`) is the language of most sources below its nearest directory that has any; and
a family's tool configuration (`eslint.config.js`) is no source of its language where the family's other languages
have sources.

A plugin (`--plugin-dir`) is a directory of modules read the same way: its ecosystems are registered (an ecosystem
may not claim another one's build file or source suffix), and its components are found beside the built-in ones.

## Invariants

Tests keep these:

- Adding a language, build system, tool or CI provider adds modules and fixtures and edits no shared list: built-in
  profiles and checks are discovered, and tests and documentation derive their expectations from the registry.
- A result names only the project's own languages; nothing in one fixture's results changes when an unrelated
  language is added.
- Checks do not name languages or tools, and never import a profile (`tests/test_architecture.py`).
- Policies read answers, never files or facts.
- The snapshots (`tests/snapshots`: for each fixture, its behaviour in `<fixture>.json`, the results and the
  answers, and what was learned in `<fixture>.facts.json`, the facts and the project map) are reproduced exactly,
  except where a change deliberately moves results and says so.
- The project corpus (`corpus/`: real repositories pinned to a commit) is recorded by `python -m corpus record` and
  two recordings compared by `python -m corpus diff`; CI records a pull request's head and its base over the same
  checkouts and shows what changed, so every parser runs over real inputs on every change. Nothing is recorded in the
  repository. Every ecosystem profile has a corpus project that stands for it, and a recording must detect it there
  (`tests/test_corpus.py`, `corpus record`). What the validator gets wrong on a corpus project is an upstream issue
  the manifest names; its fix shows in the corpus diff.
