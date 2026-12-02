"""tests/conftest.py: under `pytest -x`, as mutmut runs the tests, a test stops at its first failing subtest; and each
test starts from the state collection left the package in."""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent

MATRIX_TEST = """
import unittest


class Matrix(unittest.TestCase):
    def test_every_layout(self) -> None:
        for layout in range(4):
            with self.subTest(layout=layout):
                print(f"layout {layout}", flush=True)
                self.assertNotEqual(layout, 1)
"""

# Two tests in the order written: the first fills caches and grows the conditions diagram, the second finds neither.
STATE_TEST = """
import unittest

from project_validator import policy_tables
from project_validator.facts import conditions


class State(unittest.TestCase):
    def test_1_fills(self) -> None:
        policy_tables.load("limits")
        conditions.extend("compilers", "zcc-for-a-test")
        conditions.requiring("WRITTEN_BY_THE_FIRST_TEST")

    def test_2_finds(self) -> None:
        print(f"cached {policy_tables.load.cache_info().currsize}", flush=True)
        print(f"compilers {'zcc-for-a-test' in conditions.DIMENSIONS['compilers']}", flush=True)
        print(f"requirements {list(conditions._DIAGRAM.requirements)}", flush=True)
"""


def _run_pytest(test: str, *options: str) -> subprocess.CompletedProcess[str]:
    """pytest, with tests/conftest.py and the package, run on a test module of its own."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        shutil.copyfile(Path(__file__).with_name("conftest.py"), root / "conftest.py")
        (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        (root / "test_module.py").write_text(test, encoding="utf-8")
        command = [sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", "-p", "no:randomly", *options]
        return subprocess.run(  # noqa: S603 - this interpreter running pytest
            command, cwd=root, capture_output=True, text=True, check=False, env={**os.environ, "PYTHONPATH": str(ROOT)}
        )


@unittest.skipUnless(importlib.util.find_spec("pytest"), "only pytest reads tests/conftest.py")
class ExitFirstTests(unittest.TestCase):
    def layouts_run(self, *options: str) -> list[str]:
        completed = _run_pytest(MATRIX_TEST, *options)
        self.assertEqual(completed.returncode, 1, completed.stdout)
        # pytest prints each subtest's progress letter on the line the next subtest's output starts.
        return re.findall(r"layout \d", completed.stdout)

    def test_exit_first_stops_a_test_at_its_first_failing_subtest(self) -> None:
        # A killed mutant would otherwise pay for every remaining layout of the whole-matrix tests.
        self.assertEqual(self.layouts_run("-x"), ["layout 0", "layout 1"])

    def test_without_it_every_subtest_runs(self) -> None:
        self.assertEqual(self.layouts_run(), ["layout 0", "layout 1", "layout 2", "layout 3"])


@unittest.skipUnless(importlib.util.find_spec("pytest"), "only pytest reads tests/conftest.py")
class FreshStateTests(unittest.TestCase):
    def test_a_test_finds_nothing_an_earlier_one_computed(self) -> None:
        completed = _run_pytest(STATE_TEST)
        self.assertEqual(completed.returncode, 0, completed.stdout)
        found = dict(re.findall(r"(cached|compilers|requirements) (.*)", completed.stdout))
        self.assertEqual(
            (found["cached"], found["compilers"], found["requirements"]), ("0", "False", "[]"), completed.stdout
        )
