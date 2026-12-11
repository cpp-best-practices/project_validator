# Nix

Learn more: [Nix](https://nixos.org/).

Recognised by `flake.nix`, `default.nix`, `shell.nix` and `.nix` sources.

Commands nix runs are followed (`nix run nixpkgs#statix -- check .`, `nix develop -c <command>`, `nix shell … -c
<command>`, `devenv shell -- <command>`), but not `nix-shell --run "…"`. With treefmt (`nix fmt` or `treefmt`), the
tools in `treefmt.toml` or a treefmt-nix module (`programs.statix.enable = true;`) count as run. Without a
`.pre-commit-config.yaml`, `pre-commit run` runs the hooks `devenv.nix` enables.

## `tests-run`

A flake's `checks` output, built by `nix flake check` (or `nix build .#checks.<system>.<check>`).

## `code-formatting`

nixfmt, nixpkgs-fmt or alejandra with `--check`; `nix fmt -- --check .`; or treefmt with `--fail-on-change` or `--ci`.

## `static-analysis`

statix (`statix check .`) and deadnix (`deadnix .`).

## `copy-paste-detection`

jscpd with a `threshold`.

## `compiler-warnings`

Both statix and deadnix (Nix has no compiler warnings).

## `warnings-as-errors`

`statix check` fails on any finding; deadnix needs `--fail` (`-f`).

## `platform-matrix`

Instead of toolchains, the systems built for: those a job names (`x86_64-linux`, `aarch64-linux`, `aarch64-darwin`),
else the runner's.

## `vcs-ignore`

`result` and `result-*`.

## `committed-artifacts`

A `result` symlink.

## Not judged

`coverage` (no tool); `flake.lock` (#24).
