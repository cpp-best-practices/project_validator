"""License files, read as `LicenseFile` facts: `LICENSE`, `COPYING` and the like in any directory, and REUSE's
`LICENSES/` directory, one file per license named by its SPDX identifier (reuse.software)."""

from __future__ import annotations

import itertools
import re
from collections.abc import Iterator
from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.facts import Fact, Origin
from project_validator.facts.licenses import (
    SPDX_IDENTIFIER,
    LicenseFile,
    LicenseLink,
    ReadmeLicense,
    VendoredLicenseFile,
)
from project_validator.facts.settings import SettingsReader

# LICENSE, LICENSE.md, LICENSE-MIT, LICENCE, COPYING, COPYING.LESSER, UNLICENSE, ...
LICENSE_FILE = re.compile(r"(?:LICEN[CS]E|COPYING|UNLICENSE)(?:[-._].*)?", re.IGNORECASE)
REUSE_DIRECTORY = "LICENSES"

# SPDX identifier -> the opening of its text, lowercase with whitespace collapsed. The first match wins, so a
# license that quotes another one comes first.
KNOWN_LICENSES = tuple(
    (spdx, re.compile(text))
    for spdx, text in (
        ("AGPL-3.0", r"gnu affero general public license version 3"),
        ("LGPL-3.0", r"gnu lesser general public license version 3"),
        ("LGPL-2.1", r"gnu lesser general public license version 2\.1"),
        ("LGPL-2.0", r"gnu library general public license version 2"),
        ("GPL-3.0", r"gnu general public license version 3"),
        ("GPL-2.0", r"gnu general public license version 2"),
        ("Apache-2.0", r"apache license,? version 2\.0"),
        ("EUPL-1.2", r"european union public licen[cs]e,? v(?:ersion|\.)? ?1\.2"),
        ("EUPL-1.1", r"european union public licen[cs]e,? v(?:ersion|\.)? ?1\.1"),
        ("MPL-2.0", r"mozilla public license,? version 2\.0"),
        ("EPL-2.0", r"eclipse public license -? ?v(?:ersion)? ?2\.0"),
        ("EPL-1.0", r"eclipse public license -? ?v(?:ersion)? ?1\.0"),
        ("LPPL-1.3c", r"latex project public license.*lppl version 1\.3c"),
        ("Artistic-2.0", r"the artistic license 2\.0"),
        # "The same terms as Perl itself": the GPL (version 1 or later) or the Artistic License, Perl's dual license.
        (
            "Artistic-1.0-Perl OR GPL-1.0-or-later",
            r"terms (?:as|of) (?:the )?perl(?: 5 programming language system)? itself",
        ),
        ("ODbL-1.0", r"open database license \(odbl\)"),
        ("CC-BY-NC-4.0", r"attribution-noncommercial 4\.0 international"),
        ("CC-BY-4.0", r"attribution 4\.0 international"),
        (
            "PostgreSQL",
            r"permission to use, copy, modify, and distribute this software and its documentation for any purpose, "
            r"without fee, and without a written agreement",
        ),
        ("BSL-1.0", r"boost software license -? ?version 1\.0"),
        ("Unlicense", r"this is free and unencumbered software released into the public domain"),
        ("CC0-1.0", r"cc0 1\.0 universal"),
        ("MIT", r"permission is hereby granted, free of charge, to any person obtaining a copy"),
        ("BSD-3-Clause", r"redistribution and use in source and binary forms.*neither the name"),
        ("BSD-2-Clause", r"redistribution and use in source and binary forms"),
        ("ISC", r"permission to use, copy, modify, and/?or distribute this software for any purpose .*provided that"),
        ("0BSD", r"permission to use, copy, modify, and/?or distribute this software for any purpose"),
        ("Zlib", r"this software is provided 'as-is', without any express or implied warranty"),
    )
)
# Manifests that are where their ecosystem declares a license, in place of a license file (a Data Package's
# `licenses`), or from which its build writes the file (Dist::Zilla's dist.ini): their declaration stands in for one.
DECLARED_IN_PLACE_OF_A_FILE = ("datapackage.json", "datapackage.yaml", "datapackage.yml", "dist.ini")
# License files that hold the licenses of the components a package bundles, not its own: R's `LICENSE.note` (Writing R
# Extensions, "Licensing"; ropensci/targets declares MIT, and its LICENSE.note holds clustermq's Apache-2.0).
BUNDLED_NOTES = ("LICENSE.note",)
_QUOTED = re.compile(r"^[ \t]*>[ \t]?", re.MULTILINE)
# How much of a license file is read: every known license is recognised by its first few paragraphs.
HEAD_SIZE: int = policy_tables.load("limits")["files"]["license_head"]
_WITH = "WITH"
_OPERATORS = frozenset({"AND", "OR", _WITH})


