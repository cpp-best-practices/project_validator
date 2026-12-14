# Docker

Learn more: [Dockerfile](https://docs.docker.com/reference/dockerfile/).

A format: Dockerfiles, by name (`Dockerfile`, `Containerfile`, `Dockerfile.<stage>`) or suffix (`<name>.Dockerfile`,
`<name>.dockerfile`). Compose files are judged as YAML.

## `data-wellformed`

Every Dockerfile parses as BuildKit reads it: known instructions with arguments, and `FROM` first after any `ARG`. A
template (`Dockerfile.template`, or `{{ if ... }}` blocks) is noted, not failed. CI must parse each one: hadolint,
`docker build --check`, or a build (`docker build`, `docker buildx build`, `podman build`, `buildah build`); a
Dockerfile nothing in CI parses fails, as JSON and YAML do.

## `compiler-warnings`

Shell strict mode in every `RUN`, which runs `/bin/sh -c` (or the `SHELL` before it) and goes on after a failing
command. Each `RUN` must stop on its first failure: `set -e`, a `SHELL` with `-e`, or one command or an `&&` chain;
else FAIL. A pipe without `pipefail` is left to the linter CI runs (hadolint's DL4006; `static-analysis`). An
exec-form `RUN ["…"]` and a `SHELL` that is not a POSIX shell (PowerShell) are not asked.

## `static-analysis`

hadolint (or `hadolint/hadolint-action`; `.hadolint.yaml`), Docker's build checks (`docker build --check`, or
`--call=check`), checkov, `trivy config` (or `trivy fs` with misconfigurations in `--scanners`) or KICS.

## `warnings-as-errors`

The linter fails on any finding: hadolint does unless given a `--failure-threshold` above `info` (the action's
`failure-threshold`), which warns; `none`, `ignore` or `--no-fail` fail nothing. `docker build --check` fails on any
finding.

## `security-scanning`

The same tools: hadolint's security rules, checkov (`bridgecrewio/checkov-action`), `trivy config`
(`aquasecurity/trivy-action` with `scan-type: config`), KICS (`checkmarx/kics-github-action`). trivy needs a non-zero
`--exit-code` (the action's `exit-code`), here and in `static-analysis`, else counts as a SARIF upload
([checks](../checks.md)).

## `action-pinning`

Base images are pinned as actions are (#689): to a digest (`FROM ubuntu:24.04@sha256:…`) passes, a version tag
warns, no tag or `latest` fails. Global `ARG` defaults are filled in (`FROM ubuntu:${VARIANT}`); earlier stages and
`scratch` are not images.

## `dependency-updates`

Dependabot's `docker` (Renovate's `dockerfile`) covers each Dockerfile's directory, `.devcontainer/` too. An image
built from a variable is not asked: no updater can move it.

## `vcs-ignore`

Each Dockerfile's build context holds a `.dockerignore` with a pattern, or BuildKit's `<Dockerfile>.dockerignore` sits
beside it (#690); one without fails. The contexts are those CI builds it in (`docker build -f docker/Dockerfile .`)
and a dev container's `build.context` (by default the Dockerfile's folder). Built nowhere seen, its folder or the root
will do.

## `dependency-audit`

CI scans the built image: `trivy image` (or `aquasecurity/trivy-action`), `grype` (or `anchore/scan-action`), `docker
scout cves` (or `docker/scout-action`).

## `tests-run`

The image is built before merge (`docker build`, podman, buildah, `docker compose build`, `docker/build-push-action`,
a dev container build), else FAIL; built but not run, WARN (#691). Running it passes: container-structure-test,
goss (`dgoss run`), or a dev container's command (`devcontainers/ci` with `runCmd`, `devcontainer exec`).
`docker build --check` lints; it builds nothing.
