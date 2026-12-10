"""For the shells' `compiler-warnings`: each unit's scripts and what of strict mode each lacks (read by
`ecosystems.shell.strict`)."""

from __future__ import annotations

from dataclasses import dataclass

from project_validator.ecosystems.shell import SHELL_LANGUAGES
from project_validator.ecosystems.shell.strict import StrictMode
from project_validator.facts import Facts
from project_validator.facts.auxiliary import selectors
from project_validator.facts.structure import Unit
from project_validator.facts.tools import owner
from project_validator.questions import LanguageAnswers, units_of

# The languages whose `compiler-warnings` is strict mode.
STRICT_MODE_LANGUAGES = SHELL_LANGUAGES


@dataclass(frozen=True, slots=True, kw_only=True)
class StrictModeAnswer:
    """The scripts of `language` in `unit`, each with what of strict mode it lacks."""

    language: str
    unit: str
    scripts: tuple[tuple[str, str], ...]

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
    answers = tuple(
        StrictModeAnswer(language=language, unit=unit, scripts=tuple(sorted(scripts)))
        for unit, scripts in sorted(by_unit.items())
    )
    if units_of(language, facts):  # product code has the language: judge its units at full strength
        return LanguageAnswers(language=language, units=answers)
    return LanguageAnswers(
        language=language, units=answers, auxiliary={unit: tuple(sorted(by)) for unit, by in auxiliary.items()}
    )


__all__ = ["STRICT_MODE_LANGUAGES", "StrictModeAnswer", "strict_mode_answers"]
