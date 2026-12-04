# C++

Learn more: [C++](https://isocpp.org/).

Recognised by `.cpp`, `.cc`, `.cxx`, `.hpp`, `.hh`, `.hxx`, `.ixx` and `.cppm` sources, and by CMake
(`CMakeLists.txt`), Meson (`meson.build`), Bazel or Autotools. A project is judged by the rules of its build system;
with none, as a CMake project. The CMake code itself is judged as [CMake](cmake.md).

Code another ecosystem's build compiles (upstream #186), such as an R package's `src/`, a gem's `ext/` (mkmf), a
SwiftPM C target, OCaml stubs or cgo, with no CMake, Meson or Bazel, belongs to that build. The C++ build checks
(`ci-build-types`, `compiler-extensions`, `out-of-source-build`, `compile-commands`, `top-level-guard`, `vcs-ignore`'s
build directory, `platform-matrix`'s compilers) skip it and name the host build. Formatting, analysis and sanitizers
still apply, and the flags checks read the host's flags: `PKG_CFLAGS`, `PKG_CXXFLAGS` and `PKG_CPPFLAGS` in `Makevars`
(and `Makevars.in`, `.win`, `.ucrt`), and the flags `extconf.rb` adds.

With Bazel (`MODULE.bazel`, `WORKSPACE` or `BUILD.bazel`), the tests are the C++ test rules in BUILD files, run by
`bazel test` or `bazel coverage`. A rule tests the language of its sources, or else of its kind (`cc_test`: C and C++;
`swift_test`: Swift); a macro with unlisted sources tests an unknown language. `--compilation_mode` is the build type
(`dbg` Debug, `opt` Release). A command gets the `.bazelrc` options for `common`, the commands it inherits, each
`--config` it names and, with `--enable_platform_specific_config`, its host OS, so `--copt=-Werror` there counts.

C++ and [C](c.md) are judged separately, each by its own flags (`CMAKE_CXX_FLAGS` and `$<COMPILE_LANGUAGE:CXX>` for
C++; flags for every language count for both). A `.h` or `.inc` header takes the language of most sources below its
nearest directory that has any. CMake's `project()` enabling C does not make a project with C++ sources a C one.

With Autotools (`configure.ac`, `Makefile.am`), read without running autoconf, automake or configure: the flags
configure.ac leaves in `CFLAGS`, `CXXFLAGS` and `CPPFLAGS` (assignments, `AX_CHECK_COMPILE_FLAG`,
`AX_APPEND_COMPILE_FLAGS`, `AX_APPEND_FLAG`, `gl_WARN_ADD`, where the compiler accepts the flag; a probe that restores
`CFLAGS` adds nothing), and those a Makefile.am sets for all targets (`AM_CFLAGS`, `AM_CXXFLAGS`, `AM_CPPFLAGS`) or one
(`jq_CFLAGS`), with variables configure.ac substitutes (`$(WARN_CFLAGS)`). A flag inside `if test "x$GCC" = xyes`, or
an Automake conditional testing that, applies to GCC-like compilers; behind any other test it is an option.

## `tests-run`

CMake: `enable_testing()` or `include(CTest)`, registered tests (`add_test`, `*_discover_tests`, ...), and CI running
`ctest` (or `cmake --build … --target test`, or `cmake --workflow`). With `--build`, the project is configured and
built, and `ctest` must list at least one test (a build that cannot run is unknown). Meson: `test()` in a `meson.build`
and CI running `meson test` (or ninja's `test` target).
An executable built from test sources (in a test directory, or named like `test_ban.cpp`, `parser_test.cc`) counts
when a custom target CI builds runs it (`add_custom_target(cpptest COMMAND $<TARGET_FILE:test_with_catch>)`) or CI runs
it from the build tree (`./build/tests/unit`). One also built from product sources runs tests only with a test option
(`./bin/luanti --run-unittests`: `policy/tests.toml`).
A module Python imports (`pybind11_add_module(example ...)`, `nanobind_add_module`) with no C++ tests of its own is
tested by the Python tests CI runs that import it (`import example`); if the module name is not read (`${target}`),
this is unknown.
Autotools: a `Makefile.am` names tests (`TESTS`, `check_PROGRAMS`) and CI runs `make check` (or `distcheck`,
`recheck`) there or in an out-of-tree build (`cd build && ../configure && make check`).

## `fuzz-testing`

libFuzzer targets (`LLVMFuzzerTestOneInput`) or AFL++ targets (`__AFL_LOOP`), run in CI by a binary given a libFuzzer
option (`./fuzz_tester -max_total_time=30`), by `afl-fuzz` (target after `--`, not a `dotnet` program or `.dll`), or
by `ctest` when an `add_test` command passes a libFuzzer option (replaying crash files does not count). `ctest`'s
`-R`/`-L` and `-E`/`-LE` are matched against test names. Heuristic: a fuzz test behind an option CI never sets
(`if(ENABLE_FUZZING)`) still counts, credited to the CMake files' unit. RapidCheck tests alone warn: they are
property-based tests.

## `coverage`

A coverage tool in CI reporting branches: gcovr with a report other than the default text one (`--xml`, `--html`,
`--json`, `--sonarqube`, `--print-summary`, `--txt-metric branch`, or in `gcovr.cfg`), lcov or genhtml with
`branch_coverage=1` (or in `.lcovrc`), `gcov -b`, or `llvm-cov report`, `export` or `show -show-branches`.
OpenCppCoverage (`--export_type cobertura:… -- ctest`, Windows) reports lines only; the tests after `--` count as run.
Path or MC/DC coverage is a bonus: gcov `--conditions` or `--prime-paths`, lcov `--mcdc-coverage`,
`llvm-cov show -show-mcdc`, or `-fcondition-coverage`, `-fpath-coverage` or `-fcoverage-mcdc` on a command line, in an
environment variable, or in CMake files a CI `cmake` reads.

## `platform-matrix`

The toolchains are compilers. A job naming none uses its runner's default (gcc on Linux, AppleClang on macOS, MSVC on
Windows), unless it only runs another ecosystem's tools.

## `ci-build-types`

Every OS/compiler combination builds Debug and Release, each with and without sanitizers.

## `sanitizers`

AddressSanitizer and UndefinedBehaviorSanitizer in some configuration: `-fsanitize=address,undefined` (MSVC
`/fsanitize=address`) in build files or a CI command line; cmake_template's `ENABLE_SANITIZER_ADDRESS` and
`ENABLE_SANITIZER_UNDEFINED_BEHAVIOR` (with or without the project's prefix) on by default or set by CI; Meson's
`b_sanitize`; or an R sanitizer image (`rocker/r-devel-san` or a project's `r-devel-<compiler>-san`: both;
`rocker/r-devel-ubsan-clang`: UBSan). One of the two warns; neither fails. ThreadSanitizer and MemorySanitizer are not
asked (they exclude the other two).

## `compiler-warnings`

`-Wall -Wextra -Wpedantic -Wshadow -Wconversion`, plus `/W4` and `/permissive-` when MSVC is in CI.

## `warnings-as-errors`

`-Werror`, `/WX` or `COMPILE_WARNING_AS_ERROR` (Meson: `werror=true`) in at least one configuration.

## `compiler-extensions`

`CMAKE_CXX_EXTENSIONS` off, or Meson `cpp_std` naming a standard such as `c++20` rather than `gnu++20`, so
`-std=c++NN` is used rather than `-std=gnu++NN`. The old name `compiler-extensions` still selects the check.

## `out-of-source-build`

A CMake file compares `CMAKE_SOURCE_DIR` (or `PROJECT_SOURCE_DIR`) with the binary directory and stops with
`message(FATAL_ERROR)` (as cmake_template's `PreventInSourceBuilds.cmake` does), or sets
`CMAKE_DISABLE_IN_SOURCE_BUILD` or `CMAKE_DISABLE_SOURCE_CHANGES`. Meson projects pass. Warns otherwise.

## `compile-commands`

`CMAKE_EXPORT_COMPILE_COMMANDS` on in CMake files, a preset or the command line
(`-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`), so clang-tidy, clangd and IDEs can read the build. Meson projects pass. Warns
otherwise.

## `top-level-guard`

Tests and developer-only settings are guarded so the project works as a subproject (FetchContent, CPM,
`add_subdirectory`): an `if()` on `PROJECT_IS_TOP_LEVEL` (or `<project>_IS_TOP_LEVEL`, or
`CMAKE_SOURCE_DIR STREQUAL PROJECT_SOURCE_DIR`), a `cmake_dependent_option` on it, or Meson's
`meson.is_subproject()`. Only the guard is checked, not what it guards. Warns otherwise.

## `hardening`

`_FORTIFY_SOURCE`, `-fstack-protector-strong`, `-fcf-protection`, `-fstack-clash-protection` and
`_GLIBCXX_ASSERTIONS` or `_LIBCPP_HARDENING_MODE` (or GCC's `-fhardened`), plus
`/sdl /guard:cf /DYNAMICBASE /CETCOMPAT` when MSVC is in CI. Warns listing what is missing.

## `mutation-testing`

Mull (`mull-runner` or `mull-cxx`, settings in `mull.yml`; building with its compiler plugin alone is not a run) or
dextool (`dextool mutate`, settings in `.dextool_mutate.toml`). Neither has a recognised changes-only mode.

## `code-formatting`

A `.clang-format` (or `_clang-format`) at or above the code, checked in CI: `clang-format --dry-run -Werror` (or
`-n --Werror`, also via `xargs`), `git clang-format --diff`, run-clang-format, `DoozyX/clang-format-lint-action`,
`jidicula/clang-format-action`, or the clang-format pre-commit hook where CI runs pre-commit. `clang-format -i` counts
only if the job then fails on a change (`git diff --exit-code`) or commits it.

Artistic Style (`.astylerc`; the job must fail on a change) and uncrustify (`uncrustify.cfg`; `--check`) count too,
but only clang-format is suggested.

## `security-scanning`

CodeQL, GitLab SAST or semgrep in CI.

## `function-limits`

lizard in CI with a length limit (`-L`, `--length`, `-T length=` or `-T nloc=`), or clang-tidy (directly or via
`CMAKE_CXX_CLANG_TIDY`) with a `.clang-tidy` enabling `readability-function-size` with a positive `LineThreshold` or
`StatementThreshold`. The limit set while nothing runs clang-tidy warns; an unreadable `.clang-tidy` is unknown.
Thresholds of 1000 or more (`StatementThreshold` defaults to 800; `policy/thresholds.toml`) count as not enforced. A
coverage threshold of 0 (`gcovr --fail-under-branch 0`, `lcov --fail-under-lines 0`) gates nothing.

## `static-analysis`

clang-tidy or cppcheck: run directly (`clang-tidy`, `run-clang-tidy`, `cppcheck`), via
`cpp-linter/cpp-linter-action`, `ZedThree/clang-tidy-review` or `deep5050/cppcheck-action`, by a CI build configured
with `CMAKE_CXX_CLANG_TIDY` / `CMAKE_CXX_CPPCHECK` (command line, CMake files, target properties or presets), or by a
custom target CI builds (`cmake --build build --target lint`). clang-tidy needs its checks chosen in a `.clang-tidy`.
`cppcheck --suppress='*'` checks nothing. The Clang Static Analyzer counts as `scan-build --status-bugs`. Plain
`scan-build` and Coverity Scan (`cov-build`, uploaded to scan.coverity.com) only report: alone, they warn for half
the credit.

## `dependency-management`

CPM, FetchContent, vcpkg (`vcpkg.json`), Conan (`conanfile.txt` / `conanfile.py`) or Meson wraps
(`subprojects/*.wrap`).

## `committed-artifacts`

Object files and libraries (`*.o`, `*.obj`, `*.a`, `*.lib`, `*.so`, `*.dylib`, `*.dll`), `*.exe`, `*.pdb`,
`CMakeCache.txt`, `CMakeFiles/`, `CMakeUserPresets.json`, and a top-level `build/`, `out/` or `builddir/`.

## `vcs-ignore`

`build/` or `out/`.
