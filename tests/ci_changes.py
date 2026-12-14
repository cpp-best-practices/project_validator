"""Which heavy CI jobs a pull request may skip, and whether the jobs that had to run passed (upstream #542).

    python -m tests.ci_changes skippable origin/main >> "$GITHUB_OUTPUT"
    NEEDS='${{ toJSON(needs) }}' python -m tests.ci_changes verdict

`skippable` prints `<output>=true` for each group of jobs whose files the branch leaves alone: every changed path is
one those jobs never read. Any other path, a new one included, or an empty diff, prints false; a diff that cannot be
computed fails. `verdict` fails unless every job passed or was skipped by its group's `true`.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path

from tests.changed_mutants import git

ROOT = Path(__file__).resolve().parent.parent

# Read by no heavy job: the changelog, the contributor pages, the issue forms. A folder ends with "/".
PROSE = (
    "changelog.d/",
    ".github/ISSUE_TEMPLATE/",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "LICENSE.txt",
    ".markdownlint-cli2.yaml",
)
# The documentation site's sources (tests/build_site.py): the browser tests check its pages.
SITE = ("README.md", "docs/", "project_reports/README.md")

# Each output, with the paths that leave its jobs alone.
SKIPPABLE = {"skip_code": PROSE + SITE, "skip_browsers": PROSE}
# The jobs of ci.yml each output skips.
GATED = {
    "reference-projects": "skip_code",
    "mutation-testing": "skip_code",
    "fuzzing": "skip_code",
    "browsers": "skip_browsers",
}


def _allowed(path: str, allowed: Iterable[str]) -> bool:
    return any(path == entry or (entry.endswith("/") and path.startswith(entry)) for entry in allowed)


def skippable(changed: Iterable[str]) -> dict[str, bool]:
    """Each output: whether every one of the `changed` paths (at least one) leaves its jobs alone."""
    paths = list(changed)
    return {
        output: bool(paths) and all(_allowed(path, allowed) for path in paths) for output, allowed in SKIPPABLE.items()
    }


def failed(needs: Mapping[str, Mapping[str, object]]) -> list[str]:
    """The jobs of `needs` (GitHub's `needs` context) that neither passed nor were skipped by change detection."""
    changes = needs.get("changes", {})
    outputs = changes.get("outputs")
    skips = outputs if isinstance(outputs, Mapping) else {}
    return [
        f"{job}: {found.get('result')}"
        for job, found in needs.items()
        if found.get("result") != "success"
        and not (found.get("result") == "skipped" and skips.get(GATED.get(job, "")) == "true")
    ]


def _skippable_command(base: str) -> int:
    try:
        diff = git("diff", "--name-only", "--no-renames", f"{base}...HEAD", root=ROOT)
    except subprocess.CalledProcessError as error:
        print(f"ci_changes: cannot compare this branch with {base}: {error.stderr.strip()}", file=sys.stderr)
        return 1
    for output, value in skippable(diff.splitlines()).items():
        print(f"{output}={str(value).lower()}")
    return 0


def _verdict_command() -> int:
    bad = failed(json.loads(os.environ["NEEDS"]))
    for line in bad:
        print(f"ci_changes: {line}", file=sys.stderr)
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Which heavy CI jobs a pull request may skip; the final verdict.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("skippable", help="print each output for $GITHUB_OUTPUT").add_argument("base")
    commands.add_parser("verdict", help="fail unless every job in $NEEDS passed or was skipped by its output")
    arguments = parser.parse_args(argv)
    if arguments.command == "skippable":
        return _skippable_command(arguments.base)
    return _verdict_command()


if __name__ == "__main__":
    sys.exit(main())
