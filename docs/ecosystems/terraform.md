# Terraform

Learn more: [Terraform](https://www.terraform.io/).

Recognised by `.tf`, `.tofu` and `.tfvars` files, with the project's `.hcl` files. `tofu` (OpenTofu) counts wherever
`terraform` does. The project is one unit. The pre-commit-terraform hooks (`terraform_fmt`, `terraform_validate`,
`terraform_tflint`, `terraform_checkov`, `terraform_trivy`, `terraform_tfsec`) count as their tools; the
`clowdhaus/terraform-composite-actions/pre-commit` action runs hooks like `pre-commit run`.

## `code-formatting`

`terraform fmt -check` (`-recursive` for modules).

## `static-analysis`

`terraform validate`, tflint (`.tflint.hcl`), or a scanner below.

## `security-scanning`

checkov (`checkov -d .`, `bridgecrewio/checkov-action`), trivy (`trivy config .`, or `trivy fs` with `misconfig` in
`--scanners`; `aquasecurity/trivy-action` with `scan-type: config`), KICS (`kics scan`, `checkmarx/kics-github-action`),
terrascan (`terrascan scan`, `tenable/terrascan-action`) or tfsec (`aquasecurity/tfsec-action`). trivy needs a non-zero
`--exit-code` (the action's `exit-code`), here and in `static-analysis`, else counts as a SARIF upload
([checks](../checks.md)).

## `tests-run`

`terraform test` with `*.tftest.hcl` (or `*.tofutest.hcl`) files. Terratest tests are Go's.

## `dependency-management`

A committed `.terraform.lock.hcl` when providers are named (`required_providers` or `provider` blocks). A shared module
commits none; the configurations using it do.

## `dependency-updates`

Dependabot's `terraform` (or `opentofu`) ecosystem, or Renovate's terraform manager.

## `committed-artifacts`

`.terraform/`, state (`*.tfstate`, `*.tfstate.*`), plans (`*.tfplan`) and crash logs. State holds secrets: keep it in a
remote backend.

## `vcs-ignore`

`.terraform/`, `*.tfstate`, `*.tfstate.*`, `*.tfplan` and `crash.log`.

## `platform-matrix`

The toolchains are Terraform or OpenTofu versions: `hashicorp/setup-terraform`'s `terraform_version`,
`opentofu/setup-opentofu`'s `tofu_version`, or a `hashicorp/terraform` or `ghcr.io/opentofu/opentofu` image tag.
clowdhaus/terraform-min-max's `minVersion` and `maxVersion` outputs count as two versions. Cloud providers and
environments are not platforms.

## Not judged

Coverage, compiler warnings, hardening and build types.
