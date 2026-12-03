"""CircleCI: `.circleci/config.yml` read as the jobs its workflows run and the commands of their steps (upstream #223).

A workflow's job entry runs a job of `jobs:` once, or once per combination of its `matrix: parameters:` (named
`job-value-...`), with its parameters: the job's defaults under the entry's own and the combination's; a config with
no workflows runs each job once. `<< parameters.x >>` and `<< pipeline.parameters.x >>` are replaced by their values.
The runner is the job's `docker` images (the first runs the steps; the others are its services), `machine` or
`macos` executor, or the named executor of `executors:` it uses. A `run` step runs in `/bin/bash -eo pipefail` (in
PowerShell on Windows) unless it names a `shell`; a step that runs in the `background` cannot fail the job. A command
of `commands:` is expanded with its parameters (a `steps` step runs the steps a parameter is given), `when` and
`unless` steps run the steps they hold unless their condition is known to say otherwise, and the built-in steps
(`checkout`, the caches, the workspace, the artifacts) run nothing of the project's.

An orb's executors, commands and jobs are read as if the config defined them, under the orb's alias
(`python/default`), from the orb's definition: written inline in the config, or, for an orb of the registry, as
`policy/circleci_orbs.toml` holds it (upstream #478, #486, #489). What they run is placed at the step or the workflow
entry that uses them. A part of an orb that neither holds is not read: it is unknown.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace

from project_validator import policy_tables
from project_validator.ci import CiProvider, Load, strings
from project_validator.facts import CiJob, Fact, Origin, Unknown
from project_validator.facts.exit_status import STRICT, Shell, shell_of
from project_validator.facts.expansion import advised, script_facts
from project_validator.facts.shell import CMD, POSIX, POWERSHELL, Dialect
from project_validator.facts.updates import CIRCLECI_ORBS, Reused
from project_validator.platforms import detect_operating_systems
from project_validator.text import pattern

type _Path = tuple[str | int, ...]

_BUILT_IN_STEPS = frozenset(
    {"checkout", "setup_remote_docker", "save_cache", "restore_cache", "store_artifacts", "store_test_results"}
    | {"persist_to_workspace", "attach_workspace", "add_ssh_keys"}
)
# The keys of a workflow's job entry that are not the job's parameters.
_ENTRY_KEYS = frozenset(
    {"name", "requires", "context", "filters", "matrix", "type", "pre-steps", "post-steps", "serial-group"}
)
_PARAMETER = re.compile(r"<<\s*(pipeline\.)?parameters\.([\w-]+)\s*>>")
# The orbs of the registry the validator knows, by `namespace/orb`.
_KNOWN_ORBS: Mapping[str, object] = policy_tables.load("circleci_orbs")["orbs"]
# The kinds of part an orb defines, each used under the orb's alias.
_ORB_PARTS = ("commands", "executors", "jobs")


def _text(value: object) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _defaults(definition: Mapping[str, object]) -> dict[str, object]:
    declared = definition.get("parameters")
    if not isinstance(declared, Mapping):
        return {}
    return {
        str(name): spec["default"] for name, spec in declared.items() if isinstance(spec, Mapping) and "default" in spec
    }


@dataclass(frozen=True, slots=True)
class _Scope:
    """What a definition's `<< ... >>` references name: its parameters and the pipeline's. A reference that is the
    whole of a value is the parameter's steps (or other list or mapping) where it has some; any other is its text."""

    parameters: Mapping[str, object]
    pipeline: Mapping[str, object]

    def substituted(self, value: object) -> object:
        if isinstance(value, str):
            whole = _PARAMETER.fullmatch(value.strip())
            found = self._found(whole) if whole else None
            return found if isinstance(found, list | Mapping) else _PARAMETER.sub(self._value, value)
        if isinstance(value, list):
            return [self.substituted(item) for item in value]
        if isinstance(value, Mapping):
            return {key: self.substituted(item) for key, item in value.items()}
        return value

    def _found(self, match: re.Match[str]) -> object:
        values = self.pipeline if match[1] else self.parameters
        return values.get(match[2], match[0])

    def _value(self, match: re.Match[str]) -> str:
        return _text(self._found(match))


