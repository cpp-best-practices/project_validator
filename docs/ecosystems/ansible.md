# Ansible

Learn more: [Ansible](https://docs.ansible.com/).

A format recognised by content: a collection (`galaxy.yml`), a role (`meta/main.yml` with `galaxy_info`), an
`ansible.cfg`, a molecule scenario (`molecule/<scenario>/molecule.yml`), or a playbook (YAML plays with `hosts` and
`tasks` or `roles`). Its YAML is judged by `data-wellformed`; a role's `templates/` and Jinja `.j2` files are
templates, not parsed. A YAML file elsewhere that fails to parse and has a line opening a Jinja block
(`{% if ... %}`, or one `lookup('template', ...)` renders) is a template too.

A CI job works with the ecosystem when it runs `ansible`, `ansible-playbook`, `ansible-galaxy`, `ansible-lint`,
`ansible-test` or `molecule`, or the `ansible/ansible-lint` action.

## `tests-run`

molecule scenarios run by `molecule test`, or a collection's integration targets
(`tests/integration/targets/<target>/tasks/main.yml`) run by `ansible-test integration` (or `ansible-test units`). A
scenario with `verifier: name: testinfra` has Python tests (`molecule/<scenario>/tests/test_*.py`), counted by the
Python profile.

antsibull-nox: `nox` (or the reusable workflow
`ansible-community/antsibull-nox/.github/workflows/reusable-nox-matrix.yml`) runs the sessions `antsibull-nox.toml`
configures or `nox -e` names. `ansible_test_sanity`, `ansible_test_units` and `ansible_test_integration` run
`ansible-test`; `ansible_lint` runs ansible-lint; the `lint` session's switches (`run_ruff_check`, `run_ruff_format`,
`run_black`, `run_isort`, `run_flake8`, `run_pylint`, `run_yamllint`, `run_mypy`) run those tools.

## `static-analysis`

ansible-lint (directly, or the `ansible/ansible-lint` or `ansible-community/ansible-lint-action` actions; settings in
`.ansible-lint` or `.config/ansible-lint.yml`), checkov (`checkov -d . --framework ansible`) or KICS.

## `security-scanning`

ansible-lint's security rules (`risky-shell-pipe`, `no-log-password`, `risky-file-permissions`), checkov
(`bridgecrewio/checkov-action`) or KICS (`checkmarx/kics-github-action`).

## Not judged

ansible-lint's `production` profile or `--strict` (warnings as errors, a compiled-language check); yamllint (the Data
format's); target platforms and ansible-core versions (a format has no toolchain axis). The other checks have no tool
for playbooks.
