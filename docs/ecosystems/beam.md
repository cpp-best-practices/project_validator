# BEAM

Learn more: [BEAM](https://en.wikipedia.org/wiki/BEAM_(Erlang_virtual_machine)), [Elixir](https://elixir-lang.org/),
[Erlang](https://www.erlang.org/).

Elixir and Erlang, recognised by `.ex`, `.exs`, `.erl` and `.hrl` sources and by Mix (`mix.exs`; each umbrella
application is a unit), rebar3 (`rebar.config`) and erlang.mk. A Mix project compiles the Erlang in its `src/` too, so
its tests, coverage, Dialyzer and dependency audit count for both languages.

Each task of a command counts (`mix do format --check-formatted, credo --strict`; `rebar3 do eunit, ct, cover`), and a
`mix.exs` alias counts for the tasks it lists.

## `tests-run`

Elixir: ExUnit tests (`test/**/*_test.exs`) run by `mix test` or an excoveralls task. Erlang: EUnit (`*_test()`
functions) or Common Test (`*_SUITE.erl`) run by `rebar3 eunit` or `rebar3 ct`.

## `coverage`

Lines (`cover` measures nothing finer): `mix test --cover`, excoveralls (`mix coveralls`, `mix coveralls.json`, ...),
`rebar3 cover`, or `rebar3 eunit --cover` / `ct --cover`.

## `platform-matrix`

The toolchains are Erlang/OTP and Elixir versions: erlef/setup-beam's `otp-version` and `elixir-version`, or the
`erlang`, `elixir` and `hexpm/elixir` image tags. A job naming both counts each Elixir/OTP pairing once.

## `compiler-warnings`

Elixir: `mix credo --strict` (or `strict: true` in `.credo.exs`). Erlang: optional warnings in `erl_opts`
(`warn_missing_spec`, `warn_export_vars`, ...; `erlc_options` in `mix.exs`) and elvis (`rebar3 lint` or `elvis rock`).

## `warnings-as-errors`

Elixir: `mix compile --warnings-as-errors` (or `mix test --warnings-as-errors`), or `elixirc_options:
[warnings_as_errors: true]`. Erlang: `warnings_as_errors` in `erl_opts` or `erlc_options`, or `erlc -Werror`.

## `code-formatting`

Elixir: `mix format --check-formatted`; `.formatter.exs`. Erlang: erlfmt, as `rebar3 fmt --check` or `erlfmt --check`.

## `static-analysis`

Elixir: Credo (`mix credo`; `.credo.exs`). Erlang: elvis (with `elvis.config`) or `rebar3 xref`.

## `copy-paste-detection`

jscpd with a `threshold`.

## `type-checking`

Dialyzer for both: `mix dialyzer` (dialyxir) or `rebar3 dialyzer`. Strict mode: its optional warnings (`dialyzer:
[flags: [:underspecs, :unmatched_returns]]` in `mix.exs`, `{dialyzer, [{warnings, [...]}]}` in `rebar.config`).
eqWAlizer (`elp eqwalize-all`) counts for Erlang.

## `security-scanning`

Sobelow (`mix sobelow --exit`, or `sobelow/action`) or semgrep failing on findings. Erlang alone is skipped: no
scanner reads it.

## `dependency-audit`

`mix deps.audit` (mix_audit) or `mix hex.audit`; osv-scanner, trivy and snyk read `mix.lock`. Erlang alone is skipped:
nothing reads `rebar.lock`.

## `dependency-management`

A committed `mix.lock` or `rebar.lock` where the build file has dependencies.

## `committed-artifacts`

`_build/`, `*.beam`, a Mix project's `deps/`, `erl_crash.dump` and `rebar3.crashdump`.

## `license`

`licenses:` in `mix.exs`'s package metadata.

## `vcs-ignore`

`_build/`, `deps/` (Mix) and `erl_crash.dump`.

## `function-limits`

Erlang: lizard. Elixir alone is skipped: no tool measures its functions.

## Not judged

Hardening, build types, extensions, sanitizers, fuzz testing and mutation testing.
