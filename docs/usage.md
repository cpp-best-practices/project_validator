# Usage

How to run the validator and the options most runs need; `project_validator --help` lists them all. To act on a
report, see [Fixing findings](fixing.md); what each check looks for is on [the Checks page](checks.md).

## Requirements

- Python 3.12+ (the system Python on Ubuntu 24.04 and later). From a checkout, run `python3 -m project_validator
  <path>`; nothing needs installing beyond the two packages below.
- [PyYAML](https://pyyaml.org/) 6.0+ (`python3-yaml` on Ubuntu) and
  [pathspec](https://github.com/cpburnz/python-pathspec) 0.12+ (`python3-pathspec`).
- Optional: [rich](https://github.com/Textualize/rich) 13.0+ for the console report (`project_validator[pretty]`) and
  [textual](https://github.com/Textualize/textual) for the TUI (`[tui]`; `[all]` for both). The HTML report needs
  nothing more.
- CMake and CTest, only for `--build`.

## Commands

```sh
python3 -m project_validator path/to/project                  # judge the project
python3 -m project_validator --html report.html path/to/project
python3 -m project_validator --tui path/to/project
python3 -m project_validator --explain fuzz-testing            # what a check asks, why, and the tools it knows
python3 -m project_validator --list                            # the checks
```

## What you see

- **The console report** (on a terminal, with rich): the score, what was detected (languages, units, the code in each
  role, CI), "About the project" (shown, never judged: versions, size, dependencies, licences, history, the tools CI
  runs), the results by category, where the points are lost and the next steps. `--verbose` shows every detail and the
  checks that do not apply.
- **Plain text** (CI logs, or without rich): the same detection, then one greppable `[STATUS] check: message` line per
  check.
- **The HTML report** (`--html FILE` or `--format html`): one self-contained file with all of the above, a matrix of
  checks by language, a view per language and a searchable browser of every fact read, linked to the file on GitHub.
- **The TUI** (`--tui`, with textual): the same as a tree to browse with the arrow keys.

## Options

Output:

| Option | Meaning |
| --- | --- |
| `--format text\|json\|markdown\|html` | `markdown` lays the results out as a grid of checks against ecosystems, for a CI job summary |
| `--html FILE` | also write the HTML report to `FILE` |
| `--score` | add the score ([the score](score.md)) to the plain text, Markdown and JSON outputs; the console and HTML reports always show it |
| `-v`, `--verbose` | every detail, the checks that do not apply, and each stage |
| `--color auto\|always\|never` | color the text output (needs rich) |

Choosing what is judged:

| Option | Meaning |
| --- | --- |
| `--only CHECKS`, `--skip CHECKS` | comma-separated checks to run, or not |
| `--exclude DIR` | leave `DIR` out (test fixtures, say); repeatable |
| `--auxiliary WHAT` | judge this code as auxiliary, not the product: by role (`tooling`, `docs`, `example`, `benchmark`, `test`), language (`python`) or directory (`scripts/`). It is still judged, but its failures are warnings labelled `(auxiliary: tooling)`. Repeatable |
| `--primary WHAT` | the reverse: only this language or directory is the product, every other language's code is auxiliary. Not with `--auxiliary` |
| `--local-checks SCRIPT` | without CI, read `SCRIPT` as the pipeline. By default a `check` script or task is looked for; the checks only CI can meet then warn instead of failing |

By default every source outside vendored directories is the product's: a C++ project's `scripts/release.py` makes
Python one of its languages. A language found only in a few stray files (at most 3, under 2% of the product's lines,
none in a source folder or declared by a build file) is auxiliary by default.

Gates in CI:

| Option | Meaning |
| --- | --- |
| `--strict` | treat warnings as failures |
| `--require CHECKS` | fail (exit 1) unless every slot of these checks is in place ([gates](score.md#gates)) |
| `--min-completeness PERCENT` | fail unless this share of the gates that apply is in place |
| `--compare BEFORE.json` | say what changed since an earlier `--format json --score` run ([since an earlier score](score.md#since-an-earlier-score)) |
| `--no-regression` | with `--compare`, fail when any gate lost ground |

What is read:

| Option | Meaning |
| --- | --- |
| `--allow-unknown` | judge by what could be read when an answer depends on something that could not be. Without it, such an answer is an `ERROR`: a gap in the validator, not a finding about the project |
| `--fetch-remote` | fetch and read the reusable workflows and actions of other repositories that CI uses, at their pinned ref. Files pinned to a commit are cached under `$XDG_CACHE_HOME/project_validator/remote` |
| `--offline` | never ask the source-control host or outside services (also `PROJECT_VALIDATOR_OFFLINE`). Online, the host's settings and details are shown, never scored; the token comes from `GH_TOKEN`, `GITHUB_TOKEN` or `gh` (`GITLAB_TOKEN`, `GITEA_TOKEN`, `BITBUCKET_TOKEN` for the others) |
| `--ask-services` | show what the OpenSSF Scorecard and the package registries (PyPI, crates.io, npm) say of the project; never judged |
| `--build` | configure and build the project in a temporary directory and ask `ctest` for its tests (`--cmake`, `--ctest` name the executables) |
| `--plugin-dir DIR` | load plugins from `DIR/*.py` ([Writing a plugin](plugins.md)) |

Inspecting the validator's view: `--map` (the detected structure), `--facts` (every fact read, with where it was
found), `--answers` (each question's `yes`, `no`, `unknown` or `impossible` per language and unit; see
[the architecture](architecture.md)), `--list` and `--support-matrix` (what each check recognises for each ecosystem).

Exit codes: `0` everything passed, `1` a check failed or raised an error, `2` usage error.

## JSON outputs

Every JSON output (`--format json`, `--map`, `--facts`, `--answers`, `--list --format json`, `--support-matrix
--format json`) is an envelope naming its format and version: `{"format": "results", "version": "2", "results":
[...]}`. Each format has a JSON Schema in `project_validator/schemas`. In `results`, each check, place and next step
has a stable `id` (the HTML report's and the Markdown's anchors), each detail gives the `file` and `line` it is about
(see [Ids and locations](architecture.md#ids-and-locations)), and `about` holds what is shown without being judged.
