# Protobuf

Learn more: [Protobuf](https://protobuf.dev/).

A format, recognised by `.proto` sources (schemas and gRPC services). `buf.yaml`, buf's settings, is judged as YAML by
the Data format. A CI job works with the ecosystem when it runs `buf`, `protoc` (or `python -m grpc_tools.protoc`),
`bufbuild/buf-action` or `bufbuild/buf-setup-action`.

## `schema-validation`

The schemas compile: `buf build` (or `bufbuild/buf-action`), `protoc` on the files, or `bazel build` / `bazel test`
where BUILD files define `proto_library` rules.

## `static-analysis`

`buf lint` (STANDARD rules by default; the project's in `buf.yaml`'s `lint` section).

## `code-formatting`

`buf format --diff --exit-code` (`--diff` alone only prints; `-w` rewrites). `bufbuild/buf-action` formats unless
`format: false`.

## `schema-declared`

Every `.proto` file declares `syntax` (`proto3`) or `edition`, else protoc reads it as proto2; and `package`, else its
messages are global (buf's `PACKAGE_DEFINED` rule).

## `schema-compatibility`

`buf breaking` against the main branch (`--against .git#branch=main`) or the registry; `bufbuild/buf-action` runs it
unless `breaking: false`. Warns when CI checks nothing.

## Not judged

`buf.lock` beside a `buf.yaml` with `deps` is a planned dependency rule (#24). Generated code belongs to its language.
Checks with no schema tool are skipped.
