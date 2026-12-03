"""The dependency updates question: is everything the project depends on that an updater can update updated?

Asked of each language, in each unit that has it as the product's: the dependencies its manifests declare, named by
their package manager. And of the project as a whole: the versioned references its CI and pre-commit reuse (actions,
orbs, components, hook repositories), named by what reuses them. Each is updated when a configured updater updates
it there (upstream #581, #623). Which updater updates what, by which of its names, is policy
(policy/dependency_updates.toml); what no updater can update is not asked.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from fnmatch import fnmatchcase

from project_validator import policy_tables
from project_validator.core import Detail
from project_validator.facts import ActionStep, CiConfiguration, CiJob, Facts, Origin, StepReference, Unknown
from project_validator.facts.dependencies import directory_of
from project_validator.facts.roles import role
from project_validator.facts.tools import within
from project_validator.facts.updates import (
    AZURE_IMAGES,
    CIRCLECI_IMAGES,
    GITHUB_ACTIONS,
    GITHUB_IMAGES,
    GITLAB_IMAGES,
    PRE_COMMIT_HOOKS,
    Reused,
    Updates,
    UpdatesNothing,
    versioned_image,
)
from project_validator.questions import Answer, LanguageAnswers, Question, answer_dict, units_of, unread
from project_validator.questions.dependencies import declared_in
from project_validator.questions.pinning import LOCAL_PREFIXES
from project_validator.tools.updaters import (
    DEPENDABOT,
    DEPENDABOT_FILES,
    RENOVATE,
    RENOVATE_FILES,
    SCALA_STEWARD,
    SCALA_STEWARD_ACTION,
    SCALA_STEWARD_FILES,
)

# Where each updater reads its configuration: a file of the same name elsewhere configures nothing.
_READ_FROM = frozenset((*DEPENDABOT_FILES, *RENOVATE_FILES, *SCALA_STEWARD_FILES))
PRE_COMMIT_CI = "pre-commit.ci"
# The configuration pre-commit and pre-commit.ci read: the root's.
_PRE_COMMIT_FILES = frozenset({".pre-commit-config.yaml", ".pre-commit-config.yml"})
_WORKFLOWS = ".github/workflows/"


def _table() -> Mapping[str, Mapping[str, object]]:
    return policy_tables.load("dependency_updates")


def _strings(found: object) -> tuple[str, ...]:
    return tuple(str(item) for item in found) if isinstance(found, list) else ()


def updated_by(subject: str) -> dict[str, tuple[str, ...]]:
    """The updaters that can update `subject` (a package manager, a kind of reference), each with the names it updates
    it by; none when no updater can."""
    found = _table()["updated_by"].get(subject)
    return {str(updater): _strings(names) for updater, names in found.items()} if isinstance(found, Mapping) else {}


def off_by_default() -> frozenset[str]:
    """The Renovate managers that are off unless turned on."""
    return frozenset(_strings(_table()["renovate"]["off_by_default"]))


def _exact(subject: str) -> bool:
    return subject in _strings(_table()["dependabot"]["exact_directories"])


def _reaches(pattern: str, directory: str, *, exact: bool) -> bool:
    """Whether an entry's directory (or glob of directories) is `directory`, or, unless `exact`, above it."""
    if not set("*?[") & set(pattern):
        return pattern == directory if exact else within(directory, pattern)
    parts = directory.split("/") if directory != "." else []
    ends = (len(parts),) if exact else range(len(parts), -1, -1)
    return any(fnmatchcase("/".join(parts[:end]) or ".", pattern) for end in ends)


@dataclass(frozen=True, slots=True)
class Updater:
    """One configured updater, as the facts show it: a Dependabot entry, a Renovate configuration, Scala Steward,
    pre-commit.ci."""

    name: str
    origin: Origin
    fact: Updates | None = None

    def _runs(self, manager: str) -> bool:
        """Whether Renovate's configuration leaves `manager` on."""
        settings = self.fact
        if settings is None or not settings.enabled or manager in settings.off:
            return False
        if settings.only is not None and manager not in settings.only:
            return False
        return manager in settings.on or manager not in off_by_default()

    def updates(self, subject: str, directory: str) -> bool:
        """Whether it updates `subject` in `directory`."""
        names = updated_by(subject).get(self.name, ())
        if self.name == DEPENDABOT and self.fact is not None:
            exact = _exact(subject)
            reached = any(_reaches(pattern, directory, exact=exact) for pattern in self.fact.directories)
            return self.fact.ecosystem in names and reached
        if self.name == RENOVATE:
            return any(self._runs(name) for name in names)
        return bool(names)

    @property
    def label(self) -> str:
        """How the updater is named for what it updates: `Dependabot (pip)`, `Renovate`."""
        return f"{self.name} ({self.fact.ecosystem})" if self.name == DEPENDABOT and self.fact else self.name


