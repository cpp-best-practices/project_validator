- **CI linters are tools** ([#619](https://github.com/cpp-best-practices/project_validator/issues/619)): actionlint,
  zizmor, `glab ci lint`, `gitlab-ci-local --preview`, the GitLab CI lint API and `circleci config validate` are
  claimed by their command, each for the CI provider it lints, not by a word in CI text. Every built-in check is now an
  `answered_check` or a `repository_check`.
