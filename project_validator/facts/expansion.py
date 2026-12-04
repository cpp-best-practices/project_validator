"""Command expansion: the commands a command runs in turn, through package scripts, Make targets or hooks.

A `CommandExpander` knows one way a command runs others (`npm test` runs the package's `test` script); an `Action`
knows the command a reusable CI step runs (`psf/black@stable` runs `black --check`). Expanded
commands are facts like those CI runs directly, in the same job, with `via` naming the commands that led to them.
Expansion repeats on what it finds, and stops where a definition would run itself again. What holds in only some
builds (`Only`: a recipe in a makefile's `ifeq ($(OS),Windows_NT)`) is followed only in a job whose builds it may hold
in: one on a runner of that platform, or of a platform that is not known.
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from functools import partial
from itertools import product
from math import prod
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from project_validator.components import component_cache, known
from project_validator.evidence import DEVENV, DEVENV_HOOKS, PRE_COMMIT_CONFIGURATION
from project_validator.facts import (
    NOTHING,
    ActionStep,
    CiJob,
    Command,
    Fact,
    Origin,
    PartlyRead,
    Selection,
    Unknown,
    resolved,
)
from project_validator.facts.arguments import starts_with
from project_validator.facts.build import disjuncts
from project_validator.facts.conditions import ALWAYS, DIMENSIONS, Condition, both, only
from project_validator.facts.exit_status import Shell, masked
from project_validator.facts.placed import Placed
from project_validator.facts.shell import POSIX, Dialect, ShellCommand, ShellSyntaxError, Unsplittable, split_script
from project_validator.facts.shell_values import (
    ARGUMENT_SEPARATOR,
    ARGUMENTS,
    MOST_VALUES,
    Values,
    assigned,
    values_at,
)
from project_validator.templates import SHELL

if TYPE_CHECKING:
    from project_validator.core import Context


@dataclass(frozen=True, slots=True, kw_only=True)
class Script:
    """Shell text that a command runs in turn, where it is defined, and the directory it runs in (when it moves)."""

    text: str
    origin: Origin
    directory: str | None = None
    # Text the shell does not split, because something else substitutes it first (a Make variable).
    opaque: re.Pattern[str] | None = None
    # Whether the text is the whole of a shell script, so that what it sets is seen (a repository's script file,
    # unless it sources another), as a CI step's own script is. Its text is the file's: its commands are placed where
    # the file has them.
    whole: bool = False
    # The shell that runs the text, when known, which decides whether a command's failure fails it (see `masked`).
    shell: Shell | None = None
    # Why none of the text's commands can fail what runs it (make's `-` before a recipe line), when none can.
    advisory: str = ""
    # How the text is read: as the shell that runs it reads it (a batch file's is cmd's).
    dialect: Dialect = POSIX
    # Whether the text is an argument of the command itself (`bash -c '…'`) rather than a definition elsewhere: it is
    # where the command is, but runs no definition again (a string within it is shorter, so following ends).
    inline: bool = False
    # The files what runs its commands keeps from them, and gives them alone (see `Command.excluded`).
    excluded: Selection = ()
    included: Selection = ()
    # The arguments a whole script file is run with (`$@`), when known.
    arguments: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Invocation:
    """A command that a command runs in turn, already split: one whose definition is not shell text."""

    argv: tuple[str, ...]
    line: str
    origin: Origin
    # The files what runs it keeps from it, and gives it alone (see `Command.excluded`).
    excluded: Selection = ()
    included: Selection = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class Launched:
    """The command a launcher runs from its own arguments (`bundle exec rake` runs `rake`), where the launcher is,
    with the variables the launcher sets for it (`env CC=clang make`)."""

    argv: tuple[str, ...]
    env: Mapping[str, str] = NOTHING
    # The command whose output the launcher appends to the arguments (xargs's input, `find -exec`'s files), when it
    # appends some (see `Command.fed`).
    fed: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class Only:
    """An expansion that holds in only the builds `when` names (a recipe in a makefile's conditional, a bazel command
    with the options of the config for its host's OS)."""

    expansion: Script | Invocation | Unknown
    when: Condition


type Expansion = Script | Invocation | Launched | Unknown | Only
type Expand = Callable[[Command, Context], Iterable[Expansion] | None]


@dataclass(frozen=True, slots=True, kw_only=True)
class CommandExpander:
    """`expand` returns what a command it recognises runs in turn, or None for a command it does not recognise.
    One that reads none of the project's files (a launcher, a shell's command string) expands a command `anywhere`,
    in a directory the project does not hold too, where no definition is the project's."""

    name: str
    expand: Expand
    anywhere: bool = False


class UnreadableInput(ValueError):
    """An action's input that does not read as the action reads it (a filter that is no regular expression): what its
    commands are is unknown."""


@dataclass(frozen=True, slots=True)
class Selected:
    """A command an action runs over only some of the project's files: those `included` selects, but those `excluded`
    does (see `Command.included`): a linter super-linter runs over the files of its kind (upstream #565)."""

    argv: tuple[str, ...]
    included: Selection = ()
    excluded: Selection = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class Action:
    """A reusable CI step that runs known commands: `runs` returns them from the step's inputs (each with the files it
    reads, when it reads only some: see `Selected`). `name` is the action's repository (`psf/black`), or a Docker
    image (`docker://github/super-linter`), matched without regard to case or version. An action configured by its
    environment (super-linter) is given the step's variables too, as `$NAME` beside its inputs, and its `uses:` as
    `@uses` (`environment`); `advisory` says why its commands cannot fail the pipeline, when its inputs make them only
    report."""

    name: str
    runs: Callable[[Mapping[str, str]], Iterable[tuple[str, ...] | Selected]]
    environment: bool = False
    advisory: Callable[[Mapping[str, str]], str] | None = None


ENVIRONMENT_INPUT = "$"
# The step's own `uses:`, given to an action configured by its environment beside the variables: what it names
# (`docker://github/super-linter:v3.12.0`) tells the version, where the linters it runs differ by version.
USES_INPUT = "@uses"


def action_repository(uses: str) -> str:
    """What `uses` names, without its version: `owner/repo[/path]` before `@ref`, an image before its `:tag`."""
    found = uses.partition("@")[0].lower()
    if found.startswith("docker://"):
        image, colon, tag = found.rpartition(":")
        return image if colon and "/" not in tag and image != "docker" else found
    return found


def action_commands(step: ActionStep, actions: Iterable[Action]) -> Iterator[Command | Unknown]:
    """The commands the `step` runs, as the actions that know it say, where the step is (in its `working-directory`
    input, for actions that have one); a `cd` among them changes where the rest run."""
    repository = action_repository(step.uses)
    for action in actions:
        if action.name.lower() == repository:
            inputs = step.inputs
            if action.environment:
                variables = {f"{ENVIRONMENT_INPUT}{name}": value for name, value in step.env.items()}
                inputs = {**inputs, **variables, USES_INPUT: step.uses}
            advisory = step.advisory or (action.advisory(inputs) if action.advisory is not None else "")
            try:
                runs = tuple(action.runs(inputs))
            except (ShellSyntaxError, UnreadableInput) as error:
                split = isinstance(error, ShellSyntaxError)
                reason = f"its inputs do not split into words: {error}" if split else str(error)
                yield Unknown(origin=step.origin, subject=f"the action {step.uses}", reason=reason, hides="commands")
                continue
            yield from _step_commands(step, runs, advisory)


def _step_commands(step: ActionStep, runs: Iterable[tuple[str, ...] | Selected], advisory: str) -> Iterator[Command]:
    """The commands an action's `runs` are, in order, from the step's `working-directory` (see `action_commands`)."""
    directory = step.inputs.get("working-directory") or None
    for run in runs:
        selected = run if isinstance(run, Selected) else Selected(run)
        yield Command(
            origin=step.origin,
            job=step.job,
            argv=selected.argv,
            included=selected.included,
            excluded=selected.excluded,
            line=f"uses: {step.uses}",
            directory=directory,
            condition=step.condition,
            requires=step.requires,
            advisory=advisory,
        )
        directory = _changed(directory, selected.argv)


def script_facts(
    script: str,
    *,
    job: str,
    origin: Origin,
    env: Mapping[str, str] = NOTHING,
    directory: str | None = None,
    condition: str | None = None,
    opaque: re.Pattern[str] | None = None,
    via: tuple[Origin, ...] = (),
    dialect: Dialect = POSIX,
    whole: bool = False,
    shell: Shell | None = None,
    followed: bool = False,
    arguments: tuple[str, ...] | None = None,
) -> Iterator[Fact]:
    """The commands of a shell script a job runs (see `split_script`, `Script.whole`, `masked` for the rest)."""
    seen = _seen_assigned(script, whole or not via, dialect=dialect)
    values = values_at(script, env, opaque=opaque, arguments=arguments) if dialect is POSIX else {}
    command = partial(Command, job=job, condition=condition, via=via)
    yield from _unread(split := list(split_script(script, opaque, dialect=dialect)), origin)
    for found, advisory in _judged(split, shell, followed):
        if isinstance(found, ShellCommand):
            reached = None if found.nested or found.span is None else values.get(found.span)
            made = replace(
                _split(command, found, replace(origin, span=found.span) if whole else origin, reached),
                directory=(directory := _changed(directory, found.argv, contained=CONTAINER in env)),
                advisory=advisory,
            )
            yield from _variants(made, env, found, reached, seen)


def _variants(
    made: Command, env: Mapping[str, str], found: ShellCommand, reached: Mapping[str, Values] | None, seen: Seen
) -> Iterator[Fact]:
    """The command in each environment it may run in (see `_environments`), and what is unknown of its program."""
    for environment in _environments(env, found, reached):
        yield from _with_program(replace(made, env=environment), seen)


def _with_arguments(argv: tuple[str, ...], reached: Mapping[str, Values] | None) -> tuple[str, ...]:
    """`argv` with `"$@"` put in place, where the arguments the script was run with are known there (none shifted,
    not in a function: see `shell_values.ARGUMENTS`)."""
    known = (reached or {}).get(ARGUMENTS)
    if not known or len(known) != 1 or not any(word in _ALL_ARGUMENTS for word in argv):
        return argv
    given = tuple(word for word in min(known).split(ARGUMENT_SEPARATOR) if word)
    return tuple(found for word in argv for found in (given if word in _ALL_ARGUMENTS else (word,)))


# `"$@"`: the script's arguments, each a word.
_ALL_ARGUMENTS = frozenset({"$@", "${@}"})


def _environments(
    env: Mapping[str, str], found: ShellCommand, reached: Mapping[str, Values] | None
) -> Iterator[dict[str, str]]:
    """The environments a script's command may run in: what the script was given, with the values the script's
    variables may hold there (see `shell_values`), and the command's own assignments. A variable of several values
    that the command names makes a command for each (pi-hole's `"${RUNTIME}" run`, docker or podman), up to
    `MOST_VALUES` of them; one of values not all known, or several the command does not name, is left out."""
    if reached is None:
        yield {**env, **dict(found.env)}
        return
    reached = {name: value for name, value in reached.items() if name != ARGUMENTS}
    single = {name: min(value) for name, value in reached.items() if value is not None and len(value) == 1}
    several, choices = _choices(reached, found.argv)
    kept = {name: value for name, value in env.items() if name not in reached}
    for chosen in product(*choices):
        yield {**kept, **single, **dict(zip(several, chosen, strict=True)), **dict(found.env)}


def _choices(reached: Mapping[str, Values], argv: tuple[str, ...]) -> tuple[list[str], list[list[str]]]:
    """The variables of several values that `argv` names, each with its values; none past `MOST_VALUES` combinations."""
    named = {name for word in argv for pair in _REFERENCE.findall(word) for name in pair if name}
    several = sorted(name for name, value in reached.items() if value and len(value) > 1 and name in named)
    choices = [sorted(reached[name] or ()) for name in several]
    return ([], []) if prod(map(len, choices)) > MOST_VALUES else (several, choices)


def _split(
    command: Callable[..., Command], found: ShellCommand, origin: Origin, reached: Mapping[str, Values] | None
) -> Command:
    """The command the shell splitter found, at `origin`: its words (with the script's arguments, where `reached`
    knows them), its line and the commands piped into it."""
    argv = _with_arguments(found.argv, reached)
    return command(origin=origin, argv=argv, line=found.line, piped=found.piped)


def _unread(split: list[ShellCommand | Unsplittable], origin: Origin) -> Iterator[Fact]:
    """What the parser could not follow in a script. Read in part, it is noted, not unknown: the limit may be the
    parser's, and what it read is used. When nothing at all could be read, what the script runs is unknown."""
    problems = [found for found in split if isinstance(found, Unsplittable)]
    if problems and len(problems) == len(split):
        reasons = "; ".join(map(_placed, problems))
        yield Unknown(origin=origin, subject="the script", reason=f"nothing in it could be read: {reasons}")
        return
    for found in problems:
        yield PartlyRead(origin=origin, subject=f"the command {found.line!r}", reason=_placed(found))


def _placed(found: Unsplittable) -> str:
    """Why a script could not be read there, and where: `No closing quotation at 2:6`."""
    return f"{found.reason} at {found.span}" if found.span is not None else found.reason


def _judged(
    split: list[ShellCommand | Unsplittable], shell: Shell | None, followed: bool
) -> Iterator[tuple[ShellCommand | Unsplittable, str]]:
    """Each of a script's commands with why its failure cannot fail the script in `shell` (see `masked`): "" when it
    can, or when the shell is not known."""
    commands = [found for found in split if isinstance(found, ShellCommand)]
    reasons = iter(masked(commands, shell, followed=followed) if shell is not None else [""] * len(commands))
    return ((found, next(reasons) if isinstance(found, ShellCommand) else "") for found in split)


def advised(facts: Iterable[Fact], advisory: str) -> Iterator[Fact]:
    """`facts` with their commands marked `advisory` (see `Command.advisory`), when it is set."""
    for fact in facts:
        yield replace(fact, advisory=advisory) if advisory and isinstance(fact, Command) else fact


type Seen = frozenset[str] | None


def _seen_assigned(script: str, whole: bool, *, dialect: Dialect) -> Seen:
    """The variables a POSIX shell script sets, when what it sets is all seen: a whole script that sources no other
    file; None otherwise (a script read in part, another shell's, a script that reads another into itself)."""
    return assigned(script) if whole and dialect is POSIX and not _SOURCES.search(script) else None


# A script that reads another into itself (`. ./env.sh`, `source ci/vars`) may set what is not seen.
_SOURCES = re.compile(r"(?:^|[;&|]\s*)\s*(?:\.|source)\s+\S", re.MULTILINE)


def _with_program(command: Command, assigned: frozenset[str] | None) -> Iterator[Fact]:
    """The command, and, when the name of its program holds a variable neither the job nor the script (whose
    `assigned` variables are known) sets (`$CABAL v2-test`, `$DIR/$TOOL`, `${PREFIX}ruff`), that what runs is unknown;
    a variable in its directory alone (`${HOME}/bin/tool`) still names the program. Only a script seen whole is known
    (None: a script that sources another, or PowerShell, may set what is not seen)."""
    yield command
    argv = resolved(command)
    if argv and _EXPRESSION_NAME.fullmatch(re.split(r"[/\\](?![^{]*\}\})", argv[0])[-1]):
        reason = f"its program is the expression {argv[0]}, whose value is not known"
        yield Unknown(origin=command.origin, subject=f"the command {command.line!r}", reason=reason)
        return
    if assigned is None or not argv or _ASSIGNMENT_WORD.match(argv[0]):
        return
    # A variable the job sets, to a value that cannot be read, is set all the same; `$0` is the script itself.
    name = PurePosixPath(argv[0]).name
    unset = [
        reference.written
        for reference in SHELL.parse(name).references
        if reference.name not in {*assigned, *command.env, *_SHELL_SET}
    ]
    if unset:
        named = "is the variable" if unset[0] == name else "is named by the variable"
        reason = f"its program {named} {unset[0]}, which nothing the job runs is seen to set"
        yield Unknown(origin=command.origin, subject=f"the command {command.line!r}", reason=reason)


# What names a program wholly by an expression (`${{ matrix.runs.test }}`), not a file named with one in it.
_EXPRESSION_NAME = re.compile(r"\$\{\{[^{}]*\}\}")
# `$NAME` and `${NAME}`: the variables a command's words name.
_REFERENCE = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")
# Variables the shell sets itself: the script's own name, the last argument, the shell's path.
_SHELL_SET = frozenset({"0", "_", "BASH", "SHELL"})


# A word that sets a variable (`tag=${1:?usage: $0 <tag>}`), left whole by the split: it runs no program.
_ASSIGNMENT_WORD = re.compile(r"[A-Za-z_]\w*=")


# Where a CI service checks the project out, written as a variable.
_WORKSPACES = frozenset({"$GITHUB_WORKSPACE", "${GITHUB_WORKSPACE}", "$CI_PROJECT_DIR", "${CI_PROJECT_DIR}"})


def _changed(directory: str | None, argv: tuple[str, ...], *, contained: bool = False) -> str | None:
    """The directory the commands after `argv` run in: `cd` changes it for the rest of the script. A directory a
    variable names (`cd $BUILD_DIR`) is kept as written: it is not known, but most often the project's own build tree.
    One elsewhere (`cd /tmp`, `cd $HOME`, `cd -`, `..` that leaves the project) is outside the project, but in a
    container (`contained`), where an absolute one is the container's (see `IN_CONTAINER`)."""
    if argv[:1] != ("cd",) or len(argv) != 2:
        return directory
    target = argv[1].rstrip("/")
    if (contained or (directory or "").startswith(IN_CONTAINER)) and target.startswith("/"):
        return f"{IN_CONTAINER}{posixpath.normpath(target)}"
    if target in _WORKSPACES or target.split("/", 1)[0] in _WORKSPACES:
        target = target.split("/", 1)[1] if "/" in target else "."
        return posixpath.normpath(target)
    if target.startswith(("$HOME", "${HOME}", "/", "~", "-")):
        return OUTSIDE
    if target.startswith("$"):
        return target
    return posixpath.normpath(joined(directory, target))


# The directory of a command that runs outside the project (`cd /tmp`, `cd $HOME`).
OUTSIDE = "/"
# The variable that says a command runs in a container, and its engine (as podman sets it, `container=podman`): a
# container launcher (`docker run`) sets it for the command it runs. That command runs where the launcher does, as if
# the project were mounted there, but a directory it moves to by an absolute path (pi-hole's `cd /etc/.pihole/test`) is
# the container's (`IN_CONTAINER`, `$(container)/etc/.pihole/test`): what the container holds there is not known, and
# may be the project (copied into its image, or mounted), so it is a directory a variable names, whose runs cover the
# whole project, heuristically.
CONTAINER = "container"
IN_CONTAINER = "$(container)"


def requirements(condition: Condition) -> str:
    """What `condition` requires that no build dimension settles, as written (`$(X) == true`): nothing when it holds in
    some build without a requirement; the ways it may hold, joined, else."""
    ways = disjuncts(condition)
    if any(way.unconditional for way in ways):
        return ""
    return " or ".join(" and ".join(sorted(way.requires)) for way in ways)


def _joined(*requirements: str) -> str:
    return " and ".join(found for found in requirements if found)


def required(facts: Iterable[Fact], requires: str) -> Iterator[Fact]:
    """`facts`, each command and action step requiring `requires` too (see `Command.requires`)."""
    for fact in facts:
        yield (
            replace(fact, requires=_joined(fact.requires, requires))
            if isinstance(fact, (Command, ActionStep))
            else fact
        )


def _children(
    command: Command, expansion: Script | Invocation | Launched | Unknown, requires: str = ""
) -> Iterator[Fact]:
    via = (*command.via, command.origin)
    if isinstance(expansion, Unknown):
        yield expansion
    elif isinstance(expansion, (Invocation, Launched)):
        found = expansion if isinstance(expansion, Invocation) else command
        yield Command(
            origin=found.origin,
            job=command.job,
            argv=expansion.argv,
            line=found.line,
            env={**command.env, **expansion.env} if isinstance(expansion, Launched) else command.env,
            directory=command.directory,
            condition=command.condition,
            requires=requires,
            advisory=command.advisory,
            via=via,
            fed=expansion.fed if isinstance(expansion, Launched) else None,
            excluded=(selected := _selected(command, expansion))[0],
            included=selected[1],
        )
    else:
        yield from _script_children(command, expansion, via, requires)


def _script_children(command: Command, script: Script, via: tuple[Origin, ...], requires: str) -> Iterator[Fact]:
    commands = script_facts(
        script.text,
        job=command.job,
        origin=script.origin,
        env=command.env,
        directory=script.directory or command.directory,
        condition=command.condition,
        opaque=script.opaque,
        via=via,
        whole=script.whole,
        shell=script.shell,
        dialect=script.dialect,
        arguments=script.arguments,
    )
    excluded, included = _selected(command, script)
    commands = (
        replace(fact, excluded=excluded, included=included) if isinstance(fact, Command) else fact for fact in commands
    )
    yield from required(advised(commands, command.advisory or script.advisory), requires)


def _selected(command: Command, expansion: Script | Invocation | Launched) -> tuple[Selection, Selection]:
    """The files the commands `command` runs keep from them and are given alone: its own, and the expansion's (a
    pre-commit hook's `exclude:` and `files:`). Files given alone replace those given before, as a hook's files on the
    command line do."""
    if isinstance(expansion, Launched):
        return command.excluded, command.included
    return (*command.excluded, *expansion.excluded), expansion.included or command.included


def inside(context: Context, directory: str | None) -> bool:
    """Whether `directory` is one of the project's own (a command elsewhere runs another checkout or a generated build
    tree, whose definitions are not the project's)."""
    if directory in (None, "", "."):
        return True
    if directory.startswith(("/", "..", "$")):
        return False
    return (context.project.root / directory).is_dir()


def expand_command(
    command: Command,
    context: Context,
    expanders: Iterable[CommandExpander],
    where: Condition = ALWAYS,
    required: str | None = None,
) -> Iterator[Fact]:
    """What `command`, run in the builds `where` names, runs in turn, through every expander that recognises it, depth
    first, each command requiring what CI's command `required` and what the builds it is followed in require (a
    makefile's conditional). A command run outside the project's own directories is expanded only by the expanders
    that read none of its files (`CommandExpander.anywhere`)."""
    here = inside(context, command.directory)
    required = command.requires if required is None else required
    expanders = tuple(expanders)
    for expander in (found for found in expanders if here or found.anywhere):
        try:
            expansions = list(expander.expand(command, context) or ())
        except ShellSyntaxError as error:
            reason = f"what it runs does not split into words: {error}"
            yield Unknown(origin=command.origin, subject=f"the command {command.line!r}", reason=reason)
            continue
        for expansion, held in _followed(command, expansions, where):
            for child in _children(command, expansion, _joined(required, requirements(held))):
                yield child
                if isinstance(child, Command):
                    yield from expand_command(child, context, expanders, held, required)


def _followed(
    command: Command, expansions: list[Expansion], where: Condition
) -> Iterator[tuple[Script | Invocation | Launched | Unknown, Condition]]:
    """The expansions to follow, each with the builds it is followed in: none, when one is a definition that runs
    itself (which is followed once); and neither one that holds in none of the builds `where` names, nor a launcher's
    command that is no shorter than its own (so launching ends)."""
    held = [
        (found.expansion, both(where, found.when)) if isinstance(found, Only) else (found, where)
        for found in expansions
    ]
    chain = (*command.via, command.origin)
    definitions = (found for found, _ in held if isinstance(found, (Script, Invocation)))
    if any(found.origin in chain for found in definitions if not (isinstance(found, Script) and found.inline)):
        return
    for found, when in held:
        if when and (not isinstance(found, Launched) or len(found.argv) < len(command.argv)):
            yield found, when


def _platform(job: CiJob) -> Condition:
    """The builds a job runs: those on its runner's platform, or any, when that is not known."""
    return only("platforms", [job.os]) if job.os in DIMENSIONS["platforms"] else ALWAYS


def expanded(
    facts: Iterable[Fact], context: Context, expanders: Iterable[CommandExpander], actions: Iterable[Action] = ()
) -> Iterator[Fact]:
    """`facts`, each command followed by what it runs in turn, and each action step by the commands it runs (and what
    they run), in the builds of the job that runs it; each placed where the YAML file it was read from has it."""
    placed = Placed(lambda path: context.project.read_text(path) if context.project.exists(path) else None)
    yield from map(placed.fact, _expanded(facts, context, tuple(expanders), tuple(actions)))


def _expanded(
    facts: Iterable[Fact], context: Context, expanders: tuple[CommandExpander, ...], actions: tuple[Action, ...]
) -> Iterator[Fact]:
    platforms: dict[str, Condition] = {}
    working: set[str] = set()  # the jobs that run a command
    unread: list[ActionStep] = []  # the steps whose action the validator does not know
    for fact in facts:
        yield fact
        if isinstance(fact, CiJob):
            platforms[fact.id] = _platform(fact)
        elif isinstance(fact, Command):
            working.add(fact.job)
            yield from expand_command(fact, context, expanders, platforms.get(fact.job, ALWAYS))
        elif isinstance(fact, ActionStep):
            unread += [fact] if not known_action(fact.uses) else []
            for found in action_commands(fact, actions):
                yield found
                if isinstance(found, Command):
                    working.add(fact.job)
                    yield from expand_command(found, context, expanders, platforms.get(fact.job, ALWAYS))
    from project_validator.hosting import offline

    if not (context.options.fetch_remote and not offline(context.options.offline)):  # else read where it is used
        yield from (_unread_action(step) for step in unread if step.job not in working)


def _unread_action(step: ActionStep) -> Unknown:
    """A job that runs no command, whose work is an action of another repository the validator does not know
    (upstream #273): it may run any tool, so what it runs is unknown until --fetch-remote reads it. The reason says
    what the project can do (upstream #478); an action the validator should know is listed in its own tables, which
    `policy/inert_actions.toml` says how to add to."""
    reason = "run with `--fetch-remote` to read its action.yml, or run the tool it runs in a plain `run:` step"
    return Unknown(origin=step.origin, subject=f"the action {step.uses}", reason=reason, hides="commands")


# Actions of other repositories, by what `uses:` names: `owner/repo[/path]@ref`.
_ELSEWHERE = re.compile(r"^[\w.-]+/[\w.-]+(?:/[^@]*)?@\S+$")


@component_cache
def _setup_actions() -> tuple[re.Pattern[str], ...]:
    """How the toolchains' setup actions are told (`dtolnay/rust-toolchain`, `julia-actions/setup-julia`)."""
    from project_validator.ecosystems import registered  # the profiles define actions with this module

    patterns: list[re.Pattern[str]] = []
    for ecosystem in registered():
        if ecosystem.ci_usage is not None:
            patterns.append(ecosystem.ci_usage)
        if (toolchain := ecosystem.toolchain) is not None:
            patterns += toolchain.versions
            if toolchain.usage is not None:
                patterns.append(toolchain.usage)
            patterns += [re.compile(re.escape(repository), re.IGNORECASE) for repository, _ in toolchain.steps]
    return tuple(patterns)


def known_action(uses: str) -> bool:
    """Whether the validator knows what the action `uses` names does: one in this repository or a Docker image (read
    as they are), one it models (what it runs), one known to run none of the project's code (GitHub's own, and the
    curated list in `project_validator/policy/inert_actions.toml`), or a toolchain's setup action."""
    if not _ELSEWHERE.match(uses):
        return True
    from project_validator.ci.inert_actions import inert  # the ci package reads the profiles, which import this module

    repository = uses.partition("@")[0].lower()
    if inert(repository):
        return True
    names = (action.name.lower() for action in known_actions())
    if any(repository == name or repository.startswith(f"{name}/") for name in names):
        return True
    return any(found.search(f"uses: {uses}") for found in _setup_actions())


def from_hook(command: Command) -> bool:
    """Whether `command` runs as a pre-commit hook (one a pre-commit configuration or a `devenv.nix` defines), which
    fails when it changes a file."""
    return any(_defines_hook(origin) for origin in (*command.via, command.origin))


def _defines_hook(origin: Origin) -> bool:
    name = PurePosixPath(origin.path).name
    return name in PRE_COMMIT_CONFIGURATION or (name == DEVENV and bool(origin.at) and origin.at[0] in DEVENV_HOOKS)


def known_expanders() -> tuple[CommandExpander, ...]:
    """Every command expander defined by a module of the shared build systems, the shared tools or a profile."""
    return known(CommandExpander)


def known_actions() -> tuple[Action, ...]:
    """Every action defined by a module of the shared build systems, the shared tools or a profile."""
    return known(Action)


_ASSIGNMENT = re.compile(r"([A-Za-z_]\w*)=(.*)", re.DOTALL)


def launcher(
    name: str, prefixes: Iterable[tuple[str, ...]], with_values: frozenset[str] = frozenset(), positionals: int = 0
) -> CommandExpander:
    """An expander of the launchers whose commands start with one of `prefixes` (`("bundle", "exec")`): each runs the
    command its first positional argument starts, with the variables assigned before it (`env CC=clang make`).
    `with_values` are the launcher's options that take a value; `positionals` are the launcher's own positional
    arguments before the command (the duration of `timeout 5m make`).
    """
    starts = tuple(prefixes)

    def expand(command: Command, _: Context) -> list[Expansion] | None:
        argv = resolved(command)
        prefix = starts_with(argv, *starts)
        if prefix is None or len(argv) == len(prefix):
            return None
        return _launched(argv[len(prefix) :], with_values, positionals)

    return CommandExpander(name=name, expand=expand, anywhere=True)


def _launched(words: tuple[str, ...], with_values: frozenset[str], positionals: int) -> list[Expansion]:
    rest, env = iter(words), {}
    for word in rest:
        if (assignment := _ASSIGNMENT.fullmatch(word)) is not None:
            env[assignment[1]] = assignment[2]
        elif word == "--" or not word.startswith("-"):
            if positionals and word != "--":
                positionals -= 1
                continue
            launched = (*(() if word == "--" else (word,)), *rest)
            return [Launched(argv=launched, env=env)] if launched else []
        elif word in with_values:
            next(rest, None)
    return []


def found_at(context: Context, directory: str | None, names: Iterable[str]) -> str | None:
    """The first of `names` that exists in `directory`, relative to the project root."""
    return next((path for name in names if context.project.exists(path := joined(directory, name))), None)


def joined(directory: str | None, path: str) -> str:
    """`path` in `directory`, relative to the project root (`./tsconfig.json` is `tsconfig.json`)."""
    while path.startswith("./"):
        path = path[2:]
    if directory in (None, "", "."):
        return path
    return f"{directory.strip('/').removeprefix('./')}/{path}"


__all__ = [
    "CONTAINER",
    "IN_CONTAINER",
    "Action",
    "CommandExpander",
    "Expansion",
    "Invocation",
    "Launched",
    "Only",
    "Script",
    "Selected",
    "UnreadableInput",
    "action_commands",
    "action_repository",
    "advised",
    "expand_command",
    "expanded",
    "found_at",
    "from_hook",
    "joined",
    "known_actions",
    "known_expanders",
    "launcher",
    "required",
    "script_facts",
]
