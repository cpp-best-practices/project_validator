"""The policy tables (upstream #440): the judgement calls behind the score and the unknowns, kept as TOML files in
`project_validator/policy/`, beside the policies that judge the answers, so that they can be read, reviewed and
changed apart from the code, which only loads and applies them.

- `automake.toml`: the targets of every makefile Automake writes, and those that run the tests (see
  `build_systems.autotools`).
- `strength.toml`: what a turned-off diagnostic and a suppression cost a tool's strength (see `strength`).
- `diagnostics.toml`: each tool's diagnostics that turn everything off, and those that find bugs, with what some of
  them guard against (see `facts.suppressions.Disabler`).
- `score.toml`: the slots' weights and each check's priority, the extra credit and the checks that are never scored
  (see `score`).
- `hints.toml`: which detail of a result is a next step's hint, and how its words are fitted to the project (see
  `hints`).
- `inert_actions.toml`: the GitHub Actions known to run none of the project's code (see `ci.inert_actions`).
- `circleci_orbs.toml`: the CircleCI orbs the validator knows: their executors, commands and jobs (see
  `ci.circleci`).
- `command_lines.toml`: how a tool's command line names the files it checks (see `facts.tools`).
- `inert_commands.toml`: the options that make a command name a tool but check no code with it, or run no test, and
  the flags a later flag undoes (see `facts.tools.InertRun`, `facts.testing.NoTestSelected`, `facts.tools.undone`).
- `placeholders.toml`: what a placeholder holds, so that it earns no credit for being there (see `checks.ci_present`,
  `checks.security_policy`, `build_systems.cmake.commands`).
- `retired_ci.toml`: what a CI service no longer runs, so that a configuration asking for it is defunct (see
  `ci.defunct`).
- `security_contacts.toml`: how a security policy's email address is written out, so that it is a way to report (see
  `checks.security_policy`).
- `limits.toml`: how much work a reader spends on one thing before it notes that it could not follow it (see
  `facts.conditions`, `limits`, the CMake and Meson evaluations, and the readers of files, archives and YAML).
- `thresholds.toml`: the limits past which a threshold is no threshold: a function length limit no function reaches, a
  coverage floor that fails no run (see `facts.limits`, `facts.coverage`).
- `online.toml`: the windows the host's activity is counted in, and the outside services asked, for the "About the
  project" section (see `host_details`, `services`).
- `templates.toml`: what makes a data file that does not parse a template rather than malformed data (see
  `facts.wellformed`).
- `tests.toml`: what makes a run of an executable built with the product's sources and its tests' a run of its tests
  (see `build_systems.cmake.ctest`).

The tables are the validator's, not a project's: a project cannot override them, since that would let it change its
own score. Changing a number in a scored table (`SCORED`) changes the score, so it bumps `score.SCORE_VERSION`; a test
ties the two together through `digest`."""

from __future__ import annotations

import hashlib
import tomllib
from collections.abc import Mapping
from functools import cache
from importlib.resources import files
from typing import Any

TABLES = (
    "automake",
    "circleci_orbs",
    "command_lines",
    "diagnostics",
    "hints",
    "inert_actions",
    "inert_commands",
    "limits",
    "online",
    "placeholders",
    "retired_ci",
    "score",
    "security_contacts",
    "strength",
    "templates",
    "tests",
    "thresholds",
)
# The tables whose numbers decide the score.
SCORED = ("diagnostics", "score", "strength")


def _text(name: str) -> str:
    if name not in TABLES:
        raise KeyError(f"no policy table {name!r}: one of {', '.join(TABLES)}")
    # Read from the package's folder without importing the policies, which import most of the validator.
    return (files("project_validator") / "policy" / f"{name}.toml").read_text(encoding="utf-8")


@cache
def load(name: str) -> Mapping[str, Any]:
    """The table `name` (one of `TABLES`), read once."""
    return tomllib.loads(_text(name))


def digest_text(text: str) -> str:
    """A digest of a table's text that a checkout's line endings do not change."""
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()[:16]


def digest(*names: str) -> str:
    """One digest of the tables `names`, in that order."""
    return digest_text("".join(_text(name) for name in names))


__all__ = ["SCORED", "TABLES", "digest", "digest_text", "load"]
