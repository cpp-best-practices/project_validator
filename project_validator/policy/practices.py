"""The settings policies: every setting of the strict warning set is on (for each compiler CI builds with), and
warnings fail the build in at least one configuration. Each is worded as the practice says (`Wording`): what the
settings are called, how to set them, and the sentences the profile replaces where the policy's do not fit."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from project_validator.core import Result
from project_validator.policy import both, configured_idle, either, files, unknown
from project_validator.questions import Answer
from project_validator.questions.practices import Compiled, PracticeAnswer


def _described(
    compiled: tuple[Compiled, ...], names: Callable[[Compiled], tuple[str, ...]], joined: Callable[[Iterable[str]], str]
) -> str:
    """The `names` of each compiler, joined; compilers that have the same are named together, and when all of them
    have the same, none is named."""
    groups: dict[tuple[str, ...], list[str]] = {}
    for compiled_for in compiled:
        if found := names(compiled_for):
            groups.setdefault(found, []).append(compiled_for.compiler or "")
    if len(groups) == 1 and len(next(iter(groups.values()))) == len(compiled):
        return joined(next(iter(groups)))
    return "; ".join(f"{joined(found)} for {' and '.join(compilers)}" for found, compilers in groups.items())


def _found(compiled: Compiled) -> tuple[str, ...]:
    return tuple(name for name, _ in compiled.found)


def _missing(compiled: Compiled) -> tuple[str, ...]:
    return compiled.missing


def _why(answer: PracticeAnswer) -> tuple[str, ...]:
    """Where each missing requirement is missing, and each tool that would meet one configured but never run."""
    lacking = (f"{name}: missing in {files(paths)}" for name, paths in answer.lacking)
    return (*lacking, *(configured_idle(tool, paths) for tool, paths in answer.idle))


def _required(answer: PracticeAnswer) -> dict[str, None]:
    return dict.fromkeys(name for compiled in answer.compiled for name in compiled.missing)


def judge_warnings(answer: PracticeAnswer, *, allow_unknown: bool) -> Result:
    """Every setting on passes; some on warns, naming those missing; none fails. Unknown is an error unless
    `allow_unknown`."""
    words = answer.practice.words
    joined = words.separator.join
    if answer.answer is Answer.YES:
        return Result.passed(f"strict {words.kind} are enabled: {_described(answer.compiled, _found, joined)}")
    hint = words.hint or f"enable {joined(_required(answer))}"
    if answer.answer is Answer.UNKNOWN and not allow_unknown:
        return unknown(f"whether the strict {words.kind} are enabled", answer.unknowns, hint)
    if not answer.found():
        return Result.failed(f"no {words.kind} found; enable at least {joined(_required(answer))}", hint, *_why(answer))
    missing = _described(answer.compiled, _missing, ", ".join)
    found = f"found {_described(answer.compiled, _found, joined)}"
    return Result.warned(f"missing {words.kind}: {missing}", found, f"enable {missing}", *_why(answer))


def _settings_hint(answer: PracticeAnswer) -> str:
    """How to meet a settings practice: the profile's words, else the settings to enable (or, for a practice that
    forbids them, to remove)."""
    words = answer.practice.words
    if words.hint:
        return words.hint
    if answer.practice.forbids:
        return f"remove {words.separator.join(answer.found())}"
    return f"enable {words.separator.join(_required(answer))}"


def judge_settings(answer: PracticeAnswer, *, allow_unknown: bool) -> Result:
    """Every setting on passes (any one, for a practice met by any; or, for a practice that forbids settings, none
    found); some on warns; none fails. A language the practice skips (one whose project builds no binary) is skipped.
    Unknown is an error unless `allow_unknown`. The hardening and sanitizers policies."""
    practice, words = answer.practice, answer.practice.words
    joined = words.separator.join
    if answer.skipped is not None:
        return Result.skipped(answer.skipped)
    # Judged by what could be read, a practice that forbids settings is met when none of them was found.
    nothing_forbidden = practice.forbids and answer.answer is Answer.UNKNOWN and allow_unknown and not answer.found()
    if answer.answer is Answer.YES or nothing_forbidden:
        found = _described(answer.compiled, _found, joined)
        return Result.passed(words.passed.format(found=found) if words.passed else f"{words.kind} are enabled: {found}")
    hint = _settings_hint(answer)
    if answer.answer is Answer.UNKNOWN and not allow_unknown:
        asked = f"whether {words.kind} are kept" if practice.forbids else f"whether the {words.kind} are enabled"
        return unknown(asked, answer.unknowns, hint)
    if practice.forbids:
        return Result.failed(f"{words.failed}: {joined(answer.found())}", hint)
    if not answer.found():
        failed = words.failed or f"no {words.kind} found; enable {joined(_required(answer))}"
        return Result.failed(failed, hint, *_why(answer))
    missing = _described(answer.compiled, _missing, ", ".join)
    found = f"found {_described(answer.compiled, _found, joined)}"
    return Result.warned(f"missing {words.kind}: {missing}", found, f"enable {missing}", *_why(answer))


def judge_any_one(answer: PracticeAnswer, *, allow_unknown: bool) -> Result:
    """A setting met in some configuration passes (with advice when only one that is not preferred is); none fails,
    or warns for a practice whose wording `warns`. Unknown is an error unless `allow_unknown`."""
    words = answer.practice.words
    found = ", ".join(answer.shown())
    if answer.skipped is not None:
        return Result.skipped(answer.skipped)
    if answer.answer is Answer.YES:
        passed = (words.passed or "warnings are treated as errors with {found}").format(found=found)
        preferred_met = not words.preferred or set(words.preferred) & set(answer.found())
        return Result.passed(passed, *(() if preferred_met else (words.preference,)))
    hint = words.hint or f"enable {either(_required(answer))}"
    if answer.answer is Answer.UNKNOWN and not allow_unknown:
        return unknown(words.question or "whether warnings are treated as errors", answer.unknowns, hint)
    missed = Result.warned if words.warns else Result.failed
    if answer.parts_found:
        found, missing = both(answer.parts_found), both(answer.parts_missing)
        verb = "is" if len(answer.parts_found) == 1 else "are"
        return missed(f"warnings are only partly treated as errors: {found} {verb} set, not {missing}", hint)
    return missed(words.failed or f"warnings are not treated as errors in {words.searched}", hint)


judge_hardening = judge_settings

__all__ = ["judge_any_one", "judge_hardening", "judge_settings", "judge_warnings"]
