# Kubernetes

Learn more: [Kubernetes](https://kubernetes.io/).

Recognised by content: a Helm chart (`Chart.yaml`), a kustomization (`kustomization.yaml`), or manifests (YAML with
`apiVersion`, `kind` and `metadata` at the top level) in a directory like `k8s/`, `manifests/`, `deploy/`, `charts/` or
`kustomize/`. The files are also judged as YAML by `data-wellformed`; a chart's `templates/` and `.tpl` files are noted,
not parsed.

A CI job works with the ecosystem when it runs `helm`, `kubectl`, `kustomize`, `ct`, `kind`, `k3d` or `minikube`, a
tool below, or the `helm/kind-action`, `helm/chart-testing-action`, `azure/setup-helm`, `azure/setup-kubectl` or
`azure/k8s-deploy` actions.

## `tests-run`

helm-unittest tests (`tests/*_test.yaml` or `unittests/`, with a `suite:`) run by `helm unittest <chart>` (also as a
chart-testing `additional-commands` entry), or chart test hooks (`templates/tests/*.yaml` with `helm.sh/hook: test`)
run by `helm test` or `ct install`.

## `static-analysis`

`helm lint`, chart-testing (`ct lint`, `ct lint-and-install`), kube-linter (`.kube-linter.yaml`;
`stackrox/kube-linter-action`), checkov, `trivy config`, KICS, polaris (`polaris audit`), kyverno (`kyverno apply`,
`kyverno test`), kube-score.

## `security-scanning`

kube-linter, checkov (`bridgecrewio/checkov-action`), `trivy config` (`aquasecurity/trivy-action` with
`scan-type: config`), KICS (`checkmarx/kics-github-action`), polaris, kyverno, kube-score.

## `schema-validation`

kubeconform (`kubeconform -strict`, on the manifests or `helm template` output), kubeval, or `helm lint --strict`
(validates values against `values.schema.json`).

## Not judged

`platform-matrix` (no toolchain axis). `Chart.lock` beside a `Chart.yaml` with dependencies is a dependency rule (#24).
The other checks have no tool for manifests and are skipped.
