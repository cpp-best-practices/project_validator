- **CodeQL autobuild:** CodeQL's `autobuild` is read as the build its documented order picks (a build script, autotools,
  CMake, make; `dotnet build`; Gradle, Maven; `go build`), and as nothing for interpreted languages, instead of an
  unknown action.
