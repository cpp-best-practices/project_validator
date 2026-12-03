"""Checks made of a question and its policy: each language (or format) the project uses is judged in each unit that
has it, and the results are named by language, by unit, or by both, as far as they differ.

One result stands for several (`combined`): what was skipped is left out unless everything was, one result is
said once when all agree, and otherwise each is labelled and the worst status wins.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace

from project_validator.components import component_cache
from project_validator.core import Check, Context, Placed, Result, Status
from project_validator.ecosystems import Ecosystem, ecosystems_for, registered
from project_validator.facts import Facts
from project_validator.facts.auxiliary import as_given, auxiliary_label
from project_validator.facts.roles import AUXILIARY_UNITS
from project_validator.facts.structure import SourceFile, Unit, host_built
from project_validator.facts.tools import by_settings, handling
from project_validator.policy import Judge, unknown
from project_validator.questions import AdvisedTools, InertTools, LanguageAnswers, RanTools, UnitAnswer
from project_validator.questions.reach import Reach
from project_validator.words import folder


def labelled(results: Mapping[str, Result]) -> Result:
    """One result for several subjects, each named by its label: the worst status wins, and the least share."""
    return Result(
        status=max((result.status for result in results.values()), key=lambda status: status.severity),
        message="; ".join(f"{label}: {result.message}" for label, result in results.items()),
        details=tuple(f"{label}: {detail}" for label, result in results.items() for detail in result.details),
        share=min(result.share for result in results.values()),
    )


def combined[K](results: Mapping[K, Result], *, label: Callable[[K, tuple[K, ...]], str], none: str) -> Result:
    """One result for several subjects: skipped with `none` when there are none; the skipped ones left out, unless
    all are; the one result when all agree; otherwise each labelled (`label` is given the subject and every subject
    kept, to name it as far as it differs from the others) and the worst status wins."""
    if not results:
        return Result.skipped(none)
    if judged_ := {key: result for key, result in results.items() if result.status is not Status.SKIP}:
        results = judged_
    if len(set(results.values())) == 1:
        return next(iter(results.values()))
    kept = tuple(results)
    return labelled({label(key, kept): result for key, result in results.items()})


def _auxiliary_only(result: Result) -> tuple[str, ...]:
    """What named the auxiliary code a result is about, when every place of it is auxiliary code; else nothing."""
    if not result.places or not all(place.auxiliary for place in result.places):
        return ()
    return tuple(sorted({name for place in result.places for name in place.auxiliary}))


def _ecosystem_label(ecosystem: Ecosystem, result: Result) -> str:
    named = _auxiliary_only(result)
    return f"{ecosystem.label} ({auxiliary_label(named)})" if named else ecosystem.label


_COMPANION = "a warning, not a failure: the {label} is not the product"


def _companions(results: Mapping[Ecosystem, Result], facts: Facts) -> dict[Ecosystem, Result]:
    """The results with a companion ecosystem's failure (a documentation site's) a warning that says so, when a
    language with sources other than the companions' own configuration (a site's conf.py) is judged: the product's
    results decide the project."""
    companions = [ecosystem.companion for ecosystem in results if ecosystem.companion is not None]
    products = {
        source.language
        for source in facts.of(SourceFile)
        if source.language and not any(pattern.search(source.path) for pattern in companions)
    }
    if not any(
        ecosystem.kind == "language" and ecosystem.languages & products and result.status is not Status.SKIP
        for ecosystem, result in results.items()
    ):
        return dict(results)
    return {
        ecosystem: _warned(result, _COMPANION.format(label=ecosystem.label.lower()))
        if ecosystem.companion is not None
        else result
        for ecosystem, result in results.items()
    }


def _warned(result: Result, why: str) -> Result:
    """A failure as a warning that says `why`, its places' failures too; any other result as it is."""
    if result.status is not Status.FAIL:
        return result
    places = tuple(replace(place, result=_warned(place.result, why)) for place in result.places)
    return replace(result, status=Status.WARN, details=(*result.details, why), places=places)


def by_ecosystem(results: Mapping[Ecosystem, Result]) -> Result:
    """One result for several ecosystems, labelled by ecosystem where they differ; a result about an ecosystem's
    auxiliary code alone is always labelled, with what named that code."""
    folded = combined(
        results,
        label=lambda ecosystem, _: _ecosystem_label(ecosystem, results[ecosystem]),
        none="no recognised ecosystem in the project",
    )
    judged_ = [ecosystem for ecosystem, result in results.items() if result.status is not Status.SKIP]
    if len(judged_) == 1 and _auxiliary_only(results[judged_[0]]) and folded.status is not Status.SKIP:
        folded = labelled({_ecosystem_label(judged_[0], results[judged_[0]]): folded})
    places = tuple(
        replace(place, ecosystem=ecosystem.label)
        for ecosystem, result in results.items()
        for place in result.places or (Placed(ecosystem="", unit="", result=result),)
    )
    return replace(folded, places=places)


