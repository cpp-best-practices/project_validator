- **Opt-in and environment guards** ([#589](https://github.com/cpp-best-practices/project_validator/issues/589)):
  SimpleCov behind `if ENV["COVERAGE"]` counts only where CI sets that variable, UNKNOWN where the job doesn't settle
  it; `[workspace.lints]` counts only in crates that set `lints.workspace = true`.
