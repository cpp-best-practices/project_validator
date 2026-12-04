"""Context shown about a project without judging it (upstream #412): the "About the project" section and `about` in
the JSON. Nothing here affects a result or the score.

Each group is a function of the facts yielding `Detail`s. All but the last two read only the checkout; `host` and
`outside_services` show what was asked online (host details unless offline, services only with --ask-services).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from project_validator.about.ci import ci_shape, tools
from project_validator.about.dependencies import dependencies
from project_validator.about.detail import Detail
from project_validator.about.documents import documents
from project_validator.about.history import history
from project_validator.about.host import host
from project_validator.about.inline import inline_comments
from project_validator.about.licences import licences
from project_validator.about.publishing import publishing
from project_validator.about.services import outside_services
from project_validator.about.size import size
from project_validator.about.versions import versions
from project_validator.facts import Facts

# The groups, in the order shown.
GROUPS: tuple[Callable[[Facts], Iterable[Detail]], ...] = (
    versions,
    size,
    dependencies,
    licences,
    history,
    tools,
    inline_comments,
    ci_shape,
    publishing,
    documents,
    host,
    outside_services,
)


def about(facts: Facts) -> tuple[Detail, ...]:
    """Everything shown about the project, group by group."""
    return tuple(detail for group in GROUPS for detail in group(facts))


__all__ = ["GROUPS", "Detail", "about"]
