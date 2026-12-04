# GraphQL

Learn more: [GraphQL](https://graphql.org/).

A format recognised by a schema: a `.graphqls` file, a `schema.graphql`, a `.graphql` or `.gql` file with type
definitions, or a GraphQL Config file (`.graphqlrc`, `graphql.config.*`) naming one. Operation files then belong too;
operations without a schema recognise nothing.

## `schema-validation`

CI builds the schema and validates operations against it: `graphql-inspector validate <operations> <schema>`,
`graphql-inspector introspect` or `diff`, or GraphQL Code Generator (`graphql-codegen`).

## `static-analysis`

graphql-schema-linter (`.graphql-schema-linterrc`), or eslint with `@graphql-eslint/eslint-plugin` configured.

## `code-formatting`

`prettier --check` (or `--list-different`).

## `schema-compatibility`

- `graphql-inspector diff <main branch's schema> <schema>`;
- the `graphql-hive/graphql-inspector` action, diffing against its `schema` input (`main:schema.graphql`), unless
  `fail-on-breaking` is false;
- `rover graph check` or `rover subgraph check`, against Apollo Studio.

## Not judged

`schema-declared` (a schema names no dialect or identifier) and `schema-examples` (no tool). Generated code belongs to
its language.
