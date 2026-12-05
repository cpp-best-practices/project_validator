"""CI lint question: for each CI provider used, does CI or a pre-commit hook lint its configuration? Project-wide.

Linters are found in the configuration text, so heuristic reading hides nothing; an unread command (such as another
repository's reusable workflow) may run one, making "none found" unknown.
"""

from __future__ import annotations

from dataclasses import dataclass

from project_validator.ci import CiProvider
from project_validator.components import known
from project_validator.facts import CiConfiguration, Facts
from project_validator.facts.practices import advised_names, named
from project_validator.questions import Answer, LanguageAnswers, Question, answer_dict, unknowns_for


@dataclass(frozen=True, slots=True, kw_only=True)
class ProviderLinting:
    """A CI provider used: its `linters` that run, whether any is known (`lintable`), and `hint`, how to add one."""

    provider: str
    linters: tuple[str, ...]
    lintable: bool
    hint: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class CiLintAnswer:
    """Impossible when no CI provider used has a known linter; yes when each that has one is linted."""

    language: str = ""
    unit: str = "."
    answer: Answer
    providers: tuple[ProviderLinting, ...] = ()
    unknowns: tuple[str, ...] = ()
    # Linters CI runs only where they can't fail it, with why (upstream #479).
    advisory: tuple[tuple[str, str], ...] = ()

    def advised(self) -> tuple[tuple[str, str], ...]:
        return self.advisory

    def lintable(self) -> tuple[ProviderLinting, ...]:
        return tuple(found for found in self.providers if found.lintable)

    def as_dict(self) -> dict[str, object]:
        return answer_dict(
            self,
            self.answer,
            providers={
                found.provider: {"linters": list(found.linters), "lintable": found.lintable} for found in self.providers
            },
        )


_HEURISTIC = "the jobs and commands:"


def ci_lint_answer(facts: Facts, language: str = "") -> CiLintAnswer:
    """Which CI configuration is linted, per the facts and the known providers' linters."""
    providers = {provider.name: provider for provider in known(CiProvider)}
    used = dict.fromkeys(configuration.provider for configuration in facts.of(CiConfiguration))
    found = tuple(
        ProviderLinting(
            provider=name,
            linters=tuple(named(facts, provider.linters)) if provider is not None else (),
            lintable=provider is not None and bool(provider.linters),
            hint=provider.lint_hint if provider is not None else "",
        )
        for name in used
        for provider in (providers.get(name),)
    )
    lintable = [provider for provider in found if provider.lintable]
    if not lintable:
        return CiLintAnswer(language=language, answer=Answer.IMPOSSIBLE, providers=found)
    if all(provider.linters for provider in lintable):
        return CiLintAnswer(language=language, answer=Answer.YES, providers=found)
    unknowns = _hidden(facts)
    answer = Answer.UNKNOWN if unknowns else Answer.NO
    advisory = _advised(lintable, providers, facts)
    return CiLintAnswer(language=language, answer=answer, providers=found, unknowns=unknowns, advisory=advisory)


def _advised(
    lintable: list[ProviderLinting], providers: dict[str, CiProvider], facts: Facts
) -> tuple[tuple[str, str], ...]:
    """Linters of unlinted providers that CI runs only where they can't fail it, with why (#479)."""
    return tuple(
        linter
        for provider in lintable
        if not provider.linters and (known_ := providers.get(provider.provider)) is not None
        for linter in advised_names(facts, known_.linters)
    )


def _hidden(facts: Facts) -> tuple[str, ...]:
    """Unread jobs or commands that may run a linter; heuristic "jobs and commands" unknowns hide nothing here."""
    hidden = unknowns_for((), facts, hiding=("jobs", "commands"))
    return tuple(found for found in hidden if not found.startswith(_HEURISTIC))


def ci_linting(language: str, facts: Facts) -> LanguageAnswers[CiLintAnswer]:
    return LanguageAnswers(language=language, units=(ci_lint_answer(facts, language),))


CI_LINT_QUESTION = Question(
    name="ci-lint", description="Does CI lint its own configuration, for each provider it uses?", answer=ci_linting
)

__all__ = ["CI_LINT_QUESTION", "CiLintAnswer", "ProviderLinting", "ci_lint_answer", "ci_linting"]
