# Tabular data

Learn more: [Data Package](https://datapackage.org/).

A format, recognised by a Frictionless Data Package descriptor (`datapackage.json`, `datapackage.yaml`), a Table Schema
(`tableschema.json`), or a JSON or YAML file whose `$schema` or `profile` names a Data Package profile. A CSV alone does
not count.

## `schema-validation`

`frictionless validate datapackage.json` (or a resource, or a table with `--schema`),
`frictionlessdata/frictionless-ci`, `goodtables validate`, or `csvlint --schema=<table schema> <table>`.

## `schema-declared`

Every package or resource descriptor declares its profile (`$schema` in version 2, `profile` in version 1) and its
`name`. A standalone Table Schema is not asked.

## Not judged

A `dvc.yaml` alone. The other schema checks (#85) are not built yet.
