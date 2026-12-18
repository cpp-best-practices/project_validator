- **Unread CI and build-file checks:** `out-of-source-build` and `top-level-guard` are no longer unknown because a CI
  configuration is not read: an unread job or command hides only what a command, a tool's run or a build option
  could meet ([#778](https://github.com/cpp-best-practices/project_validator/issues/778)).
