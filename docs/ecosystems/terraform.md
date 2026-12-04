# Terraform

Learn more: [Terraform](https://www.terraform.io/).

Recognised by `.tf`, `.tofu` and `.tfvars` files; `.hcl` files (tests `*.tftest.hcl`, lockfile `.terraform.lock.hcl`)
in a Terraform project. `tofu` (OpenTofu) counts wherever `terraform` does. The project is one unit (a `modules/`
child is judged with the root that uses it). Compiled-language checks (coverage, compiler warnings, hardening, build
types) do not apply.

## `code-formatting`

`terraform fmt -check` (`-recursive` for modules) or `tofu fmt -check`. The pre-commit-terraform hook `terraform_fmt`
counts; the `clowdhaus/terraform-composite-actions/pre-commit` action runs hooks like `pre-commit run` with its `args`.

## `static-analysis`

`terraform validate` (after `terraform init -backend=false`), tflint (`.tflint.hcl` enables provider rulesets), or a
scanner from `security-scanning`. The pre-commit-terraform hooks `terraform_validate` and `terraform_tflint` count.

## `security-scanning`

checkov (`checkov -d .`, `bridgecrewio/checkov-action`), trivy (`trivy config .`, or `trivy fs` with `misconfig` in
`--scanners`; `aquasecurity/trivy-action` with `scan-type: config`), KICS (`kics scan`,
`checkmarx/kics-github-action`), terrascan (`terrascan scan`, `tenable/terrascan-action`) or tfsec (`tfsec`,
`aquasecurity/tfsec-action`). The pre-commit-terraform hooks `terraform_checkov`, `terraform_trivy` and
`terraform_tfsec` count. CodeQL and GitLab SAST do not scan HCL.

## `tests-run`

`terraform test` or `tofu test`, with `*.tftest.hcl` or `*.tofutest.hcl` files. Terratest tests are judged by the Go
profile.

## `dependency-management`

Commit `.terraform.lock.hcl` (written by `terraform init`) when providers are named (`required_providers` or
`provider` blocks). A shared module (terraform-aws-modules) commits none; the configurations using it do.

## `dependency-updates`

Dependabot's `terraform` (or `opentofu`) package ecosystem, or Renovate's terraform manager.

## `committed-artifacts`

`.terraform/`, state (`*.tfstate`, `*.tfstate.*`), plans (`*.tfplan`) and crash logs. State holds secrets: keep it in
a remote backend.

## `vcs-ignore`

`.terraform/`, `*.tfstate`, `*.tfstate.*`, `*.tfplan` and `crash.log`.

## `platform-matrix`

The toolchains are Terraform or OpenTofu versions: `hashicorp/setup-terraform`'s `terraform_version`,
`opentofu/setup-opentofu`'s `tofu_version`, or a `hashicorp/terraform` or `ghcr.io/opentofu/opentofu` image tag. A job
running `terraform` (or tflint, checkov, tfsec, terrascan, KICS, `trivy config`) without a version uses the runner's.
Cloud providers and environments are not platforms.

clowdhaus/terraform-min-max's `minVersion` and `maxVersion` outputs (from `required_version`), given to
`hashicorp/setup-terraform` or the `clowdhaus/terraform-composite-actions/pre-commit` action's `terraform-version`,
count as two versions.