def check_each_ecosystem[Rules](
    context: Context, rules: Mapping[Ecosystem, Rules], judge: Callable[[Rules, Context], Result]
) -> Result:
    """Judge each ecosystem the project uses by its rules: the worst result wins, and findings are labelled. A
    companion ecosystem's failure beside a product language is a warning (`_companions`)."""
    used = ecosystems_for(context.structure.languages_and_formats, rules)
    results = {ecosystem: judge(rules[ecosystem], context) for ecosystem in used}
    return by_ecosystem(_companions(results, context.facts))


# The gates of the product alone, which auxiliary code (tests, examples, scripts) is not asked for: the score does
# not count them for it, and an answer about a unit the map names auxiliary is not judged for them.
NOT_FOR_AUXILIARY = frozenset(
    {
        "coverage",
        "dependency-management",
        "fuzz-testing",
        "mutation-testing",
        "sanitizers",
        "hardening",
        "dependency-audit",
        "platform-matrix",
        "ci-build-types",
        "security-scanning",
        # A template's or a test's migrations change no deployed database (koyo's blueprints).
        "migration-safety",
    }
)

# The checks of a C or C++ build of its own, which C and C++ code another ecosystem's build compiles skips (upstream
# #186): that build is judged as its ecosystem's.
OF_A_NATIVE_BUILD = frozenset(
    {
        "ci-build-types",
        "compiler-extensions",
        "out-of-source-build",
        "compile-commands",
        "top-level-guard",
        "vcs-ignore",
        "platform-matrix",
    }
)

type _Place = tuple[str, str]  # (language, unit)
type _Auxiliary = Mapping[_Place, tuple[str, ...]]  # what named the auxiliary code a place's answer is about
type _Found[A] = list[tuple[A, tuple[str, ...]]]  # each answer with what named its code (nothing: the product's)

_ADVISORY = "a warning, not a failure: the {language} here is auxiliary code ({named})"


def _label(place: _Place, places: tuple[_Place, ...], auxiliary: _Auxiliary) -> str:
    """How a result is named among the others: by language, by unit, or by both, as far as they differ; and by what
    named the auxiliary code it is about, when it is."""
    language, unit = place
    languages, units = {language for language, _ in places}, {unit for _, unit in places}
    where = folder(unit, slash=False)
    name = language if len(units) == 1 else where if len(languages) == 1 else f"{language} in {where}"
    return f"{name} ({auxiliary_label(named)})" if (named := auxiliary.get(place)) else name


def _advisory(result: Result, language: str, named: tuple[str, ...]) -> Result:
    """A failure of auxiliary code alone is a warning that says so, and what named the code (`--auxiliary ...`)."""
    by = " ".join(map(as_given, named))
    return _warned(result, _ADVISORY.format(language=language, named=by))


_AUXILIARY_UNIT = "a warning, not a failure: {unit} is {role} code, not the product's"


def auxiliary_unit_roles(facts: Facts) -> dict[str, str]:
    """The units the map names test, benchmark, example, docs or tooling code, or a template, with that role, when the
    project has a product unit with code of its own (a project of benchmarks alone is judged as it is)."""
    units = facts.of(Unit)
    if not any(unit.role == "product" and (unit.languages or unit.formats) for unit in units):
        return {}
    return {unit.directory: unit.role for unit in units if unit.role in AUXILIARY_UNITS}


@dataclass(frozen=True, slots=True)
class Advised:
    """The tools a check that answers no question runs where CI can't fail, each with why (see `not_enforced`)."""

    tools: tuple[tuple[str, str], ...]
    # The tools it runs that check nothing, each with why (see `InertTools`).
    inert: tuple[tuple[str, str], ...] = ()

    def advised(self) -> tuple[tuple[str, str], ...]:
        return self.tools

    def inert_tools(self) -> tuple[tuple[str, str], ...]:
        return self.inert


def not_enforced(result: Result, answer: object) -> Result:
    """A result that did not pass says which tools CI runs for the practice where they cannot fail the pipeline: they
    run, but enforce nothing (`continue-on-error`, `allow_failure`, a tool that only reports). A failure where such a
    tool runs is a warning: an advisory tool is half the gate (upstream #282). It also says which tools CI names only
    in commands that check no code (`ruff check --version`, upstream #476): they earn nothing."""
    if result.status is Status.PASS:
        return result
    if isinstance(answer, InertTools) and (inert := answer.inert_tools()):
        result = result.with_details(*(_INERT.format(tool=tool, why=why) for tool, why in inert))
        if settled := tuple(dict.fromkeys(tool for tool, why in inert if by_settings(why))):
            result = replace(result, message=_SETTLED.format(tools=" and ".join(settled)))
    if not isinstance(answer, AdvisedTools) or not (advised := answer.advised()):
        return result
    if result.status is Status.FAIL:
        result = replace(result, status=Status.WARN)
    return result.with_details(*(_ADVISED.format(tool=tool, why=why) for tool, why in advised))


