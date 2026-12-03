from __future__ import annotations

from pathlib import PurePosixPath

from project_validator import policy_tables
from project_validator.ci import CiFile
from project_validator.ci.local_checks import entry_command
from project_validator.core import Context, Detail, Result, check
from project_validator.facts import ActionStep, Command, Unknown

_PLACEHOLDER = policy_tables.load("placeholders")["ci"]
# The steps that build, test and check nothing: CI of only these is a placeholder (upstream #480).
_DO_NOTHING = policy_tables.load("inert_commands")["programs_that_do_nothing"]
NOTHING = frozenset(_DO_NOTHING) | frozenset(_PLACEHOLDER["actions"])
ADD_CI = "add a CI configuration that builds the project and runs its tests and checks on every change"


def _steps(context: Context, live: tuple[CiFile, ...]) -> list[str] | None:
    """What the live CI runs, each step by its program (`echo`) or action (`actions/checkout`); None when what it runs
    is not all read (a script not split, an action of another repository not read), which may be any work."""
    paths = {ci_file.path for ci_file in live}
    facts = context.facts
    if any(found.origin.path in paths and found.hides in ("jobs", "commands") for found in facts.of(Unknown)):
        return None
    commands = [
        PurePosixPath(command.argv[0]).name
        for command in facts.of(Command)
        if command.argv and (command.via[0] if command.via else command.origin).path in paths
    ]
    return commands + [
        step.uses.partition("@")[0].lower() for step in facts.of(ActionStep) if step.origin.path in paths
    ]


@check(name="ci-present", description="The project has continuous integration configured", ci_only=True)
def ci_present(context: Context) -> Result:
    if context.local_pipeline:
        commands = ", ".join(entry_command(ci_file.path) for ci_file in context.ci_files)
        return Result.warned(
            f"no CI configuration; the local checks ({commands}) are read as the pipeline, so the project is judged "
            "at an entry level",
            "run the same checks in CI (GitHub Actions, GitLab CI, ...) on every change",
        )
    if not context.ci_files:
        # A provider with no configuration file (OCaml-CI) is not looked for.
        searched = ", ".join(provider.name for provider in context.providers if provider.files or provider.directories)
        return Result.failed(f"no CI configuration found (looked for {searched})", ADD_CI)
    live = context.live_ci_files
    if not live:  # a CI that no longer runs is no CI; ci-current says why each is defunct
        defunct = "; ".join(f"{found.provider} ({', '.join(found.paths)})" for found in context.ci_currency.defunct)
        return Result.failed(f"only defunct CI configuration found: {defunct}; see ci-current", ADD_CI)
    providers = ", ".join(dict.fromkeys(ci_file.provider.name for ci_file in live))
    paths = (Detail.whole(ci_file.path) for ci_file in live)
    steps = _steps(context, live)
    if steps is not None and NOTHING.issuperset(steps):
        only = f", only {', '.join(sorted(set(steps)))}" if steps else ""
        return Result.failed(
            f"the CI ({providers}) runs no build, test or check step{only}: a placeholder is no CI", *paths
        )
    return Result.passed(f"CI configuration found for {providers}", *paths)
