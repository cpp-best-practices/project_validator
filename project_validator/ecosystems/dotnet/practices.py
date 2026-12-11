""".NET's practices: the MSBuild settings asked for, and their wording."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from project_validator.ecosystems.dotnet import (
    CSHARP,
    DOTNET_LANGUAGES,
    FSHARP,
    PROJECT_FILES,
    SETTINGS_FILES,
    SHARED_SETTINGS,
    cancelled_by,
    categories_off,
    msbuild_property,
)
from project_validator.facts import Facts, Setting
from project_validator.facts.practices import Practice, PracticeName, Wording, always, required, requirement_reader
from project_validator.facts.scopes import Reached, package_reader, reached_below
from project_validator.text import Pattern, pattern

ANALYSIS_MODE = Pattern(
    "AnalysisMode Recommended or All",
    re.compile(
        r"<AnalysisMode>\s*(?:Recommended|All)\s*</AnalysisMode>"
        r"|<AnalysisLevel>\s*[\w.]*-?(?:recommended|all)\s*</AnalysisLevel>",
        re.IGNORECASE,
    ),
)


ENFORCE_CODE_STYLE = Pattern(
    "EnforceCodeStyleInBuild", re.compile(msbuild_property("EnforceCodeStyleInBuild", "true"), re.I)
)


NULLABLE = Pattern("Nullable enable", re.compile(msbuild_property("Nullable", "enable"), re.IGNORECASE))


# The .NET analyzers do not analyze F#; its compiler has warnings to turn on.
FSHARP_WARNINGS = Pattern("F# --warnon", re.compile(r"<WarnOn>[^<]+</WarnOn>|--warnon:\S+", re.IGNORECASE))


# Each is cancelled by its properties in policy/inert_commands.toml `msbuild_cancels` (upstream #477, #481).
_CSHARP_WARNINGS = (
    # A category turned off narrows these, which still count for the other categories (upstream #477).
    *(
        required(found, cancelled=cancelled_by(found.name), noted=categories_off)
        for found in (ANALYSIS_MODE, ENFORCE_CODE_STYLE)
    ),
    required(NULLABLE, cancelled=cancelled_by(NULLABLE.name)),
)


_FSHARP_WARNINGS = (required(FSHARP_WARNINGS),)


_DOTNET_WARNINGS_AS_ERRORS = (
    required(
        pattern(
            "TreatWarningsAsErrors",
            rf"{msbuild_property('TreatWarningsAsErrors', 'true')}|(?<![\w-])[-/]{{1,2}}warnaserror(?![\w:-])",
        )
    ),
)


DOTNET_WARNING_SETTINGS = requirement_reader(
    "MSBuild warning settings", SETTINGS_FILES, (*_CSHARP_WARNINGS, *_FSHARP_WARNINGS, *_DOTNET_WARNINGS_AS_ERRORS)
)


MSBUILD_PROJECTS = package_reader("MSBuild", PROJECT_FILES)


def _projects_reached(setting: Setting, facts: Facts) -> Reached:
    """A project file's settings reach that project; Directory.Build.props (and the other files MSBuild reads above
    every project) the projects below it."""
    path = PurePosixPath(setting.path)
    if path.name in SHARED_SETTINGS:
        return reached_below("MSBuild", facts, str(path.parent), below=True)
    return Reached("MSBuild", frozenset({setting.path}))


# The .NET analyzers cover C# only.
CSHARP_WARNINGS = Practice(
    name=PracticeName.WARNINGS,
    languages=frozenset({CSHARP}),
    requirements=always(*_CSHARP_WARNINGS),
    reads=(DOTNET_WARNING_SETTINGS.name,),
    scope=_projects_reached,
    words=Wording(
        kind=".NET analyzer settings",
        hint="set <AnalysisMode>All</AnalysisMode>, <EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild> and "
        "<Nullable>enable</Nullable> in Directory.Build.props",
    ),
)


FSHARP_WARNINGS_PRACTICE = Practice(
    name=PracticeName.WARNINGS,
    languages=frozenset({FSHARP}),
    requirements=always(*_FSHARP_WARNINGS),
    reads=(DOTNET_WARNING_SETTINGS.name,),
    scope=_projects_reached,
    words=Wording(
        kind=".NET analyzer settings",
        hint="turn on F# warnings with <WarnOn> (or --warnon:)",
    ),
)


WARNINGS_AS_ERRORS = Practice(
    name=PracticeName.WARNINGS_AS_ERRORS,
    languages=DOTNET_LANGUAGES,
    requirements=always(*_DOTNET_WARNINGS_AS_ERRORS),
    any_one=True,
    reads=(DOTNET_WARNING_SETTINGS.name,),
    scope=_projects_reached,
    words=Wording(
        kind="warnings as errors",
        searched="the MSBuild settings or CI configuration",
        hint="set <TreatWarningsAsErrors>true</TreatWarningsAsErrors> in Directory.Build.props",
    ),
)
