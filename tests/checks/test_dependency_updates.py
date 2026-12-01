from __future__ import annotations

import unittest

from project_validator.checks.dependency_updates import dependency_updates
from project_validator.core import Result, Status
from tests.support import (
    BARE_PROJECT,
    GITHUB_WORKFLOW,
    PROJECT_LAYOUTS,
    WELL_CONFIGURED,
    github_action,
    run_in_every_layout,
)

DEPENDABOT = (
    'version: 2\nupdates:\n  - package-ecosystem: "github-actions"\n    directory: "/"\n'
    '    schedule:\n      interval: "weekly"\n'
)


class DependencyUpdatesTests(unittest.TestCase):
    def _run(self, files: dict[str, str]) -> Result:
        return run_in_every_layout(self, dependency_updates, files, PROJECT_LAYOUTS)

    def test_applies_to_every_language(self) -> None:
        self.assertEqual(dependency_updates.languages, frozenset())

    def test_warns_without_update_configuration(self) -> None:
        result = self._run(BARE_PROJECT)
        self.assertEqual(result.status, Status.WARN)
        self.assertIn("no automated dependency updates", result.message)

    def test_passes_with_the_well_configured_fixture(self) -> None:
        result = self._run(WELL_CONFIGURED)
        self.assertEqual(result.status, Status.PASS)
        self.assertEqual(result.message, "automated dependency updates are configured with Dependabot")
        self.assertEqual(result.details, (".github/dependabot.yml",))

    def test_passes_with_any_dependabot_or_renovate_configuration(self) -> None:
        tools = {
            ".github/dependabot.yml": "Dependabot",
            ".github/dependabot.yaml": "Dependabot",
            "renovate.json": "Renovate",
            "renovate.json5": "Renovate",
            ".github/renovate.json": "Renovate",
            ".renovaterc": "Renovate",
            ".renovaterc.json": "Renovate",
        }
        for path, tool in tools.items():
            with self.subTest(path=path):
                result = self._run({path: DEPENDABOT if tool == "Dependabot" else "{}\n"})
                self.assertEqual(result.status, Status.PASS)
                self.assertEqual(result.message, f"automated dependency updates are configured with {tool}")
                self.assertEqual(result.details, (path,))

    def test_a_dependabot_file_that_updates_nothing_is_no_configuration(self) -> None:
        """`updates: []` updates nothing (upstream #480: clip, underscore and click earned the check with it)."""
        for text in ("version: 2\nupdates: []\n", "version: 2\n", "{}\n"):
            with self.subTest(text=text):
                result = self._run({".github/dependabot.yml": text})
                self.assertEqual(result.status, Status.WARN)
                self.assertEqual(
                    result.message,
                    "no automated dependency updates configured: .github/dependabot.yml has no `updates` entries, "
                    "so it updates nothing",
                )
        # Renovate's defaults update every dependency it finds, so its `{}` is a configuration.
        both = self._run({".github/dependabot.yml": "version: 2\nupdates: []\n", "renovate.json": "{}\n"})
        self.assertEqual(both.message, "automated dependency updates are configured with Renovate")

    def test_passes_with_a_scala_steward_configuration(self) -> None:
        """Scala Steward is the Scala ecosystem's update bot; cats and http4s configure it (upstream #245)."""
        for path in (".scala-steward.conf", ".github/.scala-steward.conf", ".config/.scala-steward.conf"):
            with self.subTest(path=path):
                result = self._run({path: 'updates.pin = [{ groupId = "org.scala-lang" }]\n'})
                self.assertEqual(result.status, Status.PASS)
                self.assertEqual(result.message, "automated dependency updates are configured with Scala Steward")

    def test_passes_when_ci_runs_the_scala_steward_action(self) -> None:
        result = self._run(github_action("scala-steward-org/scala-steward-action@v2"))
        self.assertEqual(result.status, Status.PASS)
        self.assertEqual(result.message, "automated dependency updates are configured with Scala Steward")
        self.assertEqual(result.details, (GITHUB_WORKFLOW,))

    def test_configuration_in_the_wrong_directory_does_not_count(self) -> None:
        result = self._run({"dependabot.yml": "version: 2\n", "docs/renovate.json": "{}\n"})
        self.assertEqual(result.status, Status.WARN)
