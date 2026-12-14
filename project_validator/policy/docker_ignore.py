"""Docker's `vcs-ignore`: each Dockerfile's build context has a `.dockerignore`; one without fails, as a project
without a version control ignore file does."""

from __future__ import annotations

from project_validator.core import Detail, Result
from project_validator.questions import Answer
from project_validator.questions.docker_ignore import DockerIgnoreAnswer

HINT = "add a .dockerignore to each build context, so that .git, secrets and build trees stay out of the image"


def docker_ignore_result(answer: DockerIgnoreAnswer) -> Result:
    """The result for Dockerfiles' build contexts: one without a .dockerignore fails."""
    if answer.answer is Answer.IMPOSSIBLE:
        return Result.skipped("no Dockerfile")
    count = len(answer.dockerfiles)
    lacking = [(path, contexts) for path, contexts in answer.dockerfiles if contexts]
    if not lacking:
        return Result.passed(f"each of {count} Dockerfile(s) builds in a context with a .dockerignore")
    return Result.failed(
        f"{len(lacking)} of {count} Dockerfile(s) build in a context without a .dockerignore",
        *(Detail(f"{path}: no .dockerignore in {contexts}", file=path) for path, contexts in lacking),
        HINT,
    )


__all__ = ["HINT", "docker_ignore_result"]
