# JVM

Learn more: [JVM](https://en.wikipedia.org/wiki/Java_virtual_machine), [Groovy](https://groovy-lang.org/),
[Java](https://dev.java/), [Kotlin](https://kotlinlang.org/).

Java, Kotlin and Groovy, recognised by `.java`, `.kt` and `.groovy` sources and Maven (`pom.xml`) or Gradle builds.
Tools that work on compiled classes (SpotBugs, JaCoCo, PIT) and Spotless judge Groovy too; javac's and kotlinc's
warning options and lizard do not. The Maven or Gradle build counts as CI configuration when CI runs it (`mvn verify`,
`gradle check`).

## `tests-run`

`@Test` methods, JUnit 3 `TestCase` classes, Kotest specs or Spock specifications (`extends Specification`) under
`src/test/java`, `src/test/kotlin` or `src/test/groovy` (or another test source set), run by `mvn test` / `verify` or
`gradle test` / `check` / `build`. Skipping the tests (`-DskipTests`, `-Dmaven.test.skip=true`, Gradle's `-x test`)
runs none.

## `fuzz-testing`

Jazzer fuzz tests (`@FuzzTest` methods, or `fuzzerTestOneInput` in `.java` or `.kt` files), run by the `jazzer` command
(with `--target_class`, a classpath option or a `.jar`), or by a Maven or Gradle test command (`mvn test`, `verify` or
`install`, `gradle test`, `check` or `build`) with `JAZZER_FUZZ=1` set in the step or job environment; without it only
the seed inputs run. jqwik and junit-quickcheck tests alone warn: they are property-based tests.

## `coverage`

JaCoCo (`jacoco:report`, `jacocoTestReport`, or `jacoco-maven-plugin` with its `report` goal bound when CI runs
`mvn verify`) or Kover (a `kover…Report` task, or its plugin when CI runs `gradle check`).

## `platform-matrix`

The toolchains are JDK versions. A test toolchain property overrides the JDK set up: `-Pmockito.test.java=11`,
`-Ptest.java.version=11`, `-Dsurefire.toolchain.version=11`.

## `compiler-warnings`

javac's `-Xlint:all`; a Kotlin-only project passes on Kotlin's default warnings. Read from `pom.xml` and every Gradle
script, convention plugins included (`buildSrc/src/main/kotlin/*.gradle.kts`).

## `warnings-as-errors`

`-Werror` for javac or kotlinc, maven-compiler-plugin's `<failOnWarning>true</failOnWarning>`, or Kotlin's
`allWarningsAsErrors`.

## `mutation-testing`

PIT, run by `mvn pitest:mutationCoverage`, the `pitest` Gradle task, `mvn verify` with the `pitest-maven` plugin and a
`mutationCoverage` goal bound, or a Gradle task that depends on `pitest` (the `info.solidsoft.pitest` plugin does not
attach it to `check`; add `check.dependsOn("pitest")`). `pitest:scmMutationCoverage` or `-DwithHistory` (Maven) counts
as running on the changes only.

## `code-formatting`

Spotless (`spotless:check`, `spotlessCheck`, or the plugin bound to `check` in pom.xml or applied in a Gradle build, run
by `mvn verify` or `gradle check`) and fmt-maven-plugin for Java and Kotlin; google-java-format
(`--set-exit-if-changed`) for Java; ktfmt (`--set-exit-if-changed`) and ktlint (without `-F`, or `ktlintCheck`) for
Kotlin. CI enforcement alone passes.

Spring Java Format counts where used (the `spring-javaformat-maven-plugin` `validate` goal bound to the build,
`spring-javaformat:validate`, or the `io.spring.javaformat` Gradle plugin, whose `checkFormat` runs with `check`), but
is never suggested.

## `function-limits`

Java: lizard in CI with a length limit, or Checkstyle with the `MethodLength` module. Kotlin: lizard, or detekt with
`LongMethod` active (on by default; `active: false` on the rule or the `complexity` rule set turns it off). A
`LongMethod` `threshold` of 1000 lines or more (`policy/thresholds.toml`) counts as not enforced. Checkstyle's `max` is
not read.

## `static-analysis`

SpotBugs (Java and Kotlin); PMD, Checkstyle and Error Prone (Java); detekt (Kotlin). Each runs by its goal or task
(`spotbugs:check`, `pmd:check`, `checkstyleMain`, `detekt`), or by its plugin bound to `check` in pom.xml or applied in
a Gradle script or convention plugin, run by `mvn verify` or `gradle check`. Error Prone runs on every build that
compiles. detekt's CLI counts as `detekt` or `detekt-cli`; it reaches the files its `--input` names, and a variable
there leaves its reach unknown.

## `security-scanning`

SpotBugs with Find Security Bugs, or PMD with its `category/java/security.xml` rules, run in CI (a setting alone does
not count). CodeQL, GitLab SAST or semgrep count too.

## `dependency-management`

Maven: `--strict-checksums` (in `.mvn/maven.config` or on a CI command line). Gradle: a committed
`gradle/verification-metadata.xml` or `gradle.lockfile`.

## `dependency-audit`

OWASP dependency-check (`dependency-check:check`, `dependency-check-maven` bound to `check` or `aggregate` and run by
`mvn verify`, `dependencyCheckAnalyze`, its CLI, or its action). The Gradle plugin adds no task to `check`.

## `committed-artifacts`

`*.class`, plus Maven's `target/` or Gradle's `build/` and `.gradle/`.

## `vcs-ignore`

Maven's `target/` or Gradle's `build/`.
