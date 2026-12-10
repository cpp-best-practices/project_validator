"""Files with a published schema (dependabot.yml, issue forms): CI validates each (ground-truth rule 12)."""

from __future__ import annotations

import unittest

from project_validator.core import Status
from project_validator.policy.published_schemas import published
from tests.support import github_job, make_context, temp_project

DEPENDABOT = {".github/dependabot.yml": "version: 2\nupdates: []\n"}
FORM = {".github/ISSUE_TEMPLATE/bug.yml": "name: Bug\ndescription: A bug\nbody: []\n"}


def _status(files: dict[str, str]) -> tuple[Status, str]:
    with temp_project(files) as root:
        found = published(make_context(root))
    assert found is not None  # noqa: S101 - every case here has a file with a published schema
    return found.result.status, found.result.message


class PublishedSchemaTests(unittest.TestCase):
    def test_a_file_no_ci_step_validates_fails(self) -> None:
        self.assertEqual(_status(DEPENDABOT)[0], Status.FAIL)

    def test_check_jsonschema_naming_the_file_validates_it(self) -> None:
        line = "check-jsonschema --builtin-schema vendor.dependabot .github/dependabot.yml"
        self.assertEqual(_status({**DEPENDABOT, **github_job("ubuntu-latest", line)})[0], Status.PASS)

    def test_a_glob_matching_the_file_validates_it(self) -> None:
        line = "check-jsonschema --builtin-schema vendor.github-issue-forms .github/ISSUE_TEMPLATE/*.yml"
        status, message = _status({**FORM, **github_job("ubuntu-latest", line)})
        self.assertEqual((status, message), (Status.PASS, "CI validates all 1 file(s) with a published schema"))
