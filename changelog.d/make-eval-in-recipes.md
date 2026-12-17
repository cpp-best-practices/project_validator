- **make's `eval` in a recipe:** `$(eval …)` in a recipe line is make's own function, which gives the shell nothing
  to run. It was read as the shell's `eval`, an unknown that hid every check its job could decide
  ([#743](https://github.com/cpp-best-practices/project_validator/issues/743)).
