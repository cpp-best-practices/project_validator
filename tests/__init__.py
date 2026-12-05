"""The test suite: offline, so results never depend on the network or the user's tokens."""

from __future__ import annotations

import os

# Never query the source-control host (see `project_validator.hosting`); its tests use a fake host.
os.environ.setdefault("PROJECT_VALIDATOR_OFFLINE", "1")
