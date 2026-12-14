- **A Dockerfile's build context needs a `.dockerignore`** (#690): `vcs-ignore` fails a Dockerfile built, by CI or a
  dev container, in a context without one. `Dockerfile.dockerignore` is no longer read as a Dockerfile.
