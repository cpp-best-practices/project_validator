- **autofix.ci lands a formatter's fixes**
  ([#731](https://github.com/cpp-best-practices/project_validator/issues/731)): the fix-mode rule names autofix.ci,
  but a job that rewrote files and ran `autofix-ci/action` failed `code-formatting` as a rewrite nothing enforces.
