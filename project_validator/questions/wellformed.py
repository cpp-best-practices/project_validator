"""The wellformed question: per format and unit, which data files parse and where and why the others do not. A test
suite's data and files too large to read are reported apart."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.ci.github_actions import GITHUB_ACTIONS, action_files, local_action
from project_validator.core import Detail
from project_validator.facts import NOTHING, ActionStep, CiJob, Command, ConfigurationFile, Facts, resolved
from project_validator.facts.arguments import program
from project_validator.facts.structure import Unit
from project_validator.facts.tools import ToolRun, owner
from project_validator.facts.wellformed import DataFile
from project_validator.questions import FORMATS, Answer, LanguageAnswers, Question, answer_dict, per_unit
from project_validator.questions.published import commands, entries, entry_for, validated


@dataclass(frozen=True, slots=True, kw_only=True)
class WellformedAnswer:
    """Whether one format's data files in one unit parse.

    `parsed`: judged files that parse; `problems`: `path:line:column: why` for each judged file that does not;
    `test_problems`: the same for test data, which may be malformed on purpose; `unread`: path -> why it was not read.
    """

    language: str
    unit: str = "."
    parsed: tuple[str, ...] = ()
    problems: tuple[str, ...] = ()
    test_problems: tuple[str, ...] = ()
    # Test data files that parsed; not judged.
    test_data: tuple[str, ...] = ()
    unread: Mapping[str, str]
    # The CI commands or pre-commit hooks that parse this format (rule 12: a parse today is a snapshot, not a gate).
    checked_by: tuple[str, ...] = ()
    # Parsed files a program CI runs must read, which refuses them when invalid: path -> program (cargo for
    # Cargo.toml).
    read_by: Mapping[str, str] = NOTHING

    @property
    def answer(self) -> Answer:
        return Answer.NO if self.problems else Answer.YES

    def as_dict(self) -> dict[str, object]:
        return answer_dict(
            self,
            self.answer,
            parsed=list(self.parsed),
            problems=list(self.problems),
            test_problems=list(self.test_problems),
            test_data=list(self.test_data),
            unread=dict(self.unread),
            checked_by=list(self.checked_by),
        )


def located(file: DataFile) -> str:
    """Where and why a file does not parse, as compilers write it: `path:line:column: why`."""
    where = f":{file.line}:{file.column}" if file.line is not None and file.column is not None else ""
    return Detail(f"{file.path}{where}: {file.problem}", file=file.path, line=file.line)


def _data_files(facts: Facts, format_: str, unit: str | None) -> list[DataFile]:
    """`format_`'s files in `unit`, or in the whole project when None."""
    units = [found.directory for found in facts.of(Unit)] or ["."]
    return [
        file
        for file in facts.of(DataFile)
        if file.format == format_ and (unit is None or owner(file.path, units) == unit)
    ]


def _problems(files: Iterable[DataFile]) -> tuple[str, ...]:
    return tuple(located(file) for file in files if file.problem is not None)


# Programs and pre-commit hook ids that parse each format, and those that do with a given word (`prettier --check`).
_PARSERS = {
    "JSON": ("check-json", "pretty-format-json", "jsonlint", "check-jsonschema", "jq"),
    "YAML": ("check-yaml", "yamllint", "check-jsonschema", "yq"),
    "TOML": ("check-toml", "taplo", "tombi"),
    "XML": ("check-xml", "xmllint"),
    "Dockerfile": ("hadolint",),
}
_WITH_WORD = {"prettier": ("--check", "-c", "--list-different"), "biome": ("check", "ci", "format", "lint")}
_PRETTIER_FORMATS = frozenset({"JSON", "YAML"})


def checked_by(format_: str, facts: Facts) -> tuple[str, ...]:
    """The programs or hooks CI runs that parse `format_` files."""
    names = set(_PARSERS.get(format_, ()))
    found: dict[str, None] = {}
    for command in facts.of(Command):
        if command.advisory:
            continue
        argv = resolved(command)
        name = program(argv)
        prettier = format_ in _PRETTIER_FORMATS and name in _WITH_WORD and set(argv[1:]) & set(_WITH_WORD[name])
        if name in names or prettier:
            found[name] = None
    return tuple(found)


