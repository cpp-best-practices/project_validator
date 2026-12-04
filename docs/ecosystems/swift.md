# Swift

Learn more: [Swift](https://www.swift.org/).

Recognised by `.swift` sources, SwiftPM (`Package.swift`), Xcode projects or Bazel (Swift test rules, `swift_test` or
a rule listing Swift sources, run by `bazel test`, as for [C++](cpp.md)). `Package.swift` and Xcode build settings and
schemes count as CI configuration.

## `tests-run`

`XCTestCase` classes or Swift Testing `@Test` functions, run by `swift test` or `xcodebuild test`.

## `fuzz-testing`

libFuzzer targets (`.swift` files with `@_cdecl("LLVMFuzzerTestOneInput")`, built with `-sanitize=fuzzer`), run in CI
as a product under `.build/` with a libFuzzer option (`.build/debug/AppFuzz -max_total_time=30`); `swift build` alone
is not a run. SwiftCheck tests alone warn: they are property-based tests.

## `coverage`

Region coverage (Swift measures no branches): `swift test --enable-code-coverage`, or `xcodebuild test` with
`-enableCodeCoverage YES` or a scheme or test plan with coverage on.

## `platform-matrix`

The toolchains are Swift or Xcode versions.

## `ci-build-types`

Every OS/toolchain combination builds debug and release (SwiftPM's `-c release` or its debug default, or xcodebuild's
`-configuration`), each with and without sanitizers.

## `sanitizers`

SwiftPM with a sanitizer (`swift test --sanitize=address`, `thread` or `undefined`), or xcodebuild with
`-enableAddressSanitizer YES` or `-enableThreadSanitizer YES`.

## `compiler-warnings`

SwiftLint running, and complete concurrency checking: Swift 6 language mode, `-strict-concurrency=complete`,
`StrictConcurrency`, or Xcode's `SWIFT_STRICT_CONCURRENCY = complete`.

## `warnings-as-errors`

`-warnings-as-errors`, SwiftPM's `treatAllWarnings(as: .error)` or Xcode's `SWIFT_TREAT_WARNINGS_AS_ERRORS = YES`.

## `hardening`

No build uses `-Ounchecked` or unchecked exclusivity.

## `mutation-testing`

Muter (`muter`, settings in `muter.conf.yml`).

## `code-formatting`

`swift format lint --strict` (or `swift-format lint -s`; plain `lint` only warns) or `swiftformat --lint`. CI
enforcement alone passes; `swift format -i` and `swiftformat` only rewrite files.

## `security-scanning`

CodeQL, GitLab SAST or semgrep in CI.

## `function-limits`

lizard in CI with a length limit, or SwiftLint with `function_body_length` on (the default; naming it in
`disabled_rules`, or leaving it out of `only_rules`, turns it off). A limit of 1000 or more (`policy/thresholds.toml`)
counts as not enforced.

## `static-analysis`

SwiftLint (`swiftlint`, not fixing), or its build tool plugin when CI builds the package. `only_rules: []` checks
nothing. A `disabled_rules` list naming every rule is not detected.

## `dependency-management`

An application (an Xcode project, or a package with an executable) commits `Package.resolved`.

## `dependency-audit`

Only multi-ecosystem scanners: osv-scanner, `trivy fs`, `snyk test`.

## `committed-artifacts`

SwiftPM's `.build/`, Xcode's `xcuserdata/` and `DerivedData/`.

## `vcs-ignore`

SwiftPM's `.build/`, or Xcode's `xcuserdata/` or `DerivedData/`.
