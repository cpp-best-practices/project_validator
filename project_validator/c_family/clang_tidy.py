"""clang-tidy's `.clang-tidy` settings, and its readability-function-size check as a C/C++ function-length limit."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from project_validator.c_family.analysis import CLANG_TIDY
from project_validator.ecosystems.model import C_FAMILY
from project_validator.facts import Fact, Facts, Setting
from project_validator.facts.limits import Rule, limiter, unlimited
from project_validator.facts.settings import SettingsReader, yaml_settings
from project_validator.facts.suppressions import FILE, GLOBAL, Disabler, Marker
from project_validator.tools.limits import function_length_limiters

CLANG_TIDY_CHECK = "readability-function-size"
LENGTH_THRESHOLDS = ("LineThreshold", "StatementThreshold")


def _read_clang_tidy(path: str, text: str) -> Iterator[Fact]:
    return yaml_settings("clang-tidy", path, text)


CLANG_TIDY_SETTINGS = SettingsReader(name="clang-tidy", files=(".clang-tidy",), read=_read_clang_tidy)


def _clang_tidy_disabled(setting: Setting) -> Iterator[tuple[str, ...]]:
    """The checks `Checks` turns off: each `-name` glob, or all of them if `-*` is followed by no enabled glob. A
    `.clang-tidy` in a subfolder turns them off for that folder's files only (docs/rules.md section 7)."""
    if setting.key != "Checks":
        return
    scope = (GLOBAL,) if PurePosixPath(setting.path).parent == PurePosixPath() else (FILE, "**")
    globs = check_globs(setting.value)
    for at, glob in enumerate(globs):
        if glob == "-*" and not any(not later.startswith("-") for later in globs[at + 1 :]):
            yield "*", *scope
        elif glob.startswith("-") and glob != "-*":
            yield glob.removeprefix("-"), *scope


# Which checks find bugs is policy, in policy/diagnostics.toml (upstream #440).
CLANG_TIDY_DISABLED = Disabler(tool="clang-tidy", settings="clang-tidy", disabled=_clang_tidy_disabled)
NOLINT = Marker(
    tool="clang-tidy",
    languages=C_FAMILY,
    pattern=re.compile(r"\bNOLINT(?:NEXTLINE|BEGIN)?\b(?:\((?P<codes>[^)]*)\))?(?P<reason>[^\n]*)"),
)
CPPCHECK_SUPPRESS = Marker(
    tool="cppcheck",
    languages=C_FAMILY,
    pattern=re.compile(r"cppcheck-suppress\s+(?P<codes>\S+)(?P<reason>[^\n]*)"),
)
PRAGMA_IGNORED = Marker(
    tool="compiler",
    languages=C_FAMILY,
    pattern=re.compile(
        # GCC and Clang's `ignored "-Wname"`; MSVC's `warning(disable : 4244 4267)`.
        r'#\s*pragma\s+(?:(?:GCC|clang)\s+diagnostic\s+ignored\s+"|warning\s*\(\s*disable\s*:\s*)(?P<codes>[^")]+)[")]'
        r"(?P<reason>[^\n]*)"
    ),
    prefix="-W",
)


def check_globs(checks: object) -> tuple[str, ...]:
    joined = ",".join(map(str, checks)) if isinstance(checks, tuple) else str(checks or "")
    return tuple(glob for glob in (part.strip() for part in joined.split(",")) if glob)


def is_enabled(name: str, globs: tuple[str, ...]) -> bool:
    """Whether `name` is enabled: the last glob matching it decides, as in clang-tidy."""
    decisions = (not glob.startswith("-") for glob in reversed(globs) if fnmatchcase(name, glob.removeprefix("-")))
    return next(decisions, False)


def _is_positive(value: object) -> bool:
    text = str(value).strip()
    return text.isdigit() and int(text) > 0


def _options(settings: Sequence[Setting]) -> Iterator[tuple[Setting, object, object]]:
    """(setting, key, value) per check option; `CheckOptions` is a mapping or a list of `key`/`value` pairs."""
    for setting in settings:
        if setting.key.startswith("CheckOptions."):
            yield setting, setting.key.removeprefix("CheckOptions."), setting.value
        elif setting.key == "CheckOptions" and isinstance(setting.value, tuple):
            pairs = (option for option in setting.value if isinstance(option, Mapping))
            yield from ((setting, option.get("key"), option.get("value")) for option in pairs)


def _thresholds(settings: Sequence[Setting]) -> list[Setting]:
    wanted = {f"{CLANG_TIDY_CHECK}.{name}" for name in LENGTH_THRESHOLDS}
    return [setting for setting, key, value in _options(settings) if key in wanted and _is_positive(value)]


def _function_size(facts: Facts) -> list[Setting]:
    """The settings of each `.clang-tidy` enabling readability-function-size with a positive threshold."""
    found: list[Setting] = []
    for path in dict.fromkeys(setting.path for setting in facts.settings("clang-tidy")):
        settings = facts.settings("clang-tidy", paths=(path,))
        checks = next((setting for setting in settings if setting.key == "Checks"), None)
        thresholds = _thresholds(settings)
        if checks is not None and is_enabled(CLANG_TIDY_CHECK, check_globs(checks.value)) and thresholds:
            found += [checks, *thresholds]
    return found


FUNCTION_SIZE = limiter(
    name="clang-tidy's readability-function-size",
    languages=C_FAMILY,
    how="clang-tidy with readability-function-size and a LineThreshold in .clang-tidy",
    runs=CLANG_TIDY.claims,
    rule=Rule(
        describe=f"{CLANG_TIDY_CHECK} with a LineThreshold or StatementThreshold in .clang-tidy",
        enabled=_function_size,
        # Defaults: StatementThreshold 800, LineThreshold none.
        unlimited=unlimited(
            "clang-tidy", {f"{CLANG_TIDY_CHECK}.LineThreshold": None, f"{CLANG_TIDY_CHECK}.StatementThreshold": 800}
        ),
    ),
    reads=("CMake", "clang-tidy"),
)
FUNCTION_LENGTH_LIMITERS = (FUNCTION_SIZE, *function_length_limiters(C_FAMILY))
