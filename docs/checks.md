# Checks

What each check looks for and when it passes. On the
[site](https://cpp-best-practices.github.io/project_validator/docs/checks.html) this page also says why each check
matters, how it is scored and what each ecosystem accepts for it, with an anchor per check (`#check-coverage`): every
report links each check's name here. To act on a report's findings, see [Fixing findings](fixing.md).

## How code is judged

Every language is judged in each unit (build root or workspace member) of the project whose code is written in it,
whatever directory that code is in: a C++ project's `scripts/release.py` or `docs/conf.py` makes Python one of its
languages, held to every check as the product is. The dial is `--auxiliary`: code it names (by role, `--auxiliary
tooling`; by language or ecosystem, `--auxiliary python`; or by directory, `--auxiliary scripts/`) is still judged in
full, where it is, but its failures are warnings labelled with what named the code, `(auxiliary: tooling)`; code
written only in tests is labelled `(tests only)`. Vendored code (`third_party/`, `vendor/`, minified bundles) is not
judged. A *format* (JSON, TOML, YAML, XML: see [Data](ecosystems/data.md); images, archives, databases and
documents: see [File
formats](ecosystems/file_formats.md)) is an ecosystem of files that are not programs, judged the same way in each
unit whose files are in it, for hygiene only; its files make no language the project's, and are read in the
configuration directories (`.github/`, `.vscode/`) too. What each check accepts for a language is on that ecosystem's
page in [the ecosystem pages](ecosystems/); `python -m project_validator --support-matrix` prints the grid of every
check against every ecosystem, with the tools each recognises (on the site as [the support
matrix](https://cpp-best-practices.github.io/project_validator/docs/support-matrix.html)).

## Every check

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

## How CI is read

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

## Known limitations

- A GitLab `include:` from another project, a URL or a template is not read.
- A GitHub matrix computed by an expression (`fromJSON(...)`) cannot be expanded; those jobs run with their matrix
  values unknown.
- Evidence is found by scanning text, so every file under the project is considered;
  use `--exclude` to leave out test fixtures or vendored code.
- A CI job that names no compiler counts as a C or C++ build with its runner's default compiler,
  unless it only runs another ecosystem's tools (e.g. pytest, but no CMake, Meson or compiler).
