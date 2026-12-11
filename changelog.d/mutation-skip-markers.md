- **Mutation skip markers**: mutmut's `# pragma: no mutate`, Stryker's `// Stryker disable`, cargo-mutants'
  `#[mutants::skip]`, `exclude_re` and `exclude_globs`, and PIT's `excludedMethods` and `excludedClasses` are
  suppressions: they weaken the tool, and a marker without a reason fails `mutation-testing`.
