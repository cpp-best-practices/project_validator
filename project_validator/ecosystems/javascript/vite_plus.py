"""Vite+ (`vp`), one program in front of the Oxc and Vitest tools (upstream #486): `vp lint` runs oxlint, `vp fmt`
oxfmt, `vp test` vitest, each with the arguments that follow; `vp check` checks the formatting with oxfmt and lints
with oxlint, the paths it is given, and with `--fix` formats and fixes instead (hono, koel)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from project_validator.facts import Command, resolved
from project_validator.facts.arguments import program
from project_validator.facts.exit_status import POSIX
from project_validator.facts.expansion import CommandExpander, Expansion, Launched, Script
from project_validator.facts.shell import quoted

if TYPE_CHECKING:
    from project_validator.core import Context

_RUNS = {"lint": "oxlint", "fmt": "oxfmt", "test": "vitest"}


def _vite_plus(command: Command, _: Context) -> list[Expansion] | None:
    argv = resolved(command)
    if program(argv) != "vp" or len(argv) < 2:
        return None
    subcommand, rest = argv[1], argv[2:]
    if subcommand in _RUNS:
        return [Launched(argv=(_RUNS[subcommand], *rest))]
    if subcommand != "check":
        return None
    # Each a string of the command's own, as `sh -c` runs: `oxfmt --check` is no shorter than `vp check`, so it is
    # not launched (see `expansion._followed`).
    paths = tuple(word for word in rest if not word.startswith("-"))
    runs = (("oxfmt",), ("oxlint", "--fix")) if "--fix" in rest else (("oxfmt", "--check"), ("oxlint",))
    lines = (" ".join(quoted(word) for word in (*run, *paths)) for run in runs)
    return [Script(text=line, origin=command.origin, shell=POSIX, inline=True) for line in lines]


VITE_PLUS = CommandExpander(name="Vite+", expand=_vite_plus)
