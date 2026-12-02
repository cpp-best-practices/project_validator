"""Whether the project's data files parse. A format's profile defines a `Parser` for each of its formats; each of the
project's own files in a format with a parser is a `DataFile` fact, parsed once at extraction, with where and why it
does not parse. Nothing here judges: the `wellformed` question counts, and its policy decides."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.components import known
from project_validator.core import Project
from project_validator.facts import Fact, Facts
from project_validator.parsing import ParseError

# Files larger than this are not parsed, and recorded as unread.
MAX_SIZE: int = policy_tables.load("limits")["files"]["most_parsed_bytes"]
NESTED_MESSAGE = "nested too deeply to read"


type Parse = Callable[[str, bytes], None]


def decoded(data: bytes) -> str:
    """A file's bytes as UTF-8 text (a byte order mark allowed); `ParseError` when they are not UTF-8."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ParseError(f"not UTF-8 ({error.reason} at byte {error.start})") from error


@dataclass(frozen=True, slots=True, kw_only=True)
class Parser:
    """How the files of one format are read for well-formedness: `parse(path, data)` returns when `data`, the bytes of
    the file at `path`, is well formed, and raises `ParseError` where it is not (the path may say how to read the
    data: a `tsconfig.json` allows comments). A profile defines one per format; they are found, not listed."""

    format: str
    parse: Parse
    # Whether the format's files are binary (an image, an archive): one is never a template, whatever its bytes hold.
    binary: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class DataFile(Fact):
    """A file in a format with a parser, and whether it parses: `problem` says why it does not (None when it does),
    at `line`:`column` when the parser says; `unread` says why it was not parsed (too large, a template). `role` is
    the file's
    (see `project_validator.facts.roles`): a test suite's data may be malformed on purpose."""

    format: str
    role: str = "product"
    problem: str | None = None
    line: int | None = None
    column: int | None = None
    # Why the file was not parsed: too large, or a template.
    unread: str | None = None

    @property
    def path(self) -> str:
        return self.origin.path


# A placeholder a build substitutes before the file is read (Gradle's and autoconf's `@GIT_BRANCH@`): a file that
# holds one and does not parse is a template, not malformed.
_PLACEHOLDER = re.compile(rb"@[A-Z][A-Z0-9_]*@")
# What else makes a file that does not parse a template (upstream #473): a word of its name, or a template block
# opening one of its lines.
_TEMPLATES = policy_tables.load("templates")
_TEMPLATE_WORDS = frozenset(_TEMPLATES["names"]["words"])
_TEMPLATE_BLOCK = re.compile(
    rb"^[ \t]*(" + b"|".join(re.escape(opener.encode()) for opener in _TEMPLATES["blocks"]["openers"]) + rb")", re.M
)


def known_parsers() -> tuple[Parser, ...]:
    """Every parser a profile or a plugin defines."""
    return known(Parser)


def parsed_formats() -> frozenset[str]:
    """The formats the known parsers read (plugins add parsers, so it is asked when needed)."""
    return frozenset(parser.format for parser in known_parsers())


def _parsed(project: Project, parser: Parser, found: DataFile) -> DataFile:
    """`found`, the data file at its path, with how it parses; a template is rendered before it is read, so it is
    not parsed as it is."""
    if found.role == "template":
        return replace(found, unread="a template, rendered before it is read")
    if project.size(found.path) > MAX_SIZE:
        return replace(found, unread=f"larger than {MAX_SIZE >> 20} MiB")
    data = project.read_bytes(found.path)
    try:
        parser.parse(found.path, data)
    except ParseError as error:
        if not parser.binary and (template := _template(found.path, data)):
            return replace(found, unread=template)
        return replace(found, problem=error.message, line=error.line, column=error.column)
    except RecursionError:
        return replace(found, problem=NESTED_MESSAGE)
    return found


def _template(path: str, data: bytes) -> str | None:
    """Why the text `data` of the file at `path`, which does not parse, is a template, if it is one."""
    if _PLACEHOLDER.search(data):
        return "a template (its @NAME@ placeholders are substituted before it is read)"
    if not _TEMPLATE_WORDS.isdisjoint(PurePosixPath(path).name.lower().split(".")[1:]):
        return "a template (its name says so), rendered before it is read"
    if block := _TEMPLATE_BLOCK.search(data):
        return f"a template (a line opens a template block, `{block[1].decode()}`), rendered before it is read"
    return None


def data_file_facts(project: Project, facts: Facts, parsers: Iterable[Parser]) -> Iterator[DataFile]:
    """Each of the project's own files (vendored ones apart) in a format one of `parsers` reads, parsed."""
    from project_validator.facts.structure import SourceFile  # structure reads the profiles, which define parsers

    by_format = {parser.format: parser for parser in parsers}
    for source in facts.of(SourceFile):
        parser = by_format.get(source.language or "")
        if parser is not None and not source.vendored:
            yield _parsed(project, parser, DataFile(origin=source.origin, format=parser.format, role=source.role))


__all__ = [
    "MAX_SIZE",
    "NESTED_MESSAGE",
    "DataFile",
    "Parse",
    "ParseError",
    "Parser",
    "data_file_facts",
    "decoded",
    "known_parsers",
    "parsed_formats",
]
