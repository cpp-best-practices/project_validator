"""The fact database: what the extractors learned about a project, each fact with where it was found.

Facts are immutable records. Extractors (CI providers first; build systems, toolchains and tools later) record them;
questions query them (see docs/architecture.md). Nothing here judges a project.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Protocol, cast, runtime_checkable

from project_validator.parsing import Span
from project_validator.templates import SHELL, known

type Location = tuple[str | int, ...]

NOTHING: Mapping[str, Any] = MappingProxyType({})
DERIVED: Mapping[str, Any] = MappingProxyType({"derived": True})
"""The metadata of a field derived from a fact's others once it is made: not recorded (`as_dict`) or compared."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Origin:
    """Where a fact was found: a file, and the place inside it (`("jobs", "test", "steps", 3, "run")`)."""

    path: str
    at: Location = ()
    # Where in the file, when the reader knows: the line, and the column when known.
    span: Span | None = None

    def __str__(self) -> str:
        """`.github/workflows/ci.yml:jobs.test.steps[3].run`; with a span, as compilers write it, then the place:
        `CMakeLists.txt:12:1`, `Makefile:40:1 (check)`."""
        place = ""
        for part in self.at:
            place += f"[{part}]" if isinstance(part, int) else f".{part}" if place else part
        if self.span is not None:
            return f"{self.path}:{self.span} ({place})" if place else f"{self.path}:{self.span}"
        return f"{self.path}:{place}" if place else self.path


@dataclass(frozen=True, slots=True, kw_only=True)
class Fact:
    origin: Origin


@dataclass(frozen=True, slots=True, kw_only=True)
class CiConfiguration(Fact):
    """A CI configuration file of `provider`, whether or not any job is read from it."""

    provider: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CiTriggers(Fact):
    """The events a CI configuration runs on (a GitHub workflow's `on:`): `push`, `pull_request`, `schedule`."""

    provider: str
    events: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class CiJob(Fact):
    """One CI job as it runs: one combination of its matrix, on one runner.

    `id` is unique in the project and names the job in other facts. `heuristic` jobs come from configuration that is
    not parsed; their commands are unknown. A job that never `builds` the project (pre-commit.ci, which only runs
    hooks) runs tools, but is no platform or build configuration the project is built on.
    """

    id: str
    provider: str
    name: str
    os: str
    matrix: Mapping[str, str] = NOTHING
    image: str | None = None
    # The runner's architecture (`arm64`, `x64`), where its labels say (see `platforms.runner_architecture`).
    arch: str = ""
    # The images of the service containers the job runs beside itself (a database its tests use).
    services: tuple[str, ...] = ()
    env: Mapping[str, str] = NOTHING
    heuristic: bool = False
    builds: bool = True


