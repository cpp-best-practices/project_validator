"""Secret scanners for committed credentials: how each is run, and the configuration files that show it is meant to."""

from __future__ import annotations

from project_validator.facts.settings import file_reader
from project_validator.text import pattern

SECRET_SCANNERS = (
    pattern("gitleaks", r"\bgitleaks\b"),
    pattern("TruffleHog", r"\btrufflehog\b"),
    pattern("detect-secrets", r"\bdetect-secrets(?:-hook)?\b"),
    pattern("ggshield", r"\bggshield\b"),
    pattern("Nosey Parker", r"\bnoseyparker\b|\bnosey-parker\b"),
)

# Configuration files showing a scanner is meant to run, read by a reader named after it.
GITLEAKS_FILES = file_reader("gitleaks", (".gitleaks.toml", ".gitleaksignore"))
DETECT_SECRETS_FILES = file_reader("detect-secrets", (".secrets.baseline",))
GGSHIELD_FILES = file_reader("ggshield", (".gitguardian.yaml", ".gitguardian.yml"))
CONFIGURED_SCANNERS = tuple(reader.name for reader in (GITLEAKS_FILES, DETECT_SECRETS_FILES, GGSHIELD_FILES))

__all__ = ["CONFIGURED_SCANNERS", "DETECT_SECRETS_FILES", "GGSHIELD_FILES", "GITLEAKS_FILES", "SECRET_SCANNERS"]
