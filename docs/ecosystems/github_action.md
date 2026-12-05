# GitHub Action

Learn more: [GitHub
Action](https://docs.github.com/en/actions/sharing-automations/creating-actions/about-custom-actions).

A format: a repository whose product is an action, with `action.yml` (or `action.yaml`) at its root. Not recognised
beside another package at the root (`pyproject.toml`, `Cargo.toml`, `CMakeLists.txt`, a workspace, ...): then the
package is the product. A JavaScript action's `package.json` and a Docker action's `go.mod` belong to the action; their
code is judged by its own profile.

## `tests-run`

A workflow running the action from the checkout (`uses: ./`).

## `static-analysis`

actionlint (or `rhysd/actionlint`; `.github/actionlint.yaml`).

## `security-scanning`

zizmor (`zizmor .` or `zizmorcore/zizmor-action`; `zizmor.yml` or `.github/zizmor.yml`).

## Not judged

`action.yml`'s name, description and branding (#30). The platform axis belongs to the action's code (a JavaScript
action's Node version).