# Paths patterns that select a run's files: (the directory they are relative to, the pattern, how it matches), as
# `facts.tools.GLOB` says.
type Selection = tuple[tuple[str, str, str], ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Command(Fact):
    """A command a CI job runs: its arguments as the shell splits them, after matrix values are substituted.

    `line` is the command as written. Arguments still holding an expression the validator cannot evaluate
    (`${{ secrets.TOKEN }}`) are kept as written.
    """

    job: str
    argv: tuple[str, ...]
    line: str
    env: Mapping[str, str] = NOTHING
    directory: str | None = None
    # The condition the step runs under (GitHub's `if:`), as written after matrix values are substituted.
    condition: str | None = None
    # What the command needs, to run, that the checkout does not settle (a secret a step's `if:` tests, a variable a
    # makefile's conditional tests that is neither the job's nor its runner's), as written; empty when it runs in the
    # runs CI makes (upstream #361).
    requires: str = ""
    # Why the command cannot fail the pipeline, when it cannot (`continue-on-error`, `allow_failure`): it runs, but
    # only advises, so it is no gate. Empty for a command whose failure fails its job.
    advisory: str = ""
    # The commands that ran this one in turn, outermost first (CI's `npm test`, then the package's test script).
    via: tuple[Origin, ...] = ()
    # The commands piped into it, first to last (see `ShellCommand.piped`).
    piped: tuple[tuple[str, ...], ...] = ()
    # The command whose output gives it more arguments, when one does (`find . -name '*.sh' | xargs shellcheck`: the
    # find; `()` when what feeds it is not known): see `facts.file_lists`.
    fed: tuple[str, ...] | None = None
    # The files what runs it keeps from it, and gives it alone (pre-commit's `exclude:` and `files:`), as a tool's own
    # settings do (see `ToolRun.excluded`); a command it runs in turn keeps them.
    excluded: Selection = ()
    included: Selection = ()
    # The arguments as run (see `resolved`), derived from `argv` and `env` once the command is made.
    words: tuple[str, ...] = field(init=False, repr=False, compare=False, metadata=DERIVED)

    def __post_init__(self) -> None:
        object.__setattr__(self, "words", _resolve(self.argv, self.env))


# Where GitHub Actions workflows are: a GitHub job's identity starts with its workflow's path, or its caller's.
GITHUB_WORKFLOWS = ".github/workflows/"


def whole_environment(command: Command) -> bool:
    """Whether a command's environment is all its job sets (upstream #361): GitHub Actions passes a job no variable
    its workflow does not name (secrets and repository variables only through expressions); other services add those
    their settings define, which the checkout does not show."""
    return command.job.startswith(GITHUB_WORKFLOWS)


def resolved(command: Command) -> tuple[str, ...]:
    """The command's arguments with the shell variables its environment defines (`$BUILD_TYPE`) put in place; a
    word that is one variable becomes the words of its value.

    A command that runs another (`sudo make`, `bundle exec rake`) is expanded into that command by a launcher (see
    `project_validator.facts.expansion.launcher`)."""
    return command.words


def _resolve(argv: tuple[str, ...], env: Mapping[str, str]) -> tuple[str, ...]:
    if not any("$" in word for word in argv):
        return argv

    def words(word: str) -> tuple[str, ...]:
        """A word that is one variable splits into the words of its value, as the shell splits an unquoted
        expansion (`$CABAL v2-test` with `CABAL="cabal -v"`)."""
        template = SHELL.parse(word)
        expanded = template.substituted(known(env))
        whole = template.whole is not None and expanded != word
        return tuple(expanded.split()) if whole and expanded.strip() else (expanded,)

    return tuple(found for word in argv for found in words(word))


@dataclass(frozen=True, slots=True, kw_only=True)
class ActionStep(Fact):
    """A reusable step a CI job runs, such as a GitHub action, with its inputs."""

    job: str
    uses: str
    inputs: Mapping[str, str] = NOTHING
    condition: str | None = None
    # What the step needs, to run, that the checkout does not settle (see `Command.requires`).
    requires: str = ""
    # Why the step cannot fail the pipeline, when it cannot (see `Command.advisory`).
    advisory: str = ""
    # The environment the step runs in (the workflow's, the job's and its own `env`), for an action configured by it
    # (super-linter's `VALIDATE_*` switches).
    env: Mapping[str, str] = NOTHING


@dataclass(frozen=True, slots=True, kw_only=True)
class StepReference(Fact):
    """A reusable step a CI configuration file refers to (`actions/checkout@v4`, a reusable workflow a job calls), as
    written, whether or not what refers to it runs: what it is pinned to is a property of the file."""

    reference: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Unknown(Fact):
    """Something an extractor could not read, so that its absence is not taken for "no".

    `hides` says what it may hide: whole `jobs` (a reusable workflow in another repository, a provider scanned
    heuristically), `commands` of a job (a line that cannot be split, a script that cannot be expanded), the
    `matrix` values of a job, or `settings` of the `tools` named. A question counts the unknowns that may hide what it
    asks about.
    """

    subject: str
    reason: str
    hides: str = "commands"
    tools: tuple[str, ...] = ()
    # The languages whose questions it counts for: a package script's program that cannot be read hides only that
    # package's languages' runs (upstream #273); none, every language's.
    languages: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True, kw_only=True)
class PartlyRead(Fact):
    """Something a reader could follow only in part (a script with what its parser takes for a syntax error). What it
    could read is used; the rest is noted, never unknown: the limit may be the reader's, not the project's, so it is
    no reason to judge a question unknown (see `Unknown` for what is)."""

    subject: str
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Setting(Fact):
    """A setting of a tool, as a configuration file writes it: `key` is dotted (`run.branch`) and `value` is a string,
    number, boolean, or tuple of those. `heuristic` settings are matched in text that is not parsed (code)."""

    tool: str
    key: str
    value: object
    heuristic: bool = False

    @property
    def path(self) -> str:
        return self.origin.path


@dataclass(frozen=True, slots=True, kw_only=True)
class ConfigurationFile(Fact):
    """A file a settings reader (`reader`, named after its tool) read, whatever it holds."""

    reader: str

    @property
    def path(self) -> str:
        return self.origin.path


