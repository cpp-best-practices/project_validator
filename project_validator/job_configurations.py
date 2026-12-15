"""The build configurations a CI job builds, with every sanitizer each runs: those its commands switch on (in the
`Job` fact) and those the build files' options turn on for its OS, compilers, build type and `-D` definitions (read
after the jobs, so added here)."""

from __future__ import annotations

from project_validator.build_configurations import BuildConfiguration
from project_validator.build_systems.cmake.build import cmake_configures
from project_validator.build_systems.cmake.settled import Build, job_definitions
from project_validator.facts import Command, Facts, resolved
from project_validator.facts.jobs import Job


def configurations(job: Job, facts: Facts) -> frozenset[BuildConfiguration]:
    """`job`'s configurations, each with the sanitizers its build options turn on added."""
    from project_validator.c_family.sanitizers import option_sanitizers  # the C family reads the facts modules

    if not any(command.job == job.job and cmake_configures(resolved(command)) for command in facts.of(Command)):
        return job.configurations
    values = job_definitions(job.job, facts)

    def added(configuration: BuildConfiguration) -> BuildConfiguration:
        builds = (
            Build(compiler=compiler, platform=job.os, configuration=configuration.build_type)
            for compiler in job.compilers
        )
        found = set(configuration.sanitizers).union(*(option_sanitizers(facts, build, values) for build in builds))
        return BuildConfiguration(build_type=configuration.build_type, sanitizers=tuple(sorted(found)))

    return frozenset(map(added, job.configurations))


__all__ = ["configurations"]
