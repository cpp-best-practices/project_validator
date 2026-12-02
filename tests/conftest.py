"""pytest's settings for the unittest suite (`python -m unittest` never reads this file).

Under `-x`, which mutmut always passes, a unittest test stops at its first failing subtest, as unittest's own failfast
mode does: pytest otherwise runs every remaining subtest, so a mutant that the first layout of a whole-matrix test
kills would still pay for every other layout (#307).

Under mutmut, every call of a mutated function passes through its trampoline, which multiplies the frames a call
takes: the readers that recurse to their nesting limits (the shell reader needs some 640 frames at its limits, of the
1,000 Python allows) would overflow on mutmut's frames alone, not the project's. The limit is raised there only, so
that an ordinary run still tests that no nesting exhausts the stack.

Each test starts from the state collection left the package in (`fresh_state`): every cache cleared, and the shared
diagram of build conditions and the values of its dimensions put back, so that no test passes or fails by what ran
before it (#541); pytest-randomly runs the tests in a different order each time to show any that would.
"""

from __future__ import annotations

import copy
import importlib
import sys
from collections.abc import Iterator
from typing import Any

import pytest
from _pytest.unittest import TestCaseFunction


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    # pytest passes the item to unittest as its result, and unittest's subTest stops on `result.failfast`.
    if isinstance(item, TestCaseFunction) and item.config.getoption("maxfail") == 1:
        item.failfast = True


# Room for mutmut's trampoline frames: a few per call, on the deepest chain an ordinary run takes.
_MUTATED_RECURSION_LIMIT = 5000


# The conditions diagram and its dimensions' values as collection left them (see `fresh_state`).
_COLLECTED = pytest.StashKey[tuple[dict[str, Any], dict[str, list[str]]]]()


def pytest_collection_finish(session: pytest.Session) -> None:
    # Collection imported the project; a mutated module imports mutmut's trampoline.
    if "mutmut.mutation.trampoline" in sys.modules:
        sys.setrecursionlimit(max(sys.getrecursionlimit(), _MUTATED_RECURSION_LIMIT))
    session.config.stash[_COLLECTED] = _collected_state()


def _collected_state() -> tuple[dict[str, Any], dict[str, list[str]]]:
    """The conditions diagram and its dimensions' values once every module of the package is imported: a module adds
    its compilers and languages when it is imported (`conditions.extend`), and the conditions the test modules build
    as they are collected are nodes of the diagram. Imported here, outside any test, so that mutmut credits no test
    with what the modules run when imported."""
    from project_validator.facts import conditions
    from tests.support import package_modules

    for module in package_modules():
        importlib.import_module(module)
    values = {dimension: list(known) for dimension, known in conditions.DIMENSIONS.items()}
    return copy.deepcopy(vars(conditions._DIAGRAM)), values


def _module_caches() -> Iterator[Any]:
    """Every `functools.cache` and `lru_cache` at the top level of a module of the package, found rather than listed,
    so that a new one is cleared too."""
    for name, module in list(sys.modules.items()):
        if name.split(".")[0] == "project_validator":
            yield from (value for value in vars(module).values() if callable(getattr(value, "cache_clear", None)))


@pytest.fixture(autouse=True)
def fresh_state(request: pytest.FixtureRequest) -> None:
    """Each test starts from the state collection left, with every cache of the package cleared: what an earlier test
    computed (a diagram grown past a limit, the tools of an aspect, a policy table) is not there for it to depend on."""
    from project_validator import components
    from project_validator.facts import conditions

    components.forget()
    for cached in _module_caches():
        cached.cache_clear()
    diagram, values = request.config.stash[_COLLECTED]
    vars(conditions._DIAGRAM).update(copy.deepcopy(diagram))
    for dimension, known in values.items():
        conditions._VALUES[dimension][:] = known
