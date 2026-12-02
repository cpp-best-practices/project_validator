"""jscpd's settings, in its `.jscpd.json` (package.json's `jscpd` key is not read). copy-paste-detection finds jscpd
by name in what CI runs (`checks.copy_paste_detection`); an `ignore` that matches every path leaves it nothing to
compare (upstream #477)."""

from __future__ import annotations

from project_validator import policy_tables
from project_validator.facts import Facts
from project_validator.facts.settings import SettingsReader, json_settings
from project_validator.facts.tools import BY_SETTINGS

# The globs that match every path, as jscpd reads them (fast-glob's).
_EVERYTHING = frozenset({"**", "**/*", "**/**", "**/*.*"})


JSCPD_SETTINGS = SettingsReader(
    name="jscpd", files=(".jscpd.json",), read=lambda path, text: json_settings("jscpd", path, text)
)


def ignores_everything(facts: Facts) -> str:
    """Why jscpd compares nothing: its settings ignore every path (`"ignore": ["**/*"]`); else ""."""
    for setting in facts.settings("jscpd"):
        patterns = setting.value if isinstance(setting.value, tuple) else (setting.value,)
        if setting.key == "ignore" and _EVERYTHING & {str(pattern) for pattern in patterns}:
            return f"{BY_SETTINGS}ignore every file: {setting.path} ignore: {', '.join(map(str, patterns))}"
    return ""


def cannot_fail(facts: Facts) -> str:
    """Why jscpd can't fail CI: its `threshold` is past any share of duplicated code, or its `minLines` or `minTokens`
    past any clone (policy/thresholds.toml's `copy_paste`); else "" (upstream #477)."""
    table = policy_tables.load("thresholds")["copy_paste"]
    limits = {
        "threshold": table["no_threshold_from"],
        "minLines": table["no_clone_from_lines"],
        "minTokens": table["no_clone_from_tokens"],
    }
    for setting in facts.settings("jscpd"):
        least = limits.get(setting.key)
        if least is not None and isinstance(setting.value, int | float) and setting.value >= least:
            return f"its settings let everything through: {setting.path} {setting.key}: {setting.value}"
    return ""


__all__ = ["JSCPD_SETTINGS", "cannot_fail", "ignores_everything"]