@dataclass(frozen=True, slots=True, kw_only=True)
class _Config:
    path: str
    jobs: Mapping[str, object]
    commands: Mapping[str, object]
    executors: Mapping[str, object]
    orbs: frozenset[str]
    pipeline: Mapping[str, object]


@dataclass(frozen=True, slots=True, kw_only=True)
class _Runner:
    os: str
    image: str | None = None
    services: tuple[str, ...] = ()
    env: Mapping[str, str] | None = None


def _images(docker: object) -> list[str]:
    entries = docker if isinstance(docker, list) else []
    return [str(entry["image"]) for entry in entries if isinstance(entry, Mapping) and "image" in entry]


def _executor(job: Mapping[str, object], config: _Config) -> Mapping[str, object] | None:
    """The executor's keys a job runs on: its own, or those of the named executor it uses; None for an orb's."""
    if not any(key in job for key in ("docker", "machine", "macos")) and "executor" in job:
        named = job["executor"]
        name = named.get("name") if isinstance(named, Mapping) else named
        found = config.executors.get(str(name))
        if not isinstance(found, Mapping):
            return None
        given = {key: value for key, value in _mapping(named).items() if key != "name"}
        resolved = _Scope({**_defaults(found), **given}, config.pipeline).substituted(found)
        return resolved if isinstance(resolved, Mapping) else None
    return job


def _runner(job: Mapping[str, object], config: _Config) -> _Runner:
    executor = _executor(job, config)
    if executor is None:
        return _Runner(os="unknown")
    env = strings(executor.get("environment"))
    if (images := _images(executor.get("docker"))) and "docker" in executor:
        return _Runner(os="linux", image=images[0], services=tuple(images[1:]), env=env)
    if "macos" in executor:
        return _Runner(os="macos", env=env)
    machine = executor.get("machine")
    if machine:
        named = f"{machine.get('image', '') if isinstance(machine, Mapping) else ''} {job.get('resource_class', '')}"
        return _Runner(os="windows" if "windows" in detect_operating_systems(named) else "linux", env=env)
    return _Runner(os="unknown", env=env)


@dataclass(frozen=True, slots=True, kw_only=True)
class _Run:
    """One run of a job: its facts go under `identity`, it is shown as `shown`, with its matrix combination."""

    identity: str
    shown: str
    matrix: Mapping[str, str]


@dataclass(frozen=True, slots=True, kw_only=True)
class _Job:
    """One run of a job, whose steps' facts go under `identity`, and whether it runs on Windows."""

    identity: str
    windows: bool


def _orb(name: str, config: _Config) -> str | None:
    owner = name.partition("/")[0]
    return owner if "/" in name and owner in config.orbs else None


def _unknown_step(config: _Config, at: _Path, name: str) -> Unknown:
    orb = _orb(name, config)
    reason = f"it is a command of the orb {orb}, which is not read" if orb else "it is not defined"
    return Unknown(origin=Origin(path=config.path, at=at), subject=f"the step {name}", reason=reason, hides="commands")


def _dialect(shell: object, *, windows: bool) -> tuple[Dialect, Shell | None]:
    """How a run step's lines are read and the shell options they run with."""
    if isinstance(shell, str):
        program = shell.split()[0].lower() if shell.split() else ""
        if "powershell" in program or "pwsh" in program:
            return POWERSHELL, None
        if program.endswith(("cmd", "cmd.exe")):
            return CMD, None
        return POSIX, shell_of(shell)
    return (POWERSHELL, None) if windows else (POSIX, STRICT)


def _run_facts(config: _Config, job: _Job, at: _Path, run: object, env: Mapping[str, str]) -> Iterator[Fact]:
    step = run if isinstance(run, Mapping) else {"command": run}
    command = step.get("command")
    if not isinstance(command, str):
        return
    dialect, shell = _dialect(step.get("shell"), windows=job.windows)
    facts = script_facts(
        command,
        job=job.identity,
        origin=Origin(path=config.path, at=(*at, "run", "command") if isinstance(run, Mapping) else (*at, "run")),
        env={**env, **strings(step.get("environment"))},
        directory=str(step["working_directory"]) if isinstance(step.get("working_directory"), str) else None,
        dialect=dialect,
        shell=shell,
    )
    yield from advised(facts, "runs in the background" if step.get("background") is True else "")


