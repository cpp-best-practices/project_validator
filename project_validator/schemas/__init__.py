"""The JSON Schemas (Draft 2020-12) of the validator's JSON outputs (upstream #467): one per format of
`project_validator.cli.JSON_FORMATS`, named after it (`results.schema.json`), each whole on its own (no reference
leaves its file), with enums for the statuses, tiers, loss causes and answers. Each schema's `version` is the
format's: a format that changes bumps its version and its schema together. They ship with the package, for a consumer to
validate against; the validator itself never reads them."""

from __future__ import annotations

import json
from importlib.resources import files

_FOLDER = files(__name__)
_SUFFIX = ".schema.json"


def names() -> tuple[str, ...]:
    """Each schema's name: the format it describes."""
    return tuple(sorted(item.name.removesuffix(_SUFFIX) for item in _FOLDER.iterdir() if item.name.endswith(_SUFFIX)))


def schema(name: str) -> dict[str, object]:
    """The schema `name` (see `names`)."""
    found: dict[str, object] = json.loads(_FOLDER.joinpath(name + _SUFFIX).read_text(encoding="utf-8"))
    return found


__all__ = ["names", "schema"]
