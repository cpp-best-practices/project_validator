# Dart

Learn more: [Dart](https://dart.dev/).

Dart and Flutter, recognised by `.dart` sources and `pubspec.yaml` (each `workspace:` package is a unit). `flutter
test`, `flutter analyze` and a Flutter SDK count wherever Dart's do.

## `tests-run`

`test()`, `testWidgets()` or `group()` in `test/**/*_test.dart` (or `integration_test/`), run by `dart test`, `flutter
test`, `dart run test` or `very_good test`. An example's tests count only when CI runs them in its directory.

## `coverage`

Branches: `dart test --coverage=<dir>`, `flutter test --coverage` or `dart run coverage:test_with_coverage`, each with
`--branch-coverage`; without it, and with `very_good test --coverage`, lines only.

## `platform-matrix`

The toolchains are Dart or Flutter SDK versions: dart-lang/setup-dart's `sdk`, subosito/flutter-action's
`flutter-version` or `channel`, and the `dart:` and cirruslabs Flutter images.

## `compiler-warnings`

Both a lint set in `analysis_options.yaml` (an included `package:lints/recommended.yaml`, `flutter_lints`,
`very_good_analysis`, ..., or rules under `linter: rules:`) and `dart analyze` in CI.

## `warnings-as-errors`

`dart analyze --fatal-infos`. `flutter analyze` is fatal by default, unless given `--no-fatal-infos` or
`--no-fatal-warnings`.

## `code-formatting`

`dart format --set-exit-if-changed`; `--output=none` alone only lists.

## `static-analysis`

`dart analyze` (settings in `analysis_options.yaml`), custom_lint (`dart run custom_lint`) or DCM (`dcm analyze`).

## `copy-paste-detection`

PMD CPD (`pmd cpd`) or jscpd with a `threshold`.

## `security-scanning`

semgrep failing on findings.

## `dependency-audit`

osv-scanner or trivy (they read `pubspec.lock`).

## `dependency-management`

An application (`publish_to: none`) commits `pubspec.lock`; a publishable package need not.

## `committed-artifacts`

`.dart_tool/` and `build/`.

## `vcs-ignore`

`.dart_tool/`.

## `function-limits`

lizard.

## Not judged

Hardening, build types, extensions, sanitizers, type checking, fuzzing and mutation testing.
