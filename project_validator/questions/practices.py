"""The settings questions: per language (and per compiler, where a practice is judged so), which settings a practice
asks for (strict warnings, warnings as errors) are met, and where."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from project_validator.facts import Facts
from project_validator.facts.practices import (
    Place,
    Practice,
    PracticeName,
    Texts,
    advised,
    ci_texts,
    met,
    notes,
    practices_of,
)
from project_validator.facts.structure import SourceFile, Unit
from project_validator.facts.tools import InertRun, known_tools, owner
from project_validator.questions import (
    EVERY_KIND,
    Answer,
    LanguageAnswers,
    Question,
    answer_dict,
    language_wide,
    units_of,
    unknowns_for,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Compiled:
    """For one compiler (None: none to tell apart), the requirements met (each with where) and those missing."""

    compiler: str | None
    found: tuple[tuple[str, tuple[str, ...]], ...]
    missing: tuple[str, ...]
    # Requirement -> what was found, when the evidence says more than its name.
    shown: tuple[tuple[str, str], ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {"compiler": self.compiler, "found": dict(self.found), "missing": list(self.missing)}


@dataclass(frozen=True, slots=True, kw_only=True)
class PracticeAnswer:
    language: str
    unit: str
    practice: Practice
    answer: Answer
    compiled: tuple[Compiled, ...]
    unknowns: tuple[str, ...] = ()
    skipped: str | None = None
    # When not met: which parts (`Practice.parts`) are found and which are not.
    parts_found: tuple[str, ...] = ()
    parts_missing: tuple[str, ...] = ()
    # When not met: requirement -> paths where it is missing, and tool -> its configuration files for tools that would
    # meet one but never run (upstream #248).
    lacking: tuple[tuple[str, tuple[str, ...]], ...] = ()
    idle: tuple[tuple[str, tuple[str, ...]], ...] = ()
    # When not met: missing requirements met only where CI can't fail, each with why.
    advisory: tuple[tuple[str, str], ...] = ()
    # When not met: tools that would meet a missing requirement but whose runs check nothing, each with why.
    inert: tuple[tuple[str, str], ...] = ()
    # What narrows the settings that meet requirements without cancelling them (`Requirement.noted`).
    notes: tuple[str, ...] = ()
    # When not met in a unit: requirements met elsewhere whose runs do not reach this unit's files of the language.
    unreached: tuple[str, ...] = ()

    def advised(self) -> tuple[tuple[str, str], ...]:
        """What meets the practice only where CI can't fail, each with why (upstream #479)."""
        return self.advisory

    def inert_tools(self) -> tuple[tuple[str, str], ...]:
        """Tools that would meet the practice but whose runs check nothing, each with why (upstream #476, #477)."""
        return self.inert

    def found(self) -> tuple[str, ...]:
        """Every requirement met for some compiler, in order."""
        return tuple(dict.fromkeys(name for compiled in self.compiled for name, _ in compiled.found))

    def shown(self) -> tuple[str, ...]:
        """What meets each met requirement as the evidence shows it (`c_std=c11`), else its name."""
        return tuple(
            dict.fromkeys(
                dict(compiled.shown).get(name, name) for compiled in self.compiled for name, _ in compiled.found
            )
        )

    def as_dict(self) -> dict[str, object]:
        return answer_dict(
            self,
            self.answer,
            practice=self.practice.name,
            compilers=[compiled.as_dict() for compiled in self.compiled],
            unknowns=list(self.unknowns),
        )


def _compiled(
    practice: Practice, facts: Facts, compiler: str | None, texts: Texts, language: str, at: Place | None = None
) -> Compiled:
    found: list[tuple[str, tuple[str, ...]]] = []
    missing: list[str] = []
    shown: list[tuple[str, str]] = []
    for requirement in practice.requirements(facts, compiler):
        found_for = met(practice, requirement, facts, compiler, texts, at)
        if evidence := tuple(where for where in found_for if not where.languages or language in where.languages):
            found.append((requirement.name, tuple(str(where) for where in evidence)))
            # Shown as found only when all of it says the same kind of thing (valgrind alone, not beside an ASan flag).
            if all(found_.shown for found_ in evidence) and (what := evidence[0].shown):
                shown.append((requirement.name, what))
        else:
            missing.append(requirement.name)
    return Compiled(compiler=compiler, found=tuple(found), missing=tuple(missing), shown=tuple(shown))


def _met(practice: Practice, compiled: tuple[Compiled, ...]) -> bool:
    if practice.forbids:
        return not any(compiled_for.found for compiled_for in compiled)
    if practice.any_one:
        return any(compiled_for.found for compiled_for in compiled)
    return bool(compiled) and all(not compiled_for.missing for compiled_for in compiled)


def _answer(practice: Practice, met: bool, unknown: bool) -> Answer:
    """Unknown when what was not read may hide a missing requirement met (or, for a forbidding practice, one found)."""
    in_doubt = met if practice.forbids else not met
    if in_doubt and unknown:
        return Answer.UNKNOWN
    return Answer.YES if met else Answer.NO