def _pinned(facts: Iterator[Fact], at: _Path) -> Iterator[Fact]:
    """The facts of an orb's part, placed where the config uses it: the orb's definition is not the config's."""
    for fact in facts:
        yield replace(fact, origin=replace(fact.origin, at=at))


def _command_facts(
    config: _Config, job: _Job, at: _Path, name: str, given: object, env: Mapping[str, str], stack: tuple[str, ...]
) -> Iterator[Fact]:
    """The steps of the config's (or an orb's) command `name`, with its parameters (the defaults under those
    `given`)."""
    if name in stack:
        yield Unknown(origin=Origin(path=config.path, at=at), subject=f"the command {name}", reason="it runs itself")
        return
    definition = config.commands[name]
    if not isinstance(definition, Mapping):
        return
    parameters = {**_defaults(definition), **_mapping(given)}
    steps = _Scope(parameters, config.pipeline).substituted(definition.get("steps"))
    if _orb(name, config) is None:
        yield from _steps_facts(config, job, ("commands", name, "steps"), steps, env, (*stack, name))
    else:
        yield from _pinned(_steps_facts(config, job, at, steps, env, (*stack, name)), at)


def _step_facts(
    config: _Config, job: _Job, at: _Path, step: object, env: Mapping[str, str], stack: tuple[str, ...]
) -> Iterator[Fact]:
    if isinstance(step, str):
        name, value = step, None
    elif isinstance(step, Mapping) and len(step) == 1:
        name, value = str(next(iter(step))), next(iter(step.values()))
    else:
        return
    if name in ("run", "deploy"):
        yield from _run_facts(config, job, at, value, env)
    elif name in ("when", "unless") and isinstance(value, Mapping):
        if _runs(name, value):
            yield from _steps_facts(config, job, (*at, name, "steps"), value.get("steps"), env, stack)
    elif name == "steps":
        yield from _steps_facts(config, job, (*at, name), value, env, stack)
    elif name in config.commands:
        yield from _command_facts(config, job, at, name, value, env, stack)
    elif name not in _BUILT_IN_STEPS:
        yield _unknown_step(config, at, name)


def _runs(name: str, step: Mapping[str, object]) -> bool:
    """Whether a `when` (or `unless`) step runs its steps: unless its condition is known not to hold (to hold)."""
    if "condition" not in step:
        return True
    return _holds(step["condition"]) is not (name == "unless")


def _holds(condition: object) -> bool | None:
    """Whether a condition holds, once the parameters are in: a value (false, null, 0 and "" do not, nor a boolean
    parameter that is false), or `equal`, `and`, `or` or `not` of others; None when it names a value not known (a
    pipeline value) or matches a pattern."""
    if isinstance(condition, Mapping):
        return _operation(condition)
    if isinstance(condition, list):
        return None
    text = "" if condition is None else _text(condition)
    return None if "<<" in text else text not in ("", "false", "0")


def _operation(condition: Mapping[object, object]) -> bool | None:
    """An `equal`, `and`, `or` or `not` condition's value; None for another (`matches`)."""
    if len(condition) != 1:
        return None
    [(logic, operands)] = condition.items()
    operator = _OPERATORS.get(str(logic))
    return None if operator is None else operator(operands)


def _equal(operands: object) -> bool | None:
    texts = {_text(operand) for operand in _list(operands)}
    return None if any("<<" in text for text in texts) else len(texts) <= 1


def _negated(operand: object) -> bool | None:
    held = _holds(operand)
    return None if held is None else not held


def _all(operands: object) -> bool | None:
    held = {_holds(operand) for operand in _list(operands)}
    return False if False in held else None if None in held else True


def _any(operands: object) -> bool | None:
    held = {_holds(operand) for operand in _list(operands)}
    return True if True in held else None if None in held else False


_OPERATORS: Mapping[str, Callable[[object], bool | None]] = {"equal": _equal, "not": _negated, "and": _all, "or": _any}


def _steps_facts(
    config: _Config, job: _Job, at: _Path, steps: object, env: Mapping[str, str], stack: tuple[str, ...] = ()
) -> Iterator[Fact]:
    for index, step in enumerate(steps if isinstance(steps, list) else []):
        yield from _step_facts(config, job, (*at, index), step, env, stack)


