# Bazel

Learn more: [Bazel](https://bazel.build/).

A format: `BUILD.bazel`, `MODULE.bazel`, `WORKSPACE`, `WORKSPACE.bzlmod` and `*.bzl`. A file named only `BUILD` is not
taken for Bazel's (Pants uses the name too). Test rules, compilation modes and `.bazelrc` are read for [C,
C++](cpp.md#build-systems) and Swift; here only the files' hygiene is judged.

## `code-formatting`

buildifier `-mode=check` or `-mode=diff` (`-d`), or keith/pre-commit-buildifier's `buildifier` hook. `.buildifier.json`
sets file types and warnings.

## `static-analysis`

buildifier `-lint=warn` or `-lint=fix`, or the `buildifier-lint` hook.

## Not judged

Tests, coverage and the compiled-language checks belong to the language Bazel builds.
