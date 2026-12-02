"""Programs that run the command that follows them (`sudo make`, `exec bats test`, `emcmake cmake`, `xvfb-run npm test`,
`timeout 5m make check`, `find … | xargs clang-format`), shared by every language: each is a launcher (see
`project_validator.facts.expansion.launcher`)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING

from project_validator.facts import Command
from project_validator.facts.expansion import Action, CommandExpander, Expansion, Launched, launcher
from project_validator.facts.file_lists import source
from project_validator.facts.shell import ShellCommand, split_script

if TYPE_CHECKING:
    from project_validator.core import Context

WRAPPERS = launcher(
    "wrappers",
    (
        *((name,) for name in ("sudo", "time", "nice", "env", "nohup", "xvfb-run", "catchsegv", "exec")),
        *((name,) for name in ("emcmake", "emmake", "emconfigure", "scan-build", "ccache", "sccache")),
    ),
    with_values=frozenset({"-u", "--user", "-g", "--group", "-n", "--adjustment"}),
)
# The plain launcher's expansion (only the function: an expander here would be found and run as well).
_XARGS = launcher(
    "xargs",
    (("xargs",),),
    with_values=frozenset(
        {"-n", "-P", "-I", "-L", "-d", "-E", "-s", "-a", "--max-args", "--max-procs", "--delimiter", "--arg-file"}
    ),
).expand


def _xargs(command: Command, context: Context) -> list[Expansion] | None:
    expansions = _XARGS(command, context)
    if expansions is None:
        return None
    fed = source(command.piped)
    return [replace(found, fed=fed) if isinstance(found, Launched) else found for found in expansions]


# xargs runs its command with the arguments it reads appended: the files the command piped into it lists.
XARGS = CommandExpander(name="xargs", expand=_xargs, anywhere=True)

_EXEC = frozenset({"-exec", "-execdir"})


def _find_exec(command: Command, _: Context) -> list[Expansion] | None:
    """`find … -exec shellcheck {} +` runs shellcheck on the files the find before `-exec` lists."""
    argv = command.argv
    if argv[:1] != ("find",) or not (_EXEC & set(argv)):
        return None
    at = next(index for index, word in enumerate(argv) if word in _EXEC)
    end = next((index for index in range(at + 1, len(argv)) if argv[index] in (";", "+")), len(argv))
    launched = tuple(word for word in argv[at + 1 : end] if word != "{}")
    return [Launched(argv=launched, fed=argv[:at])] if launched else []


# find runs the command after `-exec` (or `-execdir`) on each file it lists.
FIND_EXEC = CommandExpander(name="find -exec", expand=_find_exec, anywhere=True)
# timeout runs its command after a duration and its options (`timeout --signal=INT -k 2m 30m mutmut run`).
TIMEOUT = launcher(
    "timeout", (("timeout",),), with_values=frozenset({"-s", "--signal", "-k", "--kill-after"}), positionals=1
)


def _run_input(inputs: Mapping[str, str]) -> tuple[tuple[str, ...], ...]:
    """The commands of an action's `run` input (a command line, or several)."""
    return tuple(found.argv for found in split_script(inputs.get("run", "")) if isinstance(found, ShellCommand))


# coactions/setup-xvfb runs its `run` input under a virtual display.
XVFB_ACTION = Action(name="coactions/setup-xvfb", runs=_run_input)
# vmactions' virtual machines run their `run` input in the system they boot (tokio's FreeBSD jobs).
VM_ACTIONS = tuple(
    Action(name=f"vmactions/{system}-vm", runs=_run_input)
    for system in ("freebsd", "openbsd", "netbsd", "dragonflybsd", "solaris", "omnios")
)