def _updaters(facts: Facts) -> Iterator[Updater]:
    """Every updater the project configures where the updater reads it, the Scala Steward action CI runs, and
    pre-commit.ci when the project's pre-commit configuration is configured for it."""
    for fact in facts.of(Updates):
        if fact.origin.path in _READ_FROM:
            yield Updater(name=fact.updater, origin=fact.origin, fact=fact)
    for step in facts.of(ActionStep):
        if step.uses.partition("@")[0] == SCALA_STEWARD_ACTION:
            yield Updater(name=SCALA_STEWARD, origin=step.origin)
    for configuration in facts.of(CiConfiguration):
        if configuration.provider == PRE_COMMIT_CI:
            yield Updater(name=PRE_COMMIT_CI, origin=configuration.origin)


@dataclass(frozen=True, slots=True, kw_only=True)
class Configured:
    """What the project configures, for every answer: its updaters, the files that update nothing, and what could not
    be read of them."""

    updaters: tuple[Updater, ...]
    empty: tuple[str, ...]
    unknowns: tuple[Detail, ...]

    def files(self) -> tuple[Detail, ...]:
        """The updaters' configuration files, each once, about the file as a whole."""
        return tuple(Detail.whole(path) for path in dict.fromkeys(updater.origin.path for updater in self.updaters))

    def updating(self, subject: str, directory: str) -> tuple[str, ...]:
        """How each updater that updates `subject` in `directory` is named, each once."""
        return tuple(dict.fromkeys(found.label for found in self.updaters if found.updates(subject, directory)))

    def configures(self, updater: str) -> bool:
        return any(found.name == updater for found in self.updaters)


