"""Shell strict mode, read (ground-truth rule 1): the shells' `compiler-warnings` is strict mode in every script with a
shebang (PowerShell: every `.ps1`): `set -euo pipefail` (bash, zsh, ksh), `set -eu` (sh, dash), shebang flags
counting; `Set-StrictMode -Version Latest` and `$ErrorActionPreference = 'Stop'` (PowerShell). A later `set +e` or
`set +u` undoes it."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath

from project_validator.core import Context
from project_validator.ecosystems.shell import POWERSHELL, SHELL
from project_validator.facts import Fact, Origin
from project_validator.facts.roles import role
from project_validator.facts.settings import SettingsReader
from project_validator.facts.structure import CONFIGURATION_DIRECTORIES, PRODUCT_HIDDEN
from project_validator.tools.shell_scripts import interpreter

# What each shell needs set: bash and zsh need pipefail too; POSIX sh has none to set.
_NEEDS = {"bash": "euo pipefail", "zsh": "euo pipefail", "ksh": "euo pipefail", "sh": "eu", "dash": "eu"}
_SET = re.compile(r"^[ \t]*set[ \t]+((?:[-+][A-Za-z]+(?:[ \t]+(?:pipefail|errexit|nounset))?[ \t]*)+)", re.M)
_SHEBANG_FLAGS = re.compile(r"\A#!.*?[ \t](-[A-Za-z]+)")


@dataclass(frozen=True, slots=True, kw_only=True)
class StrictMode(Fact):
    """A script with a shebang (or a `.ps1`), its language, and what of strict mode it lacks ("" when strict)."""

    language: str
    lacks: str


def _posix_lacks(text: str, shell: str) -> str:
    needs = _NEEDS.get(shell, "eu")
    on: set[str] = set()
    if match := _SHEBANG_FLAGS.match(text):
        on |= set(match[1][1:])
    for found in _SET.finditer(text):
        _set(found[1].split(), on)
    missing = [flag for flag in ("e", "u") if flag in needs and flag not in on]
    if "pipefail" in needs and "pipefail" not in on:
        missing.append("-o pipefail")
    return " ".join(f"-{flag}" if len(flag) == 1 else flag for flag in missing)


def _set(words: list[str], on: set[str]) -> None:
    """Turn the flags in `on` on or off as a `set` command's `words` say."""
    for index, word in enumerate(words):
        following = words[index + 1] if index + 1 < len(words) else ""
        option = {"pipefail": "pipefail", "errexit": "e", "nounset": "u"}.get(following)
        if word.startswith("-"):
            on |= set(word[1:]) - {"o"}
            if "o" in word and option:  # `-o pipefail`, `-euo pipefail`
                on.add(option)
        elif word.startswith("+"):
            on -= set(word[1:]) - {"o"}
            if "o" in word and option:
                on.discard(option)


def _powershell_lacks(text: str) -> str:
    missing = []
    if not re.search(r"(?im)^\s*Set-StrictMode\s+-Version\s+(Latest|[3-9])", text):
        missing.append("Set-StrictMode -Version Latest")
    if not re.search(r"(?im)^\s*\$ErrorActionPreference\s*=\s*['\"]Stop['\"]", text):
        missing.append("$ErrorActionPreference = 'Stop'")
    return ", ".join(missing)


def _read(context: Context) -> Iterator[Fact]:
    project = context.project
    # The hidden folders whose files are the project's (`.clusterfuzzlite/build.sh`), as for its sources.
    for path in project.files(hidden=CONFIGURATION_DIRECTORIES | PRODUCT_HIDDEN):
        if role(path) == "vendored":
            continue
        suffix = PurePosixPath(path).suffix.lower()
        if suffix == ".ps1":
            text = project.read_text(path)
            yield StrictMode(origin=Origin(path=path), language=POWERSHELL, lacks=_powershell_lacks(text))
            continue
        if suffix not in ("", ".sh", ".bash", ".zsh", ".ksh"):
            continue
        head = project.read_head(path, 160)
        shell = interpreter(head)
        if shell not in _NEEDS:
            continue
        text = project.read_text(path)
        yield StrictMode(origin=Origin(path=path), language=SHELL, lacks=_posix_lacks(text, shell))


STRICT_MODE_READER = SettingsReader(name="shell strict mode", files=(), read_project=_read)


__all__ = ["STRICT_MODE_READER", "StrictMode"]
