from __future__ import annotations

from collections.abc import Mapping

from project_validator import yaml_support
from project_validator.core import Context, Detail, Result, check
from project_validator.facts import ActionStep

DEPENDENCY_UPDATERS = (
    ("Dependabot", (".github/dependabot.yml", ".github/dependabot.yaml")),
    # Every location Renovate documents for a repository's configuration (but package.json's `renovate` key).
    (
        "Renovate",
        (
            "renovate.json",
            "renovate.json5",
            ".github/renovate.json",
            ".github/renovate.json5",
            ".gitlab/renovate.json",
            ".gitlab/renovate.json5",
            ".renovaterc",
            ".renovaterc.json",
            ".renovaterc.json5",
        ),
    ),
    # Scala's update bot: the public instance reads its configuration from one of these; a project running its own
    # instance does so through the action (see `SCALA_STEWARD_ACTION`).
    ("Scala Steward", (".scala-steward.conf", ".github/.scala-steward.conf", ".config/.scala-steward.conf")),
)
SCALA_STEWARD_ACTION = "scala-steward-org/scala-steward-action"


def _updates_nothing(context: Context, path: str) -> bool:
    """Whether the Dependabot file at `path` has no `updates` entries, so that it updates nothing (upstream #480); one
    that does not parse is left to data-wellformed."""
    try:
        document = yaml_support.load(context.project.read_text(path))
    except yaml_support.YamlError:
        return False
    return not (document.get("updates") if isinstance(document, Mapping) else None)


def _configured(context: Context) -> tuple[dict[str, list[str]], list[str]]:
    """Each updater's configuration files, and the Dependabot files that update nothing (which count for none)."""
    found = {tool: [path for path in paths if context.project.exists(path)] for tool, paths in DEPENDENCY_UPDATERS}
    empty = [path for path in found["Dependabot"] if _updates_nothing(context, path)]
    found["Dependabot"] = [path for path in found["Dependabot"] if path not in empty]
    found["Scala Steward"] += dict.fromkeys(
        step.origin.path for step in context.facts.of(ActionStep) if step.uses.partition("@")[0] == SCALA_STEWARD_ACTION
    )
    return found, empty


@check(
    name="dependency-updates",
    description="Automated dependency updates are configured (Dependabot, Renovate or Scala Steward)",
)
def dependency_updates(context: Context) -> Result:
    found, empty = _configured(context)
    if tools := [tool for tool, paths in found.items() if paths]:
        return Result.passed(
            f"automated dependency updates are configured with {', '.join(tools)}",
            *(Detail.whole(path) for tool in tools for path in found[tool]),
        )
    nothing = f": {', '.join(empty)} {'has' if len(empty) == 1 else 'have'} no `updates` entries, so it updates nothing"
    return Result.warned(
        f"no automated dependency updates configured{nothing if empty else ''}",
        "consider adding .github/dependabot.yml or a Renovate configuration (renovate.json)",
    )
