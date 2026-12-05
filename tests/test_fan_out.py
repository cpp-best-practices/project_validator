"""One suite reached from many places is expanded into facts once, not once per place (redis: four Make targets each
running the whole test suite gave 39,000 local runs, and the HTML report ran out of memory)."""

from __future__ import annotations

import unittest

from project_validator.facts import Command
from project_validator.facts.local import LocalRun
from tests.support import github_job, make_context, temp_project

_SUITE = 50  # commands in the suite
_TARGETS = ("test", "check", "test-unit", "test-cluster", "test-modules", "test-sentinel")


def _files(*ci: str) -> dict[str, str]:
    suite = "".join(f"./src/runner --case {n}\n" for n in range(_SUITE))
    makefile = "".join(f"{target}:\n\tsh tests/suite.sh\n" for target in _TARGETS)
    return {"src/a.c": "", "tests/suite.sh": suite, "Makefile": makefile, **github_job("ubuntu-latest", *ci)}


def _counts(files: dict[str, str]) -> tuple[int, int]:
    with temp_project(files) as root:
        facts = make_context(root).facts
    return len(facts.of(Command)), len(facts.of(LocalRun))


class FanOutTests(unittest.TestCase):
    def test_a_suite_ci_runs_adds_no_local_runs(self) -> None:
        commands, local = _counts(_files("sh tests/suite.sh"))
        self.assertGreaterEqual(commands, _SUITE)  # the suite is expanded
        self.assertLessEqual(local, len(_TARGETS))  # only the targets themselves

    def test_a_suite_only_local_targets_run_is_expanded_once(self) -> None:
        _, local = _counts(_files("true"))
        self.assertGreaterEqual(local, _SUITE)
        self.assertLessEqual(local, _SUITE + 2 * len(_TARGETS))


if __name__ == "__main__":
    unittest.main()
