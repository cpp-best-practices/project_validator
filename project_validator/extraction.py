"""Builds the fact database: the extractors, each in the order its facts are needed by the next.

1. Structure: source files, languages and formats, build files, units (`facts.structure`).
2. Data files parsed (`facts.wellformed`); schemas read for what they declare (`facts.declaration`).
3. Repository: untracked files and committed build outputs of the project's languages (`facts.repository`).
4. Test files (`facts.testing`); with `--build`, what build probes find.
5. CI files, jobs, and the commands and steps they run, expanded (`ci`, `facts.expansion`).
6. What each job builds with and on (`ci.job_facts`).
7. Configuration settings (`facts.settings`); then other languages' tests of native modules the project builds.
8. Tool runs and what each provides (`facts.tools`).
9. Unless offline, the source-control host: branch protection, security features (`hosting`), metadata, activity,
   alerts, releases, default-branch CI (`host_details`).
10. With --ask-services and online, outside services: Scorecard, published package versions (`services`).

Plugins add components to a stage but never change the order. Each stage asks its module for components
(`tools.known_tools()`), so tests can substitute them.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sized
from typing import TYPE_CHECKING

from project_validator import ci, host_details, hosting, services
from project_validator.core import ExtractionError, Progress
from project_validator.facts import (
    Facts,
    declaration,
    expansion,
    history,
    outputs,
    repository,
    settings,
    structure,
    testing,
    tools,
    wellformed,
)
from project_validator.facts.suppressions import suppressions

if TYPE_CHECKING:
    from project_validator.core import Context, Project


def _stage[T](context: Context, name: str, compute: Callable[[], T], before: Facts | None = None) -> T:
    """Run a stage, notifying observers of start and end (time, new facts beyond `before`).

    An extractor that raises makes the whole extraction an `ExtractionError` naming the stage.
    """
    context.notify(Progress(kind="stage", name=name, done=False))
    started = time.perf_counter()
    try:
        found = compute()
    except ExtractionError:
        raise
    except Exception as error:
        raise ExtractionError(name, error) from error
    count = len(found.all) if isinstance(found, Facts) else len(found) if isinstance(found, Sized) else 0
    count -= len(before.all) if before is not None else 0
    seconds = time.perf_counter() - started
    context.notify(Progress(kind="stage", name=name, done=True, seconds=seconds, found=count))
    return found


def _data_facts(project: Project, found: Facts) -> Facts:
    """The parsed data files and what the schemas declare."""
    found = found + wellformed.data_file_facts(project, found, wellformed.known_parsers())
    return found + declaration.declaration_facts(project, found, declaration.known_declarers())


def _project_facts(context: Context) -> Facts:
    """The stages that read the project's own files: structure, data, repository, history, tests, build probes."""
    project = context.project
    found = _stage(context, "the project's structure", lambda: Facts(structure.structure_facts(project)))
    found = _stage(context, "the data files", lambda: _data_facts(project, found), before=found)
    # Only build outputs of the project's languages and formats (a documentation site's) can be committed by it.
    names = structure.project_languages(found) | structure.project_formats(found)
    built = (out for out in outputs.known_build_outputs() if out.languages & names)
    found = _stage(context, "the repository", lambda: found + repository.repository_facts(project, built), before=found)
    found = _stage(context, "the history", lambda: found + history.history_facts(project), before=found)
    found = _stage(
        context,
        "the test files",
        lambda: found + testing.test_file_facts(project, found, testing.known_test_files()),
        before=found,
    )
    if context.options.build:
        probed = (fact for probe in testing.known_probes() for fact in probe.run(project, context.options))
        found = _stage(context, "the build probes", lambda: found + probed, before=found)
    return found


def extract_facts(context: Context) -> Facts:
    """Every fact about the project, by the stages above; raises `ExtractionError` when a stage fails."""
    project = context.project
    found = _project_facts(context)
    fetches = context.options.fetch_remote and not hosting.offline(context.options.offline)
    jobs = _stage(
        context, "the CI configuration", lambda: ci.ci_facts(project, context.live_ci_files, fetch_remote=fetches)
    )
    expanders, actions = expansion.known_expanders(), expansion.known_actions()
    found = _stage(
        context, "the CI commands", lambda: found + expansion.expanded(jobs, context, expanders, actions), before=found
    )
    found = _stage(context, "the CI jobs", lambda: found + ci.job_facts(found, project), before=found)
    found = _stage(context, "the units CI tests", lambda: structure.ci_test_units(project, found), before=found)
    found = _configured(context, found)
    # Only tools of the project's languages and formats: another language's tool answers no question and would only
    # grow the facts.
    names = structure.project_languages(found) | structure.project_formats(found)
    used = tuple(tool for tool in tools.known_tools() if tool.languages & names)
    found = _stage(context, "the tests CI selects", lambda: found + testing.unselected(project, found), before=found)
    found = _stage(context, "the tool runs", lambda: found + tools.tool_runs(found, used), before=found)
    found = _stage(context, "what the tools turn off", lambda: found + suppressions(project, found), before=found)
    return _online_facts(context, found)


def _configured(context: Context, found: Facts) -> Facts:
    """Configuration settings, then tests importing the native modules they build (one stage: settings name them)."""
    readers, binders = settings.known_settings_readers(), testing.known_binders()

    def read() -> Facts:
        configured = found + settings.settings_facts(context, readers, found)
        return configured + testing.native_module_tests(context.project, configured, binders)

    return _stage(context, "the settings", read, before=found)


def _online_facts(context: Context, found: Facts) -> Facts:
    """Online facts: the source-control host unless offline; outside services only when asked."""
    options, url = context.options, context.project.origin_url()
    asked = hosting.host_facts(url, requested_offline=options.offline, details=host_details.DETAILS)
    found = _stage(context, "the source-control host", lambda: found + asked, before=found)
    said = services.service_facts(url, found, ask=options.ask_services, requested_offline=options.offline)
    return _stage(context, "the outside services", lambda: found + said, before=found)


__all__ = ["extract_facts"]
