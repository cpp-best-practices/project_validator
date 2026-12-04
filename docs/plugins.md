# Writing a plugin

A plugin is a Python file in a directory passed with `--plugin-dir DIR` ([options](usage.md#options)). It adds checks,
CI providers, ecosystems or their components without changing the validator. See [the architecture](architecture.md)
for how the parts fit; to change the validator itself, see [CONTRIBUTING.md](../CONTRIBUTING.md).

## A check or a CI provider

Every module-level `Check`, `CiProvider`, `Ecosystem` or component (`Tool`, `SettingsReader`, `CommandExpander`,
`Action`, ...) in the file is picked up:

```python
from project_validator.ci import CiProvider
from project_validator.core import Context, Result, check

EXAMPLE_CI = CiProvider(name="Example CI", files=("example-ci.yml",))


@check(name="has-readme", description="The project has a README")
def has_readme(context: Context) -> Result:
    if context.project.exists("README.md"):
        return Result.passed("README.md found")
    return Result.failed("no README.md")
```

A detail about one file says so where it is written: `Detail("src/a.c:3: a merge-conflict marker", file="src/a.c",
line=3)`, or `Detail.at(text, fact.origin)` for what a fact says. A plain string is a detail about no one file.

## Adding an ecosystem

A profile holds everything the validator knows about an ecosystem: how it is recognised, its tools, the settings its
practices ask for, and what varies between its CI jobs. Checks are generic: each judges every language some component
handles. A built-in profile lives in `project_validator/ecosystems/<name>.py` (or a package), with
`tests/layouts/<name>.py`, fixtures `tests/fixtures/well_configured_<name>` and `bare_<name>`, and
`docs/ecosystems/<name>.md`; `python -m project_validator.scaffold <name> <Label> <suffix>...` writes them all.

An ecosystem is a language (the default) or a format (`kind="format"`): files that are not programs (JSON, a
Dockerfile), judged for hygiene only. A format profile defines a `Parser` (`project_validator.facts.wellformed`) per
format for `data-wellformed`.

An ecosystem is recognised by any of:

- `BuildSystem.files`: names (`build.zig`), patterns (`*.csproj`) or directory patterns ending in `/`;
- `source_suffixes`: suffixes only it uses;
- `source_names`: names of sources with no telling suffix (`Dockerfile`, `Dockerfile.*`);
- `detect`: a probe that reads files and returns the languages or formats found;
- `ambiguous_suffixes`: shared suffixes (`.h`), counted only once recognised another way (`None` adds no language).

Claiming another ecosystem's build file, suffix or source name is an error. `--map` lists the suffixes no ecosystem
recognises.

```python
from project_validator.ecosystems.model import BuildSystem, Ecosystem, toolchain_patterns
from project_validator.facts.axes import versions_axis
from project_validator.facts.formatting import Enforcement, flagged, format_tool
from project_validator.facts.tools import defined_by

CRYSTAL = Ecosystem(
    label="Crystal",
    languages=frozenset({"Crystal"}),
    build_systems=(BuildSystem(name="Shards", files=("shard.yml",), languages=frozenset({"Crystal"})),),
    source_suffixes={".cr": "Crystal"},
    # How CI names the toolchain: `crystal: 1.14.0` to crystal-lang/install-crystal, or `crystal spec` without one.
    toolchain=toolchain_patterns(
        "Crystal",
        version=r"(\d+\.\d+(?:\.\d+)?|latest|nightly)",
        inputs=("crystal",),
        programs=(("crystal", "spec"), ("crystal", "build"), ("crystal", "run"), "shards"),
        setup=("crystal",),
    ),
)
# platform-matrix: OS x Crystal version.
CRYSTAL_VERSIONS = versions_axis("Crystal version", "Crystal", frozenset({"Crystal"}))
# code-formatting: the formatter has fixed rules; `crystal tool format --check` fails on unformatted files, without
# `--check` it rewrites them.
CRYSTAL_FORMAT = format_tool(
    name="crystal tool format",
    languages=frozenset({"Crystal"}),
    can={Enforcement.CHECK: "crystal tool format --check", Enforcement.APPLY: "crystal tool format"},
    formats=flagged(("crystal", "tool", "format"), checks=("--check",)),
    style=defined_by(),
)
```

`--list --format json` shows which ecosystems each check applies to, plugins' included.
