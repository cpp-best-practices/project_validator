"""Coverage services (Codecov, Coveralls): an upload counts as reported.

A Codecov status target (`coverage.status.project.<name>.target`) gates coverage.
"""

from __future__ import annotations

import re

from project_validator.facts.settings import SettingsReader, matched_settings

UPLOAD_ACTIONS = ("codecov/codecov-action", "coverallsapp/github-action")
UPLOADERS = frozenset({"codecov", "codecovcli", "coveralls", "coveralls-lcov"})
CODECOV = "Codecov"
CODECOV_TARGET = "status target"
_TARGET = re.compile(r"^\s*target\s*:\s*['\"]?(?:auto|\d)", re.MULTILINE)

CODECOV_SETTINGS = SettingsReader(
    name=CODECOV,
    files=("codecov.yml", ".codecov.yml", ".github/codecov.yml", ".github/.codecov.yml"),
    read=lambda path, text: matched_settings(CODECOV, path, text, {CODECOV_TARGET: (_TARGET, True)}),
)

__all__ = ["CODECOV", "CODECOV_SETTINGS", "CODECOV_TARGET", "UPLOADERS", "UPLOAD_ACTIONS"]
