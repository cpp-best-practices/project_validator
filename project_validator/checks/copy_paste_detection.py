from __future__ import annotations

from project_validator.core import Context, Result, check
from project_validator.facts.practices import advised_names, named
from project_validator.judging import Advised, not_enforced
from project_validator.text import pattern
from project_validator.tools import jscpd

COPY_PASTE_DETECTORS = (
    pattern("PMD CPD", r"\b(pmd|run\.sh|pmd\.bat)\s+cpd\b|\bcpd(\.sh|\.bat)?\s+--|\bnet\.sourceforge\.pmd\.cpd\b"),
    pattern("jscpd", r"\bjscpd\b"),
    pattern("Duplo", r"\bduplo\b"),
    pattern("Simian", r"\bsimian\b"),
    pattern("CCFinderX", r"\bccfx\b|\bccfinderx?\b"),
    pattern("SonarQube", r"\bsonar-scanner\b|\bSonarSource/(sonarqube-scan|sonarcloud-github)-action\b"),
)


@check(name="copy-paste-detection", description="CI runs copy-paste detection (e.g. PMD CPD or jscpd)")
def copy_paste_detection(context: Context) -> Result:
    detectors = named(context.facts, COPY_PASTE_DETECTORS)
    # jscpd whose settings ignore every file compares nothing (upstream #477).
    inert = (("jscpd", why),) if "jscpd" in detectors and (why := jscpd.ignores_everything(context.facts)) else ()
    # jscpd whose threshold no share of duplicated code passes, or whose clones are longer than any, can't fail CI.
    advised = (("jscpd", why),) if "jscpd" in detectors and (why := jscpd.cannot_fail(context.facts)) else ()
    if detectors := [found for found in detectors if found not in {**dict(inert), **dict(advised)}]:
        return Result.passed(f"CI runs copy-paste detection with {', '.join(detectors)}")
    result = Result.failed(
        "no copy-paste detection found in CI configuration",
        "consider adding jscpd (npx jscpd .), which reads most languages, or PMD CPD, Duplo or Simian",
    )
    return not_enforced(result, Advised((*advised_names(context.facts, COPY_PASTE_DETECTORS), *advised), inert))