def _configured(tool: str, facts: Facts) -> tuple[str, ...]:
    """The files that configure the known tool `tool`."""
    known = (found for found in known_tools() if found.name == tool)
    return tuple(
        sorted(
            {path for found in known for definition in found.definitions.values() for path in definition.found(facts)}
        )
    )


def _lacking(
    practice: Practice, facts: Facts, compiled: tuple[Compiled, ...]
) -> tuple[tuple[tuple[str, tuple[str, ...]], ...], tuple[tuple[str, tuple[str, ...]], ...]]:
    """Where each missing requirement is missing, and each tool that would meet one, configured but never run, with
    its configuration files."""
    missing = {name for compiled_for in compiled for name in compiled_for.missing}
    lacking: dict[str, tuple[str, ...]] = {}
    idle: dict[str, tuple[str, ...]] = {}
    for requirement in practice.requirements(facts, None):
        if requirement.name not in missing:
            continue
        if requirement.lacking is not None and (where := tuple(requirement.lacking(facts))):
            lacking[requirement.name] = where
        idle |= {tool: files for tool in requirement.tools if (files := _configured(tool, facts))}
    return tuple(lacking.items()), tuple(idle.items())


def _short_of(answer: PracticeAnswer, facts: Facts, texts: Texts) -> PracticeAnswer:
    """A practice not met, with what it falls short of: parts found and missing, and (unless it forbids settings)
    where requirements are missing and which tools are configured but idle."""
    practice = answer.practice
    found = tuple(part.name for part in practice.parts if met(practice, part, facts, None, texts))
    missing = tuple(part.name for part in practice.parts if found and part.name not in found)
    lacking, idle = ((), ()) if practice.forbids else _lacking(practice, facts, answer.compiled)
    absent = {name for compiled in answer.compiled for name in compiled.missing}
    advisory = () if practice.forbids else _advisory(answer, facts, absent)
    inert = _inert(practice, facts, absent)
    idle = tuple((tool, files) for tool, files in idle if tool not in dict(inert))
    return replace(
        answer, parts_found=found, parts_missing=missing, lacking=lacking, idle=idle, advisory=advisory, inert=inert
    )


def _advisory(answer: PracticeAnswer, facts: Facts, absent: set[str]) -> tuple[tuple[str, str], ...]:
    """The `absent` requirements met only where CI can't fail or another setting cancels them, each with why."""
    practice = answer.practice
    requirements = (
        requirement for compiled in answer.compiled for requirement in practice.requirements(facts, compiled.compiler)
    )
    return tuple(
        dict.fromkeys(
            (found.name, why)
            for found in requirements
            if found.name in absent and (why := advised(found, facts, practice.reads))
        )
    )


def _inert(practice: Practice, facts: Facts, absent: set[str]) -> tuple[tuple[str, str], ...]:
    """Tools that would meet an `absent` requirement but whose runs check nothing (`InertRun`), each with why."""
    tools = {tool for found in practice.requirements(facts, None) if found.name in absent for tool in found.tools}
    return tuple(dict.fromkeys((run.tool, run.reason) for run in facts.of(InertRun) if run.tool in tools))


def practice_answer(name: str, language: str, facts: Facts, unit: str | None = None) -> PracticeAnswer | None:
    """Whether CI or the build meets practice `name` for `language` (in `unit`, by what reaches it; None: anywhere);
    None when it does not apply."""
    practices = practices_of(name, language)
    if not practices:
        return None
    practice = practices[0]
    here = unit or "."
    if (skipped := practice.skipped(facts)) is not None:
        return PracticeAnswer(
            language=language, unit=here, practice=practice, answer=Answer.IMPOSSIBLE, compiled=(), skipped=skipped
        )
    if unit is not None and practice.needs_tests and unit in _untested_units(language, facts):
        return PracticeAnswer(
            language=language,
            unit=here,
            practice=practice,
            answer=Answer.IMPOSSIBLE,
            compiled=(),
            skipped=f"no {language} tests here to run under them",
        )
    at = None if unit is None else (language, unit)
    compilers = practice.compilers(facts) if practice.compilers else (None,)
    texts = ci_texts(facts)
    compiled = tuple(_compiled(practice, facts, compiler, texts, language, at) for compiler in compilers)
    # Unread settings of the tools its requirements name count too (a linter run under an unsettled requirement).
    named = tuple(
        tool for compiler in compilers for found in practice.requirements(facts, compiler) for tool in found.tools
    )
    unknowns = unknowns_for((), facts, reads=(*practice.reads, *named), language=language)
    met_ = _met(practice, compiled)
    answer = _answer(practice, met_, bool(unknowns))
    noted = tuple(
        dict.fromkeys(why for found in practice.requirements(facts, None) for why in notes(practice, found, facts))
    )
    found = PracticeAnswer(
        language=language,
        unit=here,
        practice=practice,
        answer=answer,
        compiled=compiled,
        unknowns=unknowns,
        notes=noted,
    )
    if met_:
        return found
    if at is not None:
        absent = {name for compiled_for in compiled for name in compiled_for.missing}
        elsewhere = (
            requirement.name
            for compiler in compilers
            for requirement in practice.requirements(facts, compiler)
            if requirement.name in absent and met(practice, requirement, facts, compiler, texts)
        )
        found = replace(found, unreached=tuple(dict.fromkeys(elsewhere)))
    return _short_of(found, facts, texts)


