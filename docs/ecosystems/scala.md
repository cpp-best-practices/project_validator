# Scala

Learn more: [Scala](https://www.scala-lang.org/).

Recognised by `.scala` sources and sbt (`*.sbt`), Mill (`build.mill`, `build.sc`) or scala-cli (`project.scala`)
builds. `.sc` scripts count as Scala once the project is Scala. `target/`, `out/` and `.scala-build/` are never read.

One command may run several tasks: `sbt coverage test coverageReport`, `sbt "scalafixAll --check"`,
`sbt "; core/test; Test/scalafmtCheck"` (scopes and cross-building `+` are dropped; `++3.3.5` only switches version),
`mill __.fix --check + __.compile` (the selector's last segment is the task), `scala-cli test .` (or the `scala`
runner, Scala 3.5+). The rules below are about the task, however it is run.

Not applicable: checks needing a C-family compiler (hardening, build types, extensions, sanitizers), type checking,
fuzz and mutation testing (no known tool), and dependency management (sbt, Mill and scala-cli lock nothing).

## `tests-run`

munit, ScalaTest, specs2, utest, ZIO Test or ScalaCheck suites under `src/test/scala` (or Mill's `test/src`), found by
import or base suite, run by `sbt test` (`testOnly`, `testQuick`), `mill __.test` or `scala-cli test`.

## `coverage`

scoverage (statements and branches): `sbt coverage test coverageReport` (or `coverageAggregate`), or Mill's
`__.scoverage.xmlReport` (`htmlReport`, `consoleReport`). sbt-jacoco (`sbt jacoco`) counts too.

## `platform-matrix`

The toolchains are JDK versions (as for the JVM profile: `java-version`, JDK images, coursier's `jvm` input) and the
Scala versions a job switches to (`sbt ++3.3.5 test`, `scala-cli --scala 3.3.5`, `-S 3.3.5`, a `scala-version`
input) or cross-builds (`sbt +test`, `mill __.test`) with the build's versions (`crossScalaVersions :=
Seq("2.13.16", "3.3.5")`, Mill's `Cross[Module]("2.13.16", "3.3.5")`). A job naming both runs each Scala version on
each JDK; one naming no Scala version counts only its JDKs.

## `compiler-warnings`

`-deprecation`, `-feature` and `-Xlint` (Scala 2) or `-Wunused`/`-Wall` (Scala 3) in `scalacOptions` (sbt or Mill
build, or scala-cli's `//> using options`), or sbt-tpolecat (also bundled by sbt-typelevel and sbt-http4s-org).

## `warnings-as-errors`

`-Werror` (or `-Xfatal-warnings`) in `scalacOptions`; sbt-tpolecat's CI mode (`SBT_TPOLECAT_CI=true` in CI, or
`tpolecatDefaultOptionsMode := CiMode`); or sbt-typelevel (or sbt-http4s-org) built on GitHub Actions, unless the
build sets `ThisBuild / tlFatalWarnings := false` (one project turning it off leaves the rest).

## `code-formatting`

scalafmt, with a `.scalafmt.conf` naming its version, failing on a file it would change: `sbt scalafmtCheckAll`
(`scalafmtCheck`, `scalafmtSbtCheck`), `scalafmt --check` (`--test`, `--list`), Mill's `__.checkFormat`
(`checkFormatAll`) or `scala-cli fmt --check`. `scalafmtAll`, `scalafmt`, `__.reformat` and plain `scala-cli fmt` only
rewrite.

## `static-analysis`

scalafix with rules in `.scalafix.conf`: `sbt "scalafixAll --check"` (or `scalafix`), Mill's `__.fix --check`.

## `security-scanning`

semgrep or GitLab SAST; CodeQL does not analyse Scala.

## `dependency-audit`

sbt-dependency-check (`sbt dependencyCheck`, `dependencyCheckAggregate`), snyk or GitLab Dependency Scanning;
osv-scanner and trivy read no sbt build.

## `committed-artifacts`

sbt's `target/`, Mill's `out/`, scala-cli's `.scala-build/`.

## `vcs-ignore`

`target/`, `out/` or `.scala-build/`; also worth ignoring: `.bsp/`, `.bloop/`, `.metals/`.

## `function-limits`

lizard in CI with a length limit.
