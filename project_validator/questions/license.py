"""The license question: which licenses do the project's license files hold, and does each manifest (of a language)
declare the license of the license files nearest to it?

The project's own license files are those at its root, and REUSE's `LICENSES/`. A manifest is compared with the
license files of its directory, or of the nearest directory above it that has any: a member of a monorepo may hold
its own. Every manifest outside vendored code counts, until `--auxiliary` names its code (a test fixture's manifest
declares the fixture's license, not the project's).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from project_validator.facts import Facts
from project_validator.facts.auxiliary import selectors
from project_validator.facts.licenses import DeclaredLicense, LicenseFile, LicenseLink, ReadmeLicense
from project_validator.facts.roles import role
from project_validator.facts.structure import Unit
from project_validator.questions import Answer, LanguageAnswers, Question, answer_dict
from project_validator.tools.licenses import (
    BUNDLED_NOTES,
    DECLARED_IN_PLACE_OF_A_FILE,
    REUSE_DIRECTORY,
    base_identifier,
    identifiers_in,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Mismatch:
    """A manifest that declares `declared`, which is not the license of the license files `files` hold."""

    manifest: str
    declared: str
    licenses: frozenset[str]


@dataclass(frozen=True, slots=True, kw_only=True)
class LicenseAnswer:
    """The project's license files with the licenses each holds (none when unrecognised), and the manifests whose
    declared license does not match theirs. Yes when there are license files, all recognised and matched, and each
    license one only names (`names_only`) has its text in another."""

    language: str
    unit: str = "."
    answer: Answer
    files: tuple[tuple[str, frozenset[str]], ...] = ()
    mismatches: tuple[Mismatch, ...] = ()
    # The license files that only name licenses whose text no other license file holds (upstream #480).
    names_only: tuple[tuple[str, frozenset[str]], ...] = ()
    # Where there is no license file at the root: those of the project's units (the packages of a monorepo).
    packages: tuple[tuple[str, frozenset[str]], ...] = ()
    # The licenses the project's manifests declare (`GPL-2.0-or-later`, a text only saying GPL-2.0).
    declared: frozenset[str] = frozenset()
    # Those declared where the ecosystem declares a license in place of a license file (a Data Package's descriptor,
    # Dist::Zilla's dist.ini).
    in_place: frozenset[str] = frozenset()
    # Each manifest at the root that declares a license, with its expression (`DESCRIPTION`, `GPL-3.0-only`): the
    # project's own declaration, as the root's license files are its own.
    declarations: tuple[tuple[str, str], ...] = ()
    # The README that says which licenses the project is under, with them (upstream #595).
    readme: tuple[tuple[str, frozenset[str]], ...] = ()
    # The project's license files whose license text comes after a preface of the project's (upstream #595).
    prefaced: tuple[str, ...] = ()

    def licenses(self) -> frozenset[str]:
        """The licenses of the license files, each as a manifest refines it (`GPL-2.0-or-later`) where one does."""
        found = frozenset().union(*(licenses for _, licenses in self.files))
        return frozenset(
            next((declared for declared in self.declared if _comparable(frozenset({declared})) == {spdx}), spdx)
            for spdx in found
        )

    def packages_licenses(self) -> frozenset[str]:
        return frozenset().union(*(licenses for _, licenses in self.packages))

    def unrecognised(self) -> tuple[str, ...]:
        return tuple(path for path, licenses in self.files if not licenses)

    def as_dict(self) -> dict[str, object]:
        return answer_dict(
            self,
            self.answer,
            files={path: sorted(licenses) for path, licenses in self.files},
            mismatches=[
                {"manifest": found.manifest, "declared": found.declared, "licenses": sorted(found.licenses)}
                for found in self.mismatches
            ],
        )


def _comparable(identifiers: frozenset[str]) -> frozenset[str]:
    """A license text says nothing of `-only` or `-or-later`, so those are compared as the license itself."""
    return frozenset(base_identifier(spdx) for spdx in identifiers)


def _directory(file: LicenseFile) -> str:
    """The directory a license file licenses: REUSE's `LICENSES/` licenses the directory that holds it."""
    parent = PurePosixPath(file.origin.path).parent
    return str(parent.parent if parent.name == REUSE_DIRECTORY else parent)


def _nearest(path: str, files: tuple[LicenseFile, ...]) -> frozenset[str]:
    """The licenses of the license files nearest to `path`: in its directory, or the nearest above it; a note of the
    licenses of bundled components (`BUNDLED_NOTES`) is not the package's own."""
    by_directory: dict[str, set[str]] = {}
    for file in (found for found in files if PurePosixPath(found.origin.path).name not in BUNDLED_NOTES):
        by_directory.setdefault(_directory(file), set()).update(file.licenses)
    for directory in PurePosixPath(path).parents:
        if (found := by_directory.get(str(directory))) is not None:
            return frozenset(found)
    return frozenset()