_ADVISED = "{tool} runs in CI but cannot fail it ({why})"
# A command that names the tool but checks no code (upstream #476): said, so that it is not taken for a gate.
_INERT = "{tool} runs in CI but checks nothing ({why})"
# A tool CI runs whose own settings leave it nothing to check (upstream #477): said first, not "CI does not run it".
_SETTLED = "CI runs {tools}, but its settings leave it nothing to check"


def _reached(result: Result, answer: object, *, allow_unknown: bool) -> Result:
    """A result that passes while its tools reach only part of the product's code is filled by the share they reach,
    and says which folders they miss (upstream #333). Where what they reach is not known (`Reach.unread`), it is an
    error unless `allow_unknown`, which takes it as reached."""
    found = getattr(answer, "reach", None)
    if result.status is not Status.PASS or not isinstance(found, Reach):
        return result
    language = getattr(answer, "language", "")
    missed = tuple(_lines(_MISSED, place, lines, found.lines, language) for place, lines in found.missed)
    unread = tuple(_lines(_UNREAD, place, lines, found.lines, language) for place, lines in found.unread)
    if unread and not allow_unknown:
        return unknown(f"what its runs reach of the {language} code", found.reasons, *unread, *missed)
    return replace(result.with_details(*missed, *unread), share=found.share)


def _lines(template: str, place: str, lines: int, total: int, language: str) -> str:
    return template.format(place=place, lines=lines, percent=round(100 * lines / total), language=language)


_MISSED = "no run reaches {place} ({lines} lines, {percent}% of the {language} lines)"
_UNREAD = "whether a run reaches {place} is not known ({lines} lines, {percent}% of the {language} lines)"


def _found[A: UnitAnswer](
    languages: frozenset[str], context: Context, answers: Callable[[str, Facts], LanguageAnswers[A]]
) -> _Found[A]:
    found: _Found[A] = []
    for language in sorted(languages & context.structure.languages_and_formats):
        answered = answers(language, context.facts)
        found += [(answer, answered.auxiliary.get(answer.unit, ())) for answer in answered.units]
    return found


def judged[A: UnitAnswer](
    languages: frozenset[str],
    context: Context,
    answers: Callable[[str, Facts], LanguageAnswers[A]],
    judge: Judge[A],
) -> Result:
    """The policy's judgement of each of `languages` the project uses, in each unit that has it; one result when they
    agree. A language the practice does not apply to (C in a C++ project) says nothing beside those it does. A result
    about auxiliary code alone (what `--auxiliary` named) is advisory (`_advisory`), and labelled with what named the
    code where results are labelled (`by_ecosystem` labels an ecosystem's result about auxiliary code alone always).
    Places are named by `by_ecosystem`; a result returned from here alone has unnamed places."""
    found = _found(languages, context, answers)
    auxiliary: _Auxiliary = {(answer.language, answer.unit): named for answer, named in found if named}
    results: dict[_Place, Result] = {}
    roles = auxiliary_unit_roles(context.facts)
    for answer, named in found:
        allow_unknown = context.options.allow_unknown
        result = _reached(
            not_enforced(judge(answer, allow_unknown=allow_unknown), answer), answer, allow_unknown=allow_unknown
        )
        if (role := roles.get(answer.unit)) and not named:
            result = _warned(result, _AUXILIARY_UNIT.format(unit=answer.unit, role=role))
        results[(answer.language, answer.unit)] = _advisory(result, answer.language, named) if named else result
    none = "no unit of the project is written in these languages"
    merged, named_merged = _merged(results, auxiliary)
    folded = combined(merged, label=lambda place, kept: _label(place, kept, named_merged), none=none)
    units = dict.fromkeys(unit for _, unit in results)
    return replace(folded, places=tuple(_placed(unit, results, found, auxiliary) for unit in units))


def _merged(results: Mapping[_Place, Result], auxiliary: _Auxiliary) -> tuple[dict[_Place, Result], _Auxiliary]:
    """The results with the languages of one unit that have the same result (and the same auxiliary code) as one
    place (`JavaScript and TypeScript`), so that what they share is said once; and what named each place's code."""
    groups: dict[tuple[str, Result, tuple[str, ...]], list[str]] = {}
    for (language, unit), result in results.items():
        groups.setdefault((unit, result, auxiliary.get((language, unit), ())), []).append(language)
    places = {(" and ".join(languages), unit): (result, named) for (unit, result, named), languages in groups.items()}
    return {place: result for place, (result, _) in places.items()}, {
        place: named for place, (_, named) in places.items() if named
    }


