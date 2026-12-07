"""Shell strict mode (ground-truth rule 1): the shells' `compiler-warnings` is strict mode in every script with a
shebang (PowerShell: every `.ps1`): `set -euo pipefail` (bash, zsh, ksh), `set -eu` (sh, dash), shebang flags
counting; `Set-StrictMode -Version Latest` and `$ErrorActionPreference = 'Stop'` (PowerShell). A later `set +e` or
`set +u` undoes it."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath

from project_validator.core import Context, Result
from project_validator.ecosystems.shell import POWERSHELL, SHELL, SHELL_LANGUAGES
from project_validator.facts import Fact, Facts, Origin
from project_validator.facts.auxiliary import selectors
from project_validator.facts.roles import role
from project_validator.facts.settings import SettingsReader
from project_validator.facts.structure import CONFIGURATION_DIRECTORIES, PRODUCT_HIDDEN, Unit
from project_validator.facts.tools import owner
from project_validator.questions import LanguageAnswers, units_of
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
        words = found[1].split()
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
    missing = [flag for flag in ("e", "u") if flag in needs and flag not in on]
    if "pipefail" in needs and "pipefail" not in on:
        missing.append("-o pipefail")
    return " ".join(f"-{flag}" if len(flag) == 1 else flag for flag in missing)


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


@dataclass(frozen=True, slots=True, kw_only=True)
class StrictModeAnswer:
    """The scripts of `language` in `unit`, each with what of strict mode it lacks, and those of the whole language,
    which set the grade (ground-truth rule, 2026-12-07: judged by the share across the language's scripts)."""

    language: str
    unit: str
    scripts: tuple[tuple[str, str], ...]
    language_scripts: tuple[tuple[str, str], ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {"language": self.language, "unit": self.unit, "scripts": [list(found) for found in self.scripts]}


def strict_mode_answers(language: str, facts: Facts) -> LanguageAnswers[StrictModeAnswer]:
    units = tuple(unit.directory for unit in facts.of(Unit)) or (".",)
    by_unit: dict[str, list[tuple[str, str]]] = {}
    for found in facts.of(StrictMode):
        if found.language == language:
            by_unit.setdefault(owner(found.origin.path, units), []).append((found.origin.path, found.lacks))
    named = selectors(facts)
    auxiliary: dict[str, set[str]] = {}
    for found in facts.of(StrictMode):
        if found.language == language and (by := named.matching(found.origin.path, language)):
            auxiliary.setdefault(owner(found.origin.path, units), set()).add(by)
    every = tuple(sorted(script for scripts in by_unit.values() for script in scripts))
    answers = tuple(
        StrictModeAnswer(language=language, unit=unit, scripts=tuple(sorted(scripts)), language_scripts=every)
        for unit, scripts in sorted(by_unit.items())
    )
    if units_of(language, facts):  # product code has the language: judge its units at full strength
        return LanguageAnswers(language=language, units=answers)
    return LanguageAnswers(
        language=language, units=answers, auxiliary={unit: tuple(sorted(by)) for unit, by in auxiliary.items()}
    )


def judge_strict_mode(answer: StrictModeAnswer, *, allow_unknown: bool) -> Result:
    """The language's grade, by the share of all its scripts in strict mode: all PASS, some WARN, none FAIL; the
    details list this unit's scripts that lack it."""
    del allow_unknown
    if not answer.scripts:
        return Result.skipped("no script with a shebang")
    every = answer.language_scripts or answer.scripts
    lax = [(path, lacks) for path, lacks in answer.scripts if lacks]
    off, count = sum(1 for _path, lacks in every if lacks), len(every)
    mode = (
        "Set-StrictMode and $ErrorActionPreference = 'Stop'" if answer.language == POWERSHELL else "set -euo pipefail"
    )
    if not off:
        return Result.passed(f"strict mode is on in all {count} script(s)")
    message = (
        f"strict mode is off in all {count} script(s)"
        if off == count
        else f"strict mode is off in {off} of {count} script(s)"
    )
    if len(every) > len(answer.scripts):
        message += f"; {len(lax)} of the {len(answer.scripts)} here" if lax else "; on in all here"
    details = [f"{path}: lacks {lacks}" for path, lacks in lax[:20]]
    if len(lax) > 20:
        details.append(f"and {len(lax) - 20} more")
    hint = f"start each script with {mode}"
    if off == count:
        return Result.failed(message, *details, hint)
    return Result.warned(message, *details, hint)


__all__ = ["SHELL_LANGUAGES", "STRICT_MODE_READER", "StrictMode", "judge_strict_mode", "strict_mode_answers"]
