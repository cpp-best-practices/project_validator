# Gleam

Learn more: [Gleam](https://gleam.run/).

Recognised by `.gleam` sources and `gleam.toml`. A CI job uses Gleam when it runs `gleam` or sets a `gleam-version`
(erlef/setup-beam). Erlang or JavaScript FFI modules beside the `.gleam` sources are judged by their own profiles.

## `tests-run`

Test modules under `test/` (gleeunit, startest, or `pub fn …_test()` functions), run by `gleam test`.

## `code-formatting`

`gleam format --check`.

## `vcs-ignore`

`build/`.

## `committed-artifacts`

Nothing under `build/`.

## Not judged

`compiler-warnings`, `static-analysis` and `type-checking`: the compiler's warnings are always on and no other linter
is in common use. Checks with no Gleam tool are skipped.