def configured(facts: Facts) -> Configured:
    """What the project configures, as the facts show it."""
    unknowns = (fact for fact in facts.of(Unknown) if DEPENDABOT in fact.tools and fact.origin.path in DEPENDABOT_FILES)
    return Configured(
        updaters=tuple(_updaters(facts)),
        empty=tuple(fact.origin.path for fact in facts.of(UpdatesNothing) if fact.origin.path in _READ_FROM),
        unknowns=tuple(unread(fact) for fact in unknowns),
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Updatable:
    """Something an updater can update (`subject`: a package manager, a kind of reference) in `directory`, written in
    `paths`, and what updates it there (none: nothing configured does)."""

    subject: str
    directory: str
    paths: tuple[str, ...]
    by: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {"subject": self.subject, "directory": self.directory, "paths": list(self.paths), "by": list(self.by)}


def _updatable(subject: str, directory: str, paths: Iterable[str], found: Configured) -> Updatable:
    paths_ = tuple(dict.fromkeys(paths))
    return Updatable(subject=subject, directory=directory, paths=paths_, by=found.updating(subject, directory))


def _answer(found: Iterable[Updatable], unknowns: tuple[Detail, ...]) -> Answer:
    """Yes when everything is updated; no when something is not; unknown when a configuration that could not be read
    might update it."""
    if all(updatable.by for updatable in found):
        return Answer.YES
    return Answer.UNKNOWN if unknowns else Answer.NO


@dataclass(frozen=True, slots=True, kw_only=True)
class UpdatesAnswer:
    """Whether the dependencies of `language` in `unit` are updated: each manifest an updater can update (`found`,
    by its manager), and the managers its manifests are declared for (`declared`). Impossible when no updater can
    update any of them (R packages); yes when nothing is declared."""

    language: str
    unit: str = "."
    answer: Answer
    found: tuple[Updatable, ...] = ()
    declared: tuple[str, ...] = ()
    configured: Configured

    def as_dict(self) -> dict[str, object]:
        return answer_dict(
            self,
            self.answer,
            declared=list(self.declared),
            found=[updatable.as_dict() for updatable in self.found],
            unknowns=list(self.configured.unknowns),
        )


def updates_answer(language: str, facts: Facts, unit: str = ".") -> UpdatesAnswer:
    """Whether `language`'s dependencies in `unit` are updated automatically."""
    found = configured(facts)
    declared = tuple(dict.fromkeys(declared_in(language, facts, unit)))
    updatable = tuple(
        _updatable(manager, directory_of(path), (path,), found) for manager, path in declared if updated_by(manager)
    )
    answer = Answer.IMPOSSIBLE if declared and not updatable else _answer(updatable, found.unknowns)
    return UpdatesAnswer(
        language=language,
        unit=unit,
        answer=answer,
        found=updatable,
        declared=tuple(dict.fromkeys(manager for manager, _ in declared)),
        configured=found,
    )


def dependency_updates(language: str, facts: Facts) -> LanguageAnswers[UpdatesAnswer]:
    """For a language: whether its dependencies are updated automatically in each unit that has it as the product's.
    Auxiliary code alone (a test's fixture manifests) is not asked: an updater is for what the product depends on."""
    return LanguageAnswers(
        language=language, units=tuple(updates_answer(language, facts, unit) for unit in units_of(language, facts))
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ReusedAnswer:
    """Whether the references of one kind (`language`: GitHub Actions, CircleCI orbs, pre-commit hooks) the project
    reuses are updated, in each directory an updater reads them from."""

    language: str
    unit: str = "."
    answer: Answer
    found: tuple[Updatable, ...] = ()
    configured: Configured

    def as_dict(self) -> dict[str, object]:
        return answer_dict(
            self,
            self.answer,
            found=[updatable.as_dict() for updatable in self.found],
            unknowns=list(self.configured.unknowns),
        )


def _github_directory(path: str) -> str:
    """Where Dependabot reads a GitHub reference from: `/` for the workflows, a composite action's own directory."""
    return "." if path.startswith(_WORKFLOWS) else directory_of(path)


# The kind of the images each provider's jobs run in and beside (`CiJob.image`, `services`), as updaters read them.
_JOB_IMAGES = {
    "GitHub Actions": GITHUB_IMAGES,
    "GitLab CI": GITLAB_IMAGES,
    "CircleCI": CIRCLECI_IMAGES,
    "Azure Pipelines": AZURE_IMAGES,
}


def _not_judged(path: str) -> bool:
    """Whether a reference is in code the project does not run as its own (a test's fixture, a template, an example,
    vendored code: policy/dependency_updates.toml)."""
    return role(path) in _strings(_table()["reused"]["not_judged_roles"])


def _github_references(facts: Facts) -> Iterator[tuple[str, str, str]]:
    """GitHub's `uses:`: an action or reusable workflow, or a container image (`docker://`); the project's own are
    no references."""
    for fact in facts.of(StepReference):
        path, reference = fact.origin.path, fact.reference
        if reference.startswith("docker://"):
            if versioned_image(reference.removeprefix("docker://")):
                yield GITHUB_IMAGES, ".", path
        elif not reference.startswith(LOCAL_PREFIXES):
            yield GITHUB_ACTIONS, _github_directory(path), path


def _job_images(facts: Facts) -> Iterator[tuple[str, str, str]]:
    for job in facts.of(CiJob):
        if (kind := _JOB_IMAGES.get(job.provider)) is not None:
            images = (*((job.image,) if job.image else ()), *job.services)
            yield from ((kind, ".", job.origin.path) for image in images if versioned_image(image))


def _references(facts: Facts) -> Iterator[tuple[str, str, str]]:
    """(kind, directory, path) of each versioned reference the project reuses, outside code it does not run as its own:
    GitHub's `uses:`, the images CI jobs run in, and what the readers recorded as reused. A pre-commit configuration
    other than the root's is not pre-commit's."""
    found = (
        *_github_references(facts),
        *_job_images(facts),
        *(
            (fact.kind, directory_of(fact.origin.path), fact.origin.path)
            for fact in facts.of(Reused)
            if fact.kind != PRE_COMMIT_HOOKS or fact.origin.path in _PRE_COMMIT_FILES
        ),
    )
    return (reference for reference in found if not _not_judged(reference[2]))


def reused_answers(facts: Facts) -> tuple[ReusedAnswer, ...]:
    """For each kind of reference the project reuses (every kind is one an updater can update: the policy table names
    them all), whether it is updated, in the order the kinds are first found."""
    found = configured(facts)
    places: dict[str, dict[str, list[str]]] = {}
    for kind, directory, path in _references(facts):
        places.setdefault(kind, {}).setdefault(directory, []).append(path)
    answers = []
    for kind, directories in places.items():
        updatable = tuple(_updatable(kind, directory, paths, found) for directory, paths in directories.items())
        answer = _answer(updatable, found.unknowns)
        answers.append(ReusedAnswer(language=kind, answer=answer, found=updatable, configured=found))
    return tuple(answers)


DEPENDENCY_UPDATES_QUESTION = Question(
    name="dependency-updates",
    description="Does an automated updater update each language's dependencies in each unit?",
    answer=dependency_updates,
)

__all__ = [
    "DEPENDENCY_UPDATES_QUESTION",
    "PRE_COMMIT_CI",
    "Configured",
    "ReusedAnswer",
    "Updatable",
    "Updater",
    "UpdatesAnswer",
    "configured",
    "dependency_updates",
    "off_by_default",
    "reused_answers",
    "updated_by",
    "updates_answer",
]
