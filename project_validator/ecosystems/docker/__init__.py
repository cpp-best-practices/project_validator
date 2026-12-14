"""Docker: Dockerfiles, judged as a format for hygiene.

A Dockerfile must parse (`dockerfile.py`), be linted by hadolint (also its security rules, beside checkov, trivy and
KICS), and have its image scanned for vulnerable packages in CI (`tools.py`). Compose files are YAML (the Data format).
"""

from __future__ import annotations

import re

from project_validator.ecosystems.model import Ecosystem

DOCKERFILE = "Dockerfile"
DOCKERFILE_ONLY = frozenset({DOCKERFILE})
# Commands that build an image from a Dockerfile and a context.
IMAGE_BUILDS = (
    ("docker", "build"),
    ("docker", "buildx", "build"),
    ("docker", "image", "build"),
    ("podman", "build"),
    ("buildah", "build"),
    ("buildah", "bud"),
)

DOCKER = Ecosystem(
    label="Docker",
    links={"Dockerfile": "https://docs.docker.com/reference/dockerfile/"},
    kind="format",
    languages=DOCKERFILE_ONLY,
    source_suffixes={".Dockerfile": DOCKERFILE, ".dockerfile": DOCKERFILE},
    source_names={"Dockerfile": DOCKERFILE, "Containerfile": DOCKERFILE, "Dockerfile.*": DOCKERFILE},
    not_source_names=("*.dockerignore",),
    ci_programs=(
        ("docker", "build"),
        ("docker", "buildx", "build"),
        ("docker", "compose"),
        ("podman", "build"),
        ("buildah", "build"),
        ("buildah", "bud"),
        ("hadolint",),
        ("trivy", "image"),
    ),
    # Actions that build an image or set up its builder.
    ci_usage=re.compile(r"(?<![\w-])(?:build-push-action|setup-buildx-action|setup-docker-action|bake-action)\b"),
)