def base_identifier(spdx: str) -> str:
    """A license text says nothing of `-only` or `-or-later`: the identifier of the license itself."""
    return re.sub(r"(?:-only|-or-later|\+)$", "", spdx)


def identifiers_in(expression: str) -> frozenset[str]:
    """The licenses an SPDX expression names (`MIT OR Apache-2.0`), without exceptions (`WITH LLVM-exception`)."""
    tokens = re.findall(r"[\w.+-]+", expression)
    exceptions = {following for word, following in itertools.pairwise(tokens) if word == _WITH}
    return frozenset(token for token in tokens if token not in _OPERATORS and token not in exceptions)


def _opening(head: str) -> tuple[int, str] | None:
    """Where in `head` (as words, lowercase) the text of a known license opens, and which license it is. A combined
    file (a package's license, then its bundled parts') is the license it opens with."""
    found = [
        (match.start(), index, spdx)
        for index, (spdx, opening) in enumerate(KNOWN_LICENSES)
        if (match := opening.search(_flat(head)))
    ]
    return (min(found)[0], min(found)[2]) if found else None


def _flat(head: str) -> str:
    """`head` as lowercase words; a Markdown blockquote (`> Permission is hereby granted…`) is read as its text."""
    return " ".join(_QUOTED.sub("", head).lower().split())


def recognised(path: str, text: str) -> frozenset[str]:
    """The SPDX identifiers of the licenses in a license file; none when it is not recognised."""
    if PurePosixPath(path).parent.name == REUSE_DIRECTORY:
        return frozenset({PurePosixPath(path).stem})
    head = text[:HEAD_SIZE]
    if identifiers := SPDX_IDENTIFIER.findall(head):
        return frozenset(spdx for expression in identifiers for spdx in identifiers_in(expression))
    found = _opening(head)
    return identifiers_in(found[1]) if found else frozenset()


# More words than this before a license's text, besides its copyright lines, are the project's preface to it: a title
# (`The MIT License (MIT)`) or a line introducing it (`DataFrames.jl is licensed under the MIT License:`) is not.
_PREFACE_WORDS = 12


def prefaced(text: str) -> bool:
    """Whether a license's text comes after a preface of the project's (pi-hole's, saying which commits the EUPL
    covers, upstream #595)."""
    head = text[:HEAD_SIZE]
    if (found := _opening(head)) is None:
        return False
    start, words, consumed = found[0], 0, 0
    for line in _QUOTED.sub("", head).splitlines():
        flat = _flat(line)
        if not flat:
            continue
        if consumed + len(flat) > start:
            break
        consumed += len(flat) + 1
        words += 0 if _DECLARATION_LINE.match(line) else len(flat.split())
    return words > _PREFACE_WORDS


# CRAN's stub for `License: MIT + file LICENSE`: the year and the holder the MIT text's notice names.
_CRAN_STUB = re.compile(r"\s*YEAR:[^\n]*\n\s*COPYRIGHT HOLDER:[^\n]*\s*", re.IGNORECASE)
# A file this short that speaks of licenses names the license files beside it rather than holding a license.
_NOTE_SIZE = 400


def _note(text: str) -> bool:
    """Whether a license file holds no license but a note about the others: CRAN's stub, or a short pointer."""
    return _CRAN_STUB.fullmatch(text) is not None or (len(text) < _NOTE_SIZE and "licens" in text.lower())


_GNU_ABBREVIATIONS = {"": "GPL", "lesser": "LGPL", "affero": "AGPL"}


def _gnu(kind: str, version: str) -> str:
    """A GNU license's name at `version`, in full (`GNU General Public License v3`) or short (`GPLv3`, `LGPL-2.1`)."""
    full = rf"\bGNU\s+{kind + r'\s+' if kind else ''}general\s+public\s+licen[cs]e,?\s+(?:version\s+|v)"
    # Not a part of an identifier: `GPL-3.0` in `GPL-3.0-or-later` is that identifier's.
    return rf"{full}{version}\b|\b{_GNU_ABBREVIATIONS[kind]}[- ]?v?{version}(?![\w.+-])"