def _job_facts(config: _Config, name: str, entry: Mapping[str, object], at: _Path, run: _Run) -> Iterator[Fact]:
    """The facts of a run of the config's (or an orb's) job `name`, written at `at`: an orb's are placed there."""
    if _orb(name, config) is None:
        yield from _run_facts_of_job(config, name, entry, ("jobs", name), run)
    else:
        yield from _pinned(_run_facts_of_job(config, name, entry, at, run), at)


def _run_facts_of_job(config: _Config, name: str, entry: Mapping[str, object], at: _Path, run: _Run) -> Iterator[Fact]:
    """The facts of a run of job `name`, defined at `at`: the parameters are its defaults under the workflow entry's
    own and the run's matrix combination."""
    identity, shown, matrix = run.identity, run.shown, run.matrix
    definition = config.jobs[name]
    if not isinstance(definition, Mapping):
        return
    own = {str(key): value for key, value in entry.items() if key not in _ENTRY_KEYS}
    resolved = _Scope({**_defaults(definition), **own, **matrix}, config.pipeline).substituted(definition)
    if not isinstance(resolved, Mapping):
        return
    runner = _runner(resolved, config)
    env = {**(runner.env or {}), **strings(resolved.get("environment"))}
    yield CiJob(
        origin=Origin(path=config.path, at=at),
        id=identity,
        provider=CIRCLECI.name,
        name=shown,
        os=runner.os,
        matrix=matrix,
        image=runner.image,
        services=runner.services,
        env=env,
    )
    job = _Job(identity=identity, windows=runner.os == "windows")
    steps = [*_list(entry.get("pre-steps")), *_list(resolved.get("steps")), *_list(entry.get("post-steps"))]
    yield from _steps_facts(config, job, (*at, "steps"), steps, env)


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _combinations(entry: Mapping[str, object]) -> list[dict[str, str]]:
    """The parameter values of each run of a workflow entry's `matrix`, without those it `exclude`s."""
    matrix = entry.get("matrix")
    parameters = matrix.get("parameters") if isinstance(matrix, Mapping) else None
    if not isinstance(parameters, Mapping):
        return [{}]
    names = [str(name) for name in parameters]
    values = [[_text(value) for value in _list(parameters[name]) or [parameters[name]]] for name in parameters]
    excluded = [strings(found) for found in _list(matrix.get("exclude"))] if isinstance(matrix, Mapping) else []
    found = (dict(zip(names, combination, strict=True)) for combination in itertools.product(*values))
    return [combination for combination in found if combination not in excluded]


def _entries(document: Mapping[str, object]) -> Iterator[tuple[str, str, Mapping[str, object], _Path]]:
    """Each job entry of each workflow: the workflow, the job it runs, its configuration, where it is written."""
    workflows = document.get("workflows")
    for workflow, definition in workflows.items() if isinstance(workflows, Mapping) else ():
        jobs = definition.get("jobs") if isinstance(definition, Mapping) else None
        for index, entry in enumerate(_list(jobs)):
            at: _Path = ("workflows", str(workflow), "jobs", index)
            if isinstance(entry, str):
                yield str(workflow), entry, {}, at
            elif isinstance(entry, Mapping) and len(entry) == 1:
                name, configuration = next(iter(entry.items()))
                yield str(workflow), str(name), configuration if isinstance(configuration, Mapping) else {}, at


def _workflow_facts(config: _Config, document: Mapping[str, object]) -> Iterator[Fact]:
    for workflow, name, entry, at in _entries(document):
        if name not in config.jobs:
            orb = _orb(name, config)
            reason = f"it is a job of the orb {orb}, which is not read" if orb else "it is not defined"
            yield Unknown(
                origin=Origin(path=config.path, at=at), subject=f"the job {name}", reason=reason, hides="jobs"
            )
            continue
        for combination in _combinations(entry):
            shown = str(entry.get("name") or "-".join((name, *combination.values())))
            run = _Run(identity=f"{config.path}:{workflow}:{shown}", shown=shown, matrix=combination)
            yield from _job_facts(config, name, entry, at, run)


def _mapping(value: object) -> Mapping[str, object]:
    return {str(key): item for key, item in value.items()} if isinstance(value, Mapping) else {}


