"""sourcehut builds (builds.sr.ht): `.build.yml`, or each of `.builds/*.yml`, read as a job (upstream #472).

A manifest is one job, named after its file, on its `image` (`alpine/edge`, `freebsd/latest`): the BSDs' images run
their own OS, the others Linux. Before the tasks, builds.sr.ht installs `packages` with the image's package manager,
which is read as that command. `environment` is every task's environment. Each of `tasks`, a list of one-key mappings
(`name: script`), runs as a script of its own under `set -xe`: a failing command stops the build, a pipeline fails by
its last command.

Each task starts in the home directory, into which each of `sources` is cloned, in a directory named after its
repository. The project is the source its checkout's origin remote names, else the only one, else the first; a task
that changes into it runs in the project, and one that changes into another source runs outside it. `triggers` only
say whom to notify of the result, and `secrets` only what the build may read: neither changes what runs.
"""

from __future__ import annotations

import posixpath
from collections.abc import Iterator, Mapping
from dataclasses import replace

from project_validator.ci import REPOSITORY, CiProvider, Load, strings
from project_validator.facts import CiJob, Command, Fact, Origin
from project_validator.facts.exit_status import ERREXIT
from project_validator.facts.expansion import OUTSIDE, script_facts
from project_validator.text import pattern

# Where a task starts, relative to the project: the home directory the sources are cloned into.
_HOME = ".."
# The images whose OS is not Linux, by the distribution an image names before its release (`freebsd/14.x`).
_OPERATING_SYSTEMS = {"freebsd": "freebsd", "openbsd": "openbsd", "netbsd": "netbsd"}
# The Linux distributions builds.sr.ht has images of.
_LINUX = frozenset({"alpine", "archlinux", "debian", "fedora", "guix", "nixos", "rockylinux", "ubuntu"})
# How each image's distribution installs `packages`.
_INSTALLERS = {
    "alpine": ("apk", "add"),
    "archlinux": ("pacman", "-S"),
    "debian": ("apt-get", "install"),
    "ubuntu": ("apt-get", "install"),
    "fedora": ("dnf", "install"),
    "rockylinux": ("dnf", "install"),
    "freebsd": ("pkg", "install"),
    "openbsd": ("pkg_add",),
    "netbsd": ("pkgin", "install"),
    "nixos": ("nix-env", "-iA"),
    "guix": ("guix", "install"),
}


def _distribution(image: str) -> str:
    return image.split("/", 1)[0].lower()


def _os(image: str) -> str:
    distribution = _distribution(image)
    return _OPERATING_SYSTEMS.get(distribution, "linux" if distribution in _LINUX else "unknown")


def _source_name(source: object) -> str:
    """The directory a source is cloned into: its repository's name, without a `#ref` or `.git`."""
    return posixpath.basename(str(source).split("#", 1)[0].rstrip("/")).removesuffix(".git")


def _project_source(sources: list[object], load: Load) -> str | None:
    """The name of the source that is the project: the one the checkout's origin names, else the only or first."""
    names = [_source_name(source) for source in sources]
    origin = load(REPOSITORY)
    if isinstance(origin, str) and (own := origin.rsplit("/", 1)[-1]) in names:
        return own
    return names[0] if names else None


def _in_project(directory: str | None, source: str | None) -> str | None:
    """A directory below the home directory, relative to the project once it is in the project's source."""
    if source is None or directory is None or not directory.startswith(f"{_HOME}/{source}"):
        return directory
    rest = directory.removeprefix(f"{_HOME}/{source}")
    return "." if not rest else rest[1:] if rest.startswith("/") else directory


def _installed(path: str, identity: str, image: str, packages: object, env: Mapping[str, str]) -> Iterator[Fact]:
    """The command that installs `packages`, as the image's distribution does."""
    names = [str(package) for package in packages] if isinstance(packages, list) else []
    if names and (installer := _INSTALLERS.get(_distribution(image))):
        argv = (*installer, *names)
        origin = Origin(path=path, at=("packages",))
        yield Command(origin=origin, job=identity, argv=argv, line=" ".join(argv), env=env, directory=OUTSIDE)


def _tasks(path: str, identity: str, tasks: object, env: Mapping[str, str], source: str | None) -> Iterator[Fact]:
    """The commands of each task, each a script that starts in the home directory."""
    for index, task in enumerate(tasks if isinstance(tasks, list) else []):
        if not isinstance(task, Mapping):
            continue
        for name, script in task.items():
            if not isinstance(script, str):
                continue
            origin = Origin(path=path, at=("tasks", index, str(name)))
            found = script_facts(script, job=identity, origin=origin, env=env, directory=_HOME, shell=ERREXIT)
            for fact in found:
                if isinstance(fact, Command):
                    fact = replace(fact, directory=_in_project(fact.directory, source))
                yield fact


def sourcehut_facts(path: str, document: object, load: Load) -> Iterator[Fact]:
    """The job of a build manifest, with the packages it installs and the commands of its tasks."""
    if not isinstance(document, Mapping):
        return
    image = str(document.get("image") or "")
    identity = path
    name = posixpath.splitext(posixpath.basename(path))[0].lstrip(".")
    env = strings(document.get("environment"))
    sources = document.get("sources")
    source = _project_source(sources if isinstance(sources, list) else [], load)
    origin = Origin(path=path)
    yield CiJob(origin=origin, id=identity, provider=SOURCEHUT.name, name=name, os=_os(image), image=image, env=env)
    yield from _installed(path, identity, image, document.get("packages"), env)
    yield from _tasks(path, identity, document.get("tasks"), env, source)


SOURCEHUT = CiProvider(
    name="sourcehut builds",
    files=(".build.yml",),
    directories=(".builds",),
    badges=(pattern("sourcehut builds", r"builds\.sr\.ht/\S+\.svg"),),
    facts=sourcehut_facts,
)
