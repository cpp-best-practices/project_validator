# OpenAPI/AsyncAPI

Learn more: [AsyncAPI](https://www.asyncapi.com/), [OpenAPI](https://www.openapis.org/).

A YAML or JSON file whose top-level key is `openapi` (or `swagger`), or `asyncapi`. The files are also judged as YAML or
JSON.

## `schema-validation`

CI lints the description: `spectral lint` (needs a ruleset, `.spectral.yaml`; or `stoplightio/spectral-action`),
`redocly lint`, `vacuum lint`, `swagger-cli validate` or `openapi-generator-cli validate`; for AsyncAPI, spectral or
`asyncapi validate`.

## `static-analysis`

The same linters.

## `schema-declared`

Every description declares its specification version (`openapi` or `asyncapi`) and its own (`info.version`). Swagger 2.0
warns.

## `schema-examples`

Examples checked against their schemas by spectral (`oas3-valid-media-example`, `oas3-valid-schema-example`, in
`spectral:oas`), redocly (`no-invalid-media-type-examples`) or vacuum; by contract tests (`schemathesis run`, dredd); or
by `asyncapi validate examples/...`.

## `schema-compatibility`

OpenAPI only: `oasdiff breaking <base> <revision>` (`diff` and `changelog` only report),
`oasdiff/oasdiff-action/breaking`, or `openapi-diff --fail-on-incompatible`. Not asked of AsyncAPI.
