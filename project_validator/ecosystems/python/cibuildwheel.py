"""cibuildwheel: builds wheels, then runs the test command it is given in each built wheel's environment.

The test command is `CIBW_TEST_COMMAND` in the step's environment, else `test-command` under `[tool.cibuildwheel]` in
the configuration file (`--config-file`, the action's `config-file` input, else pyproject.toml), with `{project}` and
`{package}` as the checkout. Without one, it tests nothing. Literal values only; read, never run.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import replace

from project_validator.core import Context
from project_validator.facts import Command, Origin, resolved
from project_validator.facts.arguments import program
from project_validator.facts.exit_status import shell_of
from project_validator.facts.expansion import Action, CommandExpander, Expansion, Script

_PROGRAM = "cibuildwheel"
_PLACEHOLDERS = ("{project}", "{package}")


def _action(inputs: Mapping[str, str]) -> tuple[tuple[str, ...], ...]:
    config = inputs.get("config-file", "").strip()
    return ((_PROGRAM, *(("--config-file", config) if config else ())),)


def _configured(context: Context, path: str) -> tuple[str, Origin] | None:
    """The `test-command` of a configuration file, where it is set."""
    if not context.project.exists(path):
        return None
    try:
        tool = tomllib.loads(context.project.read_text(path)).get("tool", {})
    except tomllib.TOMLDecodeError:
        return None
    found = tool.get(_PROGRAM, {}).get("test-command") if isinstance(tool, dict) else None
    if isinstance(found, list):
        found = " && ".join(str(line) for line in found)  # a list runs each in turn
    return (found, Origin(path=path, at=("tool", _PROGRAM, "test-command"))) if isinstance(found, str) else None


def _test_command(command: Command, context: Context) -> Iterator[Expansion] | None:
    argv = resolved(command)
    if program(argv) != _PROGRAM:
        return None
    if text := command.env.get("CIBW_TEST_COMMAND", "").strip():
        # Its own place, or the expansion guard takes it for the command itself.
        found: tuple[str, Origin] | None = (text, replace(command.origin, at=(*command.origin.at, "CIBW_TEST_COMMAND")))
    else:
        config = next((argv[at + 1] for at, word in enumerate(argv[:-1]) if word == "--config-file"), "pyproject.toml")
        found = _configured(context, config)
    if found is None:
        return iter(())  # builds wheels and tests nothing
    text, origin = found
    for placeholder in _PLACEHOLDERS:
        text = text.replace(placeholder, ".")
    return iter((Script(text=text, origin=origin, shell=shell_of("sh")),))


CIBUILDWHEEL_ACTION = Action(name="pypa/cibuildwheel", runs=_action)
CIBUILDWHEEL = CommandExpander(name="cibuildwheel's test command", expand=_test_command)
