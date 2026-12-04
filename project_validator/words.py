"""Shared wording, so a count or a folder reads the same in every message and view."""

from __future__ import annotations

import re

# A Markdown code span in the validator's wording: `|| true`.
CODE = re.compile(r"`([^`\n]+)`")


def counted(count: int, noun: str, plural: str | None = None) -> str:
    """`1 file`, `3 files`: a count and its noun, singular only for one."""
    return f"{count} {noun if count == 1 else plural or f'{noun}s'}"


def folder(directory: str, *, slash: bool = True) -> str:
    """A folder's name: `the root` for ".", else `src/app/` (`src/app` with `slash=False`, as units are named)."""
    if directory == ".":
        return "the root"
    return f"{directory}/" if slash else directory


def plain(text: str) -> str:
    """`text` without Markdown code marks, for plain-text views."""
    return CODE.sub(r"\1", text)


__all__ = ["CODE", "counted", "folder", "plain"]
