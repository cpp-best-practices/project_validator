# Tabular data

Learn more: [Data Package](https://datapackage.org/).

A format, recognised by a Frictionless Data Package descriptor (`datapackage.json`, `datapackage.yaml`), a Table
Schema (`tableschema.json`), or a JSON or YAML file whose `$schema` or `profile` names a Data Package profile
(datapackage.org, frictionlessdata.io, `tabular-data-package`). A CSV alone does not count. Descriptors are JSON or
YAML, so the Data format's `data-wellformed` covers parsing.

A CI job works with the ecosystem when it runs frictionless, goodtables or csvlint, or the
`frictionlessdata/frictionless-ci` action (formerly `frictionlessdata/repository`).

## `schema-validation`

CI validates tables against their schemas: `frictionless validate datapackage.json` (a package, a resource, or a table
with `--schema`; `describe` and `extract` do not validate); `frictionlessdata/frictionless-ci` (validates what its
inputs name, else the repository's data packages); `goodtables validate`; or `csvlint --schema=<table schema> <table>`
(without `--schema` it checks only that the CSV is well formed).

## `schema-declared`

Every package or resource descriptor declares its profile (`$schema` in version 2, `profile` in version 1) and its
`name`. A standalone Table Schema is not asked.

## Not judged

A `dvc.yaml` alone (data versioning; `large-files` already accepts DVC-tracked files). The other schema practices
of #85 are not yet built. Language checks are skipped.
