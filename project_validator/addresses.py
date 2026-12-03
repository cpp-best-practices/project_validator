"""How the outputs address what they show (upstream #550): one stable id for each check, place, next step and language,
built here and nowhere else, so that the JSON, the HTML report, the Markdown and the project reports' pages name a thing
alike, and a link built in one view finds it in another; and the file and line a detail points at.

The ids (`docs/architecture.md`, "Ids and locations"):

    check-<check>                          a check:      check-coverage
    check-<check>--<ecosystem>--<unit>     a place:      check-coverage--cpp--root, check-coverage--c--libs-core
    check-<check>--<ecosystem>             a place of the whole project: check-ci-present--python
    check-<check>--project                 the whole project's own result: check-license--project
    step-<check>--<ecosystem>--<unit>      a next step, named like its place: step-coverage--csharp--root
    language-<language>                    a language's or format's view: language-cpp, language-csharp

Each part is a `key`: lower case, `+` as `p` and `#` as `sharp` (C++ is `cpp`, C# `csharp`), a leading `.` as `dot`
(.NET is `dotnet`), and every other run of characters but letters, digits and `_` as one `-`, so that `--` only ever
separates parts. The root unit is `root`; the whole project's unit leaves its part out, and an ecosystem of "" (the
whole project's own gates) is `project`. The keys of the ecosystems, languages and formats are distinct (a test says
so); two directories that differ only in their separators or case would share one, which no project's units do.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from project_validator.facts import Facts

ROOT = "root"  # the root unit's key
PROJECT = "project"  # the key of the whole project's own gates, which no ecosystem's are

_OTHER = re.compile(r"[^a-z0-9_]+")


def key(name: str) -> str:
    """`name` as a part of an id: `cpp` for C++, `csharp` for C#, `dotnet` for .NET, `libs-core` for libs/core."""
    lowered = name.lower().replace("+", "p").replace("#", "sharp")
    if lowered.startswith("."):
        lowered = "dot" + lowered[1:]
    return _OTHER.sub("-", lowered).strip("-")


def _where(ecosystem: str, unit: str) -> str:
    """`cpp--root`: a place's ecosystem and unit, the whole project's unit left out."""
    parts = [key(ecosystem) or PROJECT]
    if unit:
        parts.append(ROOT if unit == "." else key(unit))
    return "--".join(parts)


def check_id(check: str) -> str:
    """`check-coverage`: where a check's result is."""
    return f"check-{key(check)}"


def place_id(check: str, ecosystem: str, unit: str) -> str:
    """`check-coverage--cpp--root`: where a check's result for an ecosystem in a unit is ("" for the whole project's
    ecosystem or unit)."""
    return f"{check_id(check)}--{_where(ecosystem, unit)}"


def step_id(check: str, ecosystem: str, unit: str) -> str:
    """`step-coverage--cpp--root`: where the next step of a check's slot for an ecosystem in a unit is."""
    return f"step-{key(check)}--{_where(ecosystem, unit)}"


def language_id(language: str) -> str:
    """`language-cpp`: where a language's or format's own view is."""
    return f"language-{key(language)}"


@dataclass(frozen=True, slots=True, kw_only=True)
class Located:
    """A detail, with the file of the project it names and the line in it, when it names one."""

    text: str
    file: str | None = None
    line: int | None = None

    def as_dict(self) -> dict[str, object]:
        return {"text": self.text, "file": self.file, "line": self.line}


# What may be a path in a detail's text, and the line that may follow it (`ci.yml:12:7`).
_PATH = re.compile(r"[\w.@+/-]+")
_LINE = re.compile(r":(\d+)")


def known_files(facts: Facts) -> frozenset[str]:
    """The files of the project a fact was read from: the paths a detail can point at."""
    return frozenset(fact.origin.path for fact in facts.all) - {"", "."}


def located(text: str, files: frozenset[str]) -> Located:
    """`text`, with the first of `files` it names and the line after it (`path:12`), if any: what a reader can open."""
    for found in _PATH.finditer(text):
        path = found.group().rstrip(".")
        if path in files:
            line = _LINE.match(text, found.start() + len(path))
            return Located(text=text, file=path, line=int(line.group(1)) if line else None)
    return Located(text=text)


__all__ = [
    "PROJECT",
    "ROOT",
    "Located",
    "check_id",
    "key",
    "known_files",
    "language_id",
    "located",
    "place_id",
    "step_id",
]
