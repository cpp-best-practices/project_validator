"""Ignore files that follow .gitignore (`.eslintignore`, `.prettierignore`): the files a tool's own settings keep it
off (upstream #333, #477). A pattern with no slash but at its end matches a name anywhere below the file; others are
anchored where it is. A negated pattern (`!keep.js`) puts back what another left out, so it is not read as leaving
anything out."""

from __future__ import annotations

from collections.abc import Iterator

from project_validator.facts import Setting
from project_validator.facts.settings import SettingsReader, settings
from project_validator.facts.tools import ANCHORED, GLOB, Scoping

# The keys of their settings: the patterns that match a name anywhere below, and those anchored where the file is.
ANYWHERE, HERE = "anywhere", "here"


def split_patterns(patterns: Iterator[str], *, gitignore: bool) -> Iterator[tuple[str, tuple[str, ...]]]:
    """The patterns as (key, patterns) settings: `**/` and, in an ignore file (`gitignore`), slash-free ones match
    anywhere."""
    anywhere: list[str] = []
    here: list[str] = []
    for pattern in patterns:
        pattern = pattern.strip()
        if not pattern or pattern.startswith(("#", "!")):
            continue
        if pattern.startswith("**/"):
            anywhere.append(pattern.removeprefix("**/"))
        elif gitignore and "/" not in pattern.rstrip("/"):
            anywhere.append(pattern)
        else:
            here.append(pattern.removeprefix("/"))
    for key, found in ((ANYWHERE, anywhere), (HERE, here)):
        if found:
            yield key, tuple(found)


def ignore_file(reader: str, file: str, name: str) -> SettingsReader:
    """The reader `reader` of the ignore file `file`, whose patterns are settings named `name` (see `ignored_by`)."""

    def read(path: str, text: str) -> Iterator[Setting]:
        return settings(name, path, split_patterns(iter(text.splitlines()), gitignore=True))

    return SettingsReader(name=reader, files=(file,), read=read)


def ignored_by(name: str, tools: tuple[str, ...]) -> tuple[Scoping, Scoping]:
    """How the patterns of the settings `name` (see `split_patterns`) scope the runs of `tools`."""
    return (
        Scoping(tools=tools, settings=name, excludes=(ANYWHERE,), how=GLOB),
        Scoping(tools=tools, settings=name, excludes=(HERE,), how=ANCHORED),
    )


__all__ = ["ANYWHERE", "HERE", "ignore_file", "ignored_by", "split_patterns"]