# A license as a text names it: "the Apache 2.0 and MIT licenses", "Apache License, Version 2.0".
_NAMES = tuple(
    (spdx, re.compile(name, re.IGNORECASE))
    for spdx, name in (
        ("Apache-2.0", r"\bapache(?:\s+license)?,?\s+(?:version\s+|v)?2(?:\.0)?\b"),
        ("MIT", r"\bMIT\b"),
        ("BSD-2-Clause", r"\b(?:2|two)-clause\s+BSD\b|\bBSD[- ]2[- ]clause\b"),
        ("BSD-3-Clause", r"\b(?:3|three)-clause\s+BSD\b|\bBSD[- ]3[- ]clause\b"),
        ("MPL-2.0", r"\bmozilla\s+public\s+license,?\s+(?:version\s+|v)?2(?:\.0)?\b|\bMPL[- ]2(?:\.0)?\b"),
        ("ISC", r"\bISC\s+licen[cs]e\b"),
        ("LPPL-1.3c", r"\blatex\s+project\s+public\s+licen[cs]e\b|\bLPPL\b"),
        ("GPL-3.0", _gnu("", "3(?:\\.0)?")),
        ("GPL-2.0", _gnu("", "2(?:\\.0)?")),
        ("LGPL-3.0", _gnu("lesser", "3(?:\\.0)?")),
        ("LGPL-2.1", _gnu("lesser", "2\\.1")),
        ("AGPL-3.0", _gnu("affero", "3(?:\\.0)?")),
        ("BSL-1.0", r"\bboost\s+software\s+licen[cs]e\b"),
    )
)


def _named(text: str) -> frozenset[str]:
    """The licenses an unrecognised text names."""
    head = text[:HEAD_SIZE]
    return frozenset(spdx for spdx, name in _NAMES if name.search(head))


# The licenses known by identifier, as a license's name alone may be written (`GPL-3.0-or-later`, `LPPL-1.3c`).
_IDENTIFIERS = frozenset(
    base_identifier(spdx)
    for spdx in itertools.chain.from_iterable(identifiers_in(expression) for expression, _ in KNOWN_LICENSES)
) | frozenset(spdx for spdx, _ in _NAMES)
# Lines a declaration holds beside the license's name: REUSE's headers (`SPDX-FileCopyrightText:`) and a copyright.
_DECLARATION_LINE = re.compile(r"\s*(?:SPDX-[\w-]+:|copyright\b|\(c\)|©)", re.IGNORECASE)
# What a license's name is written with besides its identifier: `The MIT License`, a Markdown heading, `MIT OR ...`.
_NAME_FILLER = frozenset({"the", "license", "licence", "or", "and"})
# A license's name alone is this short at most.
_NAME_SIZE = 80


def declared_only(text: str) -> frozenset[str]:
    """The licenses a license file names when it holds only their names, not their text (upstream #480): SPDX lines,
    or one line that is a license's name (`MIT`, `Apache License 2.0`), beside at most a copyright notice. None when it
    holds more: a license's text, or a note pointing to the texts (`See LICENSES/`)."""
    lines = [line for line in text[:HEAD_SIZE].splitlines() if line.strip()]
    names = [line for line in lines if not _DECLARATION_LINE.match(line)]
    if not names:
        return frozenset(spdx for expression in SPDX_IDENTIFIER.findall(text) for spdx in identifiers_in(expression))
    return _names_in(names[0]) if len(names) == 1 and len(names[0]) <= _NAME_SIZE else frozenset()


def _names_in(line: str) -> frozenset[str]:
    """The licenses `line` names when it is nothing but their names (`The MIT License`, `GPL-3.0-or-later`)."""
    found = set()
    for spdx, name in _NAMES:
        line, count = name.subn(" ", line)
        found |= {spdx} if count else set()
    tokens = [token for token in re.sub(r"[^\w.+-]+", " ", line).split() if token.lower() not in _NAME_FILLER]
    return frozenset(found | set(tokens)) if all(base_identifier(t) in _IDENTIFIERS for t in tokens) else frozenset()


