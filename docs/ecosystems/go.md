# Go

Learn more: [Go](https://go.dev/).

Recognised by `.go` sources and Go modules (`go.mod`).

## `tests-run`

`Test` functions in `*_test.go` files run by `go test`; not those under `testdata/`, which the go tool ignores (a
linter's fixtures). `go test -run '^$'` selects no test, and a `-run` word no test's name holds (`-run NoSuchTest`) none
either: such a run is no test run, and the coverage it measures is of nothing.

## `fuzz-testing`

Fuzz functions (`func FuzzXxx(f *testing.F)` in `_test.go` files), run by a CI step `go test -fuzz=<pattern>`; a plain
`go test` runs only their seed corpus, which is not fuzzing. rapid and gopter tests alone warn: they are
property-based tests, not fuzz targets.

## `coverage`

Go's tools measure statements only, so Go needs statement coverage: `go test` (or `go build`) with `-cover`,
`-coverprofile`, `-covermode` or `-coverpkg`.

## `platform-matrix`

The toolchains are Go versions.

## `sanitizers`

CI runs the race detector, `go test -race` (Go's ThreadSanitizer); `-asan` and `-msan`, the C sanitizers for cgo,
count too, with advice to run the race detector as well. Fails when none runs.

## `compiler-warnings`

`go vet` and staticcheck (golangci-lint runs both).

## `hardening`

Programs are built as position-independent executables (`-buildmode=pie`, not the default on Linux); a module with no
`package main` is skipped.

## `mutation-testing`

gremlins (`gremlins unleash`, also as `go run github.com/go-gremlins/gremlins/cmd/gremlins@v0.5.0 unleash`; settings in
`.gremlins.yaml`) or go-mutesting. `gremlins unleash --diff <branch>` counts as running on the changes only.

## `code-formatting`

gofmt, gofumpt or goimports listing what they would change (`-l` or `-d`, which CI fails on:
`test -z "$(gofmt -l .)"`), or `golangci-lint fmt --diff`. They have one style, so CI enforcement alone passes;
`gofmt -w` and `go fmt` only rewrite files.

## `function-limits`

lizard runs in CI with a length limit, or golangci-lint runs with `funlen` enabled in its configuration (in
`linters.enable`, or all linters, and not in `linters.disable`). `funlen` enabled while CI does not run golangci-lint
warns. `funlen`'s `lines` and `statements` (60 and 40 unless set) both at 1000 or more (`policy/thresholds.toml`) let
every function through: the rule is in place but not enforced.

## `static-analysis`

golangci-lint (`golangci-lint run`, `go run …/golangci-lint@v… run`, or the `golangci/golangci-lint-action`
action), go vet or staticcheck. The Go compiler has no warnings, and go vet and staticcheck report what other
compilers warn about, so they count for `compiler-warnings` and for `static-analysis` alike. golangci-lint runs both
by default, and a `.golangci.yml`, `.toml` or `.json` may enable more (`linters.enable`, `enable-all` or
`default: all`). One that turns the defaults off (`linters: default: none`, `disable-all: true`) and enables no linter
leaves golangci-lint nothing to run: the run checks nothing, and the result names the setting.

## `security-scanning`

gosec, or golangci-lint with gosec enabled in its configuration. In CI, where the tool runs (a setting alone, which
nothing CI runs reads, does not count); CodeQL, GitLab SAST or semgrep count too.

## `dependency-management`

A module that requires others commits `go.sum`. `go mod vendor` output is not third-party code committed by hand.

## `dependency-audit`

govulncheck, run directly, as `go run golang.org/x/vuln/cmd/govulncheck@…`, or as `golang/govulncheck-action`.

## `committed-artifacts`

`*.test`, `*.out` and a top-level `bin/`.

## `vcs-ignore`

`*.test` or `*.out`.
