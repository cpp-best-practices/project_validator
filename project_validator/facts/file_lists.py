"""The files a command lists for another to be given (upstream #333): `git ls-files` and `find`, as xargs, `find -exec`
or a command substitution (`$(git ls-files '*.sh')`) pass them on. What they list is read as the globs it matches, and
what `find` leaves out (`-not -path`) as what is excluded; a listing that cannot be followed (`git diff --name-only`,
`find -newer`) says why, so that what it reaches is unknown, never taken as all of the code or none of it."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from project_validator.facts.shell import ShellCommand, split_script


@dataclass(frozen=True, slots=True)
class Listed:
    """What a listing command lists, from where it runs: the globs or paths it matches (none: every file there), the
    path patterns it leaves out, or why it cannot be followed (`unread`)."""

    paths: tuple[str, ...] = ()
    excluded: tuple[str, ...] = ()
    unread: str = ""
    # The paths a command names that hold none of the files it is about (a folder that isn't there, `/dev/null`, a
    # licence): see `facts.tools._Sources.named`.
    missed: tuple[str, ...] = ()


# The options of `git ls-files` that list the tracked files as they are, and how many values each takes.
_LS_FILES = {"-z": 0, "--cached": 0, "-c": 0, "--full-name": 0, "--": 0, "--exclude-standard": 0}
# The tests of `find` that leave the files it lists as they are (or only say how to print them), with their values.
_FIND_NEUTRAL = {"-type": 1, "-print": 0, "-print0": 0, "-maxdepth": 1, "-mindepth": 1, "-xtype": 1, "-follow": 0}
_FIND_NAMES = frozenset({"-name", "-iname"})
_FIND_PATHS = frozenset({"-path", "-wholename", "-ipath"})


# Commands that pass on the lines piped into them as they are, but for their order (or repeats).
_ORDERING = frozenset({"sort", "uniq"})


def source(piped: tuple[tuple[str, ...], ...]) -> tuple[str, ...]:
    """The command whose output a pipeline passes on (`find . -name '*.sh'` in `find … | sort`), through commands that
    only order it; `()` when there is none, or it is a compound command."""
    for before in reversed(piped):
        if before[:1] and before[0] in _ORDERING:
            continue
        return before
    return ()


def _unread(argv: tuple[str, ...]) -> Listed:
    return Listed(unread=f"the files `{' '.join(argv)}` lists")


def _joined(directory: str, path: str) -> str:
    """`path` from where the listing runs, relative to the project ("." for its root)."""
    found = str(PurePosixPath(directory) / path.removeprefix("./")).removeprefix("./")
    return found if found not in ("", ".") else "."


def _ls_files(argv: tuple[str, ...], directory: str) -> Listed:
    patterns = []
    for word in argv[2:]:
        if word in _LS_FILES:
            continue
        if word.startswith("-"):
            return _unread(argv)  # `-m`, `--others`, `--deleted`: some files, by what git knows of them
        patterns.append(_joined(directory, word))
    return Listed(paths=tuple(dict.fromkeys(patterns)) if "." not in patterns else ())


# The words of a `find` expression that only group or join its tests.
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
    """The names a `find` expression lists (`-name '*.sh'`, joined by `-o`) and the paths it leaves out (`-not -path
    './vendor/*'`); None for any other test (`-newer`, `-mtime`, `-prune`, a negated name), which is not followed."""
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
    """`find`'s `-path` patterns as project path patterns: `*/x/*` also at the top (find prints `./x/…`)."""
    found: list[str] = []
    for pattern in patterns:
        found.append(_joined(directory, pattern))
        if pattern.startswith("*/"):
            found.append(_joined(directory, pattern[2:]))
    return tuple(dict.fromkeys(found))


def listed(argv: tuple[str, ...], directory: str = ".") -> Listed:
    """What the command `argv`, run in `directory`, lists: `git ls-files` and `find` are followed; any other command
    lists files that are not known."""
    if argv[:2] == ("git", "ls-files"):
        return _ls_files(argv, directory)
    if argv[:1] == ("find",):
        return _find(argv, directory)
    return _unread(argv) if argv else Listed(unread="no files")


def substituted(word: str, directory: str = ".") -> Listed | None:
    """What a word that is a command substitution (`$(git ls-files '*.sh')`, `$(find … | sort)`, backquotes) lists;
    None for a word that is not one."""
    if word.startswith("$(") and word.endswith(")") and not word.startswith("$(("):
        inner = word[2:-1]
    elif len(word) > 1 and word.startswith("`") and word.endswith("`"):
        inner = word[1:-1]
    else:
        return None
    commands = [found for found in split_script(inner) if isinstance(found, ShellCommand) and not found.nested]
    if len(commands) != 1 + len(commands[-1].piped if commands else ()):
        return Listed(unread=f"the files `{inner}` lists")  # not one pipeline: what it prints is not followed
    last = commands[-1]
    return listed(source((*last.piped, last.argv)), directory)


__all__ = ["Listed", "listed", "source", "substituted"]
