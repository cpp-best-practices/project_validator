- **Dockerfiles: shell strict mode in every `RUN`; shell strict mode follows the core rule** (#688): `compiler-warnings`
  asks each `RUN` to stop on its first failure (`set -e`, a `SHELL` with `-e`, or one command or an `&&` chain), else
  FAIL; pipefail is left to the linter (hadolint's DL4006). A shell script that stops on the first failure (`-e`;
  PowerShell's `$ErrorActionPreference = 'Stop'`) but lacks `-u`, pipefail or `Set-StrictMode` now warns.
