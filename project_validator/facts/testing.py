"""The test aspect of tools (see `project_validator.facts.tools`): a test runner's run runs the project's tests.

What makes a file a test file is a language's own (`*_test.go` with `Test` functions, `@Test` methods under
`src/test/java`): a `TestFiles` component says so, and each file it matches is a `TestFile` fact. A runner's
`Definition` is where the tests it runs are defined: the test files of the kinds it runs, or the registrations a build
system reads (CTest's `add_test`, Meson's `test()`). Runners are ordinary `Tool`s; `test_runner` and `tested` only spell
them.
"""

from __future__ import annotations

import ast
import re
import warnings
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from functools import cache
from typing import Any

from project_validator import policy_tables
from project_validator.components import known
from project_validator.core import Project
from project_validator.facts import Command, Fact, Facts, Setting
from project_validator.facts.arguments import given_options, option_values, positional, starts_with
from project_validator.facts.coverage import COVERAGE
from project_validator.facts.roles import role
from project_validator.facts.tools import Claim, Definition, Run, Tool, provided

TEST = "test"
RUNS = "runs"


@dataclass(frozen=True, slots=True, kw_only=True)
class TestFiles:
    """A kind of test file of `languages`: a source whose path matches `path` and, if given, whose text `contains` a
    test. `name` says what it is (`Test functions in *_test.go files`)."""

    name: str
    languages: frozenset[str]
    path: re.Pattern[str]
    contains: re.Pattern[str] | None = None
    # The languages (or formats) the test files are written in, when not `languages`: the tests of a format
    # recognised by content are files of another format (a Helm chart's tests are YAML).
    written_in: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True, kw_only=True)
class TestFile(Fact):
    """A source file with tests in it, of the kind `kind` (a `TestFiles` name)."""

    language: str
    kind: str


@dataclass(frozen=True, slots=True, kw_only=True)
class EmptyTests(Fact):
    """A file that would be a test file of the kind `kind`, but whose tests all have empty bodies (see `only_empty`):
    it holds no test (upstream #583)."""

    language: str
    kind: str


# A body that holds nothing but white space and comments, from its `{`.
# A line comment runs to its line's end (`// }` closes nothing).
_EMPTY_BODY = re.compile(r"\{(?:\s|//[^\n]*+|/\*.*?\*/)*\}", re.DOTALL)
# What may stand between a test's parameters and its body: the rest of the signature, but no `=` (an expression body),
# `;` or another block.
_TO_BODY = re.compile(r"[^{};=]*")


@dataclass(frozen=True, slots=True)
class _Declaration:
    """How a framework declares a test (policy/tests.toml's `test_declarations`): None, Python's parser reads them;
    `follows`, the body is the block the declaration ends at, not after its parameters."""

    languages: frozenset[str]
    pattern: re.Pattern[str] | None
    follows: bool


@cache
def _declarations() -> tuple[_Declaration, ...]:
    return tuple(
        _Declaration(
            frozenset(found["languages"]),
            None if found.get("python") else re.compile(found["declaration"]),
            bool(found.get("body_follows")),
        )
        for found in policy_tables.load("tests")["test_declarations"]
    )


def test_bodies(language: str, text: str) -> list[bool]:
    """Whether each test the source `text`, of `language`, declares has an empty body (`#[test] fn t() {}`, `def
    test_t(): pass`; policy/tests.toml's `test_declarations`)."""
    return [
        empty
        for declaration in _declarations()
        if language in declaration.languages
        for empty in (_python_bodies(text) if declaration.pattern is None else _braced_bodies(declaration, text))
    ]


def only_empty(language: str, text: str) -> bool:
    """Whether the source `text`, of `language`, declares tests and every one has an empty body (see `test_bodies`);
    false when no test is found in it."""
    bodies = test_bodies(language, text)
    return bool(bodies) and all(bodies)