def _orb_definition(orb: object) -> Mapping[str, object]:
    """An orb's definition: written inline, or that of the known orb its reference (`circleci/python@4.0.0`) names;
    empty for an orb the validator does not know."""
    if isinstance(orb, Mapping):
        return _mapping(orb)
    return _mapping(_KNOWN_ORBS.get(str(orb).partition("@")[0].lower()))


def _orb_parts(orbs: Mapping[str, object]) -> dict[str, dict[str, object]]:
    """Each kind of part the config's orbs define, by its name under the orb's alias (`python/install-packages`), each
    naming the orb's own parts under the alias too."""
    parts: dict[str, dict[str, object]] = {kind: {} for kind in _ORB_PARTS}
    for alias, orb in orbs.items():
        definition = _orb_definition(orb)
        own = {kind: _mapping(definition.get(kind)) for kind in _ORB_PARTS}
        for kind, named in own.items():
            parts[kind].update({f"{alias}/{name}": _qualified(part, alias, own) for name, part in named.items()})
    return parts


def _qualified(part: object, alias: str, own: Mapping[str, Mapping[str, object]]) -> object:
    """An orb's part (or a `when` step's body) with the orb's own executor and commands named under its alias, as the
    config names them: within the orb, they are named without it."""
    if not isinstance(part, Mapping):
        return part
    found = dict(part)
    if "executor" in found:
        found["executor"] = _qualified_name(found["executor"], alias, own["executors"])
    if isinstance(found.get("steps"), list):
        found["steps"] = [_qualified_step(step, alias, own) for step in found["steps"]]
    return found


def _qualified_name(named: object, alias: str, own: Mapping[str, object]) -> object:
    """A name (or an executor's `name:`) under the orb's alias, when it is one of the orb's `own` parts."""
    if isinstance(named, Mapping):
        return {**named, "name": _qualified_name(named.get("name"), alias, own)}
    return f"{alias}/{named}" if isinstance(named, str) and named in own else named


def _qualified_step(step: object, alias: str, own: Mapping[str, Mapping[str, object]]) -> object:
    if isinstance(step, str):
        return _qualified_name(step, alias, own["commands"])
    if not (isinstance(step, Mapping) and len(step) == 1):
        return step
    name, value = next(iter(step.items()))
    if name in ("when", "unless"):
        return {name: _qualified(value, alias, own)}
    return {_qualified_name(name, alias, own["commands"]): value}


def circleci_facts(path: str, document: object, _load: Load) -> Iterator[Fact]:
    """The jobs the config's workflows run (each job once, without workflows), with the commands of their steps."""
    if not isinstance(document, Mapping):
        return
    orbs = _mapping(document.get("orbs"))
    # An orb of the registry is reused at its version (`circleci/node@5.1`); one written inline is the config's own.
    for alias, orb in orbs.items():
        if isinstance(orb, str) and "@" in orb:
            yield Reused(origin=Origin(path=path, at=("orbs", str(alias))), kind=CIRCLECI_ORBS, reference=orb)
    parts = _orb_parts(orbs)
    config = _Config(
        path=path,
        jobs={**parts["jobs"], **_mapping(document.get("jobs"))},
        commands={**parts["commands"], **_mapping(document.get("commands"))},
        executors={**parts["executors"], **_mapping(document.get("executors"))},
        orbs=frozenset(orbs),
        pipeline=_defaults(document),
    )
    if isinstance(document.get("workflows"), Mapping):
        yield from _workflow_facts(config, document)
        return
    for name in _mapping(document.get("jobs")):
        yield from _job_facts(config, name, {}, ("jobs", name), _Run(identity=f"{path}:{name}", shown=name, matrix={}))


CIRCLECI = CiProvider(
    name="CircleCI",
    files=(".circleci/config.yml",),
    linters=(pattern("circleci config validate", r"\bcircleci\s+config\s+validate\b"),),
    lint_hint="CircleCI: run circleci config validate in CI",
    badges=(
        pattern(
            "CircleCI", r"circleci\.com/(?:gh|bb)/\S+\.svg|dl\.circleci\.com/status-badge/|img\.shields\.io/circleci/"
        ),
    ),
    facts=circleci_facts,
)
