# Shell

Learn more: [PowerShell](https://learn.microsoft.com/en-us/powershell/),
[Shell](https://en.wikipedia.org/wiki/Unix_shell).

Shell and PowerShell. Recognised by `.sh`, `.bash`, `.zsh`, `.zsh-theme`, `.zunit` and `.bats` sources (Shell), `.ps1`
and `.psm1` sources (PowerShell), and suffixless scripts whose shebang names a shell (`#!/usr/bin/env bash`) or
`pwsh`. Module manifests (`.psd1`) count for no language. There is no build system.

Helper scripts make Shell one of the project's languages. `--auxiliary shell` or `--auxiliary scripts/` turns its
failures into warnings.

## `tests-run`

Shell: bats (`*.bats` with `@test`), zunit (`*.zunit` with `@test`), shellspec (`spec/*_spec.sh` with `Describe` or
`It`) or shunit2 (`*_test.sh` sourcing shunit2) tests, run in CI by `bats tests`, `zunit`, `shellspec`, or the shunit2
script (`./tests/shop_test.sh`, `bash tests/shop_test.sh`, `shunit2 tests/shop_test.sh`). urchin tests are suffixless
scripts under `test/` (except `setup` and `teardown`) where CI runs `urchin` (`urchin test/fast`). A run inside a
docker or podman container counts, heuristically
(`"${RUNTIME}" run … bash -c 'cd /etc/.pihole/test && exec libs/bats/bin/bats "$@"'`).

PowerShell: Pester tests (`*.Tests.ps1` with `Describe` or `It`) run by `Invoke-Pester`.

## `coverage`

Shell: line coverage by kcov (`kcov --include-path=src coverage bats tests`, or `shellspec --kcov`); the wrapped test
run counts for `tests-run` too.

PowerShell: statement coverage by Pester: `Invoke-Pester -CodeCoverage <scripts>`, `-CI`, or
`CodeCoverage.Enabled = $true` in a `New-PesterConfiguration` (read heuristically from `.ps1` and `.psd1` files).

## `code-formatting`

Shell: shfmt with `-d` or `-l` (`shfmt -d .`); `-w` only rewrites. Settings in `.editorconfig`. Not applicable to
PowerShell: no tool checks without rewriting.

## `static-analysis`

Shell: shellcheck (`shellcheck <scripts>`, or the `ludeeus/action-shellcheck`, `reviewdog/action-shellcheck` or
`redhat-plumbers-in-action/differential-shellcheck` actions); settings in `.shellcheckrc`.

PowerShell: PSScriptAnalyzer (`Invoke-ScriptAnalyzer -Path . -Recurse`, or `microsoft/psscriptanalyzer-action`);
settings in `PSScriptAnalyzerSettings.psd1`.

## `compiler-warnings`

Shell: shellcheck in CI. PowerShell: PSScriptAnalyzer in CI.

## `warnings-as-errors`

Shell: shellcheck fails on any finding, so running it is enough; Differential ShellCheck fails only on new findings,
which counts as not enforced. PowerShell: `Invoke-ScriptAnalyzer -EnableExit`.

## Not judged

`platform-matrix`: shells have no version axis CI names (a PowerShell job's 5.1 or 7 is not recorded yet).
`function-limits`, `hardening`, `dependency-audit` and the others have no shell tool and are skipped.
