"""The automated dependency updaters' configuration files, read as `Updates` facts (see
`project_validator.facts.updates`): Dependabot's entries, each with its ecosystem and directories; Renovate's file,
with the managers its settings turn on and off; Scala Steward's file. And the `Reused` references an updater can
move: pre-commit's hook repositories, a Docker container action's image, a Compose file's images (a Dockerfile's base
images are the Docker profile's).

The readers read these names in any directory, as every settings reader does; only the places each updater reads
(`DEPENDABOT_FILES`, `RENOVATE_FILES`, `SCALA_STEWARD_FILES`) count, which the question knows.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping

from project_validator import yaml_support
from project_validator.ecosystems.model import ACTION_FILES
from project_validator.facts import Fact, Origin, PartlyRead
from project_validator.facts.settings import SettingsReader, unreadable
from project_validator.facts.updates import (
    COMPOSE_IMAGES,
    GITHUB_IMAGES,
    PRE_COMMIT_HOOKS,
    Reused,
    Updates,
    UpdatesNothing,
    versioned_image,
)
from project_validator.text import strip_json_comments

DEPENDABOT = "Dependabot"
RENOVATE = "Renovate"
SCALA_STEWARD = "Scala Steward"

DEPENDABOT_FILES = (".github/dependabot.yml", ".github/dependabot.yaml")
# Every location Renovate documents for a repository's configuration (but package.json's `renovate` key).
RENOVATE_FILES = (
    "renovate.json",
    "renovate.json5",
    ".github/renovate.json",
    ".github/renovate.json5",
    ".gitlab/renovate.json",
    ".gitlab/renovate.json5",
    ".renovaterc",
    ".renovaterc.json",
    ".renovaterc.json5",
)
# Scala's update bot: the public instance reads its configuration from one of these; a project running its own
# instance does so through the action (`SCALA_STEWARD_ACTION`, read from the workflows).
SCALA_STEWARD_FILES = (".scala-steward.conf", ".github/.scala-steward.conf", ".config/.scala-steward.conf")
SCALA_STEWARD_ACTION = "scala-steward-org/scala-steward-action"


def _directory(written: object) -> str:
    """A Dependabot directory (`/`, `/docs/`, `/packages/*`) as the facts write project directories ("." the root)."""
    return str(written).strip().strip("/") or "."


def _directories(entry: Mapping[object, object]) -> tuple[str, ...]:
    """The directories an entry updates: its `directory`, or its `directories` (which may be globs)."""
    written = entry.get("directories")
    if isinstance(written, list) and written:
        return tuple(_directory(item) for item in written)
    return (_directory(entry.get("directory", "/")),)


def _dependabot(path: str, text: str) -> Iterator[Fact]:
    """One `Updates` per entry of `updates` that names its ecosystem; `UpdatesNothing` when there is none."""
    try:
        document = yaml_support.load(text)
    except yaml_support.YamlError as error:
        yield unreadable(DEPENDABOT, path, error)
        return
    entries = document.get("updates") if isinstance(document, Mapping) else None
    places = yaml_support.places(text)
    found = False
    for index, entry in enumerate(entries if isinstance(entries, list) else ()):
        if isinstance(entry, Mapping) and (ecosystem := entry.get("package-ecosystem")):
            found = True
            origin = Origin(path=path, at=("updates", index), span=places(("updates", index)))
            yield Updates(origin=origin, updater=DEPENDABOT, ecosystem=str(ecosystem), directories=_directories(entry))
    if not found:
        yield UpdatesNothing(origin=Origin(path=path), updater=DEPENDABOT)


def _renovate(path: str, text: str) -> Iterator[Fact]:
    """Renovate's configuration, with what its settings say of the managers it runs: `enabledManagers`, a manager's
    own `enabled`, the whole file's `enabled`. Settings it cannot read (JSON5 beyond comments and trailing commas)
    are noted, and Renovate's defaults are taken: the file is there, and runs Renovate."""
    origin = Origin(path=path)
    try:
        config = json.loads(strip_json_comments(text)) if text.strip() else {}
    except ValueError as error:
        yield PartlyRead(origin=origin, subject=f"the {RENOVATE} settings", reason=f"{error}; its defaults are taken")
        yield Updates(origin=origin, updater=RENOVATE)
        return
    config = config if isinstance(config, Mapping) else {}
    only = config.get("enabledManagers")
    toggled = {
        str(name): value["enabled"]
        for name, value in config.items()
        if isinstance(value, Mapping) and isinstance(value.get("enabled"), bool)
    }
    yield Updates(
        origin=origin,
        updater=RENOVATE,
        on=tuple(name for name, enabled in toggled.items() if enabled),
        off=tuple(name for name, enabled in toggled.items() if not enabled),
        only=tuple(map(str, only)) if isinstance(only, list) else None,
        enabled=config.get("enabled") is not False,
    )


