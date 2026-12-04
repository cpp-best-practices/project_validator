# CMake

Learn more: [CMake](https://cmake.org/).

A format: `CMakeLists.txt` and `*.cmake`. CMake's flags, targets, presets and build types are read for the C and C++
profiles; here only the CMake code's hygiene is judged. A CI job works with it when it runs `cmake`, `ctest`, gersemi,
cmake-format, cmake-lint or cmakelint.

## `code-formatting`

gersemi (`--check` or `--diff`, or `-i` followed by `git diff --exit-code`; settings in `.gersemirc`), or cmake-format
(`--check`, or `-i`; settings in `.cmake-format.yaml`, `.cmake-format`, `.json` or `.py`). Their pre-commit hooks
count where CI runs them.

## `static-analysis`

cmake-lint (cmakelang, configured like cmake-format) or cmakelint (`.cmakelintrc`).

## `warnings-as-errors`

CMake's developer warnings fail CI: the configuring `cmake` has `-Werror=dev`, or the CI configure preset has
`"errors": {"dev": true}` in `CMakePresets.json`.

## Not judged

Tests, coverage and compiled-language checks belong to the language CMake builds. Checks with no CMake tool are
skipped.