def _own(files: tuple[LicenseFile, ...], linked: frozenset[str]) -> tuple[LicenseFile, ...]:
    """The project's own license files: at its root, or where its README links to (frog's `frog/LICENSE`); a note
    about the license files beside it is none of them where they hold a license."""
    root = [file for file in files if _directory(file) == "." or file.origin.path in linked]
    if any(file.licenses for file in root):
        root = [file for file in root if not file.note]
    return tuple(root)


def _held(file: LicenseFile, declarations: tuple[frozenset[str], ...]) -> frozenset[str]:
    """The licenses `file` holds: those it is recognised as, or those of a declaration it names every license of
    (typed-racket's LICENSE names "the Apache 2.0 and MIT licenses" its info.rkt files declare)."""
    if file.licenses or not file.named:
        return file.licenses
    named = next((found for found in declarations if _comparable(found) <= file.named), None)
    return named or frozenset()


def _names_only(own: tuple[LicenseFile, ...]) -> tuple[tuple[str, frozenset[str]], ...]:
    """The license files of `own` that only name licenses, where another does not hold the text of each (REUSE's
    `LICENSES/MIT.txt` beside a LICENSE that says `SPDX-License-Identifier: MIT`)."""
    texts = _comparable(frozenset().union(*(file.licenses for file in own if not file.declaration)))
    return tuple(
        (file.origin.path, file.licenses)
        for file in own
        if file.declaration and not _comparable(file.licenses) <= texts
    )


def license_answer(facts: Facts, language: str | None = None) -> LicenseAnswer:
    """The answer for the project, comparing the manifests of `language` (every language's, by default)."""
    files = tuple(facts.of(LicenseFile))
    declarations = tuple(identifiers_in(fact.expression) for fact in facts.of(DeclaredLicense))
    own_files = _own(files, frozenset(link.target for link in facts.of(LicenseLink)))
    own = tuple((file.origin.path, _held(file, declarations)) for file in own_files)
    mismatches = tuple(
        Mismatch(manifest=fact.origin.path, declared=fact.expression, licenses=licenses)
        for fact in _compared(facts, language)
        if (licenses := _nearest(fact.origin.path, files))
        and _comparable(identifiers_in(fact.expression)) != _comparable(licenses)
    )
    names_only = _names_only(own_files)
    licensed = bool(own) and all(licenses for _, licenses in own) and not mismatches and not names_only
    return LicenseAnswer(
        language=language or "",
        answer=Answer.YES if licensed else Answer.NO,
        files=own,
        mismatches=mismatches,
        names_only=names_only,
        packages=_packages(facts, files, own),
        prefaced=tuple(file.origin.path for file in own_files if file.preface),
        **_said(facts),
    )


def _said(facts: Facts) -> dict[str, Any]:
    """What the project says of its license besides its license files: the licenses its manifests declare, those
    declared in place of a license file, each root manifest's declaration, and the README's."""
    return {
        "declared": _declared(facts, lambda path: True),
        "in_place": _declared(facts, lambda path: PurePosixPath(path).name in DECLARED_IN_PLACE_OF_A_FILE),
        "declarations": tuple(
            (fact.origin.path, fact.expression) for fact in _compared(facts, None) if "/" not in fact.origin.path
        ),
        "readme": tuple((fact.origin.path, fact.licenses) for fact in facts.of(ReadmeLicense)),
    }


def _declared(facts: Facts, where: Callable[[str], bool]) -> frozenset[str]:
    """The identifiers the compared manifests (of every language) whose path satisfies `where` declare."""
    return frozenset(
        spdx for fact in _compared(facts, None) if where(fact.origin.path) for spdx in identifiers_in(fact.expression)
    )


def _compared(facts: Facts, language: str | None) -> Iterator[DeclaredLicense]:
    """The manifests (of `language`, or every language's) whose declared license is compared: those outside vendored
    code, test fixtures and the code `--auxiliary` names."""
    named = selectors(facts)
    return (
        fact
        for fact in facts.of(DeclaredLicense)
        if (language is None or language in fact.languages)
        and role(fact.origin.path) not in ("vendored", "test")
        and not named.matching(fact.origin.path, None)
    )


def _packages(
    facts: Facts, files: tuple[LicenseFile, ...], own: tuple[tuple[str, frozenset[str]], ...]
) -> tuple[tuple[str, frozenset[str]], ...]:
    """Where there is no license file at the root (`own`), those of the project's units (a monorepo's packages)."""
    if own:
        return ()
    units = {unit.directory for unit in facts.of(Unit)} - {"."}
    return tuple((file.origin.path, file.licenses) for file in files if _directory(file) in units)


def licenses(language: str, facts: Facts) -> LanguageAnswers[LicenseAnswer]:
    return LanguageAnswers(language=language, units=(license_answer(facts, language),))


LICENSE_QUESTION = Question(
    name="license",
    description="Which licenses do the license files hold, and does each manifest of the language declare them?",
    answer=licenses,
)

__all__ = ["LICENSE_QUESTION", "LicenseAnswer", "Mismatch", "license_answer", "licenses"]
