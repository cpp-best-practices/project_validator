# Docker

Learn more: [Dockerfile](https://docs.docker.com/reference/dockerfile/).

A format: Dockerfiles, by name (`Dockerfile`, `Containerfile`, `Dockerfile.<stage>`) or suffix (`<name>.Dockerfile`,
`<name>.dockerfile`). Compose files are judged as YAML.

## `data-wellformed`

Every Dockerfile parses as BuildKit reads it: known instructions with arguments, and `FROM` first after any `ARG`. A
template (`Dockerfile.template`, or `{{ if ... }}` blocks) is noted, not failed.

## `static-analysis`

hadolint (or `hadolint/hadolint-action`; `.hadolint.yaml`), checkov, `trivy config` (or `trivy fs` with
misconfigurations in `--scanners`) or KICS.

## `security-scanning`

The same tools: hadolint's security rules, checkov (`bridgecrewio/checkov-action`), `trivy config`
(`aquasecurity/trivy-action` with `scan-type: config`), KICS (`checkmarx/kics-github-action`). trivy needs a non-zero
`--exit-code` (the action's `exit-code`), here and in `static-analysis`, else counts as a SARIF upload
([checks](../checks.md)).

## `dependency-audit`

CI scans the built image: `trivy image` (or `aquasecurity/trivy-action`), `grype` (or `anchore/scan-action`), `docker
scout cves` (or `docker/scout-action`).

## Not judged

`tests-run` (building or smoke-testing the image), `vcs-ignore` (`.dockerignore`), and digest-pinned base images (#24).
