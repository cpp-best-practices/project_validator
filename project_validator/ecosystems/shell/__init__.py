"""Shell and PowerShell scripts, recognised by suffix or shebang, judged by the tools CI runs on them (bats, kcov,
shfmt, shellcheck; Pester, PSScriptAnalyzer).

Helper scripts make Shell a language of the project like any source; `--auxiliary` (`shell` or `scripts/`) turns
their failures into warnings.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import PurePosixPath

from project_validator.core import Project
from project_validator.ecosystems.model import Ecosystem, toolchain_patterns
from project_validator.facts.roles import role
from project_validator.tools.shell_scripts import SHELLS, interpreter

SHELL = "Shell"
POWERSHELL = "PowerShell"
SHELL_ONLY = frozenset({SHELL})
POWERSHELL_ONLY = frozenset({POWERSHELL})
SHELL_LANGUAGES = SHELL_ONLY | POWERSHELL_ONLY


def shebang_scripts(project: Project) -> Iterator[tuple[str, str]]:
    """Each suffixless script with its language, by shebang (a shell or `pwsh`); not tool wrappers such as `mvnw`."""
    for path in project.files():
        if PurePosixPath(path).suffix or role(path) == "vendored":
            continue
        named = interpreter(project.read_head(path, 160))
        if named in SHELLS:
            yield path, SHELL
        elif named == "pwsh":
            yield path, POWERSHELL


SHELL_ECOSYSTEM = Ecosystem(
    label="Shell",
    links={
        "PowerShell": "https://learn.microsoft.com/en-us/powershell/",
        "Shell": "https://en.wikipedia.org/wiki/Unix_shell",
    },
    languages=SHELL_LANGUAGES,
    source_suffixes={
        ".sh": SHELL,
        ".bash": SHELL,
        ".zsh": SHELL,
        ".zsh-theme": SHELL,
        ".zunit": SHELL,
        ".bats": SHELL,
        ".ps1": POWERSHELL,
        ".psm1": POWERSHELL,
    },
    # A module manifest is data, not a program.
    ambiguous_suffixes={".psd1": None},
    locate=shebang_scripts,
    # CI names no shell version; a job uses the toolchain when it runs a shell or one of its tools.
    toolchain=toolchain_patterns(
        SHELL,
        programs=(*sorted(SHELLS), "shellcheck", "shfmt", "bats", "shellspec", "shunit2", "kcov"),
        actions=("action-shellcheck", "setup-shfmt", "bats-action"),
    ),
    ci_programs=(("pwsh",), ("powershell",), ("Invoke-Pester",), ("Invoke-ScriptAnalyzer",)),
)
