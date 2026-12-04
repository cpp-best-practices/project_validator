# Protobuf

Learn more: [Protobuf](https://protobuf.dev/).

A format, recognised by `.proto` sources. `buf.yaml` is judged as YAML.

## `schema-validation`

The schemas compile: `buf build` (or `bufbuild/buf-action`), `protoc`, or `bazel build` / `bazel test` with
`proto_library` rules.

## `static-analysis`

`buf lint` (rules in `buf.yaml`'s `lint` section; STANDARD by default).

## `code-formatting`

`buf format --diff --exit-code` (`--diff` alone only prints). `bufbuild/buf-action` formats unless `format: false`.

## `schema-declared`

Every `.proto` file declares `syntax` or `edition`, and `package`.

## `schema-compatibility`

`buf breaking` against the main branch (`--against .git#branch=main`) or the registry; `bufbuild/buf-action` runs it
unless `breaking: false`.

## Not judged

`buf.lock` (#24). Generated code belongs to its language.
