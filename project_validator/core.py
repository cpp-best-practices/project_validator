"""Core types shared by the validator, its checks and its CI providers."""

from __future__ import annotations

import enum
import os
import shutil
import subprocess
from collections.abc import Callable, Collection, Iterator
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Literal, cast

from project_validator import policy_tables
from project_validator.remote import is_remote

if TYPE_CHECKING:
    from project_validator.ci import CiAnalysis, CiFile, CiProvider
    from project_validator.ci.defunct import CiCurrency
    from project_validator.facts import Facts, Origin
    from project_validator.project_map import ProjectStructure


class Status(enum.StrEnum):
    PASS = "PASS"  # noqa: S105 - a result status, not a password
    WARN = "WARN"
    FAIL = "FAIL"
    ERROR = "ERROR"
    SKIP = "SKIP"

    @property
    def severity(self) -> int:
        """How bad the status is, for the worst of several to win: SKIP < PASS < WARN < FAIL < ERROR."""
        return _SEVERITY.index(self)


_SEVERITY = (Status.SKIP, Status.PASS, Status.WARN, Status.FAIL, Status.ERROR)
# How much of its slot a result fills, by its status (see `project_validator.score`): a warning half, anything else that
# does not pass nothing.
FILLS = {Status.PASS: 1.0, Status.WARN: 0.5}


def filled_by(status: Status, share: float, floor: float) -> float:
    """How much of its slot a result fills, before its tools' strength: by its `status` and `share`; an unknown one
    (ERROR) its `floor` (see `Result.floor`)."""
    return floor if status is Status.ERROR else FILLS.get(status, 0.0) * share


class Detail(str):
    """A detail of a result: its text, with the file of the project it is about and the line there, given by the code
    that writes it where that code knows them (upstream #550), never read from the text. Everywhere else it is its
    text: compared, hashed, joined and printed as that, so the text and console outputs show it unchanged, and two
    details of one text are one detail (deduplicated, the first one's place stays). Text made from it is plain text
    again, unless made by `reworded`; the JSON, HTML and Markdown views read `file` and `line`."""

    __slots__ = ("file", "line")
    file: str | None
    line: int | None

    def __new__(cls, text: str, *, file: str | None = None, line: int | None = None) -> Detail:
        made = super().__new__(cls, text)
        made.file = file or None
        made.line = line if made.file else None
        return made

    @classmethod
    def at(cls, text: str, origin: Origin) -> Detail:
        """`text`, about where `origin` is: its file and line, when it is a file of the project (not one fetched from
        another repository, nor the project as a whole)."""
        if origin.path in ("", ".") or is_remote(origin.path):
            return cls(text)
        return cls(text, file=origin.path, line=origin.span.line if origin.span else None)

    @classmethod
    def whole(cls, path: str) -> Detail:
        """A file of the project named alone (`LICENSE`), about the whole file."""
        return cls(path, file=path)

    @classmethod
    def about(cls, text: str, paths: Collection[str]) -> Detail:
        """`text`, about the one file of `paths` it names; about none when it names several."""
        return cls(text, file=next(iter(paths)) if len(paths) == 1 else None)

    @classmethod
    def of(cls, text: str) -> Detail:
        """`text` as a detail: itself when it is one, else with no file or line."""
        return text if isinstance(text, Detail) else cls(text)

    @property
    def where(self) -> str:
        """`src/a.c:3`, `src/a.c`, or "" when it is about no file."""
        return f"{self.file}:{self.line}" if self.line else self.file or ""

    def as_dict(self) -> dict[str, object]:
        return {"text": str(self), "file": self.file, "line": self.line}


def reworded(text: str, detail: str) -> str:
    """`text`, written from `detail` (`C: …`, `not read: …`), about the file and line `detail` is about, if any."""
    return Detail(text, file=detail.file, line=detail.line) if isinstance(detail, Detail) else text


