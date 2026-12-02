"""The files ESLint's own settings keep it off (upstream #333): `.eslintignore`, the `ignorePatterns` of an eslintrc
(or of package.json's `eslintConfig`), and a flat config's global ignores, `globalIgnores([...])` or an object that
holds `ignores` alone. An `ignores` beside other keys only keeps that object's rules off its files, so it leaves the
run's reach as it is.

ESLint's ignore files follow .gitignore: a pattern with no slash but at its end matches a name anywhere below the
file; others are anchored where it is. A flat config's patterns are anchored where it is, but `**/` ones, and those of
`--ignore-pattern` where eslint runs."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import PurePosixPath

from project_validator import yaml_support
from project_validator.ecosystems.javascript import ESLINT_CONFIG_FILES, PACKAGE_JSON
from project_validator.facts import Setting
from project_validator.facts.settings import SettingsReader, settings
from project_validator.facts.tools import ANCHORED, Scoping
from project_validator.tools.ignore_files import ignore_file, ignored_by, split_patterns

_TOOL = "eslint ignores"

_STRING = re.compile(r"""(["'`])((?:(?!\1)[^\\]|\\.)*)\1""")
_GLOBAL_IGNORES = re.compile(r"\bglobalIgnores\(\s*\[([^\]]*)\]")
_IGNORES_ALONE = re.compile(r"\{\s*[\"']?ignores[\"']?\s*:\s*\[([^\]]*)\]\s*,?\s*\}")
_IGNORE_PATTERNS = re.compile(r"[\"']?ignorePatterns[\"']?\s*:\s*\[([^\]]*)\]")


def _strings(arrays: Iterator[re.Match[str]]) -> Iterator[str]:
    for array in arrays:
        yield from (match.group(2) for match in _STRING.finditer(array.group(1)))


def _read_config(path: str, text: str) -> Iterator[Setting]:
    name = PurePosixPath(path).name
    if name.startswith("eslint.config."):
        arrays = (*_GLOBAL_IGNORES.finditer(text), *_IGNORES_ALONE.finditer(text))
        return settings(_TOOL, path, split_patterns(_strings(iter(arrays)), gitignore=False))
    if name == PACKAGE_JSON or name.endswith((".yaml", ".yml")) or name == ".eslintrc":
        return settings(_TOOL, path, split_patterns(_document_patterns(name, text), gitignore=True))
    return settings(_TOOL, path, split_patterns(_strings(_IGNORE_PATTERNS.finditer(text)), gitignore=True))


def _document_patterns(name: str, text: str) -> Iterator[str]:
    """The `ignorePatterns` of a JSON or YAML eslintrc, or of package.json's `eslintConfig`."""
    try:
        document = yaml_support.load(text)
    except yaml_support.YamlError:
        return
    if name == PACKAGE_JSON:
        document = document.get("eslintConfig") if isinstance(document, dict) else None
    found = document.get("ignorePatterns") if isinstance(document, dict) else None
    if isinstance(found, str):
        yield found
    elif isinstance(found, list):
        yield from (str(pattern) for pattern in found)


ESLINT_IGNORE_FILE = ignore_file(".eslintignore", ".eslintignore", _TOOL)
ESLINT_IGNORES = SettingsReader(name=_TOOL, files=(*ESLINT_CONFIG_FILES, PACKAGE_JSON), read=_read_config)
# What eslint's ignores keep it off, its rules that other practices ask for don't look at either.
_ESLINT_RUNS = ("eslint", "eslint's max-lines-per-function", "eslint-plugin-security")
ESLINT_IGNORED_ANYWHERE, ESLINT_IGNORED_HERE = ignored_by(_TOOL, _ESLINT_RUNS)
# `--ignore-pattern` patterns are anchored where eslint runs, as a flat config's are where it is.
ESLINT_IGNORE_PATTERN = Scoping(tools=_ESLINT_RUNS, settings=_TOOL, options=("--ignore-pattern",), how=ANCHORED)
