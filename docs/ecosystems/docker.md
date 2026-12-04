# Docker

Learn more: [Dockerfile](https://docs.docker.com/reference/dockerfile/).

Dockerfiles, recognised by name (`Dockerfile`, `Containerfile`, `Dockerfile.<stage>`) or suffix (`<name>.Dockerfile`,
`<name>.dockerfile`). Toolchains, tests and coverage do not apply. Compose files are judged as YAML. A CI job works with
the ecosystem when it builds an image (`docker build`, `docker buildx build`, `podman build`, `buildah`,
`docker/build-push-action`) or runs a tool below.

## `data-wellformed`

Every Dockerfile parses: known instructions (`FROM`, `RUN`, `COPY`, `ARG`, …) with arguments, and the first
instruction other than `ARG` is `FROM`. Comments, line continuations (with the `# escape=` character) and heredocs
(`RUN <<EOF … EOF`) are read as BuildKit reads them. A template (`Dockerfile.template`, or template blocks such as
`{{ if ... }}`) is noted, not failed.

## `static-analysis`

hadolint (`hadolint Dockerfile`, or `hadolint/hadolint-action`; settings in `.hadolint.yaml` or the `--config` file),
checkov, `trivy config` (or `trivy fs` with misconfigurations in `--scanners`), KICS.

## `security-scanning`

hadolint's security rules (a non-root `USER`, pinned versions, no `latest` tag), checkov
(`bridgecrewio/checkov-action`), `trivy config` (`aquasecurity/trivy-action` with `scan-type: config`), KICS
(`checkmarx/kics-github-action`).

## `dependency-audit`

CI scans the built image: `trivy image <image>` (or `aquasecurity/trivy-action`, which scans an image by default),
`grype <image>` (or `anchore/scan-action`), `docker scout cves <image>` (or `docker/scout-action`).

## Not judged

`tests-run` (building or smoke-testing the image, `container-structure-test`), `vcs-ignore` (`.dockerignore`), and
digest-pinned base images (a dependency rule, #24). The other checks have no tool for Dockerfiles and are skipped.
