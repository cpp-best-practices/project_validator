# Kubernetes

Learn more: [Kubernetes](https://kubernetes.io/).

Recognised by content: a Helm chart (`Chart.yaml`), a kustomization (`kustomization.yaml`), or manifests (YAML with
top-level `apiVersion`, `kind` and `metadata`) in a directory like `k8s/`, `manifests/`, `deploy/`, `charts/` or
`kustomize/`. The files are also judged as YAML; a chart's `templates/` and `.tpl` files are not parsed.

## `tests-run`

helm-unittest tests (`tests/*_test.yaml` or `unittests/`, with a `suite:`) run by `helm unittest <chart>`, or chart test
hooks (`templates/tests/*.yaml` with `helm.sh/hook: test`) run by `helm test` or `ct install`.

## `static-analysis`

`helm lint`, chart-testing (`ct lint`, `ct lint-and-install`), kube-linter (`.kube-linter.yaml`;
`stackrox/kube-linter-action`), checkov, `trivy config`, KICS, `polaris audit`, kyverno (`apply`, `test`) or kube-score.

## `security-scanning`

kube-linter, checkov (`bridgecrewio/checkov-action`), `trivy config` (`aquasecurity/trivy-action` with `scan-type:
config`), KICS (`checkmarx/kics-github-action`), polaris, kyverno or kube-score. trivy needs a non-zero `--exit-code`
(the action's `exit-code`), here and in `static-analysis`, else counts as a SARIF upload ([checks](../checks.md)).

## `schema-validation`

kubeconform (`kubeconform -strict`, on manifests or `helm template` output), kubeval, or `helm lint --strict` (validates
values against `values.schema.json`).

## Not judged

`platform-matrix` (no toolchains); `Chart.lock` (#24).
