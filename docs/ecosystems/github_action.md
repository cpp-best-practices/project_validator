# GitHub Action

Learn more: [GitHub
Action](https://docs.github.com/en/actions/sharing-automations/creating-actions/about-custom-actions).

A format: a repository whose product is a reusable action, with `action.yml` (or `action.yaml`) at its root. Not
recognised for an action in a subdirectory (a local action), or one beside another package at the root (a manifest
such as `pyproject.toml`, `Cargo.toml`, a rockspec, a gemspec, `CMakeLists.txt`, or a workspace: `pnpm-workspace.yaml`,
`lerna.json`, `package.json` with `workspaces`); then the package is the product. A JavaScript action's
`package.json` and a Docker action's `go.mod` belong to the action, and their code is judged by its own profile. All
repositories' workflows face `ci-lint` and `action-pinning` already.

## `tests-run`

A workflow running the action from the checkout (`uses: ./`).

## `static-analysis`

actionlint (`actionlint` or `rhysd/actionlint`; settings in `.github/actionlint.yaml`).

## `security-scanning`

zizmor on the workflows and action definition (`zizmor .` or `zizmorcore/zizmor-action`; settings in `zizmor.yml` or
`.github/zizmor.yml`).

## Not judged

Commit-pinned `uses:` is `action-pinning`'s; `action.yml`'s name, description, branding and supported `runs.using`
are `packaging`'s (#30). The platform axis belongs to the action's code (a JavaScript action's Node version, under the
JavaScript profile's `platform-matrix`). The other checks have no tool for an action.
