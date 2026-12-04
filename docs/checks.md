# Checks

When each check passes. On the [site](https://cpp-best-practices.github.io/project_validator/docs/checks.html) this
page also says why each check matters, how it is scored and what each ecosystem accepts, with an anchor per check
(`#check-coverage`) that every report links to. To act on findings, see [Fixing findings](fixing.md).

## How code is judged

Each language is judged in each unit (build root or workspace member) whose code is written in it, wherever that code
is: a C++ project's `scripts/release.py` makes Python one of its languages. Code named with `--auxiliary` is still
judged, but its failures are warnings labelled `(auxiliary: ...)`. Vendored code is not judged. A *format* (JSON,
YAML, images, ...: see [Data](ecosystems/data.md) and [File formats](ecosystems/file_formats.md)) is judged for
hygiene only and makes no language the project's. What each check accepts per language is on [the ecosystem
pages](ecosystems/); `--support-matrix` prints the full grid.

## Every check

| Check | Passes when |
| --- | --- |
| `ci-present` | at least one live CI configuration is found; a defunct one (see `ci-current`) is no CI, and fails when it is the only one. Defunct configurations are left out of what every other check judges CI to do. Without any CI, the project's local checks are read as the pipeline (see `--local-checks`): ci-present warns, and the project is judged at an entry level. CI that runs no build, test or check step (only `echo`, `true`, `:`, checking out, setting a toolchain up (`*/setup-*` actions, caches, artifacts), looking at the runner (`ls`, `env`, `pwd`) or asking a program its version (`python --version`), or no step; `policy/placeholders.toml`'s `[ci]`) is a placeholder, and fails |
| `tests-run` | each language's tests exist in each unit (a separate test project's count for all of them) and CI runs them (`ctest-runs` is accepted as an old name). Warns when CI never runs the tests. A CTest test whose command cannot fail (`true`, `echo`, `cmake -E echo`) is no test, nor is a test whose body is empty (`#[test] fn t() {}`, `TEST(A, B) {}`, `def test_t(): pass`; each framework's declaration is in `policy/tests.toml`): a unit whose tests all have empty bodies has none |
| `fuzz-testing` | each language with a fuzzer has fuzz targets in each unit (libFuzzer, cargo-fuzz, atheris, Go fuzzing, ...) and CI runs them (ClusterFuzzLite or CIFuzz counts). Warns when CI never runs them, or only property-based tests exist |
| `coverage` | A coverage tool CI runs measures branch coverage, or the finest coverage any known tool measures for the language. The result says how far CI takes it (measured, reported, gated by a threshold) and suggests the next rung; path or MC/DC coverage is a bonus |
| `platform-matrix` | CI covers at least 2 operating systems, 2 toolchains (compilers or language versions) and 3 OS/toolchain combinations, counting only jobs that may build or test the project. SQL needs 2 database engine versions; browser JavaScript 2 browser engines its tests run in. A vmactions virtual machine counts as the system it boots |
| `ci-build-types` | every OS/toolchain combination in CI builds Debug and Release, each with and without sanitizers |
| `sanitizers` | sanitizers run in some configuration: AddressSanitizer and UndefinedBehaviorSanitizer for C and C++ (warns with only one), `cargo miri test` or `-Zsanitizer` for Rust, `go test -race` for Go |
| `compiler-warnings` | a strict warning set is enabled. Warns listing what is missing |
| `warnings-as-errors` | warnings fail the build, the lint or the tests |
| `compiler-extensions` | compiler extensions are off: `-std=c++NN` rather than `-std=gnu++NN` (C: `-std=cNN`), `-std=f2018` for Fortran. `cxx-extensions` is its old name |
| `out-of-source-build` | the build prevents in-source builds (a CMake guard comparing `CMAKE_SOURCE_DIR` with `CMAKE_BINARY_DIR`, or `CMAKE_DISABLE_IN_SOURCE_BUILD`; Meson always does). Warns otherwise |
| `compile-commands` | the build exports `compile_commands.json` for clang tooling (`CMAKE_EXPORT_COMPILE_COMMANDS`; Meson always does). Warns otherwise |
| `top-level-guard` | tests and developer-only settings are conditioned on the project being built on its own (`PROJECT_IS_TOP_LEVEL`; Meson: `meson.is_subproject()`), so it works as a subproject. Warns otherwise |
| `hardening` | binary hardening (exploit mitigations the build inserts) is enabled. Ecosystems that build no native binary are not judged. Warns listing what is missing |
| `code-formatting` | CI enforces each language's formatting in each unit: a formatter that fails on unformatted code, or one whose rewrite fails the job or is committed. Warns when the formatting is defined but not enforced |
| `function-limits` | function length is limited: lizard with a length limit, or the ecosystem's own tool. A rule the settings turn off still fails |
| `static-analysis` | CI runs a static analyzer on each language in each unit (every one a language requires: clang-tidy and cppcheck for C and C++), with its checks defined where it has no useful defaults. Warns when one is configured but not run, or runs short |
| `type-checking` | CI runs a static type checker on each dynamically typed language in each unit; strict mode is a bonus. Warns when one is configured but not run. Compiled languages are not judged |
| `mutation-testing` | CI runs a mutation testing tool on each language in each unit (mutmut, Mull, cargo-mutants, StrykerJS, PIT, ...); running it on a pull request's changes only is a bonus. Warns otherwise |
| `action-pinning` | every action, reusable workflow and `docker://` image CI uses from elsewhere is pinned to a full commit SHA or digest. Fails on a branch, a made-up SHA or no pin; warns on a tag (`--allow-official-tags` accepts tags for `actions/` and `github/`). Skipped without GitHub Actions |
| `ci-current` | every CI configuration is in use. Fails when one is certainly defunct (Travis CI on travis-ci.org badges only, or a retired build environment); a `.travis.yml` nothing settles is unknown; warns when one last changed more than two years before another provider's. Skipped without CI |
| `ci-lint` | CI (or a pre-commit hook) lints each CI provider's configuration: actionlint or zizmor for GitHub Actions, `glab ci lint` for GitLab, `circleci config validate`. Warns otherwise |
| `copy-paste-detection` | CI runs a duplicate code detector (PMD CPD, jscpd, Duplo, Simian, ...). Warns otherwise |
| `security-scanning` | CI scans each language's code in each unit for security problems: CodeQL, GitLab SAST, semgrep, or the language's security lints. Warns otherwise |
| `secret-scanning` | CI or a pre-commit hook runs a secret scanner (gitleaks, TruffleHog, detect-secrets, ...). Warns otherwise. GitHub's own secret scanning is a setting a checkout cannot show |
| `dependency-management` | dependencies come from a package manager and are locked where the ecosystem expects it, in each unit. Warns when they are not locked or third-party code is committed (`third_party/`, `vendor/`, submodules) |
| `dependency-audit` | CI checks each language's dependencies in each unit against known vulnerabilities (osv-scanner, `trivy fs`, `snyk test`, dependency-review, ...). Warns otherwise |
| `schema-validation` | CI validates each format's documents in each unit against their schemas (check-jsonschema, ajv, kubeconform, frictionless, ...). Fails otherwise |
| `schema-declared` | every schema declares its dialect and identifier (a JSON Schema's `$schema` and `$id`, an OpenAPI version, an XSD's `targetNamespace`, a `.proto`'s `syntax` and `package`, ...). Fails listing what each leaves out |
| `schema-examples` | CI checks each format's schema examples in each unit: valid ones pass and invalid ones fail, or contract tests run. Warns otherwise |
| `schema-compatibility` | CI checks each format's schemas in each unit for breaking changes (`buf breaking`, `oasdiff breaking`, `graphql-inspector diff`, ...). Warns otherwise |
| `link-check` | CI checks the links of each documentation site, and of plain Markdown docs, and fails on a broken one (lychee, `sphinx-build -b linkcheck`, markdown-link-check, ...); a scheduled run counts. Warns otherwise |
| `migration-safety` | CI checks each language's database migrations in each unit for changes unsafe on a live database (squawk, `atlas migrate lint`, `liquibase checks run`). Warns otherwise; projects without migrations are not judged |
| `data-wellformed` | every data file of a format with a parser (JSON, TOML, YAML, XML, or a plugin's) parses, configuration directories included; files over 5 MiB are not parsed. Fails listing each file with line and column; test data is only reported |
| `large-files` | no committed file is larger than 5 MiB (`--max-file-size`) unless Git LFS or DVC stores it. Warns listing the largest |
| `file-soundness` | where the project holds images, PDFs, fonts, media, archives or glTF models, CI runs a tool that checks them (ClamAV, YARA, or one that decodes the kind). Warns naming the kinds no tool checks |
| `repository-hygiene` | no Trojan Source characters or merge-conflict markers in code, paths differing only by case, names Windows can't check out, broken symlinks, or stray Git LFS pointers. Fails naming each; warns when only test code holds one |
| `security-policy` | a `SECURITY.md` (root, `.github/` or `docs/`) says how to report a vulnerability: an email, a link, or private vulnerability reporting. Warns otherwise, or when it is GitHub's unedited template |
| `license` | a license file holds a recognised license (an SPDX line, or a standard text). Warns when it is not recognised, only names its license, disagrees with a manifest, or only a manifest or the README names it. Fails with no license file and none named |
| `dependency-updates` | an updater (Dependabot, Renovate, ...) updates everything the project depends on that one can: each unit's dependencies, and the versioned actions, orbs, includes, hooks and container images CI and pre-commit reuse (`dependency_updates.toml`). Warns naming what is not updated; what no updater can update is not judged |
| `status-badges` | the README shows a CI status badge and a quality badge (Codecov, Coveralls, SonarCloud, ...). Warns with only one kind; fails with no README or no badge |
| `committed-artifacts` | no build output is committed (in a git checkout, only tracked files). Fails listing them |
| `vcs-ignore` | an ignore file (`.gitignore`, `.hgignore`, ...) ignores each ecosystem's build outputs. Warns when it misses them; one with no patterns is none |

## How CI is read

CI configuration is parsed, not scanned: GitHub Actions (with matrices), GitLab CI (local includes, `extends:`,
`!reference`), Travis CI, CircleCI (with the orbs `policy/circleci_orbs.toml` lists), Azure Pipelines, AppVeyor,
Google Cloud Build, sourcehut builds and Read the Docs. Jenkins, Buildkite, Drone, Cirrus CI, Bitbucket Pipelines and
Woodpecker are scanned heuristically. A pre-commit hook counts only where CI runs it (pre-commit.ci, `pre-commit
run`, `pre-commit/action`).

A job is judged by what it runs: its commands, the commands those run in turn (scripts, make targets, tasks), its
image, environment and actions. A step whose `if:` is false for a matrix combination does not run in it. super-linter,
MegaLinter and reviewdog count as the linters they run, on the files those linters read. A job that names no compiler
uses its runner's default (gcc on Linux, AppleClang on macOS, MSVC on Windows).

## Known limitations

- A GitLab `include:` from another project, a URL or a template is not read.
- A GitHub matrix computed by an expression (`fromJSON(...)`) cannot be expanded; its values are unknown.
- Use `--exclude` to leave out test fixtures or vendored code that would otherwise be read as the project's.