def _braced_bodies(declaration: _Declaration, text: str) -> Iterator[bool]:
    """Whether the body of each test `declaration` finds in `text` is empty; one with no block right after its
    signature (`fun t() = runTest { … }`, `it("x", () => check())`) has a body."""
    for found in declaration.pattern.finditer(text) if declaration.pattern else ():
        if declaration.follows:
            yield _EMPTY_BODY.match(text, found.end()) is not None
            continue
        signature = _signature_end(text, found.end())
        if signature is None:
            yield False
            continue
        between = _TO_BODY.match(text, signature)
        at = between.end() if between else signature
        yield text.startswith("{", at) and _EMPTY_BODY.match(text, at) is not None


def _signature_end(text: str, start: int) -> int | None:
    """Where the parameters a declaration opens (its last `(` is at `start - 1`, or the next one) close; None when
    they don't."""
    at = text.find("(", start - 1)
    depth = 0
    for index in range(at, len(text)) if at >= 0 else ():
        depth += {"(": 1, ")": -1}.get(text[index], 0)
        if depth == 0:
            return index + 1
    return None


def _python_bodies(text: str) -> Iterator[bool]:
    """Whether the body of each pytest or unittest test in the Python source `text` is empty: only `pass`, `...` or
    a docstring. Source that doesn't parse declares none that can be read."""
    try:
        with warnings.catch_warnings():  # the project's own code's warnings (an invalid escape) are not the validator's
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and (
            node.name.startswith("Test") or any(_test_case(base) for base in node.bases)
        ):
            yield from (_empty(found) for found in node.body if _test_function(found))
        elif _test_function(node):
            yield _empty(node)


def _test_case(base: ast.expr) -> bool:
    return (base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", "")).endswith("TestCase")


def _test_function(node: ast.stmt) -> bool:
    return isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test")


def _empty(function: ast.stmt) -> bool:
    body = function.body if isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef) else []
    return all(
        isinstance(statement, ast.Pass)
        or (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant))
        for statement in body
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Probe:
    """An extraction that runs the project's own tools, only when asked to (`--build`): `run` returns facts."""

    name: str
    run: Callable[[Project, object], Iterable[Fact]]


def known_test_files() -> tuple[TestFiles, ...]:
    return known(TestFiles)


def known_probes() -> tuple[Probe, ...]:
    return known(Probe)


def test_file_facts(project: Project, facts: Facts, kinds: Iterable[TestFiles]) -> Iterator[TestFile | EmptyTests]:
    """The source files (outside vendored code) that each kind of test file matches; one whose tests all have empty
    bodies is `EmptyTests` (upstream #583)."""
    from project_validator.facts.structure import SourceFile  # structure reads the profiles, which define test files

    kinds = tuple(kinds)
    for source in facts.of(SourceFile):
        if source.language is None or role(source.path) == "vendored":
            continue
        for kind in kinds:
            if source.language not in (kind.written_in or kind.languages) or not kind.path.search(source.path):
                continue
            text = project.read_text(source.path)
            if kind.contains is None or kind.contains.search(text):
                language = source.language if source.language in kind.languages else min(kind.languages)
                found = EmptyTests if only_empty(source.language, text) else TestFile
                yield found(origin=source.origin, language=language, kind=kind.name)


def tests_of(*kinds: str) -> Definition:
    """Tests defined by the test files of `kinds`; a runner has no tests without them. A separate test project's
    tests count for every unit."""
    names = frozenset(kinds)

    def found(facts: Facts) -> Iterator[str]:
        return (test.origin.path for test in facts.of(TestFile) if test.kind in names)

    def empty(facts: Facts) -> Iterator[tuple[str, str]]:
        return (
            (test.origin.path, f"{test.origin.path}: its tests have empty bodies")
            for test in facts.of(EmptyTests)
            if test.kind in names
        )

    return Definition(
        found=found,
        default=False,
        describe=" or ".join(kinds),
        kinds=tuple(kinds),
        from_test_units=True,
        placeholders=empty,
    )


