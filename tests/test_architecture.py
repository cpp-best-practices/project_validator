"""The structure that keeps ecosystems and practices apart: profiles hold ecosystem knowledge, checks stay generic."""

from __future__ import annotations

import ast
import importlib
import pkgutil
import sys
import unittest
from pathlib import Path

from project_validator import ecosystems
from project_validator.ecosystems import BUILT_IN, PROFILES, Ecosystem, languages_of
from tests import layouts as tests_layouts
from tests.support import PACKAGE, package_modules

CHECKS = PACKAGE / "checks"
QUESTIONS = PACKAGE / "questions"
# Checks that are neither an `answered_check` nor a `repository_check` yet; names may only be removed (#537).
GRANDFATHERED = frozenset({"ci_lint", "copy_paste_detection", "file_soundness", "secret_scanning"})
# Other modules of `checks/` and `questions/` that read text by regex, and what they read; may only shrink (#537).
REGEX_READERS = {
    "checks/dependency_management": "vendored notice file names and .gitmodules",
    "questions/ci_lint": "linters named in CI commands, until #619",
    "questions/fuzz_corpus": "README badges and seed files",
    "questions/fuzzing": "ctest's own -R and -E regexes, and libFuzzer options in a test's words",
    "questions/pinning": "the form of an action's ref",
    "questions/secrets": "secret scanners named in CI commands, until #617",
}
# Regex over text: `re`, and the matchers of `text.pattern`s.
REGEX_IMPORTS = frozenset(
    {
        "re",
        "project_validator.text.pattern",
        "project_validator.text.matching_names",
        "project_validator.facts.practices.named",
    }
)
PROFILE_MODULES = frozenset(
    f"project_validator.ecosystems.{module.name}"
    for module in pkgutil.iter_modules(ecosystems.__path__)
    if module.name != "model"
)


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found |= {node.module, *(f"{node.module}.{alias.name}" for alias in node.names)}
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return found


def _check_kinds(path: Path) -> set[str]:
    """How the module's checks are made: `answered_check`, `repository_check` or a plain `check`."""
    kinds = {"answered_check", "repository_check", "check"}
    calls = (node.func for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(node, ast.Call))
    return {call.id for call in calls if isinstance(call, ast.Name) and call.id in kinds}


def _check_modules() -> list[Path]:
    return sorted(path for path in CHECKS.glob("*.py") if path.stem != "__init__")


def _is_profile(module: str) -> bool:
    return any(module == profile or module.startswith(f"{profile}.") for profile in PROFILE_MODULES)


def _import_fresh(module: str) -> None:
    """Import `module` as if nothing of the package were imported yet, then put the original modules back."""
    saved = dict(sys.modules)
    try:
        for name in [name for name in sys.modules if name.split(".")[0] == "project_validator"]:
            del sys.modules[name]
        importlib.import_module(module)
    finally:
        sys.modules.clear()
        sys.modules.update(saved)


class ArchitectureTests(unittest.TestCase):
    def test_checks_never_import_an_ecosystem_profile(self) -> None:
        for path in sorted(CHECKS.glob("*.py")):
            with self.subTest(check=path.stem):
                profiles = sorted(module for module in _imported_modules(path) if _is_profile(module))
                self.assertEqual(profiles, [])

    def test_checks_never_name_languages(self) -> None:
        """Even a one-ecosystem practice (cxx-extensions) gets its languages from the registry or its components."""
        languages = languages_of(BUILT_IN)
        for path in sorted(CHECKS.glob("*.py")):
            with self.subTest(check=path.stem):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("project_validator.ecosystems.C_FAMILY", _imported_modules(path))
                self.assertNotRegex(text, r"languages=(?:frozenset\(\s*)?[{\[(]")
                self.assertEqual([language for language in languages if f'"{language}"' in text], [])

    def test_every_check_is_answered_or_of_the_repository(self) -> None:
        """A plain `check` with its own logic is the shape #537 retires; only the grandfathered modules keep it."""
        kinds = {path.stem: _check_kinds(path) for path in _check_modules()}
        plain = {stem for stem, made in kinds.items() if not made or made - {"answered_check", "repository_check"}}
        self.assertEqual(plain, GRANDFATHERED)

    def test_only_repository_checks_and_listed_modules_use_regex(self) -> None:
        """Commands are claimed by argv (facts/arguments.py); a regex over command text also matches an `echo`."""
        repository = {f"checks/{path.stem}" for path in _check_modules() if "repository_check" in _check_kinds(path)}
        allowed = repository | {f"checks/{stem}" for stem in GRANDFATHERED} | set(REGEX_READERS)
        found = {
            f"{path.parent.name}/{path.stem}"
            for path in sorted([*CHECKS.glob("*.py"), *QUESTIONS.glob("*.py")])
            if _imported_modules(path) & REGEX_IMPORTS
        }
        self.assertEqual(found - allowed, set())
        self.assertEqual(set(REGEX_READERS) - found, set(), "a module no longer uses regex: drop it from the list")

    def test_every_module_imports_on_its_own(self) -> None:
        """An import cycle shows up only for the module that is imported first, so each one is tried first."""
        for module in package_modules():
            with self.subTest(module=module):
                _import_fresh(module)


class ProfileTests(unittest.TestCase):
    """A profile is found by its module, so adding one edits no shared list."""

    def test_each_profile_module_defines_one_ecosystem(self) -> None:
        for name in sorted(PROFILES):
            module = importlib.import_module(f"project_validator.ecosystems.{name}")
            with self.subTest(profile=name):
                found = {id(value) for value in vars(module).values() if isinstance(value, Ecosystem)}
                self.assertEqual(found, {id(PROFILES[name])})

    def test_every_profile_is_built_in(self) -> None:
        self.assertEqual(set(BUILT_IN), set(PROFILES.values()))
        self.assertEqual({f"project_validator.ecosystems.{name}" for name in PROFILES}, PROFILE_MODULES)

    def test_every_profile_has_test_layouts(self) -> None:
        layouts = {module.name for module in pkgutil.iter_modules(tests_layouts.__path__)} - {"model"}
        self.assertEqual(layouts, set(PROFILES))
