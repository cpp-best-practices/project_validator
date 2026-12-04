"""The license policy: the project has license files of known licenses, and its manifests declare the same."""

from __future__ import annotations

from project_validator.core import Detail, Result
from project_validator.questions.license import LicenseAnswer

HINT = "add a LICENSE file with the text of a license (see https://choosealicense.com)"


def _unrecognised(answer: LicenseAnswer) -> Result:
    """A license file not recognised warns, naming the licenses the others hold (a CRAN stub beside LICENSE.md)."""
    others = f" (the others hold {', '.join(sorted(found))})" if (found := answer.licenses()) else ""
    return Result.warned(
        f"the license in {', '.join(answer.unrecognised())} is not recognised{others}",
        "use the license's standard text, or add an SPDX-License-Identifier line",
    )


def _mismatched(answer: LicenseAnswer) -> Result:
    return Result.warned(
        "the manifest declares another license than the license files",
        *(
            Detail(
                f"{found.manifest} declares {found.declared}, but the license files are "
                f"{', '.join(sorted(found.licenses))}",
                file=found.manifest,
            )
            for found in answer.mismatches
        ),
        "make the manifest's license and the license files agree",
    )


def _names_only(answer: LicenseAnswer) -> Result:
    """A license file that only names its license (an SPDX line, `MIT`) declares it, but grants nothing without the
    text the name stands for (upstream #480)."""
    paths = [path for path, _ in answer.names_only]
    names = sorted(frozenset().union(*(licenses for _, licenses in answer.names_only)))
    return Result.warned(
        f"{', '.join(paths)} only {'names' if len(paths) == 1 else 'name'} the license ({', '.join(names)}); the "
        "license text is missing",
        "put the license's full text in the file (https://choosealicense.com has each), or in REUSE's "
        "LICENSES/<identifier>.txt",
        *map(Detail.whole, paths),
    )


def _declared_alone(answer: LicenseAnswer) -> Result:
    """A license a manifest declares, with no license file (upstream #487: R's `License: GPL-3` in DESCRIPTION, a
    package.json's `license`): the project says which license it means, but not its text, which grants it."""
    declared = "; ".join(f"{path} declares {expression}" for path, expression in answer.declarations)
    return Result.warned(
        f"no license file; {declared}, without its text",
        HINT,
        *map(Detail.whole, dict.fromkeys(path for path, _ in answer.declarations)),
    )


def _readme_alone(answer: LicenseAnswer) -> Result:
    """A license only the README names, with no license file (upstream #595: biblatex's README names the LPPL): the
    project says which license it means, but not its text."""
    said = "; ".join(f"{path} says the project is under {', '.join(sorted(found))}" for path, found in answer.readme)
    return Result.warned(
        f"no license file; {said}, without its text", HINT, *(Detail.whole(path) for path, _ in answer.readme)
    )


def _licensed(answer: LicenseAnswer) -> Result:
    """Passes, naming the license files, and those whose license text comes after a preface of the project's."""
    return Result.passed(
        f"the project is licensed under {', '.join(sorted(answer.licenses()))}",
        *(Detail.whole(path) for path, _ in answer.files),
        *(
            Detail(f"{path} has a preface of the project's before the license text", file=path)
            for path in answer.prefaced
        ),
    )


def judge_license(answer: LicenseAnswer, *, allow_unknown: bool) -> Result:
    """No license file fails, unless the project's packages each have one (a monorepo), or a manifest or the README
    names the license, which warns; one not
    recognised, one that only names a license whose text no other holds, or a manifest that declares another
    license, warns. Nothing here is unknown: license files are
    read as written."""
    del allow_unknown
    if not answer.files and answer.packages:
        names = ", ".join(sorted(answer.packages_licenses())) or "unrecognised licenses"
        return Result.warned(
            f"no license file at the root; {len(answer.packages)} package license file(s) ({names})",
            "add a LICENSE at the root too, so that the repository says how it is licensed",
            *(Detail.whole(path) for path, _ in answer.packages),
        )
    if not answer.files and answer.in_place:
        return Result.warned(f"no license file; the manifest declares {', '.join(sorted(answer.in_place))}", HINT)
    if not answer.files and answer.declarations:
        return _declared_alone(answer)
    if not answer.files and answer.readme:
        return _readme_alone(answer)
    if not answer.files:
        return Result.failed("no license file", HINT)
    if answer.unrecognised():
        return _unrecognised(answer)
    if answer.names_only:
        return _names_only(answer)
    if answer.mismatches:
        return _mismatched(answer)
    return _licensed(answer)


__all__ = ["HINT", "judge_license"]
