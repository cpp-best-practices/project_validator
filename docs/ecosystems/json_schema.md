# JSON Schema

Learn more: [JSON Schema](https://json-schema.org/).

A format recognised by intent, never by plain `.json`: a `*.schema.json`, or a JSON file whose top-level `$schema` names
a json-schema.org dialect. A file whose `$schema` names another schema is an instance.

## `schema-validation`

`check-jsonschema --schemafile <schema> <documents>` (or its pre-commit hook), `ajv validate -s <schema> -d <documents>`
or `ajv test`, `jsonschema -i <document> <schema>`, or `jv <schema> <documents>`.

## `code-formatting`

`prettier --check` (or `--list-different`), or `biome format`, `biome ci` or `biome check` without `--write`.

## `schema-declared`

Every schema names its dialect (`$schema`) and itself (`$id`; `id` in draft-04 and before). Draft-07 or older warns.
Schemas under a test directory are only reported.

## `schema-examples`

`ajv test -s <schema> -d 'examples/valid/*.json' --valid` (and `--invalid`), or a validator above run on an `examples`,
`samples`, `valid` or `invalid` directory.

## `schema-compatibility`

CI diffs each schema against main's with json-schema-diff (`git show origin/main:<schema> > base.json`, then
`json-schema-diff base.json <schema>`). Two tools share the name:

- Sentry's Rust crate (`cargo install json-schema-diff --features build-binary`, `cargo binstall`, or
  `taiki-e/install-action`) reads Draft 2020-12 and prints each change with `is_breaking` for CI to fail on.
- The npm package fails when the schema accepts less, but reads only draft-07 and before: it earns nothing on a newer
  schema.