def test_runner(
    *, name: str, languages: frozenset[str], how: str, runs: Claim, tests: Definition, reads: tuple[str, ...] = ()
) -> Tool:
    """A test runner: `how` to run it, and `tests`, where the tests it runs are defined."""
    return Tool(
        name=name, languages=languages, can={TEST: {RUNS: how}}, claims=runs, reads=reads, definitions={TEST: tests}
    )


def of_the_compiled_code(runner: Tool, languages: frozenset[str]) -> Tool:
    """`runner` as a runner of the tests of the code a build compiles into what its tests exercise, in `languages`: a
    PostgreSQL extension's C under pg_regress, an R package's src/ under R CMD check (upstream #276). It is never
    suggested for those languages, and named only where the project has its tests."""
    return replace(runner, languages=languages, can={TEST: {RUNS: ""}})


@dataclass(frozen=True, slots=True, kw_only=True)
class NoTestSelected(Fact):
    """A command CI runs that selects no test (upstream #477): a skip flag (`mvn test -DskipTests`), or a filter no
    test's name matches (`phpunit --filter NoSuchTest`). A run of a tool's `aspects` that it is (its tests, and the
    coverage they measure) is no run but an inert one, which says `reason` (see `facts.tools.tool_runs`)."""

    job: str
    words: tuple[str, ...]
    reason: str
    aspects: frozenset[str] = frozenset({TEST, COVERAGE})


def unselected(project: Project, facts: Facts) -> Iterator[NoTestSelected]:
    """The commands of `facts` that select no test (see `NoTestSelected` and policy/inert_commands.toml)."""
    text = cache(lambda: _source_text(project, facts))
    for command in facts.of(Command):
        if why := _skipped(command.words) or _filtered_out(command.words, text):
            yield NoTestSelected(origin=command.origin, job=command.job, words=command.words, reason=why)


def _from(words: tuple[str, ...], prefix: Iterable[str]) -> tuple[str, ...] | None:
    """The words from where `prefix` (a program and its subcommands) starts in `words`, also after what launches it
    (`coverage run -m pytest -k x`); None when it does not."""
    prefix = tuple(prefix)
    return next((words[at:] for at in range(len(words)) if starts_with(words[at:], prefix) is not None), None)


def _skipped(words: tuple[str, ...]) -> str:
    """Why a command skips every test, by an option of its program's (`-DskipTests`), else ""."""
    for found in policy_tables.load("inert_commands")["selects_no_test"]:
        if (argv := _from(words, found["program"])) is not None:
            given = set(given_options(argv))
            if option := next((str(option) for option in found["options"] if option in given), None):
                return f"{found['why']} ({option})"
    return ""


def _filtered_out(words: tuple[str, ...], text: Callable[[], str]) -> str:
    """Why a command's test filter selects no test: it is one word, which no source file holds, else "" (see
    policy/inert_commands.toml's `test_filters`)."""
    for found in policy_tables.load("inert_commands")["test_filters"]:
        if (argv := _from(words, found["program"])) is None:
            continue
        given, value = _filter(argv, found)
        word = re.fullmatch(found["pattern"], value) if value else None
        if word is not None and word[1].lower() not in text():
            return f"no test's name matches {given}"
    return ""


def _filter(argv: tuple[str, ...], found: Mapping[str, Any]) -> tuple[str, str]:
    """A test runner's filter in `argv`, as given (`--filter NoSuchTest`) and its value, by its option or as its first
    positional argument before `--`; ("", "") when there is none."""
    if option := found.get("option"):
        values = option_values(argv, option)
        return (f"{option} {values[-1]}", values[-1]) if values else ("", "")
    before = argv[: argv.index("--")] if "--" in argv else argv
    words, _ = positional(before[len(found["program"]) - 1 :], frozenset(found.get("with_values", ())))
    return (words[0], words[0]) if words else ("", "")


