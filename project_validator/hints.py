"""Next-step hints (upstream #484): the detail of a result that says what to do, and its words fitted to the project.

A next step's hint is the first detail of its result that says what to do (`hint`), rather than what was found. The
policies word their advice for every project; before a result is reported, the advice is fitted to the one at hand
(`fitted`), by the table `policy/hints.toml`: a placeholder for a file the project chooses (`<your .asd file>`) becomes
the project's own file where it has exactly one that fits, a phrase becomes its own tool's where it uses one (Eldev
rather than Eask), and an alternative for a build system it does not use (`(Meson: …)`) is left out. A hint so never
names an invented file, or a build system or tool the project does not have.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.core import Context, ExtractionError, Result
from project_validator.facts.roles import role
from project_validator.facts.structure import BuildFile, Unit

_TABLE = policy_tables.load("hints")
ADVICE: frozenset[str] = frozenset(_TABLE["advice"])
# The label of one of several languages or CI providers a detail is about (`Elixir: `, `GitHub Actions: `).
_LABEL = re.compile(r"^[^:]{1,40}: ")
_WORD = re.compile(r"[A-Za-z]+")


def says_what_to_do(detail: str) -> bool:
    """Whether `detail` is advice (`consider running gcovr in CI`, `Elixir: commit mix.lock`), not what was found."""
    for text in (detail, _LABEL.sub("", detail, count=1)):
        if (word := _WORD.match(text)) is not None and word[0].lower() in ADVICE:
            return True
    return False


def hint(details: Sequence[str]) -> str:
    """The first detail that says what to do, else ""."""
    return next((detail for detail in details if says_what_to_do(detail)), "")


# What a build system's setting is, in a hint: anything but parentheses and semicolons, and parenthesised parts.
_SETTING = r"[^();]*(?:\([^()]*\)[^();]*)*"


def _alternative(system: str) -> re.Pattern[str]:
    """The setting of a build system a hint gives in parentheses, after the advice for every build: alone in them
    (`(Meson: …)`), first (`(CMake: …; `) or after another (`; Meson: …`)."""
    said = rf"{re.escape(system)}: {_SETTING}"
    return re.compile(rf"\s*\({said}\)|(?<=\(){said};\s*|;\s*{said}(?=[;)])")


_ALTERNATIVES = {system: _alternative(system) for system in _TABLE["alternatives"]}


def _fits(context: Context, path: str, rule: Mapping[str, str]) -> bool:
    if not fnmatchcase(PurePosixPath(path).name, rule["glob"]) or role(path) != "product":
        return False
    return "contains" not in rule or re.search(rule["contains"], context.project.read_text(path)) is not None


def _filled(context: Context, placeholder: str) -> str:
    """The project's one file a placeholder stands for, or the placeholder (none fits, or several)."""
    rule = _TABLE["placeholders"][placeholder]
    found = [path for path in context.project.tracked_files() if _fits(context, path, rule)]
    if len(found) != 1:
        return placeholder
    return PurePosixPath(found[0]).stem if rule.get("part") == "stem" else found[0]


def _has(context: Context, name: str) -> bool:
    """Whether a unit of the project has the file `name` at its top."""
    units = {fact.directory for fact in context.facts.of(Unit)} | {"."}
    return any(context.project.exists(str(PurePosixPath(unit, name))) for unit in units)


def _fitter(context: Context) -> Callable[[str], str]:
    """How a piece of advice is said in the project's words (see the module's description), made once a run."""
    return context.facts.shared("hints.fitter", lambda: _new_fitter(context))


def _new_fitter(context: Context) -> Callable[[str], str]:
    facts = context.facts
    built_with = {fact.build_system for fact in facts.of(BuildFile)}
    dropped = [pattern for system, pattern in _ALTERNATIVES.items() if system not in built_with]
    phrases = [pair for runner in _TABLE["runners"] if _has(context, runner["file"]) for pair in runner["phrases"]]
    placeholders: dict[str, str] = {}

    def fit(detail: str) -> str:
        for pattern in dropped:
            detail = pattern.sub("", detail)
        for phrase, own in phrases:
            detail = detail.replace(phrase, own)
        for placeholder in (name for name in _TABLE["placeholders"] if name in detail):
            if placeholder not in placeholders:
                placeholders[placeholder] = _filled(context, placeholder)
            detail = detail.replace(placeholder, placeholders[placeholder])
        return detail

    return fit


def _refitted(result: Result, fit: Callable[[str], str]) -> Result:
    details = tuple(fit(detail) if says_what_to_do(detail) else detail for detail in result.details)
    places = tuple(replace(place, result=_refitted(place.result, fit)) for place in result.places)
    if details == result.details and not places:
        return result
    return replace(result, details=details, places=places)


def fitted(result: Result, context: Context) -> Result:
    """`result` with its advice, and its places' advice, said in the project's words; as it is, when the facts
    could not be extracted (a check that reads none still judges)."""
    try:
        fit = _fitter(context)
    except ExtractionError:
        return result
    return _refitted(result, fit)


def placeholders() -> Iterable[str]:
    """The placeholders a hint may name a file the project chooses by."""
    return tuple(_TABLE["placeholders"])


__all__ = ["ADVICE", "fitted", "hint", "placeholders", "says_what_to_do"]
