"""Bazel, read without running it: BUILD file rules (`syntax`), commands' build types and tests (`build`), rc options
(`rc`)."""

from __future__ import annotations

from project_validator.build_systems.bazel.build import BAZEL, BAZEL_BUILD_FILES, BAZEL_TEST
from project_validator.build_systems.bazel.rc import BAZELRC

__all__ = ["BAZEL", "BAZELRC", "BAZEL_BUILD_FILES", "BAZEL_TEST"]