class Facts:
    """Every fact about one project, in the order the extractors recorded them, with the queries questions use."""

    __slots__ = ("_kinds", "_shared", "all")

    def __init__(self, found: Iterable[Fact] = ()) -> None:
        self.all = tuple(found)
        self._kinds: dict[type[Fact], tuple[Fact, ...]] = {}
        self._shared: dict[str, object] = {}

    def shared[T](self, key: str, compute: Callable[[], T]) -> T:
        """What `compute` makes of these facts, made once (the texts requirements are matched in)."""
        if key not in self._shared:
            self._shared[key] = compute()
        return cast(T, self._shared[key])

    def __iter__(self) -> Iterator[Fact]:
        return iter(self.all)

    def __add__(self, more: Iterable[Fact]) -> Facts:
        return Facts((*self.all, *more))

    def of[F: Fact](self, kind: type[F]) -> tuple[F, ...]:
        """The facts of `kind` (or a subclass), in order."""
        if kind not in self._kinds:
            self._kinds[kind] = tuple(fact for fact in self.all if isinstance(fact, kind))
        return self._kinds[kind]  # type: ignore[return-value]

    def where[F: Fact](self, kind: type[F], **fields: object) -> tuple[F, ...]:
        """The facts of `kind` whose `fields` have the values given."""
        return tuple(
            fact for fact in self.of(kind) if all(getattr(fact, name) == value for name, value in fields.items())
        )

    def settings(self, tool: str, *, paths: Iterable[str] | None = None) -> tuple[Setting, ...]:
        """The settings of `tool`, in the files `paths` (in that order) or anywhere."""
        found = self.where(Setting, tool=tool)
        if paths is None:
            return found
        return tuple(setting for path in dict.fromkeys(paths) for setting in found if setting.path == path)

    def setting(self, tool: str, key: str, *, paths: Iterable[str] | None = None) -> Setting | None:
        """The first setting of `tool` called `key`, in the files `paths` (in that order) or anywhere."""
        return next((setting for setting in self.settings(tool, paths=paths) if setting.key == key), None)

    def first_file(self, reader: str, paths: Iterable[str]) -> str | None:
        """The first of `paths` that `reader` read: the file a tool reads when it reads the first that exists."""
        read = {found.path for found in self.where(ConfigurationFile, reader=reader)}
        return next((path for path in paths if path in read), None)

    def configured(self, tool: str, paths: Iterable[str]) -> str | None:
        """The first of `paths` that has a setting of `tool`: the file the tool reads, when it reads the first."""
        return next((setting.path for setting in self.settings(tool, paths=paths)), None)

    def as_dicts(self) -> list[dict[str, object]]:
        return [as_dict(fact) for fact in self.all]


@runtime_checkable
class Plain(Protocol):
    """A value of a fact that writes its own JSON-ready form."""

    def as_dict(self) -> dict[str, object]: ...


def as_dict(fact: Fact) -> dict[str, object]:
    """A fact as JSON-ready data: its kind, then its fields, with the origin written out."""
    data: dict[str, object] = {"kind": type(fact).__name__}
    for item in dataclasses.fields(fact):
        if not item.metadata.get("derived"):
            data[item.name] = _plain(getattr(fact, item.name))
    return data


def _plain(value: object) -> object:
    if isinstance(value, Origin):
        return str(value)
    if isinstance(value, Plain):
        return value.as_dict()  # a value that writes itself (an `Applies`, with its open sets)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        # A value of a fact (where a build file's setting applies): its fields that say something.
        fields = ((item.name, getattr(value, item.name)) for item in dataclasses.fields(value))
        return {name: _plain(item) for name, item in fields if item is not None and item != frozenset()}
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_plain(item) for item in value]
    if isinstance(value, frozenset):
        return sorted((_plain(item) for item in value), key=repr)
    return value


def collected(groups: Iterable[Iterable[Fact]]) -> Facts:
    return Facts(tuple(fact for group in groups for fact in group))


__all__ = [
    "DERIVED",
    "GITHUB_WORKFLOWS",
    "NOTHING",
    "ActionStep",
    "CiConfiguration",
    "CiJob",
    "CiTriggers",
    "Command",
    "ConfigurationFile",
    "Fact",
    "Facts",
    "Origin",
    "PartlyRead",
    "Setting",
    "StepReference",
    "Unknown",
    "as_dict",
    "collected",
    "resolved",
    "whole_environment",
]
