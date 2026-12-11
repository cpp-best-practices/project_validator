"""Cargo's `[workspace.lints]`, which apply only to the crates that opt in with `[lints] workspace = true` (#589)."""

from __future__ import annotations

import posixpath
import re
from collections.abc import Iterator, Mapping
from dataclasses import replace

from project_validator.core import Context
from project_validator.facts import Fact, Origin, Setting
from project_validator.facts.manifests import Unreadable, read_toml
from project_validator.facts.settings import toml_settings

MANIFEST = "Cargo.toml"


def _manifest(context: Context, path: str) -> Mapping[str, object]:
    """The parsed manifest at `path`; empty if missing or unreadable (its own readers report that)."""
    if not context.project.exists(path):
        return {}
    document = read_toml(context.project.read_text(path))
    return {} if isinstance(document, Unreadable) else document


def _opts_in(manifest: Mapping[str, object]) -> bool:
    lints = manifest.get("lints")
    return isinstance(lints, Mapping) and lints.get("workspace") is True


def _workspace_of(context: Context, crate: str, manifest: Mapping[str, object]) -> str | None:
    """The workspace manifest a crate belongs to: `package.workspace`, else the nearest one at or above it."""
    package = manifest.get("package")
    named = package.get("workspace") if isinstance(package, Mapping) else None
    directory = posixpath.dirname(crate)
    if isinstance(named, str):
        path = posixpath.normpath(posixpath.join(directory, named, MANIFEST))
        return path if "workspace" in _manifest(context, path) else None
    while True:
        path = posixpath.join(directory, MANIFEST) if directory else MANIFEST
        if "workspace" in (manifest if path == crate else _manifest(context, path)):
            return path
        if not directory:
            return None
        directory = posixpath.dirname(directory)


def lint_inheritors(context: Context) -> Iterator[tuple[str, str]]:
    """(crate manifest, workspace manifest) for each crate that opts in to its workspace's lints."""
    for path in context.project.files():
        if posixpath.basename(path) != MANIFEST:
            continue
        manifest = _manifest(context, path)
        if _opts_in(manifest) and (workspace := _workspace_of(context, path, manifest)) is not None:
            yield path, workspace


def inherited_settings(context: Context, tool: str, table: str) -> Iterator[Fact]:
    """`[workspace.lints.<table>]` as settings of `tool` in each crate that inherits it, where they apply."""
    for crate, workspace in lint_inheritors(context):
        text = context.project.read_text(workspace)
        for fact in toml_settings(tool, workspace, text, "workspace", "lints", table):
            if isinstance(fact, Setting):
                yield replace(fact, origin=Origin(path=crate, at=("lints", "workspace")))


# A TOML table header (`[workspace.lints.rust]`), and whether it is one of the workspace lint tables.
_HEADER = re.compile(r"^[ \t]*\[(?!\[)[ \t]*([^\]\n]*)\][ \t]*(?:#[^\n]*)?$", re.MULTILINE)
_WORKSPACE_LINTS = re.compile(r"""["']?workspace["']?\s*\.\s*["']?lints["']?\s*(?:\.|$)""")


def workspace_lint_tables(text: str) -> tuple[str, str]:
    """A manifest's text split in two: without its `[workspace.lints]` tables, and those tables alone."""
    own: list[str] = []
    inherited: list[str] = []
    start, keep = 0, True
    for header in _HEADER.finditer(text):
        (own if keep else inherited).append(text[start : header.start()])
        start, keep = header.start(), not _WORKSPACE_LINTS.match(header[1].strip())
    (own if keep else inherited).append(text[start:])
    return "".join(own), "".join(inherited)
