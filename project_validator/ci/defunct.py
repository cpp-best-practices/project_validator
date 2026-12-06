"""Which of the project's CI configurations are defunct, left from a CI it no longer runs on.

A dead configuration misleads readers about what is tested, so it counts against the project (`checks.ci_current`).
Evidence:

- **certain:** the README's badges for the provider come only from a shut-down host (travis-ci.org), or the
  configuration asks for something the provider no longer runs (`CiProvider.retired`; upstream #488);
- **history:** it last changed more than `STALE_AFTER` before another provider's. A lone provider is never judged
  by age. Without git history, file modification times stand in, unless they are all within `FRESH` of each other
  (a fresh checkout).

A provider that needs setup outside the repository (`policy/ci_setup.toml`: an app, a pipeline, a server, or Travis's
credits) is shown to run only by a live badge or the history.
Without either it is still judged as live (a wide range of CI is allowed), but `ci-current` errs on it
(`CiCurrency.unsettled`), booked on its own in the ledger (ground-truth rule 16).
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass

from project_validator import policy_tables, yaml_support
from project_validator.ci import CiFile, CiProvider
from project_validator.core import Detail, Project

# How far behind another provider's configuration one may fall before it looks left behind.
STALE_AFTER = 2 * 365 * 24 * 60 * 60
_YEAR = 365.25 * 24 * 60 * 60
# Modification times this close together come from one checkout or unpacking, and tell nothing.
FRESH = 24 * 60 * 60


@dataclass(frozen=True, slots=True, kw_only=True)
class Defunct:
    """A provider whose configuration (`paths`) is defunct, and why: `certain` reasons, and what its `history` shows."""

    provider: str
    paths: tuple[str, ...]
    certain: tuple[str, ...] = ()
    history: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class Unsettled:
    """A configuration of a provider that needs setup outside the repository, with no evidence that it runs: judged
    as live, an error in `ci-current` (ground-truth rule 16, `policy/ci_setup.toml`)."""

    provider: str
    reason: str
    paths: tuple[str, ...] = ()


_SETUP = policy_tables.load("ci_setup")


def _needs_evidence(provider: CiProvider) -> str:
    """Why `provider` counts only with evidence that it runs, or "" when a repository's host runs it by default."""
    if provider.name in _SETUP["default"]:
        return ""
    return provider.unproven or _SETUP["setup"].get(
        provider.name, f"{provider.name} needs setup outside the repository"
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class CiCurrency:
    """The defunct providers, and whether some providers' ages could not be compared (`undated`)."""

    defunct: tuple[Defunct, ...]
    undated: bool
    unsettled: tuple[Unsettled, ...] = ()


def ci_currency(project: Project, ci_files: Sequence[CiFile], readmes: Sequence[str]) -> CiCurrency:
    """Which providers of `ci_files` are defunct, from the badges `readmes` show and the history of the files."""
    providers = {ci_file.provider.name: ci_file.provider for ci_file in ci_files}
    paths = {name: tuple(f.path for f in ci_files if f.provider.name == name) for name in providers}
    known, dated = _dates(project, paths)
    found, unsettled = [], []
    texts = [project.read_text(readme) for readme in readmes]
    for name, provider in providers.items():
        certain = (*_badge_reasons(provider, paths[name][0], readmes, texts), *_retired(project, provider, paths[name]))
        history = _left_behind(name, paths[name][0], known, dated)
        if certain or history:
            found.append(Defunct(provider=name, paths=paths[name], certain=certain, history=history))
        elif (why := _needs_evidence(provider)) and not _shown_live(provider, texts, name in known and len(known) > 1):
            reason = f"{paths[name][0]}: no README badge or history shows that {name} runs it: {why}"
            unsettled.append(Unsettled(provider=name, reason=reason, paths=paths[name]))
    return CiCurrency(defunct=tuple(found), undated=len(providers) > 1 and not known, unsettled=tuple(unsettled))


def _badge_reasons(provider: CiProvider, path: str, readmes: Sequence[str], texts: Sequence[str]) -> Iterator[str]:
    """Each README badge of `provider` from a shut-down host, as a reason its configuration is defunct."""
    for readme, text in zip(readmes, texts, strict=True):
        if retired := _retired_badge(provider, text):
            yield Detail(f"{path}: {readme}'s {provider.name} badge is of {retired}", file=path)


def _retired(project: Project, provider: CiProvider, paths: Iterable[str]) -> Iterator[str]:
    """What each configuration file of `provider` asks for that it no longer runs; nothing from unparsable files."""
    if (retired := provider.retired) is None:
        return
    for path in paths:
        try:
            document = provider.parse(project.read_text(path))
        except yaml_support.YamlError:
            continue
        yield from (Detail(f"{path}: {why}", file=path) for why in retired(document))


def _shown_live(provider: CiProvider, texts: Iterable[str], dated: bool) -> bool:
    """Whether a live badge, other evidence (`ci_setup.toml [evidence]`), or the history (dated and not left behind)
    shows the configuration is current."""
    texts = tuple(texts)
    evidence = [re.compile(found) for found in _SETUP["evidence"].get(provider.name, ())]
    return (
        dated
        or any(badge.regex.search(text) for text in texts for badge in provider.badges)
        or any(found.search(text) for text in texts for found in evidence)
    )


def _retired_badge(provider: CiProvider, readme: str) -> str | None:
    """What became of the badge host, when the README shows no badge of `provider` from a live host."""
    if any(badge.regex.search(readme) for badge in provider.badges):
        return None
    return next((retired.name for retired in provider.retired_badges if retired.regex.search(readme)), None)


def _dates(project: Project, paths: dict[str, tuple[str, ...]]) -> tuple[dict[str, int], bool]:
    """When each provider's configuration last changed, by git history, else by modification times (`True` then); empty
    for a lone provider or a fresh checkout."""
    if len(paths) < 2:
        return {}, False
    changed = {name: _newest(project.last_changed(path) for path in found) for name, found in paths.items()}
    known = {name: when for name, when in changed.items() if when is not None}
    if known:
        return known, False
    files = [project.modified(path) for found in paths.values() for path in found]
    if not files or max(files) - min(files) <= FRESH:
        return {}, False
    return {name: max(project.modified(path) for path in found) for name, found in paths.items()}, True


def _newest(dates: Iterable[int | None]) -> int | None:
    """The latest of `dates`; None when none is known."""
    return max((when for when in dates if when is not None), default=None)


def _left_behind(name: str, path: str, changed: dict[str, int], dated: bool) -> tuple[str, ...]:
    """Why provider `name` looks left behind: the most recently changed provider, if more than `STALE_AFTER` later."""
    own = changed.get(name)
    others = [(when, other) for other, when in changed.items() if other != name]
    if own is None or not others:
        return ()
    newest, other = max(others)
    if newest - own <= STALE_AFTER:
        return ()
    years = int((newest - own) / _YEAR)
    when = f"last modified {_day(own)} (its file date)" if dated else f"last changed {_day(own)}"
    return (Detail(f"{path}: {when}, {years} years before {other} ({_day(newest)})", file=path),)


def _day(seconds: int) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(seconds))


__all__ = ["FRESH", "STALE_AFTER", "CiCurrency", "Defunct", "Unsettled", "ci_currency"]
