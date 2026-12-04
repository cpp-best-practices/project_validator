# Usage

`project_validator --help` lists every option; these are the ones most runs need. To act on a report: [Fixing
findings](fixing.md).

## Requirements

- Python 3.12+, [PyYAML](https://pyyaml.org/) 6.0+ and [pathspec](https://github.com/cpburnz/python-pathspec) 0.12+
  (`python3-yaml`, `python3-pathspec` on Ubuntu). A checkout then runs as `python3 -m project_validator <path>`.
- Optional: [rich](https://github.com/Textualize/rich) 13.0+ for the console report (`project_validator[pretty]`),
  [textual](https://github.com/Textualize/textual) for the TUI (`[tui]`; `[all]` for both).
- CMake and CTest, only for `--build`.

## What you see

| View | How | Shows |
| --- | --- | --- |
| Console report | on a terminal, with rich | the score, what was detected, "About the project" (shown, never judged), the results by category, where points are lost, the next steps |
| Plain text | CI logs, or without rich | the detection, then one `[STATUS] check: message` line per check |
| HTML report | `--html FILE` | one self-contained file: all of the above, a matrix of checks by language, a view per language, and a searchable browser of every fact read |
| TUI | `--tui`, with textual | the same as a tree |

## Options

`project_validator --help` describes each option. By task:

| To | Use |
| --- | --- |
| choose the output | `--format`, `--html`, `--tui`, `--score`, `--verbose`, `--color` |
| learn about the checks | `--explain CHECK`, `--list`, `--support-matrix` |
| choose what is judged | `--only`, `--skip`, `--exclude`, `--auxiliary`, `--primary`, `--local-checks`, `--max-file-size`, `--allow-official-tags` |
| gate CI | `--strict`, `--require`, `--min-completeness` ([gates](score.md#gates)); `--compare`, `--no-regression` ([since an earlier score](score.md#since-an-earlier-score)) |
| choose what is read | `--allow-unknown`, `--fetch-remote`, `--offline`, `--ask-services`, `--build`, `--plugin-dir` ([plugins](plugins.md)) |
| see the validator's own view | `--map`, `--facts`, `--answers` ([the architecture](architecture.md)) |

What `--help` leaves out:

- **Product and auxiliary code.** Every source outside vendored directories is the product's, except a language found
  only in a few stray files (at most 3, under 2% of the product's lines, none in a source folder or declared by a build
  file); `--primary` naming it keeps it the product's. `--auxiliary` code is still judged, but its failures are warnings
  labelled `(auxiliary: tooling)`.
- **Without CI**, the local checks are read as the pipeline: the script `--local-checks` names, else each of `check.sh`,
  `check`, `check.ps1` or `check.py` (at the root or in `scripts/`, `tools/` or `bin/`), a `check` target of make or
  just, a `check` script of `package.json` or `composer.json`, and pre-commit's hooks. The checks only CI can meet
  (`ci-present`, `ci-current`, `ci-lint`, `action-pinning`, `platform-matrix`, `ci-build-types`) then warn instead of
  failing.
- **Unknown answers.** An answer that depends on something unread is an `ERROR`: a gap in the validator, not a finding
  about the project. `--allow-unknown` judges by what could be read.
- **Online**, the host's settings are shown, never scored. The token comes from `GH_TOKEN`, `GITHUB_TOKEN` or `gh`
  (`GITLAB_TOKEN`, `GITEA_TOKEN`, `BITBUCKET_TOKEN`); `PROJECT_VALIDATOR_OFFLINE` is `--offline`. What the token
  cannot read (Dependabot and code scanning alerts need access to the repository's security alerts) is said, not
  guessed.
- **Other repositories' workflows and actions.** Without `--fetch-remote`, a job that calls another repository's
  reusable workflow, or only an action the validator does not know, is unknown. Files it reads at a full commit are
  cached under `$XDG_CACHE_HOME/project_validator/remote`; nothing is fetched offline.
- **Exit codes:** `0` everything passed, `1` a check failed or errored, `2` usage error.

## JSON outputs

Every JSON output (`--format json`, `--map`, `--facts`, `--answers`, and `--list` or `--support-matrix` with `--format
json`) is an envelope naming its format and version, `{"format": "results", "version": "2", "results": [...]}`, with a
JSON Schema in `project_validator/schemas`. In `results`, each check, place and next step has a stable `id`, and each
detail the `file` and `line` it is about ([Ids and locations](architecture.md#ids-and-locations)); `about` holds what is
shown without being judged.
