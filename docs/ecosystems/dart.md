# Dart

Learn more: [Dart](https://dart.dev/).

Dart and Flutter, recognised by `.dart` sources and pub's `pubspec.yaml` (each `workspace:` package is its own unit).
`flutter test`, `flutter analyze` and a Flutter SDK count wherever `dart test`, `dart analyze` and a Dart SDK do. A
`build/` next to a pubspec is never read.

Not applicable: checks needing a C-family compiler (hardening, build types, extensions, sanitizers), type checking,
fuzz and mutation testing (no known tool).

## `tests-run`

`test()`, `testWidgets()` or `group()` calls in `test/**/*_test.dart` (or `integration_test/`), run by `dart test`,
`flutter test`, `dart run test` or `very_good test` (also in reactivecircus/android-emulator-runner's `script`, where
a `cd` holds only to the line's end). Example tests (`example/integration_test/`) count only when CI runs them in the
example's directory (`cd example && flutter test integration_test/`).

## `coverage`

Branch coverage: `dart test --coverage=<dir>` or `flutter test --coverage` with `--branch-coverage` (Dart 2.17+);
without it, lines only. `dart run coverage:test_with_coverage` is the same; `very_good test --coverage` counts lines.

## `platform-matrix`

The toolchains are Dart or Flutter SDK versions: dart-lang/setup-dart's `sdk` (`3.5`, `stable`; default stable),
subosito/flutter-action's `flutter-version`, or its `channel` (default `stable`), and the `dart:3.5` and cirruslabs
Flutter images.

## `compiler-warnings`

Both: a lint set included in `analysis_options.yaml` (`package:lints/recommended.yaml`, `flutter_lints`,
`very_good_analysis`, `lint/strict`, `dart_flutter_team_lints`; a value or a list) or rules under `linter: rules:`,
and `dart analyze` (or `flutter analyze`) in CI.

## `warnings-as-errors`

`dart analyze --fatal-infos` (errors and warnings are already fatal). `flutter analyze` is fatal on both by default,
unless given `--no-fatal-infos` or `--no-fatal-warnings`. The last of `--fatal-infos` and `--no-fatal-infos` wins.

## `code-formatting`

`dart format --set-exit-if-changed` (with `--output=none`). Plain `dart format` rewrites; `--output=none` alone only
lists.

## `static-analysis`

`dart analyze` (or `flutter analyze`; lints and `analyzer:` settings in `analysis_options.yaml`), custom_lint
(`dart run custom_lint`) or DCM (`dcm analyze`).

## `security-scanning`

semgrep; CodeQL and GitLab SAST do not read Dart.

## `dependency-audit`

osv-scanner or trivy (they read `pubspec.lock`); snyk and GitLab Dependency Scanning do not.

## `dependency-management`

An application (`publish_to: none`) commits `pubspec.lock`; a publishable package without one passes.

## `committed-artifacts`

`.dart_tool/` and `build/`.

## `vcs-ignore`

`.dart_tool/`; also worth ignoring: `build/`, `coverage/`.

## `function-limits`

lizard in CI with a length limit.
