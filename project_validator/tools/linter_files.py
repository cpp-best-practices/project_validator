"""The files each linter of a runner of many linters reads (super-linter, MegaLinter: upstream #565), as a selection of
the project's files (see `Command.included`): the file types `policy/linter_files.toml` gives it, narrowed by the
runner's filters. A run is credited only for the languages of the files it selects (see `facts.tools`)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from project_validator import policy_tables
from project_validator.facts import Selection
from project_validator.facts.expansion import UnreadableInput
from project_validator.facts.tools import GLOB, REGEX

_TABLE = policy_tables.load("linter_files")
MEGALINTER_FILES: Mapping[str, Mapping[str, Any]] = _TABLE["megalinter"]
SUPER_LINTER_FILES: Mapping[str, Mapping[str, Any]] = _TABLE["super_linter"]


def _checked(pattern: str, name: str) -> str:
    try:
        re.compile(pattern)
    except re.error as error:
        raise UnreadableInput(f"its {name} {pattern!r} is no regular expression ({error})") from error
    return pattern


def _types(entry: Mapping[str, Any]) -> Selection:
    """The files of the types `entry` gives: a glob of each extension, and the names, matched in full."""
    extensions = tuple((".", f"*{found}", GLOB) for found in entry.get("extensions", ()))
    names = "|".join(f"(?:{found})" for found in entry.get("names", ()))
    return (*extensions, *(((".", f"(?:^|/)(?:{names})$", REGEX),) if names else ()))


def selection(
    entry: Mapping[str, Any] | None, *, include: Iterable[tuple[str, str]] = (), exclude: Iterable[tuple[str, str]] = ()
) -> tuple[Selection, Selection]:
    """The files a linter reads, as (included, excluded): those of the types `entry` gives (all, for no entry) that
    every filter of `include` matches, but those a filter of `exclude` matches. Each filter is (its setting's name,
    its regular expression), which matches anywhere in a file's path; one that does not compile is unreadable. A
    filter of `include` excludes what it does not match, as the types alone include."""
    unmatched = tuple((".", f"^(?!.*?(?:{_checked(pattern, name)}))", REGEX) for name, pattern in include if pattern)
    excluded = tuple((".", _checked(pattern, name), REGEX) for name, pattern in exclude if pattern)
    return (_types(entry) if entry is not None else ()), (*unmatched, *excluded)


__all__ = ["MEGALINTER_FILES", "SUPER_LINTER_FILES", "selection"]
