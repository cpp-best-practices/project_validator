"""The files `git ls-files` or `find` list for another command, via xargs, `-exec` or `$(...)` (upstream #333).

A listing becomes globs plus exclusions (`-not -path`). One that cannot be followed (`find -newer`) says why, so its
reach is unknown rather than all or none.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from project_validator.facts.shell import ShellCommand, split_script


@dataclass(frozen=True, slots=True)
class Listed:
    """What a listing command lists: matched globs (none: everything), excluded patterns, or why it is `unread`."""

    paths: tuple[str, ...] = ()
    excluded: tuple[str, ...] = ()
    unread: str = ""
    # Named paths that hold none of the relevant files (a missing folder, `/dev/null`): see
    # `facts.tools._Sources.named`.
    missed: tuple[str, ...] = ()


# `git ls-files` options that list tracked files unchanged, with their value counts.
_LS_FILES = {"-z": 0, "--cached": 0, "-c": 0, "--full-name": 0, "--": 0, "--exclude-standard": 0}
# `find` tests that do not filter by name or path, with their value counts.
_FIND_NEUTRAL = {"-type": 1, "-print": 0, "-print0": 0, "-maxdepth": 1, "-mindepth": 1, "-xtype": 1, "-follow": 0}
_FIND_NAMES = frozenset({"-name", "-iname"})
_FIND_PATHS = frozenset({"-path", "-wholename", "-ipath"})


# Commands that only reorder or deduplicate piped lines.
_ORDERING = frozenset({"sort", "uniq"})


def source(piped: tuple[tuple[str, ...], ...]) -> tuple[str, ...]:
    """The command a pipeline's output comes from, skipping ordering commands (`find …` in `find … | sort`); `()` if
    none or compound."""
    for before in reversed(piped):
        if before[:1] and before[0] in _ORDERING:
            continue
        return before
    return ()


def _unread(argv: tuple[str, ...]) -> Listed:
    return Listed(unread=f"the files `{' '.join(argv)}` lists")


def _joined(directory: str, path: str) -> str:
    """`path` relative to the project root ("." for the root)."""
    found = str(PurePosixPath(directory) / path.removeprefix("./")).removeprefix("./")
    return found if found not in ("", ".") else "."


def _ls_files(argv: tuple[str, ...], directory: str) -> Listed:
    patterns = []
    for word in argv[2:]:
        if word in _LS_FILES:
            continue
        if word.startswith("-"):
            return _unread(argv)  # `-m`, `--others`, `--deleted`: a subset by git state
        patterns.append(_joined(directory, word))
    return Listed(paths=tuple(dict.fromkeys(patterns)) if "." not in patterns else ())


# `find` words that only group or join tests.
_FIND_GROUPING = frozenset({"(", ")", "-o", "-or", "-a", "-and"})


def _find(argv: tuple[str, ...], directory: str) -> Listed:
    words = list(argv[1:])
    roots = []
    while words and not words[0].startswith(("-", "!", "(")):
        roots.append(_joined(directory, words.pop(0)))
    tests = _find_tests(words)
    if tests is None:
        return _unread(argv)
    names, excluded = tests
    roots = roots or ["."]
    if not names:
        return Listed(paths=() if "." in roots else tuple(roots), excluded=_excluded(excluded, directory))
    globs = [name if root == "." else f"{root}/{name}" for root in roots for name in names]
    return Listed(paths=tuple(dict.fromkeys(globs)), excluded=_excluded(excluded, directory))


def _find_tests(words: list[str]) -> tuple[list[str], list[str]] | None:
    """The `-name` globs and `-not -path` exclusions of a `find` expression; None for any other test (`-newer`)."""
    names: list[str] = []
    excluded: list[str] = []
    negated = False
    while words:
        word = words.pop(0)
        if word in _FIND_GROUPING:
            continue
        if word in ("!", "-not"):
            negated = True
            continue
        if word in _FIND_NEUTRAL:
            del words[: _FIND_NEUTRAL[word]]
        elif word in _FIND_NAMES and words and not negated:
            names.append(words.pop(0))
        elif word in _FIND_PATHS and words and negated:
            excluded.append(words.pop(0))
        else:
            return None
        negated = False
    return names, excluded


def _excluded(patterns: list[str], directory: str) -> tuple[str, ...]:
    """`-path` patterns as project patterns; `*/x/*` also matches at the top (find prints `./x/…`)."""
    found: list[str] = []
    for pattern in patterns:
        found.append(_joined(directory, pattern))
        if pattern.startswith("*/"):
            found.append(_joined(directory, pattern[2:]))
    return tuple(dict.fromkeys(found))


def listed(argv: tuple[str, ...], directory: str = ".") -> Listed:
    """What `argv` run in `directory` lists; only `git ls-files` and `find` are followed."""
    if argv[:2] == ("git", "ls-files"):
        return _ls_files(argv, directory)
    if argv[:1] == ("find",):
        return _find(argv, directory)
    return _unread(argv) if argv else Listed(unread="no files")


def substituted(word: str, directory: str = ".") -> Listed | None:
    """What a command substitution word (`$(git ls-files '*.sh')`, backquotes) lists; None if not one."""
    if word.startswith("$(") and word.endswith(")") and not word.startswith("$(("):
        inner = word[2:-1]
    elif len(word) > 1 and word.startswith("`") and word.endswith("`"):
        inner = word[1:-1]
    else:
        return None
    commands = [found for found in split_script(inner) if isinstance(found, ShellCommand) and not found.nested]
    if len(commands) != 1 + len(commands[-1].piped if commands else ()):
        return Listed(unread=f"the files `{inner}` lists")  # not a single pipeline: not followed
    last = commands[-1]
    return listed(source((*last.piped, last.argv)), directory)


__all__ = ["Listed", "listed", "source", "substituted"]
