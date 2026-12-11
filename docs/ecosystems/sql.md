# SQL

Learn more: [SQL](https://en.wikipedia.org/wiki/SQL).

`.sql` files alone do not make a SQL project. They count beside one of: a dbt project (`dbt_project.yml`); SQL tooling
settings (`.sqlfluff`, `[tool.sqlfluff]`, `.sqlfmt.toml`, `sqlc.yaml`); a migration tool (`flyway.conf`,
`liquibase.properties`, `atlas.hcl`, Flyway-named `V1__init.sql` files, or `.sql` files under `migrations/`,
`db/migrate/` or `db/migrations/`); pgTAP tests (`SELECT plan(...)` under `tests/`); or a PostgreSQL extension's
`*.control` file.

## `code-formatting`

`sqlfluff lint` (its layout rules), `sqlfmt --check`, or the `sqlfluff-lint`, `sqlfluff-fix` or `sqlfmt` pre-commit
hooks.

## `static-analysis`

`sqlfluff lint` (dialect and rules in `.sqlfluff`, `[tool.sqlfluff]`, or `[sqlfluff]` in `setup.cfg` or `tox.ini`),
squawk, `sqlc vet`, tsqllint, or `dbt parse` / `dbt compile`.

## `copy-paste-detection`

PMD CPD (`pmd cpd`) or jscpd with a `threshold`.

## `tests-run`

- dbt: schema tests (`tests:`, `data_tests:` or `unit_tests:` in YAML under `models/`, `seeds/` or `snapshots/`) or
  singular tests (`tests/*.sql`), run by `dbt test` or `dbt build`.
- pgTAP tests run by `pg_prove`.
- A PostgreSQL extension: pg_regress tests (`test/sql/*.sql`) run by PGXS's `make installcheck`, TAP tests (`t/*.pl`) by
  `make prove_installcheck`; both count for its C or C++ too (#276).

Whether CI provides a database is not checked.

## `migration-safety`

A project with migrations (as recognised above) runs squawk (`squawk migrations/*.sql`, or `sbdchd/squawk-action` with
`fail-on-violations: true`), `atlas migrate lint` (or `ariga/atlas-action/migrate/lint`), or `liquibase checks run`.

## `dependency-management`

dbt packages (`packages.yml` or `dependencies.yml`): commit the `package-lock.yml` `dbt deps` writes.

## `committed-artifacts`

A dbt project's `target/`, `dbt_packages/` and `logs/`.

## `vcs-ignore`

A dbt project ignores all three.

## `platform-matrix`

The platforms are the database engine versions of CI's service containers (GitHub's and GitLab's `services:`), from the
image name and tag: PostgreSQL (PostGIS too), MySQL, MariaDB, SQL Server, CockroachDB, ClickHouse, TimescaleDB. Two
versions pass; operating systems are not asked.

## Not judged

Coverage, compiler warnings, hardening, build types, fuzzing, mutation testing, `security-scanning` and
`function-limits`.
