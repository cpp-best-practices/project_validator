# Clojure

Learn more: [Clojure](https://clojure.org/).

Recognised by `.clj`, `.cljs` and `.cljc` sources and by `deps.edn` (Clojure CLI), `project.clj` (Leiningen), `bb.edn`
(Babashka) and `shadow-cljs.edn`. A tool run through a CLI alias (`clojure -M:test`, `-X:test`, `-T:build test`) is
known by the alias name (`:test`, `:kaocha`, `:cloverage`, `:cljfmt`, `:nvd`).

## `tests-run`

`deftest`, `defspec` or speclj `describe` under `test/` or `spec/` (or `*_test.clj`, `*_spec.clj`), run by `clojure
-M:test`, `lein test`, `lein kaocha`, `kaocha`, `bb test` or `shadow-cljs compile test`.

## `coverage`

cloverage (forms and lines, the finest Clojure has): `lein cloverage` or `clojure -M:coverage`.

## `platform-matrix`

The toolchains are JDK versions, as for [JVM](jvm.md#platform-matrix). The Clojure version in `deps.edn` is a
dependency.

## `compiler-warnings`

clj-kondo run (`clj-kondo --lint src test`, `lein clj-kondo`, `clojure -M:clj-kondo`), and `*warn-on-reflection*` set
(`:global-vars` in `project.clj`, or `(set! *warn-on-reflection* true)` in the namespaces).

## `warnings-as-errors`

clj-kondo without `--fail-level error` (it fails on warnings by default).

## `code-formatting`

cljfmt (`cljfmt check`, `lein cljfmt check`, `clojure -M:cljfmt check`), `cljstyle check` or `zprint --check`. Settings:
`.cljfmt.edn`, `.cljstyle`, `.zprintrc`.

## `static-analysis`

clj-kondo; linters in `.clj-kondo/config.edn`.

## `copy-paste-detection`

jscpd with a `threshold`.

## `security-scanning`

semgrep failing on findings.

## `dependency-audit`

nvd-clojure (`clojure -M:nvd`, `lein nvd check`) or clj-watson.

## `committed-artifacts`

`.cpcache/`, `target/`, `.shadow-cljs/` and `.nrepl-port`.

## `vcs-ignore`

Those of the above the project's build systems write; `.nrepl-port` always.

## Not judged

`type-checking`; `function-limits` (lizard does not parse Clojure); `dependency-management` (no lock file); fuzzing and
mutation testing (no known tool); `ci-build-types`, `hardening`, `compiler-extensions` (no debug or release builds).
