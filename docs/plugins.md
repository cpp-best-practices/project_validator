# Writing a plugin

A plugin adds checks, CI providers, ecosystems or their components to the validator without changing it: a
Python file in a directory passed with `--plugin-dir DIR` ([options](usage.md#options)). How the validator is put
together is in [the architecture](architecture.md); to change the validator itself, see
[CONTRIBUTING.md](../CONTRIBUTING.md).

## A check or a CI provider

Any module-level `Check`, `CiProvider` or `Ecosystem` in a file passed with `--plugin-dir` is picked up, and so is
any component: a `Tool` (a formatter, a coverage tool), a `SettingsReader`, a `CommandExpander` or an `Action`
(see [the architecture](architecture.md)):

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

A detail about one file of the project says so where it is written: `Detail("src/a.c:3: a merge-conflict marker",
file="src/a.c", line=3)` (from `project_validator.core`), or `Detail.at(text, fact.origin)` for what a fact says. The
JSON gives its `file` and `line`, and the HTML report and the Markdown link the file; a plain string is a detail about
no one file.

## Adding an ecosystem

Everything the validator knows about a language lives in its profile under `project_validator/ecosystems/`:
how it is recognised (build systems, source suffixes, how CI names its toolchain versions), the tools it uses
(formatters and coverage tools, which say how CI runs them), the settings its practices ask for, and what varies
between its CI jobs (compilers, toolchain versions). The checks are generic: each one judges every language some
component handles, and does not apply to the others. A plugin can add an ecosystem and its components the same way,
without changing the validator.

A built-in profile is found by its module or package, `project_validator/ecosystems/<name>.py` or `<name>/`; it comes
with its own `tests/layouts/<name>.py`, fixtures `tests/fixtures/well_configured_<name>` and
`tests/fixtures/bare_<name>`, and page `docs/ecosystems/<name>.md`, and no shared list names it.
`python -m project_validator.scaffold <name> <Label> <suffix>...` writes them: a package recognising the language by
its suffixes and its CI toolchain (guessed from the name, to be checked), with a module each for its tools and its
practices, and the fixtures' files that are not about the language; what is left is the language's own knowledge.

An ecosystem is a language (`kind="language"`, the default) or a format (`kind="format"`): a kind of file that is not
a program (JSON, YAML, a Dockerfile), with no toolchain, tests or coverage, whose files are judged for hygiene. A
format's `languages` are its format names, the key every tool and check uses, so a tool that handles `"YAML"` applies
its check to the format; a format profile defines a `Parser` (`project_validator.facts.wellformed`) for each of its
formats, and `data-wellformed` judges their files. The built-in `data` profile is one.

A project is recognised as an ecosystem by any of:

- `BuildSystem.files`: exact names (`build.zig`), file name patterns (`*.csproj`) or directory patterns
  ending in `/` (`*.xcodeproj/`), matched anywhere in the project;
- `source_suffixes`: suffixes only this ecosystem uses;
- `source_names`: file names, or name patterns, of sources with no telling suffix (`Dockerfile`, `Dockerfile.*`);
- `detect`: a probe that reads the project (e.g. `project.read_head(path)`) and returns the languages, or formats,
  it found, for ecosystems that file names cannot show (a Kubernetes manifest is YAML with `apiVersion` and `kind`);
- `ambiguous_suffixes`: suffixes other ecosystems may share (`.h`, `.pl`), counted only once the ecosystem
  was recognised another way. A suffix mapped to `None` is accounted for without adding a language.

Registering an ecosystem that claims another one's build file, source suffix or source name is an error.
`--map` lists the suffixes no ecosystem recognises, so the gaps are visible.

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
# code-formatting: the formatter has one style; `crystal tool format --check` fails on unformatted files, without
# `--check` it rewrites them.
CRYSTAL_FORMAT = format_tool(
    name="crystal tool format",
    languages=frozenset({"Crystal"}),
    can={Enforcement.CHECK: "crystal tool format --check", Enforcement.APPLY: "crystal tool format"},
    formats=flagged(("crystal", "tool", "format"), checks=("--check",)),
    style=defined_by(),
)
```

`--list --format json` shows which ecosystems each check applies to, including those added by plugins.
