"""A branch whose simple test the job settles runs, or not, as the test says (ground-truth rule, 2026-12-07; lazygit:
`go test -cover` sits in `if [ -n "$LAZYGIT_GOCOVERDIR" ]`, which CI never sets)."""

from __future__ import annotations

import json
import unittest

from project_validator.checks.coverage import coverage
from project_validator.core import Status
from project_validator.facts import Command
from tests.support import GITHUB_WORKFLOW, facts_with_steps, make_context, temp_project

_GO = {
    "go.mod": "module example.com/a\n\ngo 1.22\n",
    "a.go": "package a\n\nfunc One() int { return 1 }\n",
    "a_test.go": 'package a\n\nimport "testing"\n\nfunc TestOne(t *testing.T) { if One() != 1 { t.Fatal() } }\n',
}
_COVER = "go test -cover ./..."


def _judged(script: str, env: dict[str, str] | None = None, *, container: bool = False) -> tuple[Status, str]:
    """What `coverage` says of the Go code. The message tells the two test commands apart: without a threshold both
    fail."""
    job: dict[str, object] = {"runs-on": "ubuntu-latest", "steps": [{"run": script}]}
    if env:
        job["env"] = env
    if container:
        job["container"] = "golang:1.22"
    with temp_project({**_GO, GITHUB_WORKFLOW: json.dumps({"jobs": {"build": job}})}) as root:
        result = coverage.run(make_context(root))
    return next((place.result.status, place.result.message) for place in result.places if place.ecosystem == "Go")


def _branch(test: str, then: str = _COVER, otherwise: str = "go test ./...") -> str:
    return f"if {test}; then\n  {then}\nelse\n  {otherwise}\nfi"


class HelperTests(unittest.TestCase):
    def test_the_two_test_commands_are_judged_differently(self) -> None:
        """Every test here compares the two: were they judged alike, none would test anything."""
        self.assertEqual(
            _judged(_COVER)[1],
            "statement coverage is reported with go test -cover, but no threshold fails CI when it falls",
        )
        self.assertEqual(_judged("go test ./...")[1], "no statement coverage measurement found in what CI runs")


class SettledTests(unittest.TestCase):
    def test_a_variable_the_job_never_sets_rules_out_its_n_branch(self) -> None:
        self.assertEqual(_judged("go test ./..."), _judged(_branch('[ -n "$GOCOVERDIR" ]')))
        self.assertEqual(_judged(_COVER), _judged(_branch('[ -z "$GOCOVERDIR" ]')))
        self.assertEqual(_judged("go test ./..."), _judged(_branch('[ "$GOCOVERDIR" ]')))

    def test_the_job_s_value_settles_it(self) -> None:
        script = _branch('[ -n "$GOCOVERDIR" ]', then="go test ./...", otherwise=_COVER)
        self.assertEqual(_judged("go test ./..."), _judged(script, {"GOCOVERDIR": "out"}))

    def test_comparisons_against_literals(self) -> None:
        self.assertEqual(_judged(_COVER), _judged(_branch("[[ $MODE == cover ]]"), {"MODE": "cover"}))
        self.assertEqual(_judged("go test ./..."), _judged(_branch('test "$MODE" = cover'), {"MODE": "plain"}))
        self.assertEqual(_judged(_COVER), _judged(_branch('[ "$MODE" != cover ]'), {"MODE": "plain"}))
        self.assertEqual(_judged("go test ./..."), _judged(_branch('! [ -z "$UNSET" ]')))

    def test_elif_and_else_follow_the_earlier_tests(self) -> None:
        script = (
            f'if [ -n "$UNSET" ]; then\n  {_COVER}\nelif [ -z "$UNSET" ]; then\n  go test ./...\nelse\n  {_COVER}\nfi'
        )
        self.assertEqual(_judged("go test ./..."), _judged(script))

    def test_the_value_where_the_test_is(self) -> None:
        lazygit = (
            'if [ -n "$COVERDIR" ]; then\n  COVERDIR=$(pwd)\n  export COVERDIR\n  '
            + _COVER
            + "\nelse\n  go test ./...\nfi"
        )
        self.assertEqual(_judged("go test ./..."), _judged(lazygit))
        earlier = "MODE=plain\n" + _branch('[ "$MODE" = cover ]')
        self.assertEqual(_judged("go test ./..."), _judged(earlier))


class EitherBranchTests(unittest.TestCase):
    """What is not settled leaves either branch possible: the coverage branch may run."""

    def test_runner_variables_and_unknown_tests(self) -> None:
        cover = _judged(_COVER)
        self.assertEqual(cover, _judged(_branch('[ -z "$CI" ]', then="go test ./...", otherwise=_COVER)))
        self.assertEqual(cover, _judged(_branch('[ "$GITHUB_EVENT_NAME" = push ]')))
        self.assertEqual(cover, _judged(_branch("[ -f go.sum ]")))
        self.assertEqual(cover, _judged(_branch("[[ $MODE == c* ]]"), {"MODE": "plain"}))
        self.assertEqual(cover, _judged(_branch('[ -n "$GOCOVERDIR" ]'), container=True))

    def test_a_branch_in_a_function_nothing_calls(self) -> None:
        """No values are known where nothing calls: its tests settle nothing."""
        script = "f() {\n" + _branch('[ -n "$GOCOVERDIR" ]') + "\n}"
        self.assertEqual(_judged(_COVER), _judged(script))

    def test_eval_may_set_any(self) -> None:
        script = 'eval "$(./env.sh)"\n' + _branch('[ -n "$GOCOVERDIR" ]')
        self.assertEqual(_judged(_COVER), _judged(script))

    def test_a_variable_the_script_sets(self) -> None:
        script = "GOCOVERDIR=$(mktemp -d)\n" + _branch('[ -n "$GOCOVERDIR" ]')
        self.assertEqual(_judged(_COVER), _judged(script))


class ArgumentDefaultsTests(unittest.TestCase):
    """go-github's script/test.sh: `if [ "$#" = "0" ]; then set -- <defaults>; fi`, then `go test "$@"`."""

    _SCRIPT = '#!/bin/sh\nif [ "$#" = "0" ]; then\n  set -- -race ./...\nfi\ngo test "$@"\n'

    def _argv(self, step: str, script: str = _SCRIPT) -> list[tuple[str, ...]]:
        found = facts_with_steps({"script/t.sh": script, **_GO}, step)
        return [
            command.argv for command in found.all if isinstance(command, Command) and command.argv[:2] == ("go", "test")
        ]

    def test_the_arguments_given_skip_the_defaults(self) -> None:
        self.assertEqual(self._argv("script/t.sh -cover ./..."), [("go", "test", "-cover", "./...")])

    def test_no_arguments_take_the_defaults(self) -> None:
        self.assertEqual(self._argv("script/t.sh"), [("go", "test", "-race", "./...")])

    def test_set_with_a_variable_leaves_them_unknown(self) -> None:
        self.assertEqual(self._argv("script/t.sh", '#!/bin/sh\nset -- "$X" a\ngo test "$@"\n'), [("go", "test", "$@")])


if __name__ == "__main__":
    unittest.main()
