# SQL

Learn more: [SQL](https://en.wikipedia.org/wiki/SQL).

`.sql` files alone (a `schema.sql`, a migrations directory in a service) do not make a SQL project. They count once the
project shows it works in SQL: a dbt project (`dbt_project.yml`); SQL tooling configured (`.sqlfluff` or a
`[tool.sqlfluff]` table in `pyproject.toml`, `.sqlfmt.toml`, `sqlc.yaml`); a migration tool (`flyway.conf`,
`liquibase.properties`, `atlas.hcl`, Flyway-named `V1__init.sql` files, or a `migrations/`, `db/migrate/` or
`db/migrations/` directory of `.sql` files); pgTAP tests (`SELECT plan(...)` under `tests/`); or a PostgreSQL
extension's `*.control` file (`default_version`, `module_pathname`).

Coverage, compiler warnings, hardening, build types, fuzzing, mutation testing, `security-scanning` and
`function-limits` do not apply.

## `code-formatting`

`sqlfluff lint` (its layout rules fail on a file it would reformat; `sqlfluff fix` and `sqlfluff format` rewrite) or
`sqlfmt --check` (plain `sqlfmt` rewrites); or the pre-commit hooks `sqlfluff-lint`, `sqlfluff-fix` and `sqlfmt`.
Running one is enough.

## `static-analysis`

`sqlfluff lint` (dialect and rules in `.sqlfluff`, `[tool.sqlfluff]`, or `[sqlfluff]` in `setup.cfg` or `tox.ini`);
squawk (Postgres migrations); `sqlc vet`; tsqllint; or `dbt parse` (or `dbt compile`).

## `tests-run`

`dbt test` or `dbt build`, with schema tests (`tests:`, `data_tests:` or `unit_tests:` in the YAML under `models/`,
`seeds/` or `snapshots/`) or singular tests (`tests/*.sql` selecting from a `ref()` or `source()`). pgTAP tests
(`tests/*.sql` with `SELECT plan(...)`) run by `pg_prove`. A PostgreSQL extension's pg_regress tests (`test/sql/*.sql`)
run by PGXS's `make installcheck`, and its TAP tests (`t/*.pl` using `PostgreSQL::Test::Cluster`) by
`make prove_installcheck`; both count for its C or C++ code too (upstream #276). PGXS targets (`installcheck`,
`prove_installcheck`, `install`, ...) are known where the Makefile includes `$(PGXS)`. Whether CI provides a database is
not checked.

## `migration-safety`

A project with migrations (Flyway-named files, or `.sql` files under `migrations/`, `db/migrate/` or `db/migrations/`)
has CI check them for changes unsafe on a live database: squawk (`squawk migrations/*.sql`, npm's `squawk-cli`, or
`sbdchd/squawk-action` with `fail-on-violations: true`, as by default it only comments), `atlas migrate lint` (or
`ariga/atlas-action/migrate/lint`), or `liquibase checks run`. Warns when CI checks nothing. Skipped without migrations.

## `dependency-management`

dbt packages declared in `packages.yml` (or `dependencies.yml`): commit the `package-lock.yml` that `dbt deps` writes
(dbt 1.7+).

## `committed-artifacts`

A dbt project's `target/`, `dbt_packages/` or `logs/`. Does not apply to other SQL projects.

## `vcs-ignore`

A dbt project ignores `target/`, `dbt_packages/` and `logs/`.

## `platform-matrix`

The platforms are the database engine versions CI's service containers run (GitHub's `services:`, GitLab's), read from
the image name and tag as `PostgreSQL 16`, `MySQL 8.4`, `MariaDB 11`, `SQL Server 2022`, `CockroachDB 24.1`,
`ClickHouse 24` or `TimescaleDB 2` (PostGIS counts as PostgreSQL). Two engine versions pass; operating systems are not
required.