def _read(path: str, text: str) -> Iterator[Fact]:
    file = PurePosixPath(path)
    reuse = file.parent.name == REUSE_DIRECTORY
    if reuse or (LICENSE_FILE.fullmatch(file.name) and file.suffix not in _code_suffixes()):
        declared = declared_only(text)
        found = recognised(path, text) or declared
        named = frozenset() if found else _named(text)
        yield LicenseFile(
            origin=Origin(path=path),
            licenses=found,
            note=not found and _note(text),
            named=named,
            declaration=bool(declared),
            preface=bool(found) and not declared and prefaced(text),
        )


# A Markdown link (`[text](frog/LICENSE)`) or an HTML one (`href="frog/LICENSE"`) to a file in the repository.
_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)|href=[\"']([^\"']+)")


# A README's line saying which license the project is under: "licensed under the MIT License", "distributed and/or
# modified under the conditions of the LaTeX Project Public License", "released under GPL-3.0-or-later"; the name ends
# at the sentence's end, not at a version's dot (`version 2.1`).
_UNDER = re.compile(
    r"\b(?:licen[cs]ed|distributed|released|modified|available)\b[^.\n]{0,40}?\bunder\s+(?:the\s+)?"
    r"(?:(?:terms|conditions)\s+of\s+(?:the\s+)?)?(?P<name>(?:[^.\n;:()]|\.(?=\d)){2,100})",
    re.IGNORECASE,
)


def _readme_licenses(text: str) -> frozenset[str]:
    """The licenses the first line of a README that says the project is under one names, by name or identifier."""
    for match in _UNDER.finditer(text):
        name = match["name"]
        named = frozenset(spdx for spdx, pattern in _NAMES if pattern.search(name))
        tokens = re.sub(r"[^\w.+-]+", " ", name).split()
        identifiers = frozenset(token for token in tokens[:1] if base_identifier(token) in _IDENTIFIERS)
        if found := named | identifiers:
            return found
    return frozenset()


def _read_links(path: str, text: str) -> Iterator[Fact]:
    """The license files the project's README (at the root) links to, and the license it says the project is under."""
    if "/" in path:
        return
    for match in _LINK.finditer(text):
        target = (match[1] or match[2]).removeprefix("./").split("#")[0]
        if "://" not in target and not target.startswith("/") and LICENSE_FILE.fullmatch(PurePosixPath(target).name):
            yield LicenseLink(origin=Origin(path=path), target=target)
    if licenses := _readme_licenses(text):
        yield ReadmeLicense(origin=Origin(path=path), licenses=licenses)


def _code_suffixes() -> frozenset[str]:
    """The suffixes of a language's sources: `License.pm` and `license.t` are code about licenses (Dist::Zilla)."""
    from project_validator.ecosystems import registered  # the profiles define the suffixes; they read licenses

    languages = (ecosystem for ecosystem in registered() if ecosystem.kind == "language")
    found = (suffix for ecosystem in languages for suffix in ecosystem.source_suffixes or {})
    return frozenset((*found, *_TEST_SCRIPTS))


# Perl's test scripts, which its profile finds by directory rather than by suffix.
_TEST_SCRIPTS = (".t",)


def _any_case(name: str) -> str:
    return "".join(f"[{letter.upper()}{letter.lower()}]" for letter in name) + "*"


_LICENSE_FILES = (*(_any_case(name) for name in ("licence", "license", "copying", "unlicense")), f"{REUSE_DIRECTORY}/*")
LICENSE_FILES = SettingsReader(name="license files", files=_LICENSE_FILES, read=_read)


def _read_vendored(path: str, text: str) -> Iterator[Fact]:
    for found in _read(path, text):
        if isinstance(found, LicenseFile) and not found.note:
            yield VendoredLicenseFile(origin=found.origin, licenses=found.licenses | found.named)


VENDORED_LICENSE_FILES = SettingsReader(
    name="vendored license files", files=_LICENSE_FILES, read=_read_vendored, vendored=True
)

LICENSE_LINKS = SettingsReader(
    name="README license links and statements", files=(_any_case("readme"),), read=_read_links
)

__all__ = [
    "LICENSE_FILES",
    "LICENSE_LINKS",
    "REUSE_DIRECTORY",
    "VENDORED_LICENSE_FILES",
    "identifiers_in",
    "recognised",
]