def _untested_units(language: str, facts: Facts) -> frozenset[str]:
    """The units known to have no tests: the tests question is not unknown (redis's C has a Tcl suite it cannot read),
    defines none of `language` there, and the unit has no test files in any language."""
    from project_validator.questions.testing import tests  # testing's tool answers import this module's neighbours

    def untested() -> frozenset[str]:
        units = tuple(found.directory for found in facts.of(Unit)) or (".",)
        test_files = {
            owner(str(PurePosixPath(source.path).parent), units)
            for source in facts.of(SourceFile)
            if source.role == "test"
        }
        answers = tests(language, facts).units
        defined = {
            owner(str(PurePosixPath(path).parent), units)
            for answer in answers
            for _, paths in answer.defined
            for path in paths
        }
        return frozenset(
            answer.unit
            for answer in answers
            if answer.answer is not Answer.UNKNOWN and answer.unit not in defined and answer.unit not in test_files
        )

    return facts.shared(f"units untested in {language}", untested)


def practice_answers(name: str) -> Callable[[str, Facts], LanguageAnswers[PracticeAnswer]]:
    """Per unit with the language's own code, by what reaches it (ground-truth rule, 2026-12-07); language-wide when
    only auxiliary code has it."""

    def answers(language: str, facts: Facts) -> LanguageAnswers[PracticeAnswer]:
        units = units_of(language, facts)
        if not units or not practices_of(name, language):
            return language_wide(language, facts, lambda: practice_answer(name, language, facts))
        found = tuple(answer for unit in units if (answer := practice_answer(name, language, facts, unit)) is not None)
        return LanguageAnswers(language=language, units=found)

    return answers


warning_answers = practice_answers(PracticeName.WARNINGS)
error_answers = practice_answers(PracticeName.WARNINGS_AS_ERRORS)
hardening_answers = practice_answers(PracticeName.HARDENING)
extension_answers = practice_answers(PracticeName.EXTENSIONS)
sanitizer_answers = practice_answers(PracticeName.SANITIZERS)
out_of_source_answers = practice_answers(PracticeName.OUT_OF_SOURCE)
compile_commands_answers = practice_answers(PracticeName.COMPILE_COMMANDS)
top_level_guard_answers = practice_answers(PracticeName.TOP_LEVEL_GUARD)

WARNINGS_QUESTION = Question(
    name=PracticeName.WARNINGS,
    description="Which of the strict warning settings each language asks for are on?",
    answer=warning_answers,
)
HARDENING_QUESTION = Question(
    name=PracticeName.HARDENING,
    description="Which of the hardening settings each language asks for are on?",
    answer=hardening_answers,
)
WARNINGS_AS_ERRORS_QUESTION = Question(
    name=PracticeName.WARNINGS_AS_ERRORS,
    description="Do warnings fail the build for each language?",
    answer=error_answers,
    kinds=EVERY_KIND,
)
EXTENSIONS_QUESTION = Question(
    name=PracticeName.EXTENSIONS,
    description="Are compiler extensions to the language standard turned off for each compiled language?",
    answer=extension_answers,
)
SANITIZERS_QUESTION = Question(
    name=PracticeName.SANITIZERS,
    description="Which of the sanitizers each language asks for are used in some configuration?",
    answer=sanitizer_answers,
)
OUT_OF_SOURCE_QUESTION = Question(
    name=PracticeName.OUT_OF_SOURCE,
    description="Does the build prevent in-source builds?",
    answer=out_of_source_answers,
)
COMPILE_COMMANDS_QUESTION = Question(
    name=PracticeName.COMPILE_COMMANDS,
    description="Does the build export compile_commands.json?",
    answer=compile_commands_answers,
)
TOP_LEVEL_GUARD_QUESTION = Question(
    name=PracticeName.TOP_LEVEL_GUARD,
    description="Are tests and developer-only settings guarded for use as a subproject?",
    answer=top_level_guard_answers,
)

__all__ = [
    "COMPILE_COMMANDS_QUESTION",
    "EXTENSIONS_QUESTION",
    "HARDENING_QUESTION",
    "OUT_OF_SOURCE_QUESTION",
    "SANITIZERS_QUESTION",
    "TOP_LEVEL_GUARD_QUESTION",
    "WARNINGS_AS_ERRORS_QUESTION",
    "WARNINGS_QUESTION",
    "Compiled",
    "PracticeAnswer",
    "compile_commands_answers",
    "extension_answers",
    "out_of_source_answers",
    "practice_answer",
    "practice_answers",
    "sanitizer_answers",
    "top_level_guard_answers",
]
