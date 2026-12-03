# Usage

How to run the validator, what each view shows, every option and the JSON outputs. To act on what a report says, see
[Fixing findings](fixing.md); what each check looks for is on [the Checks page](checks.md).

## Requirements

- Python 3.12+ (the system Python on Ubuntu 24.04 LTS and later; no installation step,
  run with `python3 -m project_validator <path>`)
- [PyYAML](https://pyyaml.org/) 6.0+ (`python3-yaml` on Ubuntu, or `python3 -m pip install PyYAML`)
- [pathspec](https://github.com/cpburnz/python-pathspec) 0.12+ (`python3-pathspec` on Ubuntu, or `python3 -m pip install
  pathspec`)
- Optionally [rich](https://github.com/Textualize/rich) 13.0+ for the console report (`pip install
  project_validator[pretty]`), and [textual](https://github.com/Textualize/textual) for the TUI (`[tui]`; `[all]` for
  both). The HTML report needs nothing more
- CMake / CTest, only for `--build` (already required by any CMake project being validated)

On a machine without Python 3.12, `uv run` or a distro backport will work.
In CI, use `actions/setup-python` with `python-version: "3.x"` (or any version from 3.12).

## Commands

```sh
python3 -m project_validator path/to/project
python3 -m project_validator --list
python3 -m project_validator --map path/to/project
python3 -m project_validator --facts path/to/project
python3 -m project_validator --answers path/to/project
python3 -m project_validator --only coverage,platform-matrix --format json path/to/project
python3 -m project_validator --html report.html --score path/to/project
python3 -m project_validator --explain fuzz-testing
python3 -m project_validator --tui path/to/project
```

## What you see

What you see:

- **In a terminal** (with rich): a header with the score, then what was detected (each language and what recognised it,
  the units, the code in each role and how it is judged, the CI, what the source-control host says of the repository,
  how much was read), what is shown about the project without being judged ("About the project": the versions each
  language declares beside those CI tests, its size, dependencies, licences, history, releases, the tools CI runs, the
  shape of its CI, where it publishes and its documents; online, what the host says of the repository's metadata,
  activity, security alerts, latest release and default-branch CI, and with `--ask-services` its OpenSSF Scorecard
  score and the versions the package registries publish), the results grouped by category with a line per language where
  they differ, and the score's breakdown, where its points are lost and the next steps. Progress is shown while the
  project is read. `--verbose` shows every detail and the checks that do not apply.
- **Elsewhere** (CI logs, or without rich): the same detection, then one greppable `[STATUS] check: message` line per
  check, each detail said once.
- **The HTML report** (`--html FILE`, or `--format html`): one self-contained file, light and dark, with the score, what
  was detected, every result with why it matters, a matrix of checks by language, where the points are lost, the next
  steps, a searchable browser of every fact the validator read (linked to the file on GitHub for a checkout) and how
  long each stage took. Each
  language's name opens its own view: where its files are, and what each check says of it. Results open and close with
  the arrow keys too.
- **The TUI** (`--tui`, with textual): the stages as they are read, then a tree of the overview, what was detected,
  each language's own page (where its files are, and what each check says of it), the results, where the points are
  lost, the next steps and the facts by kind. The arrow keys walk the tree: Right expands a branch or enters it, Left
  collapses it or leaves it.

## Options

| Option | Meaning |
| --- | --- |
| `--list` | list the available checks; with `--format json`, also the ecosystems each one applies to; with `--format markdown`, as a table of check, ecosystems and description |
| `--support-matrix` | print what each check recognises for each ecosystem: the grid of every check against every ecosystem, with the tools each recognises (markdown; JSON with `--format json`). A tool several ecosystems share (CodeQL, osv-scanner, lizard) is listed once below the grid with the ecosystems it reads |
| `--map` | print the detected project structure as JSON: languages, formats (what its data files are in), build systems, the signals that recognised each ecosystem, the file suffixes no ecosystem recognises, vendored files (other projects' code and minified bundles, which add no language), the units the project is judged in (one for most projects; each package of a monorepo and each build root of a mixed-language project), and the CI providers, jobs and toolchains |
| `--facts` | print the facts found about the project as JSON, each with where it was found: the source and build files with their languages, the settings the configuration files hold (per tool), the CI jobs (one per matrix combination), the commands and actions each runs, the commands those run in turn (package scripts, Deno tasks, Composer scripts, Make targets, just recipes, pixi and mise tasks, tox environments, nox sessions, pre-commit hooks), what the coverage tools CI runs measure, and what could not be read (see [the architecture](architecture.md)) |
| `--answers` | print the answers to every question about the project as JSON, per language in each unit of the project: each `yes`, `no`, `unknown` (something that could answer it was not read) or `impossible` (no known tool provides it for the language), with what shows it (the tools CI runs and the files that define them, the coverage at each granularity, the settings met, the platforms, the manifests and lockfiles, …) and what the known tools could do |
| `--only CHECKS` / `--skip CHECKS` | comma separated check names to run / not run |
| `--format text\|json\|markdown\|html` | output format; `text` is the console report on a terminal with rich, plain text otherwise; `html` prints the HTML report; `json` gives each check's result and, in `places`, its result for each ecosystem in each unit (status, message, details, the tools that ran, what `--auxiliary` named); `markdown` lays those places out as a grid of checks against ecosystems, for a CI job summary (and says so when no ecosystem was recognised) |
| `--score` | also print the tooling score ([the score](score.md)) in the plain text, markdown and JSON outputs (the console and HTML reports always show it): **100% means every quality gate that applies to each part of the project is in place**, with extra credit above it for complementary tools once every gate is; how many gates are in place; where its points are lost, by cause, with what corrects each; and the next steps worth the most. The JSON output gains a `score` beside its `results`. The statuses and the exit code do not change |
| `--require CHECKS`, `--min-completeness PERCENT` | fail the run (exit 1) unless every slot of these checks (comma separated, or the option repeated) is in place, or this share of the gates that apply is in place (0 to 100), saying why on stderr ([the score](score.md#gates)) |
| `--compare BEFORE.json`, `--no-regression` | say what changed since the score an earlier `--format json --score` run wrote, what each gate loses first; with `--no-regression`, fail the run when any gate lost ground ([the score](score.md#since-an-earlier-score)) |
| `--html FILE` | also write the self-contained HTML report to `FILE`, whatever `--format` prints |
| `-v`, `--verbose` | in the console report, show every detail, the checks that do not apply, and each stage of the reading |
| `--explain CHECK` | explain a check: what it looks for, why it matters, what each of its slots weighs, and the tools it recognises for each language |
| `--tui` | browse the analysis in the terminal (needs textual) |
| `--color auto\|always\|never` | color the text output (needs rich); `auto` colors only on a terminal when `NO_COLOR` is unset |
| `--exclude DIR` | leave `DIR`, relative to the project, out of the validation (e.g. test fixtures); may be repeated |
| `--build` | configure and build the project in a temporary directory and ask `ctest` for its tests; a build that cannot run makes whether there are tests unknown |
| `--strict` | treat warnings as failures |
| `--auxiliary WHAT` | judge this code as auxiliary, not the product's: by role (`tooling`, `docs`, `example`, `benchmark`, `test`), by language or ecosystem (`python`, `c++`), or by directory (`scripts/`); may be repeated. Every check still judges it in full, but its failures are warnings, labelled with what named the code: `(auxiliary: tooling)`. Without it, every source outside vendored directories is the product's: a C++ project's `scripts/release.py` makes Python one of its languages, held to every check. A language written only in a few stray files outside auxiliary code is auxiliary by default, labelled `(only in a few stray files)`: at most 3 files, under 2% of the product's lines, none in a source folder (`src/`, `lib/`, `pkg/`), and declared by no build file, like a root helper script or a packaging formula. `--primary` naming the language keeps it the product's |
| `--primary WHAT` | the other way round: judge only this code as the product's, by language or ecosystem (`c++`) or by directory (`src/`), and every other language's code as auxiliary, labelled `(outside --primary c++)`; formats (YAML, JSON, CMake, …) are judged as they are; may be repeated, and not given with `--auxiliary` |
| `--max-file-size MIB` | committed files larger than this belong in Git LFS or DVC (default: 5) |
| `--local-checks SCRIPT` | without CI, read `SCRIPT` as the pipeline. By default the local checks are looked for: a `check.sh` (or `check`, `check.ps1`, `check.py`, at the root or in `scripts/`, `tools/` or `bin/`), a `check` target of make or just, a `check` script of `package.json` or `composer.json`, and pre-commit's hooks. What they run counts as CI's would; the checks only CI can satisfy (ci-present, ci-current, ci-lint, action-pinning, platform-matrix, ci-build-types) warn instead of failing, as the project is judged at an entry level |
| `--allow-official-tags` | let the actions GitHub publishes (`actions/`, `github/`) be pinned to tags |
| `--fetch-remote` | read the reusable workflows (`owner/repo/.github/workflows/x.yml@ref`) and composite actions (`owner/repo/path@ref`) of other repositories that CI uses, fetched from GitHub at the ref they are pinned to; without it they are not read, and a job that calls such a workflow is unknown. A file pinned to a full commit is cached under `$XDG_CACHE_HOME/project_validator/remote`; an action the validator already knows is never fetched; nothing is fetched offline |
| `--offline` | never ask the source-control host (GitHub, GitLab, Gitea, Bitbucket) for the repository's settings, which the report shows with what was detected, nor for its details (GitHub's metadata, activity, open security alerts, latest release and default-branch CI), which "About the project" shows (it never scores either), nor the outside services of `--ask-services`; `PROJECT_VALIDATOR_OFFLINE` set does the same. Online, the host is asked with a token from `GH_TOKEN`, `GITHUB_TOKEN` or the `gh` login (`GITLAB_TOKEN`, `GITEA_TOKEN`, `BITBUCKET_TOKEN` for the others); what the token cannot read (Dependabot and code scanning alerts need access to the repository's security alerts) is said, never guessed. The activity's window and when a pull request is stale are in `project_validator/policy/online.toml` |
| `--ask-services` | ask outside services what they say of the project, shown in "About the project" and never judged: the [OpenSSF Scorecard](https://scorecard.dev) score of the repository the origin remote names, and the latest version PyPI, crates.io and npm publish of the package each top manifest names, beside the manifest's version. Off by default (each is a call to a service the project did not choose), and never offline; the services and their addresses are in `project_validator/policy/online.toml` |
| `--allow-unknown` | judge by what could be read when an answer depends on CI configuration that could not be (a provider scanned heuristically, a matrix computed by an expression, a reusable workflow in another repository). Without it, such an answer is an `ERROR`: a gap in the validator's tooling, not a finding about the project |
| `--cmake PATH` / `--ctest PATH` | the executables used by `--build` |
| `--plugin-dir DIR` | load extra checks and CI providers from `DIR/*.py` |

Exit codes: `0` everything passed, `1` a check failed or raised an error, `2` usage error.

## JSON outputs

Every JSON output (`--format json`, `--map`, `--facts`, `--answers`, `--list --format json`, `--support-matrix
--format json`) is an object that names its format and that format's version, with what it holds under the format's
name: `{"format": "results", "version": "2", "results": [...]}`; the formats are `results`, `map`, `facts`,
`answers`, `checks` and `support-matrix`. The `results` output also holds, under `about`, what is shown about the
project without being judged: each detail's group, subject, text and data. In it, each check, place and next step has
a stable `id`, which the HTML report and the Markdown use as their anchors, and each detail gives the `file` and
`line` it is about, as the check that wrote it knew them (see [Ids and locations](architecture.md#ids-and-locations)).
