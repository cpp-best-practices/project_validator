# GraphQL

Learn more: [GraphQL](https://graphql.org/).

A format recognised by a schema in the schema definition language: a `.graphqls` file, a `schema.graphql`, a
`.graphql` or `.gql` file with type definitions (`type`, `interface`, `enum`, `input`, `scalar`, `union`, `schema`,
`directive`, or an `extend` of one), or a GraphQL Config file (`.graphqlrc`, `graphql.config.*`) naming the schema.
Then operation files (`.graphql`, `.gql`) belong too; operations alone, with no schema, recognise nothing.

A CI job works with the ecosystem when it runs graphql-inspector (`graphql-inspector`, `@graphql-inspector/cli`),
GraphQL Code Generator (`graphql-codegen`, `@graphql-codegen/cli`, `gql-gen`), graphql-schema-linter, Apollo's rover,
or the `graphql-hive/graphql-inspector` action (formerly `kamilkisiela/graphql-inspector`).

## `schema-validation`

CI builds the schema and validates operations against it: `graphql-inspector validate <operations> <schema>`,
`graphql-inspector introspect` or `diff`, or GraphQL Code Generator.

## `static-analysis`

graphql-schema-linter (all rules on by default; settings in `.graphql-schema-linterrc`), or eslint with
`@graphql-eslint/eslint-plugin` named in the eslint configuration or `package.json`.

## `code-formatting`

prettier (`--check`, `--list-different`), with `.prettierrc` or `package.json` configuration, or defaults.

## `schema-compatibility`

One of, in CI:

- `graphql-inspector diff <main branch's schema> <schema>`.
- The `graphql-hive/graphql-inspector` action, diffing against the ref its `schema` input names
  (`main:schema.graphql`); with `fail-on-breaking` false it only annotates.
- `rover graph check` (`rover subgraph check`), against the graph in Apollo Studio.

Warns when CI checks nothing.

## Not judged

`schema-declared` (a schema names no dialect or identifier) and `schema-examples` (no tool). `graphql-inspector
coverage` and `similar` never fail. Generated code belongs to its language. The other checks have no tool for schemas.
