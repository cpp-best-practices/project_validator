# JSON Schema

Learn more: [JSON Schema](https://json-schema.org/).

A format recognised by intent, never by plain `.json`: a `*.schema.json`, or a JSON file whose top-level `$schema`
names a json-schema.org dialect. A file whose `$schema` names another schema is an instance. Parse errors belong to
`data-wellformed`.

A CI job works with the ecosystem when it runs check-jsonschema, ajv, the `jsonschema` CLI or jv.

## `schema-validation`

CI validates documents against schemas: `check-jsonschema --schemafile <schema> <documents>` (or its pre-commit hook),
`ajv validate -s <schema> -d <documents>` or `ajv test` (ajv-cli), `jsonschema -i <document> <schema>`, or
`jv <schema> <documents>`.

## `code-formatting`

prettier (`--check`, `--list-different`) or biome (`biome format`, `biome ci`, `biome check` without `--write`), with
their configuration (`.prettierrc`, `biome.json`) or defaults.

## `schema-declared`

Every schema names its dialect (`$schema`) and itself (`$id`; `id` in draft-04 and before). Draft-07 or older warns.
Schemas under a test directory are reported, not judged.

## `schema-examples`

CI checks the schemas' examples: `ajv test -s <schema> -d 'examples/valid/*.json' --valid` (and `--invalid`), or a
validator (check-jsonschema, `ajv validate`, `jsonschema`, jv) run on an `examples`, `samples`, `valid` or `invalid`
directory. Warns when CI checks none.

## `schema-compatibility`

CI diffs each schema against main's with json-schema-diff (`git show origin/main:<schema> > base.json`, then
`json-schema-diff base.json <schema>`). Two tools share the name:

- Sentry's Rust crate, installed with `cargo install json-schema-diff --features build-binary`, `cargo binstall` or
  `taiki-e/install-action` (`tool: json-schema-diff`). Reads Draft 2020-12; prints each change as JSON with
  `is_breaking` for CI to fail on.
- The npm package (`npx`, npm, package.json). Fails when the schema accepts less, but reads only draft-07 and before,
  so it earns nothing on a Draft 2019-09 or 2020-12 schema.

Warns when CI checks nothing. The language checks (coverage, platform matrix, …) are skipped.
