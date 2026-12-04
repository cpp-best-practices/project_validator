# Clojure

Learn more: [Clojure](https://clojure.org/).

Recognised by `.clj`, `.cljs` and `.cljc` sources and by `deps.edn` (Clojure CLI), `project.clj` (Leiningen), `bb.edn`
(Babashka) and `shadow-cljs.edn`. In a Clojure project, `.bb` scripts are Clojure and EDN files belong to it.
`.cpcache`, `target` beside a build file and `.shadow-cljs` are build trees.

A tool run through a Clojure CLI alias (`clojure -M:test`, `-X:test`, `-T:build test`) is known by the alias name
(`:test`, `:kaocha`, `:cloverage`, `:cljfmt`, `:nvd`).

## `tests-run`

`deftest` (clojure.test), `defspec` or speclj `describe` under `test/` or `spec/` (or `*_test.clj`, `*_spec.clj`), run
by `clojure -M:test` (an alias named for tests, kaocha or coverage), `lein test`, `lein kaocha`, `kaocha`, `bb test`,
or `shadow-cljs compile test`. `lein with-profile P <task>` and project.clj `:aliases` run the task they name.

## `coverage`

cloverage (forms and lines, the finest Clojure has): `lein cloverage` or its CLI alias (`clojure -M:coverage`).

## `platform-matrix`

The toolchains are JDK versions, as for the JVM profile (`actions/setup-java`'s `java-version`, a `temurin:` image).
The Clojure version in `deps.edn` is a dependency, not a toolchain.

## `compiler-warnings`

clj-kondo in CI (`clj-kondo --lint src test`, `lein clj-kondo`, `clojure -M:clj-kondo`; installing it via
setup-clojure's `clj-kondo:` input is not running it), and `*warn-on-reflection*` set (`:global-vars` in
`project.clj`, or `(set! *warn-on-reflection* true)` in the namespaces).

## `warnings-as-errors`

clj-kondo without `--fail-level error` (it fails on warnings by default).

## `code-formatting`

cljfmt (`cljfmt check`, `lein cljfmt check`, `clojure -M:cljfmt check`; `fix` only rewrites), cljstyle (`check`) or
zprint (`--check`). Settings in `.cljfmt.edn`, `.cljstyle` or `.zprintrc`; each has a default.

## `static-analysis`

clj-kondo, with the linters in `.clj-kondo/config.edn` (its defaults without).

## `security-scanning`

semgrep (CodeQL and GitLab SAST do not read Clojure).

## `dependency-audit`

nvd-clojure (`clojure -M:nvd`, `lein nvd check`) or clj-watson.

## `committed-artifacts`

`.cpcache/` (CLI), `target/` (Leiningen and tools.build), `.shadow-cljs/`, and `.nrepl-port`.

## `vcs-ignore`

Those of the above the project's build systems write; `.nrepl-port` always.

## Not judged

`type-checking` (dynamically typed); `function-limits` (lizard does not parse Clojure); `dependency-management`
(`deps.edn` and `project.clj` pin versions, no lock file); no known fuzzer or mutation tool; `ci-build-types`,
`hardening`, `compiler-extensions` (the JVM has no debug or release builds).
