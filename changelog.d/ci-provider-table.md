- **CI providers in one table** (`policy/ci_setup.toml`): which need evidence that they run, and when each runs by
  default, from its own documentation. pre-commit.ci now needs its badge or history like any app (its `ci:` section
  is configuration, not evidence). A Google Cloud Build trigger is set outside the repository, so whether its steps
  run before merge is unknown.
