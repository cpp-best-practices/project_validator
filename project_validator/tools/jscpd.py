"""jscpd's settings, in its `.jscpd.json`, a `--config` file its command names, or package.json's `jscpd` key.
copy-paste-detection finds jscpd by name in what CI runs (`checks.copy_paste_detection`); an `ignore` that matches every
path leaves it nothing to compare, and with no threshold it exits 0 whatever it finds (upstream #477)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from project_validator import policy_tables
from project_validator.core import Detail
from project_validator.facts import Command, ConfigurationFile, Facts, resolved
from project_validator.facts.arguments import has_option, option_values, program
from project_validator.facts.expansion import joined
from project_validator.facts.settings import SettingsReader, json_settings
from project_validator.facts.tools import BY_SETTINGS, runs_nothing

# The globs that match every path, as jscpd reads them (fast-glob's).
_EVERYTHING = frozenset({"**", "**/*", "**/**", "**/*.*"})
# jscpd as a word of a command line, with the version `npx` is told to run (`jscpd@4.3.0`).
_JSCPD = re.compile(r"jscpd(?:@\S+)?")


def arguments(command: Command) -> tuple[str, ...] | None:
    """The words of `command` from where it runs jscpd (`npx --yes jscpd@4.3.0 .` from `jscpd@4.3.0`); None when it runs
    none, or only prints its name (`echo jscpd`)."""
    words = resolved(command)
    if runs_nothing(command):
        return None
    return next((words[at:] for at, word in enumerate(words) if _JSCPD.fullmatch(program((word,)))), None)


def _configurations(command: Command) -> list[str]:
    """The settings files a command that runs jscpd names (`--config ci/cpd.json`), relative to the project."""
    argv = arguments(command)
    return [joined(command.directory, path) for path in option_values(argv, "--config", "-c")] if argv else []


JSCPD_SETTINGS = SettingsReader(
    name="jscpd",
    files=(".jscpd.json",),
    read=lambda path, text: json_settings("jscpd", path, text),
    named_by=_configurations,
)
JSCPD_IN_PACKAGE_JSON = SettingsReader(
    name="package.json jscpd",
    files=("package.json",),
    read=lambda path, text: json_settings("jscpd", path, text, "jscpd"),
)


def ignores_everything(facts: Facts) -> str:
    """Why jscpd compares nothing: its settings ignore every path (`"ignore": ["**/*"]`); else ""."""
    for setting in facts.settings("jscpd"):
        patterns = setting.value if isinstance(setting.value, tuple) else (setting.value,)
        if setting.key == "ignore" and _EVERYTHING & {str(pattern) for pattern in patterns}:
            said = f"{BY_SETTINGS}ignore every file: {setting.path} ignore: {', '.join(map(str, patterns))}"
            return Detail.at(said, setting.origin)
    return ""


def cannot_fail(facts: Facts) -> str:
    """Why jscpd can't fail CI: its `threshold` is past any share of duplicated code, or its `minLines` or `minTokens`
    past any clone, in its settings or on its command line, or nothing makes it fail at all (policy/thresholds.toml's
    `copy_paste`); else "" (upstream #477)."""
    table = policy_tables.load("thresholds")["copy_paste"]
    runs = [argv for command in facts.of(Command) if (argv := arguments(command))]
    if _unread(facts):
        return _past_limits(facts, runs, table)
    return _past_limits(facts, runs, table) or _ungated(facts, runs, table)


def _unread(facts: Facts) -> bool:
    """Whether a run of jscpd names a configuration the project does not hold (`--config missing.json`): jscpd then
    fails whatever it finds, and super-linter gives it its own, whose threshold is 0 (see `tools.super_linter`); so
    the run is no advisory one."""
    read = {found.path for found in facts.of(ConfigurationFile) if found.reader == JSCPD_SETTINGS.name}
    return any(path not in read for command in facts.of(Command) for path in _configurations(command))


def _past_limits(facts: Facts, runs: list[tuple[str, ...]], table: Mapping[str, Any]) -> str:
    """Why jscpd's settings, or the options of one of its `runs`, let everything through, else ""."""
    limits = {
        "threshold": table["no_threshold_from"],
        "minLines": table["no_clone_from_lines"],
        "minTokens": table["no_clone_from_tokens"],
    }
    for setting in facts.settings("jscpd"):
        least = limits.get(setting.key)
        if least is not None and isinstance(setting.value, int | float) and setting.value >= least:
            said = f"its settings let everything through: {setting.path} {setting.key}: {setting.value}"
            return Detail.at(said, setting.origin)
    for option, key in table["options"].items():
        least = limits[key]
        given = (value for argv in runs for value in option_values(argv, option))
        if past := next((value for value in given if _number(value) >= least), None):
            return f"its options let everything through: {option} {past}"
    return ""


def _number(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        return float("-inf")


def _ungated(facts: Facts, runs: list[tuple[str, ...]], table: Mapping[str, Any]) -> str:
    """Why jscpd exits 0 whatever it finds: CI runs it (on command lines that are read), and neither its settings nor
    one of its `runs` gives it a gate (policy/thresholds.toml's `copy_paste.gates`); else ""."""
    gates, no_gate = table["gates"], table["no_gate"]
    if not runs or any(_gated(argv, gates, no_gate) for argv in runs):
        return ""
    settings = facts.settings("jscpd")
    if any(found.key.split(".")[0] in gates and str(found.value) != no_gate.get(found.key) for found in settings):
        return ""
    return "it has no threshold, so it exits 0 whatever it finds"


def _gated(argv: tuple[str, ...], gates: Mapping[str, list[str]], no_gate: Mapping[str, str]) -> bool:
    """Whether a run of jscpd is given one of the `gates` on its command line, with a value that sets one."""
    return any(
        has_option(argv, *options) and no_gate.get(key) not in option_values(argv, *options)
        for key, options in gates.items()
        if options
    )


__all__ = ["JSCPD_IN_PACKAGE_JSON", "JSCPD_SETTINGS", "arguments", "cannot_fail", "ignores_everything"]