@dataclass(frozen=True, slots=True, kw_only=True)
class Result:
    status: Status
    message: str
    details: tuple[str, ...] = ()
    # The results this one was folded from, one per ecosystem in each unit; not compared, not printed as text or JSON.
    places: tuple[Placed, ...] = field(default=(), compare=False)
    # How much of what the gate asks about it covers, for a result that passes on part of it (its tools reach only
    # some of a language's code, upstream #333): what the score fills it by.
    share: float = 1.0
    # For an unknown result (ERROR), what the known facts alone fill (see `fill`): what was not read may hide a run,
    # but the runs that were read are there, so it fills at least that, and deleting what could not be read never
    # raises the score (upstream #478).
    floor: float = 0.0

    @property
    def fill(self) -> float:
        """How much of its slot it fills, before its tools' strength (see `filled_by`)."""
        return filled_by(self.status, self.share, self.floor)

    @classmethod
    def passed(cls, message: str, *details: str) -> Result:
        return cls(status=Status.PASS, message=message, details=details)

    @classmethod
    def warned(cls, message: str, *details: str) -> Result:
        return cls(status=Status.WARN, message=message, details=details)

    @classmethod
    def failed(cls, message: str, *details: str) -> Result:
        return cls(status=Status.FAIL, message=message, details=details)

    @classmethod
    def skipped(cls, message: str, *details: str) -> Result:
        """The check does not apply (to the project, or to this language in it): not a finding."""
        return cls(status=Status.SKIP, message=message, details=details)

    def with_details(self, *details: str) -> Result:
        return Result(
            status=self.status,
            message=self.message,
            details=self.details + details,
            places=self.places,
            share=self.share,
            floor=self.floor,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class Placed:
    """One ecosystem's result in one unit ("." for the root, "" for the whole project), with the tools that ran for
    the practice there."""

    ecosystem: str  # the label; "" until by_ecosystem names it
    unit: str
    result: Result
    tools: tuple[str, ...] = ()
    # What `--auxiliary` named the code the result is about by (a role, a language, a directory), when the result
    # is about auxiliary code alone.
    auxiliary: tuple[str, ...] = ()


DEFAULT_MAX_FILE_SIZE: int = policy_tables.load("limits")["files"]["most_bytes"]


@dataclass(frozen=True, slots=True, kw_only=True)
class Options:
    build: bool = False
    cmake: str = "cmake"
    ctest: str = "ctest"
    # Committed files larger than this, in bytes, belong in Git LFS or DVC.
    max_file_size: int = DEFAULT_MAX_FILE_SIZE
    # Actions published by GitHub (actions/, github/) may be pinned to tags.
    allow_official_tags: bool = False
    # Judge answers that depend on configuration that could not be read by what could, instead of erroring.
    allow_unknown: bool = False
    # The script read as the pipeline of a project without CI, instead of the ones found (upstream #384).
    local_checks: str | None = None
    # Never ask the source-control host's API for the repository's settings (upstream #385; see `hosting`).
    offline: bool = False
    # Read the reusable workflows and composite actions of other repositories CI uses, fetched from GitHub at the ref
    # they are pinned to (upstream #248; see `remote`).
    fetch_remote: bool = False
    # Ask outside services (OpenSSF Scorecard, the package registries) what they say of the project, shown in "About
    # the project" (upstream #412; see `services`). Off by default, and offline.
    ask_services: bool = False


_SKIPPED_DIRECTORIES = frozenset({"node_modules", "__pycache__"})


def _exists(path: Path) -> bool:
    """Whether `path` (a name a directory listing gave) is there to read: not a symlink to nothing."""
    return not path.is_symlink() or path.exists()


def _directories(relative: str) -> Iterator[str]:
    """The directories a path is in, as git lists an ignored directory: `a/`, then `a/b/`."""
    parts = PurePosixPath(relative).parts[:-1]
    return ("/".join(parts[: index + 1]) + "/" for index in range(len(parts)))


def _is_cmake_file(name: str) -> bool:
    return name == "CMakeLists.txt" or name.endswith(".cmake")


@dataclass(frozen=True, slots=True)
class Project:
    """Read-only view of the source tree being validated; paths are POSIX and relative to `root`."""

    root: Path
    excluded: frozenset[PurePosixPath] = frozenset()
    # What `--auxiliary` named as not the product's code (see `project_validator.facts.auxiliary`), as given.
    auxiliary: tuple[str, ...] = ()
    # What `--primary` named as the product's, the rest being auxiliary (upstream #386), as given.
    primary: tuple[str, ...] = ()
    # The files listed so far, by what was asked: the tree is walked once, as it is when first asked.
    _listed: dict[object, Collection[str]] = field(default_factory=dict, repr=False, compare=False)

    def exists(self, relative: str) -> bool:
        """Whether the file exists, with its name spelled exactly so (`makefile` is not `Makefile`, even where file
        names are compared without case, as on Windows and macOS)."""
        path = self.root / relative
        return path.is_file() and path.name in self._entries(path.parent) and not self._git_ignores(relative)

    def _entries(self, directory: Path) -> frozenset[str]:
        """The names in `directory`, listed once (`exists` is asked about many files of the same directory)."""
        key = ("entries", str(directory))
        if key not in self._listed:
            self._listed[key] = frozenset(os.listdir(directory))
        return frozenset(self._listed[key])

    def read_text(self, relative: str) -> str:
        return (self.root / relative).read_text(encoding="utf-8", errors="replace")

    def read_bytes(self, relative: str) -> bytes:
        return (self.root / relative).read_bytes()

    def read_head(self, relative: str, size: int = 4096) -> str:
        """The first `size` bytes of a file as text: enough for a content probe, cheap for a large file."""
        with (self.root / relative).open("rb") as file:
            return file.read(size).decode("utf-8", errors="replace")

    def files_in(self, relative_directory: str, suffixes: tuple[str, ...]) -> list[str]:
        directory = self.root / relative_directory
        if not directory.is_dir():
            return []
        found = (
            str(PurePosixPath(relative_directory, entry.name))
            for entry in directory.iterdir()
            if entry.is_file() and entry.name.endswith(suffixes)
        )
        return sorted(path for path in found if not self._git_ignores(path))

    def size(self, relative: str) -> int:
        return (self.root / relative).stat().st_size

    def files(self, *, hidden: frozenset[str] = frozenset()) -> list[str]:
        """Every file of the project, skipping hidden, excluded and vendored directories and build trees.

        `hidden` names hidden top-level directories (`.github`) to include all the same, or, written `**/name`, hidden
        directories at any depth (`**/.vitepress`, a VitePress site's configuration under `docs/`).
        """
        if ("files", hidden) not in self._listed:
            self._listed[("files", hidden)] = sorted(self._walk_files(hidden))
        return list(self._listed[("files", hidden)])

    def tracked_files(self) -> list[str]:
        """The files git tracks in the project, or every file when it is not a git checkout; exclusions apply."""
        if "tracked" not in self._listed:
            self._listed["tracked"] = self._git_tracked_files()
        return list(self._listed["tracked"])

    def _git_tracked_files(self) -> list[str]:
        git = shutil.which("git")
        if git is None:
            return self._every_file()
        listed = subprocess.run(  # noqa: S603 - argv list, no shell
            [git, "-C", str(self.root), "ls-files", "-z"], capture_output=True, check=False
        )
        if listed.returncode != 0:
            return self._every_file()
        paths = listed.stdout.decode("utf-8", errors="replace").split("\0")
        if not any(paths) and self._ignored(git):
            return self._every_file()
        return sorted(path for path in paths if path and not self._excludes(path) and (self.root / path).is_file())

    def origin_url(self) -> str | None:
        """The URL of the checkout's `origin` remote (where the project is published), or None; None too for a
        directory inside a checkout, which is not published where the checkout is."""
        if "origin" not in self._listed:
            url = self._checkout_git("config", "--get", "remote.origin.url") or ""
            self._listed["origin"] = (url,) if url else ()
        return next(iter(self._listed["origin"]), None)

    def shallow(self) -> bool:
        """Whether the checkout holds only part of its history (a shallow clone); true outside a checkout too, which
        holds none of it."""
        if "shallow" not in self._listed:
            self._listed["shallow"] = (self._checkout_git("rev-parse", "--is-shallow-repository") or "true",)
        return "false" not in self._listed["shallow"]

    def git(self, *arguments: str) -> str | None:
        """What git prints for the checkout whose root the project is (its history, its tags); None for any other
        project, or when git is not installed or fails."""
        return self._checkout_git(*arguments)

    def last_changed(self, relative: str) -> int | None:
        """When a commit last changed the file, in seconds since the epoch; None without its history: outside a
        checkout whose root the project is, in a shallow clone (whose one commit changed every file), or for a file git
        does not track."""
        if self.shallow():
            return None
        found = self._checkout_git("log", "-1", "--format=%ct", "--", relative)
        return int(found) if found and found.isdigit() else None

    def modified(self, relative: str) -> int:
        """When the file was last written, in seconds since the epoch."""
        return int((self.root / relative).stat().st_mtime)

    def _checkout_git(self, *arguments: str) -> str | None:
        """What git prints, stripped, for a checkout whose root the project is; None for any other project, or when git
        is not installed or fails."""
        git = shutil.which("git")
        if git is None or not (self.root / ".git").exists():
            return None
        found = subprocess.run(  # noqa: S603 - argv list, no shell
            [git, "-C", str(self.root), *arguments], capture_output=True, check=False
        )
        return found.stdout.decode("utf-8", errors="replace").strip() if found.returncode == 0 else None

    def ignored(self) -> tuple[str, ...]:
        """The paths git ignores and does not track, left out of the project (a directory ends in `/`), sorted."""
        return tuple(sorted(self._ignored_paths()))

    def _git_ignores(self, relative: str) -> bool:
        """Whether git ignores the file and does not track it: in a checkout, it is not the project's (generated code,
        a downloaded SDK, mutmut's mutants/)."""
        ignored = self._ignored_paths()
        return bool(ignored) and any(path in ignored for path in (relative, *_directories(relative)))

    def _ignored_paths(self) -> frozenset[str]:
        """What git ignores in the project and does not track, files and whole directories (`generated/`)."""
        if "ignored" not in self._listed:
            self._listed["ignored"] = frozenset(self._git_ignored())
        return frozenset(self._listed["ignored"])  # the set itself: frozenset() of a frozenset copies nothing

    def _git_ignored(self) -> list[str]:
        """What git lists as ignored and untracked; nothing outside a checkout, or where the checkout ignores the
        project itself (it is no checkout of the project, see `_ignored`)."""
        git = shutil.which("git")
        if git is None or self._ignored(git):
            return []
        arguments = ("ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
        listed = subprocess.run(  # noqa: S603 - argv list, no shell
            [git, "-C", str(self.root), *arguments], capture_output=True, check=False
        )
        if listed.returncode != 0:
            return []
        return [path for path in listed.stdout.decode("utf-8", errors="replace").split("\0") if path]

    def _ignored(self, git: str) -> bool:
        """Whether the checkout around the project ignores its directory (mutmut's mutants/): then it is no checkout of
        the project, and every file counts as tracked."""
        root = self.root.resolve()
        ignored = subprocess.run(  # noqa: S603 - argv list, no shell
            [git, "-C", str(root.parent), "check-ignore", "-q", root.name], capture_output=True, check=False
        )
        return ignored.returncode == 0

    def _excludes(self, relative: str) -> bool:
        return any(parent in self.excluded for parent in PurePosixPath(relative).parents)

    def cmake_files(self) -> list[str]:
        return [path for path in self.files() if _is_cmake_file(PurePosixPath(path).name)]

    def _every_file(self) -> list[str]:
        """What a project that is no git checkout holds, as `tracked_files` counts it: its files and its build trees,
        which `files` leaves out (a committed `target/` is still committed)."""
        return sorted(self._walk_files(frozenset(), build_trees=True))

    def _walk_files(self, hidden: frozenset[str], *, build_trees: bool = False) -> Iterator[str]:
        from project_validator.ecosystems import is_build_tree

        for directory, subdirectories, files in os.walk(self.root):
            current = Path(directory)
            relative = PurePosixPath(current.relative_to(self.root).as_posix())
            subdirectories[:] = [
                name
                for name in subdirectories
                if _shown(name, top=current == self.root, hidden=hidden)
                and name not in _SKIPPED_DIRECTORIES
                and relative / name not in self.excluded
                and (build_trees or not is_build_tree(current / name))
                and not self._git_ignores(f"{relative / name}/")
            ]
            # A symlink to nothing has no content to read: it is not a file of the project.
            found = (str(PurePosixPath(relative, name)) for name in files if _exists(current / name))
            yield from (path for path in found if not self._git_ignores(path))


def _shown(name: str, *, top: bool, hidden: frozenset[str]) -> bool:
    """Whether a directory is walked for its name: not hidden, or a hidden one `hidden` names (see `Project.files`)."""
    return not name.startswith(".") or (top and name in hidden) or f"**/{name}" in hidden


class ExtractionError(Exception):
    """The facts could not be extracted: an extractor (`stage`) raised `error`. Nothing can be judged, and the cause
    is the validator's (a file it cannot read, a bug), not the project's."""

    def __init__(self, stage: str, error: Exception) -> None:
        super().__init__(f"the facts could not be extracted: {stage} raised {type(error).__name__}: {error}")
        self.stage = stage
        self.error = error


@dataclass(frozen=True, slots=True, kw_only=True)
class Progress:
    """What the validator is doing, for a view to show while it works: an extraction stage or a check, starting or
    done. A stage that is done says how long it took and how many facts it `found`; a check is `index` of `total`."""

    kind: Literal["stage", "check"]
    name: str
    done: bool
    seconds: float = 0.0
    found: int = 0
    index: int = 0
    total: int = 0


type Observer = Callable[[Progress], None]


class Context:
    """Everything a check may inspect; CI discovery is computed once and shared between checks."""

    def __init__(self, project: Project, providers: tuple[CiProvider, ...], options: Options) -> None:
        self.project = project
        self.providers = providers
        self.options = options
        self._shared: dict[str, object] = {}
        self._extracted: Facts | ExtractionError | None = None
        self._observers: list[Observer] = []

    def observe(self, observer: Observer) -> None:
        """Have `observer` told what the validator does from now on (see `Progress`)."""
        self._observers.append(observer)

    def notify(self, event: Progress) -> None:
        for observer in self._observers:
            observer(event)

    def shared[T](self, key: str, compute: Callable[[], T]) -> T:
        """What `compute` returns, computed once: extractors that read the same files (CMake's, for its facts and its
        custom targets) share the work."""
        if key not in self._shared:
            self._shared[key] = compute()
        return cast(T, self._shared[key])

    @cached_property
    def ci_files(self) -> tuple[CiFile, ...]:
        from project_validator.ci import find_ci_files
        from project_validator.ci.local_checks import local_check_files

        # Without CI, a local check script or task is read as the pipeline (upstream #384).
        return find_ci_files(self.project, self.providers) or local_check_files(self.project, self.options.local_checks)

    @cached_property
    def local_pipeline(self) -> bool:
        """Whether the pipeline is the local checks: the project has no CI, and is judged at an entry level."""
        from project_validator.ci.local_checks import LOCAL_CHECKS

        return bool(self.ci_files) and all(ci_file.provider is LOCAL_CHECKS for ci_file in self.ci_files)

    @cached_property
    def ci_currency(self) -> CiCurrency:
        """Which CI configurations are defunct (see `project_validator.ci.defunct`)."""
        from project_validator.ci.defunct import ci_currency
        from project_validator.evidence import README, documents

        # The README status-badges reads: the first found (at the root, then in .github/ and docs/).
        return ci_currency(self.project, self.ci_files, documents(self, README)[:1])

    @cached_property
    def live_ci_files(self) -> tuple[CiFile, ...]:
        """The CI configuration files but those of a defunct provider: what CI is judged to do is what live CI does,
        and a defunct configuration counts against the project once, in `ci-current`."""
        left_out = {path for defunct in self.ci_currency.defunct for path in defunct.paths}
        return tuple(ci_file for ci_file in self.ci_files if ci_file.path not in left_out)

    @cached_property
    def ci_analysis(self) -> CiAnalysis:
        """The CI jobs the facts show, as the checks judge them."""
        from project_validator.ci import ci_analysis

        return ci_analysis(self.facts)

    @property
    def facts(self) -> Facts:
        """The fact database (see `project_validator.facts`), built once, in stages, by
        `project_validator.extraction`. When an extractor fails, the failure is kept too: every later use raises the
        same `ExtractionError` without extracting again."""
        if self._extracted is None:
            self._extracted = self._extract()
        if isinstance(self._extracted, ExtractionError):
            raise self._extracted
        return self._extracted

    def _extract(self) -> Facts | ExtractionError:
        from project_validator.extraction import extract_facts

        try:
            return extract_facts(self)
        except ExtractionError as error:
            return error
        except Exception as error:  # noqa: BLE001 - any failure of an extractor is kept, to be reported once
            return ExtractionError("an extractor", error)

    @property
    def extraction_error(self) -> ExtractionError | None:
        """Why the facts could not be extracted, once that was tried; None before, and when they could."""
        return self._extracted if isinstance(self._extracted, ExtractionError) else None

    @cached_property
    def known_only(self) -> Context | None:
        """The project as if what was not read hid no run: its facts without the unknowns that may hide a job or a
        command (see `Unknown.hides`), by which an unknown result's floor is found (see `Result.floor`); None when
        there are none, or no facts. The unknowns that may hide settings stay: a setting that was not read may turn a
        tool off."""
        from project_validator.facts import Facts, Unknown

        if self.extraction_error is not None:
            return None
        facts = tuple(self.facts)
        kept = tuple(fact for fact in facts if not (isinstance(fact, Unknown) and fact.hides in ("jobs", "commands")))
        if len(kept) == len(facts):
            return None
        known = Context(self.project, self.providers, self.options)
        known._extracted = Facts(kept)
        return known

    @cached_property
    def structure(self) -> ProjectStructure:
        from project_validator.project_map import map_project

        return map_project(self.facts, self.live_ci_files, self.ci_analysis, self.ci_currency.defunct)

    @cached_property
    def tracked_files(self) -> tuple[str, ...]:
        """The files git tracks, or every file outside a git checkout (see `Project.tracked_files`)."""
        return tuple(self.project.tracked_files())

    def committed(self, relative: str) -> bool:
        return relative in self.tracked_files


type CheckFunction = Callable[[Context], Result]


def _no_languages() -> frozenset[str]:
    return frozenset()


@dataclass(frozen=True, slots=True, kw_only=True)
class Check:
    name: str
    description: str
    run: CheckFunction = field(repr=False)
    # Former names, still accepted by --only and --skip.
    aliases: tuple[str, ...] = ()
    # The languages of the components the check judges, asked when needed (plugins add components); none for a check
    # of every project.
    languages_from: Callable[[], frozenset[str]] = field(default=_no_languages, repr=False, compare=False)
    # The tool aspect the check judges (coverage, format): how the support matrix names its tools; None for a check
    # without tools.
    aspect: str | None = None
    # Whether only CI can satisfy the check (ci-present, platform-matrix): judged at an entry level, it warns instead of
    # failing when the pipeline is a project's local checks (upstream #384).
    ci_only: bool = False

    @property
    def languages(self) -> frozenset[str]:
        """The languages the check judges, as now known; none for a check that judges every project."""
        return self.languages_from()

    def applies_to(self, languages: frozenset[str]) -> bool:
        """A check without languages is language agnostic; others apply to projects using one of their languages."""
        return not self.languages or bool(self.languages & languages)


def check(
    *, name: str, description: str, languages: frozenset[str] = frozenset(), ci_only: bool = False
) -> Callable[[CheckFunction], Check]:
    """Turn a function taking a `Context` and returning a `Result` into a discoverable `Check`."""

    def wrap(function: CheckFunction) -> Check:
        return Check(
            name=name, description=description, run=function, languages_from=lambda: languages, ci_only=ci_only
        )

    return wrap
