"""Licenses: the license files of the project and the licenses they hold, and the license each manifest declares.

The license files are read by a shared reader (see `project_validator.tools.licenses`); a profile reads the license
its manifests declare (`declared_license_reader`).
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from project_validator.facts import Fact, Origin
from project_validator.facts.settings import SettingsReader

# A REUSE-style header naming a file's license (`SPDX-License-Identifier: MIT`), in a license file or a source.
SPDX_IDENTIFIER = re.compile(r"SPDX-License-Identifier:\s*([^\n*]+?)\s*(?:\*/|-->)?\s*$", re.MULTILINE)


@dataclass(frozen=True, slots=True, kw_only=True)
class LicenseFile(Fact):
    """A license file, and the SPDX identifiers of the licenses it holds: none when it is not recognised. A `note`
        holds no license but says something of the license files beside it (CRAN's `YEAR:`/`COPYRIGHT HOLDER:` stub, a
        short file saying which of them apply). An unrecognised text `named` licenses by name ("distributed under the
        Apache 2.0 and MIT licenses", pointing to their texts elsewhere). A `declaration` names its licenses (an SPDX
        line, `MIT License`) without holding their text (upstream #480). A `preface` of the project's comes before the
    text of the license it holds (pi-hole's, before the EUPL's, upstream #595)."""

    licenses: frozenset[str]
    note: bool = False
    named: frozenset[str] = frozenset()
    declaration: bool = False
    preface: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class VendoredLicenseFile(Fact):
    """A license file of another project vendored into this one, and the licenses it holds (shown, never judged)."""

    licenses: frozenset[str]


@dataclass(frozen=True, slots=True, kw_only=True)
class LicenseLink(Fact):
    """The project's README links to the license file at `target` (frog's badge, to `frog/LICENSE`)."""

    target: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ReadmeLicense(Fact):
    """The project's README says which license the project is under (biblatex's "distributed and/or modified under
    the conditions of the LaTeX Project Public License", upstream #595): the `licenses` it names."""

    licenses: frozenset[str]


@dataclass(frozen=True, slots=True, kw_only=True)
class DeclaredLicense(Fact):
    """A manifest of `languages` (`Cargo.toml`, a `.csproj`) that declares the license as an SPDX expression."""

    expression: str
    languages: frozenset[str]


def declared_license_reader(
    *, name: str, files: tuple[str, ...], languages: frozenset[str], declared: Callable[[str], str | None]
) -> SettingsReader:
    """A reader of the manifests `files`, of `languages`, whose license `declared` reads from their text as an SPDX
    expression (None when they declare none, or do not parse: their package manager says so)."""

    def read(path: str, text: str) -> Iterator[Fact]:
        try:
            expression = declared(text)
        except ValueError:  # TOML and JSON errors are ValueErrors
            return
        if expression:
            yield DeclaredLicense(origin=Origin(path=path), expression=expression, languages=languages)

    return SettingsReader(name=name, files=files, read=read)


def toml_license(table: str) -> Callable[[str], str | None]:
    """The license declared as `license = "<SPDX expression>"` in `table` of a TOML manifest; the older table form
    (`license = {text = ...}`) names no SPDX expression."""

    def declared(text: str) -> str | None:
        found = tomllib.loads(text).get(table)
        license_ = found.get("license") if isinstance(found, dict) else None
        return license_ if isinstance(license_, str) else None

    return declared


__all__ = [
    "SPDX_IDENTIFIER",
    "DeclaredLicense",
    "LicenseFile",
    "LicenseLink",
    "ReadmeLicense",
    "VendoredLicenseFile",
    "declared_license_reader",
    "toml_license",
]
