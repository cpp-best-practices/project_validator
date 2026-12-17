"""Dependency audit question: per language and unit, does CI check dependencies for known vulnerabilities?"""

from __future__ import annotations

from dataclasses import dataclass, fields

from project_validator.facts import Facts
from project_validator.facts.audit import AUDIT, RUNS
from project_validator.facts.dependencies import known_package_managers
from project_validator.questions import EVERY_KIND, Answer, LanguageAnswers, Question
from project_validator.questions.dependencies import dependency_answer
from project_validator.questions.tooling import ToolAnswer, aspect_answers


@dataclass(frozen=True, slots=True, kw_only=True)
class AuditAnswer(ToolAnswer):
    """Whether CI audits the language's dependencies in the unit. `none_declared`: a tool audits the language, its
    package managers are known and the unit declares nothing for any, so there is nothing to audit (#722)."""

    none_declared: bool

    def as_dict(self) -> dict[str, object]:
        # Only where it is so, as the tool answer's other occasional fields are.
        return {**ToolAnswer.as_dict(self), **({"none_declared": True} if self.none_declared else {})}


_audited = aspect_answers(AUDIT, RUNS)


def dependency_audit(language: str, facts: Facts) -> LanguageAnswers[AuditAnswer]:
    """Whether CI audits `language`'s dependencies in each unit that has it, with whether the unit declares any."""
    found = _audited(language, facts)
    return LanguageAnswers(
        language=found.language,
        units=tuple(audit_answer(unit, facts) for unit in found.units),
        auxiliary=found.auxiliary,
    )


def audit_answer(asked: ToolAnswer, facts: Facts) -> AuditAnswer:
    """`asked`, with whether the unit declares no dependencies: not so where no tool audits the language, no package
    manager of it is known (a Dockerfile's packages), or a manifest could not be read."""
    found = dependency_answer(asked.language, facts, known_package_managers(), asked.unit, asked.auxiliary)
    possible = Answer.IMPOSSIBLE not in (asked.answer, found.answer)
    none = possible and not found.declared and not found.unknowns
    return AuditAnswer(**{field.name: getattr(asked, field.name) for field in fields(asked)}, none_declared=none)


DEPENDENCY_AUDIT_QUESTION = Question(
    name="dependency-audit",
    description="Does CI check each language's dependencies in each unit against known vulnerabilities?",
    answer=dependency_audit,
    kinds=EVERY_KIND,
)

__all__ = ["DEPENDENCY_AUDIT_QUESTION", "AuditAnswer", "audit_answer", "dependency_audit"]
