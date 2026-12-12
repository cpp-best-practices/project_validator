- **Analyzer settings count where the build applies them**: `static-analysis` follows the build's scoping too. A
  package's `[lints.clippy]` configures that package only (the root's no longer configures `fuzz/`), CMake's
  `CMAKE_CXX_CLANG_TIDY` or `CXX_CLANG_TIDY` on a target runs clang-tidy on the targets it reaches, and an analyzer
  package counts in a unit when every .NET project there references it.
