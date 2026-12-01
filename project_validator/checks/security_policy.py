"""Whoever finds a vulnerability knows how to report it privately."""

from __future__ import annotations

import re

from project_validator import policy_tables
from project_validator.core import Context, Result, check
from project_validator.evidence import documents

# SECURITY.md, and the Kubernetes organisation's SECURITY_CONTACTS (whose header links its reporting process).
SECURITY_POLICY = re.compile(r"SECURITY(?:\.(?:md|markdown|rst|txt|adoc)|_CONTACTS)?", re.IGNORECASE)
# A way to report: an email address (also written out, `name <at> host <dot> com`), a link, or a forge's private
# vulnerability reporting.
REPORTING = re.compile(
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|https?://\S+|private vulnerability report|security advisor(?:y|ies)"
    r"|\w+\s*[<\[({]\s*at\s*[>\])}]\s*\w+\s*[<\[({]\s*dot\s*[>\])}]\s*\w+",
    re.IGNORECASE,
)
# GitHub's SECURITY.md template (upstream #480): its instructions, and its sample versions as table cells.
_TEMPLATE = policy_tables.load("placeholders")["security_policy"]
_SAMPLE_VERSIONS = [re.compile(rf"\|\s*{re.escape(version)}\s*\|") for version in _TEMPLATE["sample_versions"]]
HINT = (
    "add a SECURITY.md that says how to report a vulnerability privately: an email address, or GitHub's private "
    "vulnerability reporting (Settings > Code security, then link to /security/advisories/new)"
)


def _template_left(text: str) -> str | None:
    """How `text` is GitHub's template rather than a policy, when it keeps a section as the template wrote it."""
    words = " ".join(text.split()).casefold()
    if kept := [line for line in _TEMPLATE["instructions"] if line.casefold() in words]:
        return f'it still says "{kept[0]}"'
    if all(version.search(text) for version in _SAMPLE_VERSIONS):
        return f"it still lists the template's sample versions ({', '.join(_TEMPLATE['sample_versions'])})"
    return None


@check(name="security-policy", description="A security policy says how to report a vulnerability privately")
def security_policy(context: Context) -> Result:
    policies = documents(context, SECURITY_POLICY)
    if not policies:
        return Result.warned("no security policy", HINT)
    texts = {path: context.project.read_text(path) for path in policies}
    templates = {path: why for path, text in texts.items() if (why := _template_left(text))}
    if reporting := [path for path, text in texts.items() if path not in templates and REPORTING.search(text)]:
        return Result.passed(f"{reporting[0]} says how to report a vulnerability")
    if templates:
        path, why = next(iter(templates.items()))
        return Result.warned(f"{path} is GitHub's template, not a policy: {why}", HINT)
    return Result.warned(f"{policies[0]} does not say how to report a vulnerability", HINT)
