"""Automated dependency updates: what an update bot (Dependabot, Renovate, Scala Steward) is configured to update, and
the versioned references a project reuses that an update bot can update (a CircleCI orb, a GitLab component, a
pre-commit hook's `rev:`, a Dockerfile's base image; GitHub's `uses:` are `StepReference`s, and the images CI jobs
run in are their `CiJob`s').

What updates what is policy (policy/dependency_updates.toml), by the names each updater gives it: a Dependabot
`package-ecosystem`, a Renovate manager. The readers of the updaters' files are in `project_validator.tools.updaters`;
the references are read where their files are (the CI readers; pre-commit's by `tools.updaters`).
"""

from __future__ import annotations

from dataclasses import dataclass

from project_validator.facts import Fact

# What the references are, as the policy table names them.
GITHUB_ACTIONS = "GitHub Actions"
CIRCLECI_ORBS = "CircleCI orbs"
GITLAB_PROJECT_INCLUDES = "GitLab includes"
GITLAB_COMPONENTS = "GitLab components"
AZURE_REPOSITORIES = "Azure Pipelines repositories"
AZURE_TASKS = "Azure Pipelines tasks"
PRE_COMMIT_HOOKS = "pre-commit hooks"
# The container images what reuses them names at a version (`postgres:16`, `python:3.13-slim@sha256:…`).
GITHUB_IMAGES = "GitHub Actions images"
GITLAB_IMAGES = "GitLab images"
CIRCLECI_IMAGES = "CircleCI images"
AZURE_IMAGES = "Azure Pipelines images"
DOCKERFILE_IMAGES = "Dockerfile images"
COMPOSE_IMAGES = "Compose images"


def versioned_image(reference: str) -> bool:
    """Whether a container image reference names a version an updater can move: a tag other than `latest`, or a
    digest; not one built from variables (`${BASE}`), which the reference alone does not settle."""
    if "$" in reference or not reference.strip():
        return False
    if "@sha256:" in reference:
        return True
    _, _, tag = reference.rpartition("/")[2].partition(":")
    return bool(tag) and tag != "latest"


@dataclass(frozen=True, slots=True, kw_only=True)
class Updates(Fact):
    """An updater's configuration. A Dependabot file records one per entry of `updates`: the `ecosystem` it updates
    in `directories` (project directories, "." for the root, or globs of them), placed where the file has it. Another
    updater's file records one for the whole file, with what its settings say of the managers it runs (Renovate's):
    those turned `on` and `off`, `only` those (`enabledManagers`), or none at all (not `enabled`)."""

    updater: str
    ecosystem: str = ""
    directories: tuple[str, ...] = (".",)
    on: tuple[str, ...] = ()
    off: tuple[str, ...] = ()
    only: tuple[str, ...] | None = None
    enabled: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class UpdatesNothing(Fact):
    """An updater's configuration with nothing to update (a Dependabot file with no `updates` entries, upstream #480:
    clip, underscore and click earned the check with one)."""

    updater: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Reused(Fact):
    """A versioned reference the project reuses (`circleci/node@5.1`, a pre-commit hook repository at its `rev:`), of
    the `kind` the policy table names."""

    kind: str
    reference: str


__all__ = [
    "AZURE_IMAGES",
    "AZURE_REPOSITORIES",
    "AZURE_TASKS",
    "CIRCLECI_IMAGES",
    "CIRCLECI_ORBS",
    "COMPOSE_IMAGES",
    "DOCKERFILE_IMAGES",
    "GITHUB_ACTIONS",
    "GITHUB_IMAGES",
    "GITLAB_COMPONENTS",
    "GITLAB_IMAGES",
    "GITLAB_PROJECT_INCLUDES",
    "PRE_COMMIT_HOOKS",
    "Reused",
    "Updates",
    "UpdatesNothing",
    "versioned_image",
]
