# OpenAPI/AsyncAPI

Learn more: [AsyncAPI](https://www.asyncapi.com/), [OpenAPI](https://www.openapis.org/).

A YAML or JSON file whose top-level key is `openapi` (or `swagger`, the 2.0 name) is an OpenAPI description; one whose
key is `asyncapi` is an AsyncAPI description. The files are also judged as YAML or JSON. A CI job works with the
ecosystem when it runs spectral, redocly, vacuum, swagger-cli or the AsyncAPI CLI, or `stoplightio/spectral-action`.

## `schema-validation`

CI lints the description: spectral (`spectral lint`, with a ruleset in `.spectral.yaml`, which it needs; or
`stoplightio/spectral-action`), redocly (`redocly lint`; `redocly.yaml`), vacuum (`vacuum lint`),
`swagger-cli validate`, `openapi-generator-cli validate`; for AsyncAPI, spectral or `asyncapi validate`.

## `static-analysis`

The same linters.

## `schema-declared`

Every description declares its specification version (`openapi` or `asyncapi`) and its own (`info.version`). Swagger
2.0 (`swagger: "2.0"`) warns: OpenAPI 3.0 superseded it.

## `schema-examples`

Examples checked against their schemas by spectral (`oas3-valid-media-example`, `oas3-valid-schema-example`, in
`spectral:oas`; the AsyncAPI ruleset's example rules), redocly (`no-invalid-media-type-examples`) or vacuum, or by
contract tests: `schemathesis run` (or `st run`), dredd. `asyncapi validate examples/...` checks AsyncAPI examples.
Warns when CI checks none.

## `schema-compatibility`

CI checks an OpenAPI description for breaking changes against the main branch's: `oasdiff breaking <base> <revision>`
(`oasdiff diff` and `changelog` only report), `oasdiff/oasdiff-action/breaking` with `base` and `revision`, or
`openapi-diff --fail-on-incompatible`. Warns when CI checks nothing. Not asked of AsyncAPI: its CLI's `diff` cannot
fail.

## Not judged

The other checks have no tool for a description and are skipped.
