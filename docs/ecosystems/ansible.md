# Ansible

Learn more: [Ansible](https://docs.ansible.com/).

A format recognised by content: a collection (`galaxy.yml`), a role (`meta/main.yml` with `galaxy_info`), an
`ansible.cfg`, a molecule scenario (`molecule/<scenario>/molecule.yml`), or a playbook (YAML plays with `hosts` and
`tasks` or `roles`). Its YAML is judged by `data-wellformed`; a role's `templates/` and `.j2` files are templates, not
parsed.

## `tests-run`

molecule scenarios run by `molecule test`, or a collection's integration targets
(`tests/integration/targets/<target>/tasks/main.yml`) run by `ansible-test integration` (or `units`). A scenario's
testinfra tests are Python's.

antsibull-nox: `nox` (or its reusable workflow `reusable-nox-matrix.yml`) runs the sessions `antsibull-nox.toml`
configures or `nox -e` names: `ansible_test_sanity`, `ansible_test_units`, `ansible_test_integration`, `ansible_lint`,
and the `lint` session's `run_<tool>` switches (ruff, black, isort, flake8, pylint, yamllint, mypy).

## `static-analysis`

ansible-lint (or the `ansible/ansible-lint` action; `.ansible-lint` or `.config/ansible-lint.yml`), checkov
(`--framework ansible`) or KICS.

## `security-scanning`

ansible-lint's security rules (`risky-shell-pipe`, `no-log-password`, `risky-file-permissions`), checkov or KICS.

## Not judged

ansible-lint's `production` profile or `--strict`; yamllint ([Data](data.md)'s); target platforms and ansible-core
versions (a format has no toolchains).
