"""The wellformed question: per format and unit, which data files parse and where and why the others do not. A test
suite's data and files too large to read are reported apart."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from project_validator.core import Detail
from project_validator.facts import Command, Facts, resolved
from project_validator.facts.arguments import program
from project_validator.facts.structure import Unit
from project_validator.facts.tools import owner
from project_validator.facts.wellformed import DataFile
from project_validator.questions import FORMATS, Answer, LanguageAnswers, Question, answer_dict, per_unit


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


def _data_files(facts: Facts, format_: str, unit: str) -> list[DataFile]:
    units = [found.directory for found in facts.of(Unit)] or ["."]
    return [file for file in facts.of(DataFile) if file.format == format_ and owner(file.path, units) == unit]


def _problems(files: Iterable[DataFile]) -> tuple[str, ...]:
    return tuple(located(file) for file in files if file.problem is not None)


# Programs and pre-commit hook ids that parse each format, and those that do with a given word (`prettier --check`).
_PARSERS = {
    "JSON": ("check-json", "pretty-format-json", "jsonlint", "check-jsonschema", "jq"),
    "YAML": ("check-yaml", "yamllint", "check-jsonschema", "yq"),
    "TOML": ("check-toml", "taplo", "tombi"),
    "XML": ("check-xml", "xmllint"),
}
_WITH_WORD = {"prettier": ("--check", "-c", "--list-different"), "biome": ("check", "ci", "format", "lint")}
_PRETTIER_FORMATS = frozenset({"JSON", "YAML"})


def checked_by(format_: str, facts: Facts) -> tuple[str, ...]:
    """The programs or hooks CI runs that parse `format_` files."""
    names = set(_PARSERS.get(format_, ()))
    found: dict[str, None] = {}
    for command in facts.of(Command):
        argv = resolved(command)
        name = program(argv)
        if name in names:
            found[name] = None
        elif format_ in _PRETTIER_FORMATS and name in _WITH_WORD and set(argv[1:]) & set(_WITH_WORD[name]):
            found[name] = None
    return tuple(found)


def wellformed_answer(format_: str, facts: Facts, unit: str = ".") -> WellformedAnswer:
    """How the files of `format_` in `unit` parse."""
    files = _data_files(facts, format_, unit)
    judged = [file for file in files if file.role != "test" and file.unread is None]
    return WellformedAnswer(
        language=format_,
        unit=unit,
        parsed=tuple(file.path for file in judged if file.problem is None),
        problems=_problems(judged),
        test_problems=_problems(file for file in files if file.role == "test"),
        test_data=tuple(file.path for file in files if file.role == "test" and file.unread is None),
        unread={file.path: file.unread for file in files if file.unread is not None},
        checked_by=checked_by(format_, facts),
    )


def wellformed_files(language: str, facts: Facts) -> LanguageAnswers[WellformedAnswer]:
    return per_unit(language, facts, lambda unit, _: wellformed_answer(language, facts, unit))


WELLFORMED_QUESTION = Question(
    name="wellformed",
    description="Which data files of each format in each unit parse, and where do the others break?",
    answer=wellformed_files,
    kinds=FORMATS,
)

__all__ = ["WELLFORMED_QUESTION", "WellformedAnswer", "located", "wellformed_answer", "wellformed_files"]
