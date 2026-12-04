# BEAM

Learn more: [BEAM](https://en.wikipedia.org/wiki/BEAM_(Erlang_virtual_machine)), [Elixir](https://elixir-lang.org/),
[Erlang](https://www.erlang.org/).

Elixir and Erlang, recognised by `.ex`, `.exs`, `.erl` and `.hrl` sources and by Mix (`mix.exs`; an umbrella's
`apps_path` applications are units of their own), rebar3 (`rebar.config`) and erlang.mk (a committed `erlang.mk` the
Makefile includes; the `rebar.config` it writes beside it is its artifact). A Mix project compiles the Erlang modules in
its `src/` too, so its tests, coverage, Dialyzer and dependency audit count for both languages.

A command may run several tasks (`mix do format --check-formatted, credo --strict`, or with `+`;
`rebar3 do eunit, ct, cover`; `rebar3 as test cover`); each counts. A Mix alias
(`aliases: [lint: ["format --check-formatted", "credo --strict"]]` in `mix.exs`) counts for the tasks it lists.

Hardening, build types, extensions, sanitizers, fuzz testing and mutation testing do not apply.

## `tests-run`

ExUnit tests (`test/**/*_test.exs` with `test`, `describe`, `property` or `doctest`) run by `mix test` or an
excoveralls task; EUnit tests (`*_test()` functions in `.erl` files) or Common Test suites (`*_SUITE.erl` with `all()`)
run by `rebar3 eunit` or `rebar3 ct`. In a Mix project, `mix test` counts for the Erlang modules too.

## `coverage`

Line coverage (`cover` measures nothing else): `mix test --cover`, excoveralls (`mix coveralls`, `mix coveralls.json`,
`mix coveralls.github`, ...), or `rebar3 cover` (or `rebar3 eunit --cover`, `rebar3 ct --cover`).

## `platform-matrix`

The toolchains are Erlang/OTP and Elixir versions, named by erlef/setup-beam's `otp-version` and `elixir-version`, by
the `erlang` and `elixir` images (`elixir:1.18.3-otp-27`, `hexpm/elixir:1.18.3-erlang-27.3`), or by a
`-otp-`/`-erlang-` tag. A job naming both counts each Elixir/OTP pairing once (`Elixir 1.18 / OTP 27`).

## `compiler-warnings`

Elixir: Credo's strict set, `mix credo --strict` (or `strict: true` in `.credo.exs`). Erlang: optional warnings in
`erl_opts` (`warn_missing_spec`, `warn_export_vars`, ... in `rebar.config`, or `erlc_options` in `mix.exs`) and elvis
(`rebar3 lint` or `elvis rock`).

## `warnings-as-errors`

Elixir: `mix compile --warnings-as-errors` (or `mix test --warnings-as-errors`) in CI, or
`elixirc_options: [warnings_as_errors: true]` in `mix.exs`. Erlang: `warnings_as_errors` in `erl_opts`
(`rebar.config`) or `erlc_options` (`mix.exs`), or `erlc -Werror`.

## `code-formatting`

`mix format --check-formatted` (plain `mix format` rewrites; `--dry-run` alone only lists); settings in
`.formatter.exs`. Erlang: erlfmt, `rebar3 fmt --check` (plain `rebar3 fmt` rewrites) or `erlfmt --check`.

## `static-analysis`

Credo (`mix credo`, checks in `.credo.exs`) for Elixir; elvis (`rebar3 lint` or `elvis rock`, with `elvis.config`) or
`rebar3 xref` for Erlang.

## `type-checking`

Dialyzer, as `mix dialyzer` (dialyxir) or `rebar3 dialyzer`, for both languages. Its optional warnings are strict mode,
a bonus: `dialyzer: [flags: [:underspecs, :unmatched_returns]]` in `mix.exs`, `{dialyzer, [{warnings, [...]}]}` in
`rebar.config`. eqWAlizer (`elp eqwalize-all`) counts for Erlang.

## `security-scanning`

Sobelow (`mix sobelow --exit`, or the `sobelow/action` action) for Phoenix applications; GitLab SAST and semgrep count
too. An Erlang-only project is skipped: no scanner reads Erlang.

## `dependency-audit`

mix_audit (`mix deps.audit`), or `mix hex.audit` for retired packages; osv-scanner, trivy or snyk count too (they read
`mix.lock`). Nothing reads `rebar.lock`, so Erlang alone is skipped.

## `dependency-management`

A `mix.exs` with dependencies commits `mix.lock`; a `rebar.config` with `deps` commits `rebar.lock`.

## `committed-artifacts`

`_build/` (and `.beam` files), a Mix project's `deps/`, and crash dumps (`erl_crash.dump`, `rebar3.crashdump`).

## `license`

`licenses:` in `mix.exs`'s package metadata.

## `vcs-ignore`

`_build/`, `deps/` (Mix) and `erl_crash.dump`, as in the `mix new` and `rebar3 new` ignore files.

## `function-limits`

Erlang: lizard with a length limit. Elixir-only projects are skipped: no tool measures Elixir functions.
