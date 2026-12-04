# Fortran

Learn more: [Fortran](https://fortran-lang.org/).

Recognised by Fortran sources: fixed form (`.f`, `.for`, `.ftn`, `.f77`), free form (`.f90`, `.f95`, `.f03`, `.f08`,
`.f18`), preprocessed (`.F`, `.F90` and the like, `.fpp`, fypp `.fypp`), and pFUnit `.pf` files in a Fortran project.
Built with fpm (`fpm.toml`), CMake (`project()` or `enable_language()` enabling Fortran) or Meson (`project()` declaring
`'fortran'`).

Shared with C and C++: CMake and Meson facts (`add_compile_options` applies to Fortran;
`$<$<COMPILE_LANGUAGE:CXX>:…>` and `CMAKE_CXX_FLAGS` do not), ctest and `meson test`, gcov and its reports, lizard.

## `tests-run`

ctest, `meson test`, or `fpm test` (Fortran test programs and modules in `test/` or `tests/`, and pFUnit tests).

## `coverage`

gcov, gcovr or lcov.

## `platform-matrix`

The toolchains are compilers: gfortran (GCC), Intel's ifx and ifort, and LLVM's flang. A job counts when it builds
Fortran (gfortran, ifx, fpm, `fortran-lang/setup-fortran`) or uses the build tools shared with C and C++.
`fortran-lang/setup-fortran`'s `compiler: intel` means Intel's compilers.

## `ci-build-types`

fpm builds its `--profile` (debug by default).

## `compiler-warnings`

Per compiler CI builds with: gfortran `-Wall -Wextra -Wpedantic -Wimplicit-interface` (`-Wall` includes
`-Wconversion`); flang `-pedantic`; ifx and ifort `-warn all`. On a CI command line, in the CMake or Meson files for
that compiler, or from fpm's debug profile (`-Wall -Wextra -Wimplicit-interface`), unless an fpm command gives its own
`--flag` (or `FPM_FFLAGS`) without `--profile`.

## `warnings-as-errors`

`-Werror` (gfortran, flang) or `-warn errors` (ifx, ifort), on a command line, in the build files, or through CMake's
`COMPILE_WARNING_AS_ERROR` or Meson's `werror`.

## `hardening`

`-fstack-protector-strong`, `-fcf-protection` and `-fstack-clash-protection` (or GCC 14's `-fhardened`); ifx takes
the first two. A project with no Fortran `program` outside its tests is a library and skipped.

## `compiler-extensions`

A standard instead of the compiler's dialect: `-std=f2018` (or another, gfortran and flang), `-stand f18` (ifx,
ifort), or Meson's `fortran_std`.

## `code-formatting`

fprettify checking (`--diff` or `--stdout`); settings in `.fprettify.rc`.

## `static-analysis`

fortitude (`fortitude check`).

## `function-limits`

lizard.

## `dependency-management`

fpm's `[dependencies]` and `[dev-dependencies]` in `fpm.toml`, CMake's CPM and FetchContent, Meson's wraps. None has a
lockfile: pin fpm dependencies by `tag` or `rev`.

## `dependency-audit`

Skipped: no vulnerability database covers fpm's git dependencies.

## `security-scanning`

Skipped: no known scanner analyses Fortran (CodeQL, GitLab SAST and semgrep do not).

## `committed-artifacts`

Object files, libraries, executables, module files (`*.mod`, `*.smod`) and a top-level `build/`.

## `vcs-ignore`

`build/`, and `*.mod` or `*.smod`.