def _pre_commit_hooks(path: str, text: str) -> Iterator[Fact]:
    """Each hook repository at its `rev:`, which an updater can move (`local` and `meta` are no repositories); a
    configuration that does not parse is left to data-wellformed."""
    try:
        config = yaml_support.load(text)
    except yaml_support.YamlError:
        return
    repos = config.get("repos") if isinstance(config, Mapping) else None
    for index, repo in enumerate(repos if isinstance(repos, list) else ()):
        if isinstance(repo, Mapping) and (rev := repo.get("rev")) and repo.get("repo") not in (None, "local", "meta"):
            origin = Origin(path=path, at=("repos", index))
            yield Reused(origin=origin, kind=PRE_COMMIT_HOOKS, reference=f"{repo['repo']}@{rev}")


def _compose_images(path: str, text: str) -> Iterator[Fact]:
    """Each image a Compose file's services name at a version; one that does not parse is left to data-wellformed."""
    try:
        document = yaml_support.load(text)
    except yaml_support.YamlError:
        return
    services = document.get("services") if isinstance(document, Mapping) else None
    for name, service in services.items() if isinstance(services, Mapping) else ():
        image = service.get("image") if isinstance(service, Mapping) else None
        if isinstance(image, str) and versioned_image(image):
            origin = Origin(path=path, at=("services", str(name), "image"))
            yield Reused(origin=origin, kind=COMPOSE_IMAGES, reference=image)


def _action_image(path: str, text: str) -> Iterator[Fact]:
    """The image a Docker container action runs (`runs.image: docker://alpine:3.20`), at a version; a Dockerfile it
    builds is read as a Dockerfile."""
    try:
        document = yaml_support.load(text)
    except yaml_support.YamlError:
        return
    runs = document.get("runs") if isinstance(document, Mapping) else None
    image = runs.get("image") if isinstance(runs, Mapping) else None
    if isinstance(image, str) and image.startswith("docker://") and versioned_image(image.removeprefix("docker://")):
        yield Reused(origin=Origin(path=path, at=("runs", "image")), kind=GITHUB_IMAGES, reference=image)


def _scala_steward(path: str, _text: str) -> Iterator[Fact]:
    yield Updates(origin=Origin(path=path), updater=SCALA_STEWARD)


DEPENDABOT_READER = SettingsReader(name="Dependabot configuration", files=DEPENDABOT_FILES, read=_dependabot)
RENOVATE_READER = SettingsReader(name="Renovate configuration", files=RENOVATE_FILES, read=_renovate)
SCALA_STEWARD_READER = SettingsReader(
    name="Scala Steward configuration", files=SCALA_STEWARD_FILES, read=_scala_steward
)

PRE_COMMIT_HOOKS_READER = SettingsReader(
    name="pre-commit hook repositories",
    files=(".pre-commit-config.yaml", ".pre-commit-config.yml"),
    read=_pre_commit_hooks,
)

ACTION_IMAGE_READER = SettingsReader(name="action images", files=ACTION_FILES, read=_action_image)
# Compose's file names.
COMPOSE_IMAGES_READER = SettingsReader(
    name="Compose images",
    files=("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml"),
    read=_compose_images,
)

__all__ = [
    "ACTION_IMAGE_READER",
    "COMPOSE_IMAGES_READER",
    "DEPENDABOT",
    "DEPENDABOT_FILES",
    "DEPENDABOT_READER",
    "PRE_COMMIT_HOOKS_READER",
    "RENOVATE",
    "RENOVATE_FILES",
    "RENOVATE_READER",
    "SCALA_STEWARD",
    "SCALA_STEWARD_ACTION",
    "SCALA_STEWARD_FILES",
    "SCALA_STEWARD_READER",
]