def _tools_ran(answer: object) -> tuple[str, ...]:
    """The tools CI ran for an answer, when it says (not every answer is about tools)."""
    return answer.tools_ran() if isinstance(answer, RanTools) else ()


def _placed[A: UnitAnswer](
    unit: str, results: Mapping[_Place, Result], found: _Found[A], auxiliary: _Auxiliary
) -> Placed:
    """One unit's result across the languages judged there, with the tools that ran for the practice in it, and what
    named the auxiliary code the result is about, when it is."""
    here = {language: result for (language, where), result in results.items() if where == unit}
    named = sorted({name for (_, where), found_ in auxiliary.items() if where == unit for name in found_})
    return Placed(
        ecosystem="",
        unit=unit,
        result=combined(here, label=lambda language, _: language, none=""),
        tools=tuple(dict.fromkeys(tool for answer, _ in found if answer.unit == unit for tool in _tools_ran(answer))),
        auxiliary=tuple(named),
    )


def _asked[A: UnitAnswer](
    name: str, answers: Callable[[str, Facts], LanguageAnswers[A]], auxiliary_unit: Callable[[A], bool] | None
) -> Callable[[str, Facts], LanguageAnswers[A]]:
    """`answers`, but for those about units the map names auxiliary that the check does not ask (see
    `answered_check`), beside a product unit."""
    if auxiliary_unit is None and name not in NOT_FOR_AUXILIARY:
        return answers
    keep = auxiliary_unit or (lambda _answer: False)

    def asked(language: str, facts: Facts) -> LanguageAnswers[A]:
        found, roles = answers(language, facts), auxiliary_unit_roles(facts)
        return replace(found, units=tuple(answer for answer in found.units if answer.unit not in roles or keep(answer)))

    return asked


def _hosted[A: UnitAnswer](judge: Judge[A], facts: Facts) -> Judge[A]:
    """`judge`, but for C and C++ code another ecosystem's build compiles, which it skips (see `OF_A_NATIVE_BUILD`)."""
    hosts = host_built(facts)

    def judging(answer: A, *, allow_unknown: bool) -> Result:
        if (host := hosts.get((answer.unit, answer.language))) is not None:
            return Result.skipped(f"built by its {host} build, not a C or C++ build of its own")
        return judge(answer, allow_unknown=allow_unknown)

    return judging


def _runner[A: UnitAnswer](
    name: str,
    handled: Callable[[], frozenset[str]],
    answers: Callable[[str, Facts], LanguageAnswers[A]],
    judge: Judge[A],
) -> Callable[[Context], Result]:
    """How an answered check runs: each ecosystem's languages it handles judged by `judge` (C and C++ code another
    ecosystem's build compiles skipped, for the checks of a native build)."""

    def run(context: Context) -> Result:
        now = handled()
        by_ecosystem_ = {e: e.languages & now for e in registered() if e.languages & now}
        judging = _hosted(judge, context.facts) if name in OF_A_NATIVE_BUILD else judge
        return check_each_ecosystem(
            context, by_ecosystem_, lambda judged_languages, found: judged(judged_languages, found, answers, judging)
        )

    return run


def answered_check[A: UnitAnswer](
    *,
    name: str,
    description: str,
    answers: Callable[[str, Facts], LanguageAnswers[A]],
    judge: Judge[A],
    aspect: str | None = None,
    languages: Callable[[], frozenset[str]] | None = None,
    aliases: tuple[str, ...] = (),
    auxiliary_unit: Callable[[A], bool] | None = None,
) -> Check:
    """A check that judges a question's answers by a policy, for each ecosystem the project uses (its findings
    labelled by ecosystem as other checks' are). It applies to the languages its known tools handle (`aspect`), or to
    `languages`. An answer about a unit the map names auxiliary (a cargo-fuzz crate, a benchmark package) is judged
    when `auxiliary_unit` says so; by default unless the check is a gate of the product alone (`NOT_FOR_AUXILIARY`)."""
    if languages is None:
        if aspect is None:
            raise TypeError("answered_check needs an aspect or languages")
        languages = handling(aspect)
    handled = component_cache(languages)
    run = _runner(name, handled, _asked(name, answers, auxiliary_unit), judge)
    return Check(name=name, description=description, run=run, languages_from=handled, aspect=aspect, aliases=aliases)


__all__ = [
    "NOT_FOR_AUXILIARY",
    "OF_A_NATIVE_BUILD",
    "Advised",
    "answered_check",
    "auxiliary_unit_roles",
    "by_ecosystem",
    "check_each_ecosystem",
    "combined",
    "judged",
    "labelled",
    "not_enforced",
]
