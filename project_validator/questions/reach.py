"""How much of a language's code the runs of a gate's tools reach (upstream #333): a run reaches the paths its command
names, or all of its scope when it names none. Only the product's code counts: a run that skips tests, tooling or
examples misses none of it, nor one that skips a build file written in a language (Package.swift, project.clj) or a
tool's configuration (vitest.config.ts), nor what an outside generator wrote (protoc's, SWIG's).
Weighed by lines. Code that only runs whose files are not known (`ruff check $CHANGED_FILES`) could reach is neither
reached nor missed: its reach is unknown."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator.ecosystems import formats
from project_validator.facts import Facts
from project_validator.facts.analysis import ANALYSIS, TYPE_CHECK
from project_validator.facts.formatting import FORMAT
from project_validator.facts.structure import BuildFile, SourceFile, Unit
from project_validator.facts.tools import ToolRun, owner

# The aspects a run provides for the files it is given: formatting and analysing them.
PATHED = frozenset({FORMAT, ANALYSIS, TYPE_CHECK})


@dataclass(frozen=True, slots=True, kw_only=True)
class Reach:
    """The share of a unit's product lines of a language its runs reach, and the folders (or files) they miss, each
    with its lines; those only runs whose files are not known could reach (`unread`), and why each is not known
    (`reasons`). The share counts what is unread as reached."""

    share: float
    lines: int
    missed: tuple[tuple[str, int], ...]
    unread: tuple[tuple[str, int], ...] = ()
    reasons: tuple[str, ...] = ()


# Tools' own configuration written in the language (vitest.config.ts, eslint.config.js, .prettierrc.cjs): not the
# product's code a linter is pointed at.
_CONFIGURATION = ("*.config.*", ".*")


def _configuration(path: str) -> bool:
    name = PurePosixPath(path).name
    return any(fnmatchcase(name, pattern) for pattern in _CONFIGURATION)


def _place(path: str, unit: str) -> str:
    """Where a missed file is, for findings: the folder it is in below its unit, or the file itself."""
    relative = PurePosixPath(path).relative_to(unit) if unit != "." else PurePosixPath(path)
    top = relative.parts[0]
    return (
        str(PurePosixPath(unit) / top) + ("/" if len(relative.parts) > 1 else "")
        if unit != "."
        else top + ("/" if len(relative.parts) > 1 else "")
    )


def _product_files(language: str, unit: str, facts: Facts) -> list[SourceFile]:
    """The unit's product files of `language`, but for build files written in a language and tools' configuration."""
    units = tuple(found.directory for found in facts.of(Unit)) or (".",)
    # A format's own files may be build files (CMakeLists.txt, BUILD.bazel): they are its code.
    builds = {found.origin.path for found in facts.of(BuildFile)} if language not in formats() else set()
    return [
        source
        for source in facts.of(SourceFile)
        if source.language == language
        and source.role == "product"
        and source.path not in builds
        and not _configuration(source.path)
        and not source.generator  # an outside generator's output is not the project's to check
        and owner(str(PurePosixPath(source.path).parent), units) == unit
    ]


def reach(language: str, unit: str, facts: Facts, runs: Iterable[ToolRun]) -> Reach | None:
    """What `runs` reach of `language`'s product code in `unit`; None when they reach all of it (or it has no lines)."""
    runs = tuple(runs)
    known = [run for run in runs if not run.unread]
    files = _product_files(language, unit, facts)
    total = sum(source.lines for source in files)
    missed: dict[str, int] = {}
    unread: dict[str, int] = {}
    reasons: dict[str, None] = {}
    for source in files:
        if any(run.reaches(source.path) for run in known):
            continue
        guessed = [run for run in runs if run.unread and run.reaches(source.path)]
        place = _place(source.path, unit)
        found = unread if guessed else missed
        found[place] = found.get(place, 0) + source.lines
        reasons.update(dict.fromkeys(f"what {run.tool} reaches: its files are {run.unread}" for run in guessed))
    lost = sum(missed.values())
    if not lost and not unread:
        return None
    return Reach(
        share=(total - lost) / total,
        lines=total,
        missed=tuple(sorted(missed.items())),
        unread=tuple(sorted(unread.items())),
        reasons=tuple(reasons),
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class FolderReach:
    """Which tools reach one folder (or file) of a language's product code in a unit, for the Detected view: each of
    them reaches all of its files (`all`), some (`part`), none (`none`), or what is not known (`unknown`)."""

    place: str
    lines: int
    all: tuple[str, ...] = ()
    part: tuple[str, ...] = ()
    unknown: tuple[str, ...] = ()
    none: tuple[str, ...] = ()


def folders(language: str, unit: str, facts: Facts, runs: Iterable[ToolRun]) -> tuple[FolderReach, ...]:
    """Each folder of `language`'s product code in `unit`, most lines first, with which tools of `runs` reach it."""
    runs = tuple(runs)
    tools = tuple(dict.fromkeys(run.tool for run in runs))
    placed: dict[str, list[SourceFile]] = {}
    for source in _product_files(language, unit, facts):
        placed.setdefault(_place(source.path, unit), []).append(source)
    found = []
    for place, sources in placed.items():
        kinds: dict[str, list[str]] = {"all": [], "part": [], "unknown": [], "none": []}
        for tool in tools:
            kinds[_how_far(tool, sources, runs)].append(tool)
        lines = sum(source.lines for source in sources)
        found.append(FolderReach(place=place, lines=lines, **{kind: tuple(names) for kind, names in kinds.items()}))
    return tuple(sorted(found, key=lambda folder: (-folder.lines, folder.place)))


def _how_far(tool: str, sources: list[SourceFile], runs: tuple[ToolRun, ...]) -> str:
    """How far the runs of `tool` reach `sources`: "all", "part", "unknown" (only its runs of unknown reach may), or
    "none"."""
    own = [run for run in runs if run.tool == tool]
    reached = [any(run.reaches(source.path) for run in own if not run.unread) for source in sources]
    if all(reached):
        return "all"
    if any(reached):
        return "part"
    unread = any(run.unread and run.reaches(source.path) for run in own for source in sources)
    return "unknown" if unread else "none"


__all__ = ["PATHED", "FolderReach", "Reach", "folders", "reach"]
