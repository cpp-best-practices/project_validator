# project_validator

[![ci](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml/badge.svg)](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/cpp-best-practices/project_validator/graph/badge.svg)](https://codecov.io/gh/cpp-best-practices/project_validator)

A tool to validate a project's build, CI and tooling against best practices.

It recognises a project's languages and build systems, and judges each language by its own
ecosystem's tools: a C++ project needs branch coverage from gcovr or llvm-cov, a Python project from coverage.py, a
Rust project from cargo-llvm-cov. [docs/ecosystems](docs/ecosystems) has a page for each supported ecosystem, saying
how it is recognised and what each check accepts for it; `project_validator --list` shows which checks apply to which
ecosystems, and `--format markdown` lays a project's results out as a grid of checks against ecosystems, each
cell naming the tools that ran. The grid for project_validator itself is in the job summary of every
[CI run](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml?query=branch%3Amain).
Checks that do not apply to any of the project's languages are reported as `SKIP`. A project using several languages
is judged for each of them and gets the worst result. In a project of no recognised language, only the checks that
apply to every project run.
More ecosystems can be added with plugins (see [Adding an ecosystem](#adding-an-ecosystem)).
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
version. To run from a checkout instead, nothing needs installing: see Requirements.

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

## Usage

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

| Option | Meaning |
| --- | --- |
| `--list` | list the available checks; with `--format json`, also the ecosystems each one applies to; with `--format markdown`, as a table of check, ecosystems and description |
| `--support-matrix` | print what each check recognises for each ecosystem: the grid of every check against every ecosystem, with the tools each recognises (markdown; JSON with `--format json`). A tool several ecosystems share (CodeQL, osv-scanner, lizard) is listed once below the grid with the ecosystems it reads |
| `--map` | print the detected project structure as JSON: languages, formats (what its data files are in), build systems, the signals that recognised each ecosystem, the file suffixes no ecosystem recognises, vendored files (other projects' code and minified bundles, which add no language), the units the project is judged in (one for most projects; each package of a monorepo and each build root of a mixed-language project), and the CI providers, jobs and toolchains |
| `--facts` | print the facts found about the project as JSON, each with where it was found: the source and build files with their languages, the settings the configuration files hold (per tool), the CI jobs (one per matrix combination), the commands and actions each runs, the commands those run in turn (package scripts, Deno tasks, Composer scripts, Make targets, just recipes, pixi and mise tasks, tox environments, nox sessions, pre-commit hooks), what the coverage tools CI runs measure, and what could not be read (see [docs/architecture.md](docs/architecture.md)) |
| `--answers` | print the answers to every question about the project as JSON, per language in each unit of the project: each `yes`, `no`, `unknown` (something that could answer it was not read) or `impossible` (no known tool provides it for the language), with what shows it (the tools CI runs and the files that define them, the coverage at each granularity, the settings met, the platforms, the manifests and lockfiles, …) and what the known tools could do |
| `--only CHECKS` / `--skip CHECKS` | comma separated check names to run / not run |
| `--format text\|json\|markdown\|html` | output format; `text` is the console report on a terminal with rich, plain text otherwise; `html` prints the HTML report; `json` gives each check's result and, in `places`, its result for each ecosystem in each unit (status, message, details, the tools that ran, what `--auxiliary` named); `markdown` lays those places out as a grid of checks against ecosystems, for a CI job summary (and says so when no ecosystem was recognised) |
| `--score` | also print the tooling score ([docs/score.md](docs/score.md)) in the plain text, markdown and JSON outputs (the console and HTML reports always show it): **100% means every quality gate that applies to each part of the project is in place**, with extra credit above it for complementary tools once every gate is; how many gates are in place; where its points are lost, by cause, with what corrects each; and the next steps worth the most. The JSON output gains a `score` beside its `results`. The statuses and the exit code do not change |
| `--require CHECKS`, `--min-completeness PERCENT` | fail the run (exit 1) unless every slot of these checks (comma separated, or the option repeated) is in place, or this share of the gates that apply is in place (0 to 100), saying why on stderr ([docs/score.md](docs/score.md#gates)) |
| `--compare BEFORE.json`, `--no-regression` | say what changed since the score an earlier `--format json --score` run wrote, what each gate loses first; with `--no-regression`, fail the run when any gate lost ground ([docs/score.md](docs/score.md#since-an-earlier-score)) |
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

Every JSON output (`--format json`, `--map`, `--facts`, `--answers`, `--list --format json`, `--support-matrix
--format json`) is an object that names its format and that format's version, with what it holds under the format's
name: `{"format": "results", "version": "2", "results": [...]}`; the formats are `results`, `map`, `facts`,
`answers`, `checks` and `support-matrix`. The `results` output also holds, under `about`, what is shown about the
project without being judged: each detail's group, subject, text and data. In it, each check, place and next step has
a stable `id`, which the HTML report and the Markdown use as their anchors, and each detail names the `file` and
`line` it points at (see [Ids and locations](docs/architecture.md#ids-and-locations)).

### Stability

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

## Checks

Every language is judged in each unit (build root or workspace member) of the project whose code is written in it,
whatever directory that code is in: a C++ project's `scripts/release.py` or `docs/conf.py` makes Python one of its
languages, held to every check as the product is. The dial is `--auxiliary`: code it names (by role, `--auxiliary
tooling`; by language or ecosystem, `--auxiliary python`; or by directory, `--auxiliary scripts/`) is still judged in
full, where it is, but its failures are warnings labelled with what named the code, `(auxiliary: tooling)`; code
written only in tests is labelled `(tests only)`. Vendored code (`third_party/`, `vendor/`, minified bundles) is not
judged. A *format* (JSON, TOML, YAML, XML: see [Data](docs/ecosystems/data.md); images, archives, databases and
documents: see [File
formats](docs/ecosystems/file_formats.md)) is an ecosystem of files that are not programs, judged the same way in each
unit whose files are in it, for hygiene only; its files make no language the project's, and are read in the
configuration directories (`.github/`, `.vscode/`) too. What each check accepts for a language is on that ecosystem's
page in [docs/ecosystems](docs/ecosystems); `python -m project_validator --support-matrix` prints the grid of every
check against every ecosystem, with the tools each recognises (on the site as [the support
matrix](https://cpp-best-practices.github.io/project_validator/docs/support-matrix.html)).

| Check | Passes when |
| --- | --- |
| `ci-present` | at least one live CI configuration is found; a defunct one (see `ci-current`) is no CI, and fails when it is the only one. Defunct configurations are left out of what every other check judges CI to do. Without any CI, the project's local checks are read as the pipeline (see `--local-checks`): ci-present warns, and the project is judged at an entry level. CI that runs no build, test or check step (only `echo`, `true`, `:` and `actions/checkout`, or no step) is a placeholder, and fails |
| `tests-run` | each language's tests exist in each unit (a separate test project's count for all of them) and CI runs them (`ctest-runs` is accepted as an old name). Warns when CI never runs the tests. A CTest test whose command cannot fail (`true`, `echo`, `cmake -E echo`) is no test |
| `fuzz-testing` | each language with a fuzzer has fuzz targets in each unit (libFuzzer, cargo-fuzz, atheris, Go fuzzing, ...) and CI runs them (a ClusterFuzzLite or CIFuzz action, or a CTest registration that passes a libFuzzer option, counts). Warns when CI never runs the targets, when CI runs a fuzzer but no targets are recognised, or when only property-based tests exist |
| `coverage` | A coverage tool CI runs measures branch coverage, or the finest coverage any known tool can measure for the language when none measures branches. The result says how far CI takes it: measured, reported (a report shows the numbers; an upload to Codecov or Coveralls counts) or gated (CI fails under a threshold; a Codecov status target counts), and suggests the next rung. Path or MC/DC coverage is a bonus. A setting counts when CI runs the tool that reads it |
| `platform-matrix` | CI covers at least 2 operating systems (counting only the jobs that may build or test the project: not one that only uses `actions/checkout` or an action known to run none of its code, such as `dessant/lock-threads`), 2 toolchains (compilers, or the ecosystem's language versions) and 3 OS/toolchain combinations; for SQL, 2 database engine versions (the service containers CI runs: `postgres:16`), whatever the OS; for JavaScript that runs in the browser (a page loads one of its product sources, or its package.json names `browser` or `browserslist`, and it installs no `bin`), 2 browser engines (Chromium, Firefox, WebKit) that its browser tests run in (Playwright, Cypress, Karma, Web Test Runner, Vitest's browser mode, TestCafe), whatever the OS: each engine is an implementation of its own, as compilers are, while browser code never runs on Node. A job in one of vmactions' virtual machines (`vmactions/freebsd-vm`) counts as the system it boots (FreeBSD, OpenBSD, NetBSD, ...), not its runner's, and a job there that names no compiler builds with the system's own (clang on FreeBSD and OpenBSD, gcc on NetBSD) |
| `ci-build-types` | every OS/toolchain combination in CI builds Debug and Release, each with and without sanitizers |
| `sanitizers` | sanitizers are used in some configuration: for C and C++, AddressSanitizer and UndefinedBehaviorSanitizer (`-fsanitize=address,undefined`, MSVC's `/fsanitize=address`, cmake_template's `ENABLE_SANITIZER_*` options, Meson's `b_sanitize`), warning when only one of the two is; for Rust, `cargo miri test` or a nightly `-Zsanitizer` build; for Go, `go test -race` (the race detector; `-asan` and `-msan` count too). Fails when none is used; `ci-build-types` asks that each platform builds with and without them |
| `compiler-warnings` | a strict warning set is enabled. Warns listing what is missing |
| `warnings-as-errors` | warnings fail the build, the lint or the tests |
| `compiler-extensions` | compiler extensions to the language standard are turned off, so `-std=c++NN` (C: `-std=cNN`) is used rather than `-std=gnu++NN` (`-std=gnuNN`); for Fortran, `-std=f2018` rather than the GNU dialect. `cxx-extensions`, its old name, still selects it |
| `out-of-source-build` | the build prevents in-source builds: a CMake file compares `CMAKE_SOURCE_DIR` with `CMAKE_BINARY_DIR` (and stops with `message(FATAL_ERROR)` when they are equal), or sets `CMAKE_DISABLE_IN_SOURCE_BUILD`; Meson always builds out of source. Warns otherwise |
| `compile-commands` | the build exports `compile_commands.json`, so clang-based tooling (clang-tidy, clangd, IDEs) can read it: `CMAKE_EXPORT_COMPILE_COMMANDS` on in the CMake files, a preset or on the command line; Meson always writes it. Warns otherwise |
| `top-level-guard` | tests and developer-only settings are conditioned on the project being built on its own (`PROJECT_IS_TOP_LEVEL`, `CMAKE_SOURCE_DIR STREQUAL PROJECT_SOURCE_DIR`; Meson: `meson.is_subproject()`), so that it works as a subproject through FetchContent, CPM or `add_subdirectory`. Warns otherwise |
| `hardening` | binary hardening is enabled: exploit mitigations that the build inserts into the binary (static analysis and dependency audits are judged by `security-scanning` and `dependency-audit`). Ecosystems that build no native binary are not judged. Warns listing what is missing |
| `code-formatting` | CI enforces each language's formatting in each unit: a formatter run that fails on unformatted code, or one that rewrites it where the job fails on the change or commits it (a pre-commit hook, `git diff --exit-code`). Its style is defined (e.g. `.clang-format`) or the tool's own. Warns when the style is defined but CI does not enforce it |
| `function-limits` | function length is limited: lizard runs with a length limit (`lizard --length 30`), or one of the ecosystem's own tools limits it |
| `static-analysis` | CI runs a static analyzer on each language in each unit (and every analyzer a language requires: clang-tidy and cppcheck for C and C++), with its checks defined where it has no defaults worth running. Warns when an analyzer is configured but does not run, or runs short; fails when none runs |
| `type-checking` | CI (or a pre-commit hook CI runs) runs a static type checker on each dynamically typed language in each unit. Strict mode is a bonus; without it the result suggests it. Warns when a type checker is configured but does not run; fails when none runs. Compiled languages, whose compilers check types, are not judged |
| `mutation-testing` | CI runs a mutation testing tool on each language in each unit (mutmut, cosmic-ray, Mull, cargo-mutants, gremlins, StrykerJS, PIT, Stryker.NET, Infection, mutant, Muter); running it on a pull request's changes only is a bonus (heuristic: the mutant names are taken as the pull request's changes). Warns when a tool is configured but does not run, or when none is found |
| `action-pinning` | every action and reusable workflow CI uses from another repository, in its workflows and in the local composite actions they use, is pinned to a full commit SHA (`actions/checkout@<SHA> # v4.2.2`), and every `docker://` image to a digest. Fails when one is pinned to a branch, to a made-up commit (a SHA that repeats a pattern, `0000…`) or not at all; warns when one is pinned to a tag or an abbreviated commit (`--allow-official-tags` accepts tags for `actions/` and `github/`). Skipped without GitHub Actions |
| `ci-current` | every CI configuration is in use. Fails when one is certainly defunct (a `.travis.yml` whose README badges are only of travis-ci.org, which shut down in June 2021, or that asks for a build environment Travis CI has retired: `dist: precise`, `trusty` or `xenial`, or macOS by `os: osx` or `osx_image`); a `.travis.yml` nothing settles either way (no retired environment, no travis-ci.com badge, no history that keeps it current beside another provider) is unknown, since Travis CI no longer builds open-source projects for free; warns when one last changed more than two years before another provider's configuration, by the git history or, without it, the file dates (dates within a day of each other, a fresh checkout's, are not compared). A project's only CI is never judged by age; skipped without CI |
| `ci-lint` | CI (or a pre-commit hook) lints the configuration of each CI provider it uses: GitHub Actions with actionlint or zizmor, GitLab CI with `glab ci lint` or `gitlab-ci-local --preview`, CircleCI with `circleci config validate`. Warns otherwise; skipped without CI, or when no linter is known for the providers used |
| `copy-paste-detection` | CI runs a duplicate code detector (PMD CPD, jscpd, Duplo, Simian, CCFinderX or SonarQube); warns otherwise |
| `security-scanning` | CI scans each language's code in each unit for security problems: CodeQL, GitLab SAST or semgrep, or the language's security lints where CI runs them. DevSkim (`microsoft/DevSkim-Action`) only uploads SARIF, so it counts as advisory: a warning. Warns otherwise |
| `secret-scanning` | CI or a pre-commit hook runs a secret scanner: gitleaks, TruffleHog, detect-secrets, ggshield or Nosey Parker. Warns otherwise, and says so when a scanner is configured (`.gitleaks.toml`, `.secrets.baseline`, `.gitguardian.yaml`) but nothing runs it. GitHub's own secret scanning is a repository setting, which cannot be seen from a checkout |
| `dependency-management` | dependencies come from a package manager and are locked (where the ecosystem expects a lock), in each unit (a lockfile locks its directory and those below it). Passes with a note when no dependencies are declared. Warns when they are not locked, or when third-party code is committed (`third_party/`, `external/`, `extern/`, `vendor/` other than `go mod vendor` output, or git submodules) |
| `dependency-audit` | CI checks each language's dependencies in each unit against known vulnerabilities. osv-scanner, `trivy fs`, `snyk test`, GitLab Dependency Scanning and `actions/dependency-review-action` (and their actions) count for every ecosystem whose lockfiles they read. Warns otherwise |
| `schema-validation` | CI validates each format's documents in each unit against their schemas: check-jsonschema, ajv, the `jsonschema` CLI or jv for JSON Schema instances; kubeconform, kubeval or `helm lint --strict` for Kubernetes manifests; frictionless (or its action), goodtables or csvlint with a schema for a Data Package's tables; `graphql-inspector validate` or GraphQL Code Generator for GraphQL operations. Fails otherwise |
| `schema-declared` | every schema declares its dialect and its identifier, so that it is read as meant and can be referred to: a JSON Schema's `$schema` and `$id` (a draft older than 2019-09 warns), an OpenAPI or AsyncAPI description's version and `info.version` (Swagger 2.0 warns), an XSD's `targetNamespace` and, on each document of one of the project's XSDs, the schema's location (`xsi:schemaLocation`, or an `xml-model` instruction), a `.proto` file's `syntax` (or `edition`) and `package`, a Data Package descriptor's profile and `name`. Judged per format in each unit; a test suite's schemas are reported, not judged. Fails listing what each schema leaves out |
| `schema-examples` | CI checks the examples that come with each format's schemas in each unit: valid ones that must pass and invalid ones that must fail (`ajv test --valid`, `--invalid`), a validator run on an `examples` directory (check-jsonschema, jv, xmllint, jing), a linter whose rules validate a description's examples (spectral, redocly, vacuum), or contract tests (schemathesis, dredd). Warns otherwise |
| `schema-compatibility` | CI checks each format's schemas in each unit for breaking changes against the main branch or a registry: `buf breaking` (or `bufbuild/buf-action`), `oasdiff breaking` (or `oasdiff/oasdiff-action/breaking`), `openapi-diff --fail-on-incompatible`, json-schema-diff, `graphql-inspector diff` (or `graphql-hive/graphql-inspector`), `rover graph check`. Warns otherwise |
| `link-check` | CI checks each documentation site's links in each unit, and plain Markdown documentation's (a root `docs/` of Markdown no generator renders), and fails on a broken one: lychee (or `lycheeverse/lychee-action`), `sphinx-build -b linkcheck`, markdown-link-check (or its action), mdbook-linkcheck (`[output.linkcheck]` in `book.toml`), MkDocs' htmlproofer plugin, linkinator, muffet, htmltest, HTMLProofer or LinkChecker. A scheduled run counts, since links rot without a change to the repository. Warns otherwise |
| `migration-safety` | CI checks each language's database migrations in each unit for changes that are unsafe to apply to a live database (a lock held on a busy table, a column dropped): squawk (or `sbdchd/squawk-action` with `fail-on-violations: true`), `atlas migrate lint` (or `ariga/atlas-action/migrate/lint`), `liquibase checks run`. Warns otherwise; a project without migrations (Flyway-named files, or `.sql` under `migrations/`, `db/migrate/`, `db/migrations/`) is not judged |
| `data-wellformed` | every data file of a format with a parser (JSON, TOML, YAML and XML are built in; a plugin's format adds its own) parses, judged per format in each unit, the configuration in `.github/`, `.gitlab/`, `.circleci/`, `.buildkite/`, `.devcontainer/` and `.vscode/` included. JSON that tools read with comments (`*.jsonc`, `tsconfig*.json`, `jsconfig.json`, `devcontainer.json`, `.vscode/*.json`) may have comments and trailing commas; YAML tags of any tool (GitLab's `!reference`) are accepted; XML external entities are never read. Files over 5 MiB are not parsed. Fails listing each file that does not parse, with the line and column. Data files under test directories (`tests/`, `spec/`, `fixtures/`, …) are read but only reported, not judged: a parser's test data is malformed on purpose |
| `large-files` | no committed file is larger than 5 MiB (`--max-file-size`) unless Git LFS stores it (`filter=lfs` in a `.gitattributes`) or DVC tracks it (a `.dvc` file beside it). In a git checkout only the files git tracks are judged. Warns listing the largest files |
| `file-soundness` | where the project holds images, PDFs, fonts, audio or video, archives or glTF models, CI (or a pre-commit hook) runs a tool that checks them: ClamAV or YARA for every kind, or one that decodes the kind (ImageMagick's `identify -regard-warnings`, pngcheck, jpeginfo, `qpdf --check`, veraPDF, fontbakery, ffprobe, gltf_validator). Warns naming the kinds no tool checks; skips without such files |
| `repository-hygiene` | no Trojan Source characters (bidirectional embeddings, overrides and isolates) or merge-conflict markers in source code (prose and data, such as translations and a guide to merging, may hold them), paths that differ only by case, names Windows can't check out (`aux.h`, `a:b`, a trailing dot), broken symbolic links, or Git LFS pointers committed where no `.gitattributes` stores the file in LFS. Fails naming each; where only test code holds one (a fixture kept on purpose), warns |
| `security-policy` | a `SECURITY.md` (or `.rst`, `.txt`, ...) at the root, in `.github/` or in `docs/` says how to report a vulnerability: an email address (also written out, `security [at] example [dot] com` or `security at example dot com`), a link, or the forge's private vulnerability reporting. Warns otherwise, and when the policy is GitHub's template, with a section left as GitHub wrote it (its instructions on reporting, or its sample versions 5.1.x, 5.0.x, 4.0.x, < 4.0) |
| `license` | a license file (`LICENSE`, `LICENSE.md`, `LICENSE-MIT`, `COPYING`, `UNLICENSE`, ... or REUSE's `LICENSES/` directory) holds a recognised license: an `SPDX-License-Identifier` line, or the standard text of AGPL, LGPL, GPL, Apache-2.0, MPL-2.0, EPL-2.0, BSL-1.0, Unlicense, CC0-1.0, MIT, BSD, ISC, 0BSD or Zlib. Warns when the license is not recognised, when a license file only names its license (an SPDX line or `MIT`, without the text no other license file holds), or when a manifest declares another one. Fails without a license file |
| `dependency-updates` | Dependabot, Renovate or Scala Steward is configured; warns otherwise. A Dependabot file with no `updates` entries updates nothing, and counts as none |
| `status-badges` | the README (at the root, in `.github/` or in `docs/`) shows a CI status badge of any supported CI provider (GitHub Actions `badge.svg`, GitLab pipeline, CircleCI, ... or their shields.io badges) and a quality badge (Codecov, Coveralls, SonarCloud, Codacy, Code Climate, DeepSource, Coverity Scan, OpenSSF Scorecard or Best Practices). Warns when only one kind is shown; fails when there is no README or no badge |
| `committed-artifacts` | no build output is committed. In a git checkout only the files git tracks are judged; `--exclude` keeps fixtures out. Fails listing the outputs |
| `vcs-ignore` | a `.gitignore`, `.hgignore`, `.bzrignore` or `.fossil-settings/ignore-glob` ignores the build outputs of each ecosystem in the project. Warns when an ignore file misses them; one with no patterns (only comments and blank lines) is none |

CI detection is pluggable too. These configurations are parsed as YAML:

- GitHub Actions workflows, including `strategy.matrix` with `include`/`exclude`;
- GitLab CI pipelines, including `parallel: matrix:`, local `include:` files, `extends:` and `!reference`;
- `.travis.yml`: its build matrix, with `jobs.include`, `exclude` and `allow_failures`. A job left to its language's
  default script is unknown;
- `.circleci/config.yml`: the jobs its workflows run, `matrix: parameters:`, and the config's `commands:` and
  executors. An inline orb is read, and so is an orb of the registry that `policy/circleci_orbs.toml` lists
  (executors such as `python/default` and `win/default`, setup and upload commands); another orb's parts are unknown;
- Azure Pipelines (`azure-pipelines.yml`, `.azure-pipelines/azure-pipelines.yml`, `.vsts-ci.yml`, or, when none of
  those, a YAML file elsewhere that is clearly a pipeline): stages, jobs, matrix legs, `$(variables)` and the common
  tasks. Templates are unknown;
- AppVeyor: its image, platform, configuration and environment matrix, `for:` sections and `%VARIABLES%`;
- Google Cloud Build (`cloudbuild.yaml`, and `*.cloudbuild.yaml` at the top or in `build/`): each step's command
  in its builder's image;
- sourcehut builds (`.build.yml`, `.builds/*.yml`): each manifest a job on its `image`, with the `packages` it
  installs, its `environment`, and each of its `tasks` a script that starts where its `sources` are cloned;
- Read the Docs (`.readthedocs.yaml`): the documentation build it runs, which builds nothing of the project's.

A job is judged by what it runs: its commands (and the commands those run in turn), its image, environment and actions.
A GitHub step or job whose `if:` is false for a matrix combination does not run in it (`runner.os`, `matrix.*`, `env.*`
and `contains`/`startsWith`/`endsWith` are evaluated; conditions on anything else are kept), and expressions whose
values are known are evaluated the way GitHub evaluates them before a step runs. Each build system reads the build types
from its own commands (`-DCMAKE_BUILD_TYPE`, `--config`, `ctest -C`, `meson setup --buildtype`, `cargo --release`,
`swift build -c`, `xcodebuild -configuration`). Jenkins, Buildkite, Drone, Cirrus CI, Bitbucket Pipelines and Woodpecker
are detected and scanned heuristically. pre-commit.ci is the CI of a `.pre-commit-config.yaml` with a `ci:` section: it
runs the hooks (but `ci.skip`), and builds nothing, so it is no platform or build configuration. A pre-commit hook
counts only where CI runs it (pre-commit.ci, `pre-commit run` or `pre-commit/action`). super-linter
(`super-linter/super-linter`, `github/super-linter`, or its Docker image) runs the linters its `VALIDATE_<LINTER>`
environment switches leave on (every one when none is set; only those set true when any is; every one but those set
false otherwise), each counted as that tool's own run would be; with `DISABLE_ERRORS=true` it only reports. MegaLinter
(`oxsecurity/megalinter` and its flavors, its Docker images, or `mega-linter-runner`) runs the linters its flavor holds
and its `.mega-linter.yml` and environment (`ENABLE`, `ENABLE_LINTERS`, `DISABLE`, `DISABLE_LINTERS`) leave on, as
`policy/megalinter.toml` lists them; a linter whose errors it disables (`DISABLE_ERRORS`, a formatter's by default)
only reports. A job that
names no compiler is counted with its runner's default compiler (gcc on Linux, AppleClang on macOS, MSVC on Windows).

Known limitations:

- A GitLab `include:` from another project, a URL or a template is not read.
- A GitHub matrix computed by an expression (`fromJSON(...)`) cannot be expanded; those jobs run with their matrix
  values unknown.
- Evidence is found by scanning text, so every file under the project is considered;
  use `--exclude` to leave out test fixtures or vendored code.
- A CI job that names no compiler counts as a C or C++ build with its runner's default compiler,
  unless it only runs another ecosystem's tools (e.g. pytest, but no CMake, Meson or compiler).

## Writing a Plugin

Any module-level `Check`, `CiProvider` or `Ecosystem` in a file passed with `--plugin-dir` is picked up, and so is
any component: a `Tool` (a formatter, a coverage tool), a `SettingsReader`, a `CommandExpander` or an `Action`
(see [docs/architecture.md](docs/architecture.md)):

```python
from project_validator.ci import CiProvider
from project_validator.core import Context, Result, check

EXAMPLE_CI = CiProvider(name="Example CI", files=("example-ci.yml",))


@check(name="has-readme", description="The project has a README")
def has_readme(context: Context) -> Result:
    if context.project.exists("README.md"):
        return Result.passed("README.md found")
    return Result.failed("no README.md")
```

### Adding an ecosystem

Everything the validator knows about a language lives in its profile under `project_validator/ecosystems/`:
how it is recognised (build systems, source suffixes, how CI names its toolchain versions), the tools it uses
(formatters and coverage tools, which say how CI runs them), the settings its practices ask for, and what varies
between its CI jobs (compilers, toolchain versions). The checks are generic: each one judges every language some
component handles, and does not apply to the others. A plugin can add an ecosystem and its components the same way,
without changing the validator.

A built-in profile is found by its module or package, `project_validator/ecosystems/<name>.py` or `<name>/`; it comes
with its own `tests/layouts/<name>.py`, fixtures `tests/fixtures/well_configured_<name>` and
`tests/fixtures/bare_<name>`, and page `docs/ecosystems/<name>.md`, and no shared list names it.
`python -m project_validator.scaffold <name> <Label> <suffix>...` writes them: a package recognising the language by
its suffixes and its CI toolchain (guessed from the name, to be checked), with a module each for its tools and its
practices, and the fixtures' files that are not about the language; what is left is the language's own knowledge.

An ecosystem is a language (`kind="language"`, the default) or a format (`kind="format"`): a kind of file that is not
a program (JSON, YAML, a Dockerfile), with no toolchain, tests or coverage, whose files are judged for hygiene. A
format's `languages` are its format names, the key every tool and check uses, so a tool that handles `"YAML"` applies
its check to the format; a format profile defines a `Parser` (`project_validator.facts.wellformed`) for each of its
formats, and `data-wellformed` judges their files. The built-in `data` profile is one.

A project is recognised as an ecosystem by any of:

- `BuildSystem.files`: exact names (`build.zig`), file name patterns (`*.csproj`) or directory patterns
  ending in `/` (`*.xcodeproj/`), matched anywhere in the project;
- `source_suffixes`: suffixes only this ecosystem uses;
- `source_names`: file names, or name patterns, of sources with no telling suffix (`Dockerfile`, `Dockerfile.*`);
- `detect`: a probe that reads the project (e.g. `project.read_head(path)`) and returns the languages, or formats,
  it found, for ecosystems that file names cannot show (a Kubernetes manifest is YAML with `apiVersion` and `kind`);
- `ambiguous_suffixes`: suffixes other ecosystems may share (`.h`, `.pl`), counted only once the ecosystem
  was recognised another way. A suffix mapped to `None` is accounted for without adding a language.

Registering an ecosystem that claims another one's build file, source suffix or source name is an error.
`--map` lists the suffixes no ecosystem recognises, so the gaps are visible.

```python
from project_validator.ecosystems.model import BuildSystem, Ecosystem, toolchain_patterns
from project_validator.facts.axes import versions_axis
from project_validator.facts.formatting import Enforcement, flagged, format_tool
from project_validator.facts.tools import defined_by

CRYSTAL = Ecosystem(
    label="Crystal",
    languages=frozenset({"Crystal"}),
    build_systems=(BuildSystem(name="Shards", files=("shard.yml",), languages=frozenset({"Crystal"})),),
    source_suffixes={".cr": "Crystal"},
    # How CI names the toolchain: `crystal: 1.14.0` to crystal-lang/install-crystal, or `crystal spec` without one.
    toolchain=toolchain_patterns(
        "Crystal",
        version=r"(\d+\.\d+(?:\.\d+)?|latest|nightly)",
        inputs=("crystal",),
        programs=(("crystal", "spec"), ("crystal", "build"), ("crystal", "run"), "shards"),
        setup=("crystal",),
    ),
)
# platform-matrix: OS x Crystal version.
CRYSTAL_VERSIONS = versions_axis("Crystal version", "Crystal", frozenset({"Crystal"}))
# code-formatting: the formatter has one style; `crystal tool format --check` fails on unformatted files, without
# `--check` it rewrites them.
CRYSTAL_FORMAT = format_tool(
    name="crystal tool format",
    languages=frozenset({"Crystal"}),
    can={Enforcement.CHECK: "crystal tool format --check", Enforcement.APPLY: "crystal tool format"},
    formats=flagged(("crystal", "tool", "format"), checks=("--check",)),
    style=defined_by(),
)
```

`--list --format json` shows which ecosystems each check applies to, including those added by plugins.

## Development

[docs/architecture.md](docs/architecture.md) describes how the validator is put together;
[docs/history.md](docs/history.md) what each step of its rearchitecture changed.

```sh
python3 -W error -m unittest
```

CI runs the same tests with pytest, on every core and in a random order (`pip install --require-hashes -r
.github/requirements/test.txt`, then `python -m pytest -n auto -p randomly`). Each test starts from the state
collection left (`tests/conftest.py` clears the package's caches and puts back the conditions diagram), and a test
that still depends on what ran before it fails in some orders. The run's header names its order (`Using
--randomly-seed=<n>`): `--randomly-seed=<n>` repeats it, `--randomly-seed=last` repeats the previous run's, and `-p
no:randomly` runs the tests in the order they are written.
A test bounds the work it guards by counting it (`tests.support.calls`), never by timing it.

The project validates itself; CI runs the same command:

```sh
python3 -m project_validator --strict --exclude tests/fixtures .
```

CI also appends `--format markdown` output to the job summary, a grid of every check against the ecosystems in the
project: open the latest [CI run on
main](https://github.com/cpp-best-practices/project_validator/actions/workflows/ci.yml?query=branch%3Amain) to see it.

Each quality gate is its own CI job, so a pull request shows which one failed.
To run them locally:

| CI job | Command |
| --- | --- |
| `lint` | `ruff check .`; on a pull request, `python -m tests.changelog check origin/main` too: a change to `project_validator/` adds a [changelog fragment](changelog.d/README.md), unless the pull request is labelled `no-changelog` |
| `formatting` | `ruff format --check --diff .` |
| `typing` | `mypy` |
| `copy-paste-detection` | `npx --yes jscpd@4.3.0` (settings in `.jscpd.json`) |
| `function-limits` | `lizard --length 30 --warnings_only project_validator tests` |
| `mutation testing` | `mapfile -t p < <(python tests/changed_mutants.py origin/main...HEAD) && mutmut run "${p[@]}"`: the mutants of the functions a pull request changes (settings in `[tool.mutmut]`; with no patterns, `mutmut run` would mutate everything); `mutmut results` lists survivors. mutmut copies the tree into `mutants/`, which the self-referential tests need to be a git repository: `git -C mutants init && git -C mutants add -A` after a first run. CI caches the verdicts between runs (`python tests/mutation_cache.py save\|restore DIR`, which keeps a verdict only while its function and the tests covering it are unchanged), and a push to `main` collects the map of tests to functions a new pull request starts from. A weekly run (`mutation-full.yml`) mutates the whole package in eight shards (`python tests/changed_mutants.py --shard 3/8`), each continuing from its own cache, and lists the survivors that are new. Under `pytest -x`, as mutmut runs it, a test stops at its first failing subtest (`tests/conftest.py`) |
| `javascript` | `npm ci`, then `npm run format`, `npm run lint`, `npm run typecheck` and `npm test`: the JavaScript of the browser page (`web/`) and of the HTML report (`project_validator/views/assets`), with the tools `package.json` pins (prettier, ESLint with eslint-plugin-security and warnings failing it, tsc checking the scripts from their JSDoc, `node --test` in jsdom under c8, failing below every line and branch covered). The report tests render reports with the package of this checkout (`$PYTHON`, else `python3`) |
| `browsers` | `npx playwright install chromium firefox webkit && npm run test:browsers`: the page and the report in each browser engine (Playwright), Pyodide and GitHub stood in for |
| `stryker` | `npm run mutate`: the JavaScript's mutants (StrykerJS, `stryker.config.json`), incremental from `reports/stryker-incremental.json`, which CI caches between runs |
| `fuzzing (repository input)` | `npm run fuzz`: what the page makes of a visitor's repository input (Jazzer.js) |
| `npm audit` | `npm audit`: the JavaScript tools `package-lock.json` pins (none ships) |
| `pages` | `python tests/build_site.py _site` (needs `Markdown`): the documentation site, written to `_site/`; CI publishes it to GitHub Pages from `main` and only builds it on a pull request that changes the builder or its workflow |
| `corpus` | `python -m corpus record out/head` then `python -m corpus diff out/base out/head`: the [project corpus](corpus/README.md), real repositories pinned to a commit, validated and compared between two versions of the validator (CI compares a pull request with its base branch); about 9 GB of shallow checkouts, cached in `~/.cache/project_validator/corpus` |
| `fuzzing` | `python tests/fuzz/fuzz_<parser>.py fuzz-corpus tests/fuzz/corpus/<parser> -max_total_time=60` for each of the six parsers (atheris), in its own workflow (`fuzzing.yml`, ten minutes a target weekly). Each target's corpus is cached between runs under a key of the target and the modules it imports (`python tests/fuzz/fingerprint.py <parser>`), and pruned with `-merge=1` before it is saved; the committed seeds are always read. The unit tests replay the seeds and the crash inputs of fixed crashes ([`tests/fuzz/crashes/`](tests/fuzz/crashes/README.md)) on every OS. Locally, write new corpus entries to a temp directory first: `python tests/fuzz/fuzz_<parser>.py "$(mktemp -d)" tests/fuzz/corpus/<parser> -max_total_time=60` |

Branch coverage is measured with [coverage.py](https://coverage.readthedocs.io/)
(configured in `pyproject.toml`, which fails the report below 95%):

```sh
python3 -m pip install "coverage>=7.10"
coverage run --branch -m unittest
coverage report
```

CI uploads the coverage report to [Codecov](https://codecov.io/gh/cpp-best-practices/project_validator)
and fails if branch coverage drops below the threshold.

### Releasing

1. Set the new version in `project_validator/__init__.py` (`__version__`, the one source of the version).
2. Run `python -m tests.changelog assemble <version>`: it appends the bullets of the
   [changelog fragments](changelog.d/README.md) to the version's section of [CHANGELOG.md](CHANGELOG.md)
   (`## <version>`), in the order of their file names, making the section if there is none, and deletes the
   fragments. Review the section, and merge it with the version.
3. Push the tag `v<version>`. The release workflow (`.github/workflows/release.yml`) checks that the tag, the version
   and the changelog agree (and that no fragment is left in `changelog.d/`), builds the sdist and the wheel, installs
   the wheel in a clean environment and runs it, publishes to PyPI with trusted publishing (its `pypi` environment can
   require approval), and makes the GitHub release with the changelog section as its notes.

## Dependency Policy

The validator is meant to run anywhere a project can be built,
with as little setup as possible. To keep it that way:

- **The standard library comes first.** If something can reasonably be
  done with the Python standard library, do it that way.
- **External dependencies are allowed, but must be carefully weighed.**
  A PR that adds one must explain:
  - what problem it solves that the standard library can't reasonably solve
  - how mature it is, how well it's maintained, and its license
  - its transitive dependencies (fewer is better; pure-Python is preferred)
  - whether it can be **optional**, with the validator degrading gracefully
    (and saying so in its output) when it's missing
- **Required dependencies** are listed in `pyproject.toml` with a lower bound
  and justified in this section. **Optional dependencies** go in an
  `[project.optional-dependencies]` extra.
- Plugins (checks) must not add dependencies that the rest of the validator
  doesn't already have.
- **The JavaScript tools are for development only.** `package.json` pins the tools that check the browser page's
  and the report's scripts; nothing of npm ships in the package or the page.

### Current Dependencies

| Dependency | Kind | Why |
| --- | --- | --- |
| [PyYAML](https://pyyaml.org/) `>=6.0` | required | The standard library has no YAML parser, and CI configuration is YAML. PyYAML is mature, MIT licensed, has no dependencies, and is packaged by every major distro (`python3-yaml` on Ubuntu). It is required rather than optional because scanning CI files as text cannot tell which compiler runs on which OS, nor apply a matrix's `include`/`exclude`, so it over-counts platform combinations and can pass `platform-matrix` for a project that should fail. Without PyYAML the validator exits with an error that says how to install it. |
| [pathspec](https://github.com/cpburnz/python-pathspec) `>=0.12` | required | Matches `.gitignore` entries as git does (`vcs-ignore` asks whether an entry ignores each build output). git's rules (wildmatch, `**` matching zero or more directories, character classes such as `[!a]`, anchoring, directory-only entries) are subtle: a hand-written matcher got eight of them wrong. pathspec is the de facto Python implementation (black, yamllint and others use it), MPL-2.0 licensed (file-level copyleft, compatible with depending on it), pure Python with no dependencies, actively maintained, and packaged by every major distro (`python3-pathspec` on Ubuntu 24.04 is 0.12). It is required rather than optional because a wrong answer here passes or fails `vcs-ignore` wrongly, and a fallback would keep the hand-written matcher and its bugs. Without pathspec the validator exits with an error that says how to install it. |
| [rich](https://github.com/Textualize/rich) `>=13.0` | optional (`pretty`, `tui` and `all` extras) | The console report: colour, tables, progress while the project is read. MIT licensed and widely used. Without it the validator prints plain text and says so. |
| [textual](https://github.com/Textualize/textual) `>=1.0` | optional (`tui` and `all` extras) | The TUI (`--tui`), built on rich by its authors. MIT licensed. Without it `--tui` says how to install it. |
| [coverage.py](https://coverage.readthedocs.io/) `>=7.10` | development only (`coverage` extra) | Measures the branch coverage of the test suite; the standard library's `trace` module does not measure branches. coverage.py is the de facto Python coverage tool, Apache 2.0 licensed and has no required dependencies. The validator itself never imports it. |
| [ruff](https://docs.astral.sh/ruff/), [mypy](https://mypy-lang.org/), [lizard](https://github.com/terryyin/lizard), [jscpd](https://github.com/kucherenko/jscpd), [mutmut](https://mutmut.readthedocs.io/), [pytest](https://docs.pytest.org/) (with [pytest-timeout](https://github.com/pytest-dev/pytest-timeout), which fails a test past ten minutes), [atheris](https://github.com/google/atheris) | CI only | The lint, typing, function-limits and copy-paste-detection quality gates, the mutation-testing gate (mutmut needs pytest to run the suite) and atheris, the fuzz-testing gate. They are installed by their CI jobs and are never imported by the validator. |

PyYAML and pathspec are the only required dependencies.

The tools CI installs are locked with hashes: each `.github/requirements/<job>.in` names a job's tools,
and `<job>.txt` pins them and everything they depend on, by version and hash. CI installs them with
`--require-hashes`, so a tampered package fails the install. Dependabot updates both files; to change
a tool by hand, edit its `.in` file and recompile the lock with pip-tools:

```sh
cd .github/requirements
pip-compile --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url --output-file=<job>.txt <job>.in
```
