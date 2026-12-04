# Bazel

Learn more: [Bazel](https://bazel.build/).

A format: `BUILD.bazel`, `MODULE.bazel`, `WORKSPACE`, `WORKSPACE.bzlmod` and `*.bzl`. Bazel's test rules, compilation
modes and `.bazelrc` options are read for the C, C++ and Swift profiles; here only the files' hygiene is judged. A CI
job works with them when it runs `bazel`, `bazelisk` or buildifier. A file named only `BUILD` is not taken for Bazel's
(Pants uses the name too); `.bazelrc` is not Starlark.

## `code-formatting`

buildifier with `-mode=check` or `-mode=diff` (`-d`); or with no mode or `-mode=fix`, followed by
`git diff --exit-code`. `.buildifier.json` sets file types and warnings. keith/pre-commit-buildifier's `buildifier`
hook counts where CI runs it.

## `static-analysis`

buildifier `-lint=warn` or `-lint=fix`. keith/pre-commit-buildifier's `buildifier` and `buildifier-lint` hooks lint
where CI runs them.

## Not judged

Tests, coverage and compiled-language checks belong to the language Bazel builds. Checks with no tool for Bazel files
are skipped.
