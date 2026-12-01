"""Whoever finds a vulnerability knows how to report it privately."""

from __future__ import annotations

import re

from project_validator import policy_tables
from project_validator.core import Context, Result, check
from project_validator.evidence import documents

# SECURITY.md, and the Kubernetes organisation's SECURITY_CONTACTS (whose header links its reporting process).
SECURITY_POLICY = re.compile(r"SECURITY(?:\.(?:md|markdown|rst|txt|adoc)|_CONTACTS)?", re.IGNORECASE)
# GitHub's SECURITY.md template (upstream #480): its instructions, and its sample versions as table cells.
_TEMPLATE = policy_tables.load("placeholders")["security_policy"]
# How an email address is written out (policy/security_contacts.toml, see `_written_addresses`).
_WRITTEN = policy_tables.load("security_contacts")["written_addresses"]


def _spelled(spellings: list[str]) -> tuple[str, str]:
    """`@` or `.` as `spellings` write it out: in brackets (`[at]`, `( dot )`), and as a word set apart by spaces."""
    bracketed = [
        rf"\s*{re.escape(s[0])}\s*{re.escape(s[1:-1])}\s*{re.escape(s[-1])}\s*" for s in spellings if not s.isalpha()
    ]
    words = [rf"\s+{re.escape(s)}\s+" for s in spellings if s.isalpha()]
    return "|".join(bracketed), "|".join(words)


def _written_addresses(table: dict[str, list[str]]) -> str:
    """An email address written out (policy/security_contacts.toml): `name [at] host [dot] com` or `name [at] host.com`,
    whose bracketed `@` is no prose; `name at host dot com`, whose `.` is spelled out too, and `name @ host com`, each
    ending in a known top-level domain. Each part may be quoted as code (`` `name` at `host` dot `cc` ``)."""
    at_bracketed, at_word = _spelled(table["at"])
    dot_bracketed, dot_word = _spelled(table["dot"])
    # The name starts a word (so that a run of dotted words is tried once, not from each of its words).
    local, label = r"(?<![\w.+`-])`?[\w.+-]+`?", r"`?[\w-]+`?"
    domain = rf"`?(?:{'|'.join(map(re.escape, table['top_level_domains']))})\b`?"
    spelled_dot, any_dot = f"(?:{dot_bracketed}|{dot_word})", rf"(?:{dot_bracketed}|{dot_word}|\.)"
    hosts = (
        rf"(?:{at_bracketed}){label}(?:{any_dot}{label})+",
        rf"(?:{at_word}){label}(?:{spelled_dot}{label})*{spelled_dot}{domain}",
        rf"\s+@\s+{label}(?:{any_dot}{label})*(?:{any_dot}|\s+){domain}",
    )
    return rf"{local}(?:{'|'.join(hosts)})"


# A way to report: an email address (also written out, see `_written_addresses`), a link, or a forge's private
# vulnerability reporting.
REPORTING = re.compile(
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|https?://\S+|private vulnerability report|security advisor(?:y|ies)"
    rf"|{_written_addresses(_WRITTEN)}",
    re.IGNORECASE,
)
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