def _source_text(project: Project, facts: Facts) -> str:
    """The paths and text of the project's source files outside vendored code, in lower case: a test's name is
    written there (its function, class or file's name, a data set's). Not its data files: CI's configuration names
    the filter."""
    from project_validator.ecosystems import formats
    from project_validator.facts.structure import SourceFile

    data = formats()
    sources = [
        source.path
        for source in facts.of(SourceFile)
        if source.language and source.language not in data and role(source.path) != "vendored"
    ]
    return "\n".join(part.lower() for path in sources for part in (path, project.read_text(path)))


@dataclass(frozen=True, slots=True, kw_only=True)
class NativeModule(Fact):
    """Code of `language` built into the module `module` that code of `host` imports: a pybind11 or nanobind module
    (`pybind11_add_module(example ...)`), a PyO3 crate. `module` is None when its name could not be read."""

    language: str
    host: str
    module: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Binder:
    """How a manifest of `manager` builds code of `language` into a module `host` imports: whether it `builds` one, by
    its text (a crate that depends on PyO3), and the module's name, by `module` (None when it cannot be read)."""

    manager: str
    language: str
    host: str
    builds: Callable[[str], bool]
    module: Callable[[str], str | None]


@dataclass(frozen=True, slots=True, kw_only=True)
class TestedThrough(Fact):
    """The test files of `host` that import the native module of `language` built at `origin` (see `NativeModule`),
    which test its code (the maintainer, on upstream #526: ast-grep's crates/pyo3 has no Rust tests, and its pytest
    tests test it). `module` is None when the module's name could not be read: whether any test imports it is then
    unknown."""

    language: str
    host: str
    module: str | None
    tests: tuple[str, ...] = ()


def known_binders() -> tuple[Binder, ...]:
    return known(Binder)


# How a test file of each host language imports a module, by the module's name.
_IMPORTS: Mapping[str, Callable[[str], re.Pattern[str]]] = {
    "Python": lambda module: re.compile(rf"^[ \t]*(?:from|import)[ \t]+{re.escape(module)}\b", re.MULTILINE),
}


def _bound(project: Project, facts: Facts, binders: Iterable[Binder]) -> Iterator[NativeModule]:
    """The native modules the manifests of each binder's package manager build."""
    from project_validator.facts.dependencies import Declared

    for binder in binders:
        for manifest in facts.where(Declared, manager=binder.manager):
            if binder.builds(text := project.read_text(manifest.origin.path)):
                module = binder.module(text)
                yield NativeModule(origin=manifest.origin, language=binder.language, host=binder.host, module=module)


def native_module_tests(project: Project, facts: Facts, binders: Iterable[Binder]) -> Iterator[TestedThrough]:
    """For each native module (`NativeModule`, and those the binders find), the test files of its host that import
    it."""
    for native in (*facts.of(NativeModule), *_bound(project, facts, binders)):
        imports = _IMPORTS[native.host](native.module) if native.module is not None else None
        tests = (
            ()
            if imports is None
            else tuple(
                test.origin.path
                for test in facts.where(TestFile, language=native.host)
                if imports.search(project.read_text(test.origin.path))
            )
        )
        yield TestedThrough(
            origin=native.origin, language=native.language, host=native.host, module=native.module, tests=tests
        )


def tested(*, read: Iterable[Setting | str] = (), heuristic: bool = False) -> Run:
    return provided(TEST, RUNS, read=read, heuristic=heuristic)


__all__ = [
    "RUNS",
    "TEST",
    "Binder",
    "NativeModule",
    "NoTestSelected",
    "Probe",
    "TestFile",
    "TestFiles",
    "TestedThrough",
    "known_binders",
    "known_probes",
    "known_test_files",
    "native_module_tests",
    "of_the_compiled_code",
    "test_file_facts",
    "test_runner",
    "tested",
    "tests_of",
    "unselected",
]
