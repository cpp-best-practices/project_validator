"""The pinning question: which reusable steps does CI refer to, and what is each pinned to?

Answered for the whole project, whether or not a step runs. Local steps (`./.github/actions/x`) are not references.
Yes when every reference is pinned to a full commit; the policy decides any exceptions (tags of GitHub's own actions).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from project_validator.ci import CiProvider
from project_validator.components import known
from project_validator.facts import CiConfiguration, Facts, Origin, StepReference
from project_validator.questions import Answer, LanguageAnswers, Question, answer_dict

FULL_COMMIT = re.compile(r"[0-9a-f]{40}")
SHORT_COMMIT = re.compile(r"[0-9a-f]{7,39}")
VERSION_TAG = re.compile(r"v?\d+(?:\.\d+)*(?:[-+][\w.]+)?")
# Actions GitHub itself publishes.
OFFICIAL_OWNERS = ("actions/", "github/")

UNPINNED = "not pinned"
BRANCH = "pinned to a branch"
TAG = "pinned to a tag"
SHORT = "pinned to an abbreviated commit"
MADE_UP = "pinned to a made-up commit: its SHA repeats a pattern"
# A real commit's SHA repeats no pattern this short (one digit, `0123456789`): the odds are 16**-20.
_LONGEST_PATTERN = 20


# A same-repository action or workflow (`./.github/actions/x`, `$/.github/workflows/w.yml`) runs at the triggering
# commit: nothing to pin.
LOCAL_PREFIXES = ("./", "$/")


def pinning(reference: str) -> str | None:
    """How loosely `reference` is pinned; None when it is pinned to a commit (or a digest) or is local."""
    if reference.startswith(LOCAL_PREFIXES):
        return None
    if reference.startswith("docker://"):
        return None if "@sha256:" in reference else TAG
    _, _, ref = reference.partition("@")
    if not ref:
        return UNPINNED
    if FULL_COMMIT.fullmatch(ref):
        return MADE_UP if _repeats(ref) else None
    if SHORT_COMMIT.fullmatch(ref):
        return SHORT
    return TAG if VERSION_TAG.fullmatch(ref) else BRANCH


def _repeats(sha: str) -> bool:
    """Whether `sha` repeats a pattern of at most `_LONGEST_PATTERN` characters (upstream #480: `0000…`, `0123…`).

    Checking the SHA really exists would need the network.
    """
    return any(sha[period:] == sha[:-period] for period in range(1, _LONGEST_PATTERN + 1))


@dataclass(frozen=True, slots=True, kw_only=True)
class Reference:
    """A step reference in CI file `path`: `how` loosely it is pinned (None: to a commit), whether GitHub publishes
    it, and where the file first writes it."""

    path: str
    reference: str
    how: str | None
    official: bool
    origin: Origin


@dataclass(frozen=True, slots=True, kw_only=True)
class PinningAnswer:
    """Yes when every reference is pinned to a commit; impossible when no CI provider used has reusable steps."""

    language: str = ""
    unit: str = "."
    answer: Answer
    references: tuple[Reference, ...] = ()

    def loose(self) -> tuple[Reference, ...]:
        return tuple(reference for reference in self.references if reference.how)

    def as_dict(self) -> dict[str, object]:
        return answer_dict(
            self,
            self.answer,
            references=[
                {"path": found.path, "reference": found.reference, "pinning": found.how} for found in self.references
            ],
        )


def _has_reusable_steps(facts: Facts) -> bool:
    providers = {provider.name: provider for provider in known(CiProvider)}
    used = (providers.get(configuration.provider) for configuration in facts.of(CiConfiguration))
    return any(provider is not None and provider.step_references is not None for provider in used)


def pinning_answer(facts: Facts, language: str = "") -> PinningAnswer:
    """What CI's reusable steps are pinned to."""
    if not _has_reusable_steps(facts):
        return PinningAnswer(language=language, answer=Answer.IMPOSSIBLE)
    # A local composite action's references are recorded per job using it; count them once.
    written: dict[tuple[str, str], Origin] = {}
    for fact in facts.of(StepReference):
        written.setdefault((fact.origin.path, fact.reference), fact.origin)
    references = tuple(
        Reference(
            path=path,
            reference=reference,
            how=pinning(reference),
            official=reference.startswith(OFFICIAL_OWNERS),
            origin=origin,
        )
        for (path, reference), origin in written.items()
        if not reference.startswith(LOCAL_PREFIXES)
    )
    loose = any(reference.how for reference in references)
    return PinningAnswer(language=language, answer=Answer.NO if loose else Answer.YES, references=references)


def pinned_steps(language: str, facts: Facts) -> LanguageAnswers[PinningAnswer]:
    return LanguageAnswers(language=language, units=(pinning_answer(facts, language),))


PINNING_QUESTION = Question(
    name="action-pinning",
    description="Which reusable steps does CI refer to, and what is each pinned to?",
    answer=pinned_steps,
)

__all__ = [
    "BRANCH",
    "MADE_UP",
    "PINNING_QUESTION",
    "SHORT",
    "TAG",
    "UNPINNED",
    "PinningAnswer",
    "Reference",
    "pinned_steps",
    "pinning",
    "pinning_answer",
]
