- **Dockerfiles' images are built and run before merge** (#691): `tests-run` fails an image CI never builds and warns
  on one it only builds; container-structure-test, goss or a dev container's command running it passes. A weaker run's
  detail now says what it does rather than that it cannot fail CI.