def _read_by(paths: Iterable[str], facts: Facts) -> dict[str, str]:
    known, ran = entries(), commands(facts)
    # A CI configuration that does not parse runs nothing, so its CI reads it on every run (ci-lint judges it).
    ci = {job.origin.path: job.provider for job in facts.of(CiJob)} | _local_actions(facts)
    found = {path: ci[path] for path in paths if path in ci}
    # A tool CI runs reads the settings files it is configured by, and the build tool its build file.
    running = {run.tool for run in facts.of(ToolRun) if not run.advisory}
    settings = {found.path: found.reader for found in facts.of(ConfigurationFile) if found.reader in running}
    for path in paths:
        if (entry := entry_for(path, known)) is not None and (by := validated(path, entry, ran)):
            found[path] = by
        elif path in settings:
            found[path] = settings[path]
        elif by := _build_tool(path, ran):
            found[path] = by
    return found


def _local_actions(facts: Facts) -> dict[str, str]:
    """The metadata of each local action, which GitHub Actions reads each time a step that can fail a change uses it
    (#708)."""
    return {
        path: GITHUB_ACTIONS.name
        for step in facts.of(ActionStep)
        if not step.advisory and (directory := local_action(step.uses)) is not None
        for path in action_files(directory)
    }


def _build_tool(path: str, ran: Iterable[tuple[str, ...]]) -> str:
    """The build tool CI runs that reads build file `path` (policy/build_file_readers.toml), or ""."""
    name = PurePosixPath(path).name
    for entry in policy_tables.load("build_file_readers")["file"]:
        if name in entry["names"]:
            for argv in ran:
                if any(program(argv) == found[0] and set(found[1:]) <= set(argv[1:]) for found in entry["programs"]):
                    return program(argv)
    return ""


def _relabelled(files: list[DataFile], read_by: Mapping[str, str]) -> list[DataFile]:
    """The files, those a tool CI runs reads made product code."""
    # A file a tool CI runs reads is no test data, wherever it is (fuzz/Cargo.toml).
    return [replace(file, role="product") if file.path in read_by and file.role == "test" else file for file in files]


def _test_data(files: Iterable[DataFile]) -> tuple[str, ...]:
    """The paths of the test data files that were read."""
    return tuple(file.path for file in files if file.role == "test" and file.unread is None)


def wellformed_answer(format_: str, facts: Facts, unit: str | None = None) -> WellformedAnswer:
    """How the files of `format_` in `unit` (the whole project when None) parse."""
    files = _data_files(facts, format_, unit)
    read_by = _read_by([file.path for file in files if file.unread is None and file.problem is None], facts)
    files = _relabelled(files, read_by)
    judged = [file for file in files if file.role != "test" and file.unread is None]
    return WellformedAnswer(
        language=format_,
        unit=unit or ".",
        read_by=read_by,
        parsed=tuple(file.path for file in judged if file.problem is None),
        problems=_problems(judged),
        test_problems=_problems(file for file in files if file.role == "test"),
        test_data=_test_data(files),
        unread={file.path: file.unread for file in files if file.unread is not None},
        checked_by=checked_by(format_, facts),
    )


def wellformed_files(language: str, facts: Facts) -> LanguageAnswers[WellformedAnswer]:
    """One answer per format in each unit holding its files (docs/rules.md section 1: every check per unit)."""
    return per_unit(language, facts, lambda unit, _: wellformed_answer(language, facts, unit))


WELLFORMED_QUESTION = Question(
    name="wellformed",
    description="Which data files of each format in each unit parse, and where do the others break?",
    answer=wellformed_files,
    kinds=FORMATS,
)

__all__ = ["WELLFORMED_QUESTION", "WellformedAnswer", "located", "wellformed_answer", "wellformed_files"]
