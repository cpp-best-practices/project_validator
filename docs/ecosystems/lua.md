# Lua

Learn more: [Lua](https://www.lua.org/).

Recognised by `.lua` (Luau `.luau`, Teal `.tl`) sources and LuaRocks `*.rockspec` files; a project without a rockspec
(a Neovim plugin) is Lua too. Linters stand in for compiler warnings.

Not applicable: the C-family compiler checks (hardening, build types, extensions, sanitizers), fuzz and mutation
testing, dependency management (no common lockfile), dependency audit (no auditor reads rockspecs) and
`warnings-as-errors` (luacheck and selene already fail on a warning).

## `tests-run`

busted specs (`describe`/`it` in `spec/**/*_spec.lua`, or `tests/` for plenary.nvim), run by `busted`,
`luarocks test`, or `nvim --headless -c "PlenaryBustedDirectory tests"`.

## `coverage`

luacov line coverage (the most Lua has): `busted --coverage` (or `-c`, or `coverage = true` in `.busted`),
`luarocks test -- --coverage`, or `luacov`.

## `platform-matrix`

The toolchains are Lua versions and implementations (`5.1` to `5.4`, `luajit-2.1`, `luajit-openresty`), from
leafo/gh-actions-lua's `luaVersion` or a `lua-version` input. For a Neovim plugin, the Neovim version
rhysd/action-setup-vim installs with `neovim: true` (`Neovim stable`, `Neovim nightly`, `Neovim v0.10.0`).

## `compiler-warnings`

luacheck (`.luacheckrc`) or selene (`selene.toml`) in CI.

## `code-formatting`

StyLua with `--check` in CI (plain `stylua` rewrites): directly, `JohnnyMorganz/stylua-action` with
`args: --check .`, or the `stylua` / `stylua-check` pre-commit hooks. `stylua.toml` is optional.

## `static-analysis`

luacheck (`.luacheckrc`) or selene, whose `selene.toml` names the standard library (`std = "lua54"`).

## `type-checking`

lua-language-server on LuaCATS annotations (`lua-language-server --check .`, `.luarc.json`), emmylua_check
(`.emmyrc.json`), luau-analyze for Luau, or `tl check` (or `tl gen --check`) for Teal. `.luarc.json` with
`"diagnostics": {"enable": false}` checks nothing.

## `security-scanning`

semgrep (CodeQL and GitLab SAST do not read Lua).

## `committed-artifacts`

`lua_modules/`, `.luarocks/`, and luacov output (`luacov.stats.out`, `luacov.report.out`).

## `vcs-ignore`

`lua_modules/` or `.luarocks/` when there is a rockspec, and `luacov.*.out`.

## `function-limits`

lizard in CI with a length limit.
