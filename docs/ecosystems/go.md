# Go

Learn more: [Go](https://go.dev/).

Recognised by `.go` sources and Go modules (`go.mod`).

## `tests-run`

`Test` functions in `*_test.go` files run by `go test`, outside `testdata/`. `go test -run '^$'`, or a `-run` pattern
no test name matches (`-run NoSuchTest`), runs no test.

## `fuzz-testing`

Fuzz functions (`func FuzzXxx(f *testing.F)` in `_test.go` files) run in CI by `go test -fuzz=<pattern>`; plain
`go test` runs only the seed corpus. rapid and gopter tests alone warn: they are property-based tests.

## `coverage`

Statement coverage (Go measures nothing else): `go test` or `go build` with `-cover`, `-coverprofile`, `-covermode` or
`-coverpkg`.

## `platform-matrix`

The toolchains are Go versions.

## `sanitizers`

The race detector in CI, `go test -race`. `-asan` and `-msan` (for cgo) count too, with advice to add `-race`.

## `compiler-warnings`

`go vet` and staticcheck (golangci-lint runs both).

## `hardening`

Programs built with `-buildmode=pie` (not the default on Linux). A module with no `package main` is skipped.

## `mutation-testing`

gremlins (`gremlins unleash`, or via `go run github.com/go-gremlins/gremlins/cmd/gremlins@v0.5.0 unleash`; settings in
`.gremlins.yaml`) or go-mutesting. `gremlins unleash --diff <branch>` counts as running on the changes only.

## `code-formatting`

gofmt, gofumpt or goimports with `-l` or `-d` and CI failing on output (`test -z "$(gofmt -l .)"`), or
`golangci-lint fmt --diff`. CI enforcement alone passes. `gofmt -w` and `go fmt` only rewrite files.

## `function-limits`

lizard in CI with a length limit, or golangci-lint with `funlen` enabled (in `linters.enable` or all linters, not in
`linters.disable`). `funlen` enabled but golangci-lint not run in CI warns. `funlen` `lines` and `statements` (default
60 and 40) both at 1000 or more (`policy/thresholds.toml`) count as not enforced.

## `static-analysis`

golangci-lint (`golangci-lint run`, `go run …/golangci-lint@v… run`, or `golangci/golangci-lint-action`), go vet or
staticcheck; go vet and staticcheck count for `compiler-warnings` too. `.golangci.yml`, `.toml` or `.json` may enable
more linters (`linters.enable`, `enable-all`, `default: all`). Turning the defaults off (`linters: default: none`,
`disable-all: true`) with no linter enabled checks nothing, and the result names the setting.

## `security-scanning`

gosec, or golangci-lint with gosec enabled, run in CI (a setting alone does not count). CodeQL, GitLab SAST or semgrep
count too.

## `dependency-management`

A module that requires others commits `go.sum`. `go mod vendor` output does not count as hand-committed third-party
code.

## `dependency-audit`

govulncheck, run directly, as `go run golang.org/x/vuln/cmd/govulncheck@…`, or as `golang/govulncheck-action`.

## `committed-artifacts`

`*.test`, `*.out` and a top-level `bin/`.

## `vcs-ignore`

`*.test` or `*.out`.
