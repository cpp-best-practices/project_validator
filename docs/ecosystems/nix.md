# Nix

Learn more: [Nix](https://nixos.org/).

Recognised by `flake.nix`, `default.nix`, `shell.nix` and `.nix` sources. A CI job uses Nix when it runs `nix`,
`nix-build`, `nix-shell`, a tool below or `cachix`, or installs it with `cachix/install-nix-action`,
`DeterminateSystems/nix-installer-action` or `nixbuild/nix-quick-install-action`.

## `tests-run`

A flake's `checks` output, built by `nix flake check` (or `nix build .#checks.<system>.<check>`).

## `code-formatting`

nixfmt, nixpkgs-fmt or alejandra with `--check`; or `nix fmt` with `--check` (or treefmt's `--fail-on-change`) passed
through: `nix fmt -- --check .`.

With treefmt (`nix fmt` or `treefmt`), the tools it runs count as run: those in `treefmt.toml`, or the programs a
treefmt-nix module enables (`programs.statix.enable = true;` in `treefmt.nix` or `nix/treefmt.nix`). With `--ci`, any
change fails the run.

## `static-analysis`

statix (`statix check .`) and deadnix (`deadnix .`).

## `compiler-warnings`

Both statix and deadnix in CI (Nix has no compiler warnings).

## `warnings-as-errors`

`statix check` fails on any finding; deadnix needs `--fail` (`-f`).

## `platform-matrix`

Besides the OS, the axis is the system built for: the ones a job names (`x86_64-linux`, `aarch64-linux`,
`aarch64-darwin`), else the runner's (`x86_64-linux` on Linux, `aarch64-darwin` on macOS). Two OSes, two systems and
three combinations pass, e.g. a Linux job also building `aarch64-linux` (binfmt) plus a macOS job.

## `vcs-ignore`

`result` and `result-*` symlinks from `nix build`.

## `committed-artifacts`

A `result` symlink.

## Not judged

`coverage` (no tool for Nix). `flake.lock`, committed and updated automatically (`update-flake-lock`, Renovate), is a
dependency rule (#24).

Commands nix runs are followed: `nix run nixpkgs#statix -- check .`, `nix develop -c <command>`,
`nix shell … -c <command>`, devenv's `devenv [<options>] shell -- <command>`; not `nix-shell --run "…"`. Without a
committed `.pre-commit-config.yaml`, `pre-commit run` and `prek run` run the hooks `devenv.nix` enables
(`git-hooks.hooks.rustfmt.enable = true;`, or older `pre-commit.hooks`).
