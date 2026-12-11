# Lua

Learn more: [Lua](https://www.lua.org/).

Recognised by `.lua` (Luau `.luau`, Teal `.tl`) sources and LuaRocks `*.rockspec` files; a project without a rockspec (a
Neovim plugin) is Lua too.

## `tests-run`

busted specs (`spec/**/*_spec.lua`, or `tests/` for plenary.nvim), run by `busted`, `luarocks test`, or `nvim --headless
-c "PlenaryBustedDirectory tests"`.

## `coverage`

luacov (lines, the finest Lua has): `busted --coverage` (`-c`, or `coverage = true` in `.busted`), `luarocks test --
--coverage`, or `luacov`.

## `platform-matrix`

The toolchains are Lua versions and implementations (`5.1` to `5.4`, `luajit-2.1`, `luajit-openresty`):
leafo/gh-actions-lua's `luaVersion` or a `lua-version` input. For a Neovim plugin, the Neovim version
rhysd/action-setup-vim installs.

## `compiler-warnings`

luacheck (`.luacheckrc`) or selene (`selene.toml`).

## `code-formatting`

`stylua --check` (or `JohnnyMorganz/stylua-action` with `args: --check .`, or the `stylua` pre-commit hooks).
`stylua.toml` is optional.

## `static-analysis`

luacheck, or selene with a `selene.toml` naming the standard library (`std = "lua54"`).

## `copy-paste-detection`

PMD CPD (`pmd cpd`) or jscpd with a `threshold`.

## `type-checking`

`lua-language-server --check .` on LuaCATS annotations (`.luarc.json`), emmylua_check (`.emmyrc.json`), luau-analyze for
Luau, or `tl check` for Teal.

## `security-scanning`

semgrep failing on findings.

## `committed-artifacts`

`lua_modules/`, `.luarocks/`, `luacov.stats.out` and `luacov.report.out`.

## `vcs-ignore`

`lua_modules/` or `.luarocks/` when there is a rockspec, and `luacov.*.out`.

## `function-limits`

lizard.

## Not judged

Hardening, build types, extensions, sanitizers, fuzzing and mutation testing; `dependency-management` (no common lock
file); `dependency-audit` (no auditor reads rockspecs); `warnings-as-errors` (luacheck and selene already fail on a
warning).
