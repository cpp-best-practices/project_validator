# .NET

Learn more: [.NET](https://dotnet.microsoft.com/), [C#](https://learn.microsoft.com/en-us/dotnet/csharp/),
[F#](https://fsharp.org/).

C# and F#, recognised by `.cs` and `.fs` sources and MSBuild project and solution files. Project files and
`Directory.Build.props` count as CI configuration when CI builds.

## `tests-run`

A test project referencing `Microsoft.NET.Test.Sdk` (or `MSTest.Sdk`) with `[Fact]`, `[Test]` or `[TestMethod]`
tests, run by `dotnet test` in CI or in a Cake task CI runs (`dotnet cake`, `dotnet-cake` or
`dotnet tool run dotnet-cake`, with `--target` or the default target, whose `DotNetTest` runs `dotnet test`). A
`--filter` no test name matches (`--filter NoSuchTest`, `Name=NoSuchTest`) runs no test.

## `fuzz-testing`

SharpFuzz targets (`.cs` or `.fs` files calling `Fuzzer.Run`, `Fuzzer.OutOfProcess.Run` or `Fuzzer.LibFuzzer.Run`) run
in CI by `libfuzzer-dotnet`, or by `afl-fuzz` with `dotnet` or a `.dll` after `--`. `sharpfuzz` only instruments, so
it is not a run. FsCheck tests alone warn: they are property-based tests.

## `coverage`

coverlet (`dotnet test --collect "XPlat Code Coverage"`, `CollectCoverage=true` on the command line or in MSBuild
settings, a `.runsettings` file adding the collector, or the `coverlet` console tool), `dotnet-coverage collect` or
`dotnet test --coverage`.

## `platform-matrix`

The toolchains are .NET SDK versions.

## `compiler-warnings`

C#: `AnalysisMode` (or `AnalysisLevel`) Recommended or All, `EnforceCodeStyleInBuild`, and `Nullable` `enable`, in a
project file or `Directory.Build.props`. F#-only: more compiler warnings (`<WarnOn>`, `--warnon:`). An `.editorconfig`
or `.globalconfig` covering every C# project with `dotnet_analyzer_diagnostic.severity = none`, or `RunAnalyzers`
false, counts as not enforced; a single category's line (`category-Style`) is noted, and the settings still count.

## `warnings-as-errors`

`TreatWarningsAsErrors` or `-warnaserror`.

## `mutation-testing`

Stryker.NET (`dotnet stryker`; settings in `stryker-config.json`). `dotnet stryker --since` (or `--since:<branch>`)
counts as running on the changes only.

## `code-formatting`

C#: `dotnet format --verify-no-changes` (settings in `.editorconfig`) or `csharpier check` (or `--check`). F#:
`fantomas --check`. Directly or as `dotnet` local tools. CI enforcement alone passes.

## `function-limits`

lizard in CI with a length limit. F# is skipped: no known tool limits F# function length.

## `static-analysis`

C#: an analyzer package beyond the SDK's (Roslynator, SonarAnalyzer, StyleCop.Analyzers or Meziantou.Analyzer)
referenced by a project or `Directory.*.props`, with CI building (`dotnet build`, `test`, `pack`, `publish`,
`msbuild`). F#: FSharpLint (`dotnet fsharplint lint`). `<RunAnalyzers>false</RunAnalyzers>`,
`<EnableNETAnalyzers>false</EnableNETAnalyzers>` or `<AnalysisMode>None</AnalysisMode>` in every C# project (or a
`Directory.Build.props` above it) turns all analyzers off, the security analyzers too: the result says they check
nothing. `NoWarn` turns off only the rules it names.

## `security-scanning`

The analyzers' Security category (`AnalysisModeSecurity`, or `category-Security` severity warning or error in
`.editorconfig` or `.globalconfig`), or Security Code Scan, with CI building; a setting nothing in CI reads does not
count. CodeQL, GitLab SAST or semgrep count too.

## `dependency-management`

Committed `packages.lock.json` files lock NuGet `PackageReference`s.

## `dependency-audit`

`NuGetAuditMode` `all` in the MSBuild files, with CI restoring or building, or `dotnet list package --vulnerable`.

## `license`

`PackageLicenseExpression`.

## `committed-artifacts`

`obj/`, `*.dll`, `*.pdb` and `*.nupkg`.

## `vcs-ignore`

`bin/` or `obj/`.

`hardening` is not judged for .NET yet.
