- **Policy constants in tables** ([#538](https://github.com/cpp-best-practices/project_validator/issues/538)): the
  platform-matrix minimums, action-pinning's official owners and local prefixes, and ctest's test-selecting options
  move to `policy/*.toml`; a test fails on new such constants in code unless `policy/allowed_constants.toml` names them.
