# PHP

Learn more: [PHP](https://www.php.net/).

Recognised by `.php` sources and `composer.json`. Composer scripts CI runs (`composer test`) are read.

## `tests-run`

`*Test.php` files with PHPUnit or Pest tests, run by phpunit, pest, paratest, `php artisan test` or `composer test`.

## `coverage`

PHPUnit, Pest or ParaTest with `--path-coverage` (or `pathCoverage="true"` in the configuration, with a report):
branches and paths, so the path bonus too. Line coverage alone does not count.

## `platform-matrix`

The toolchains are PHP versions.

## `compiler-warnings`

`error_reporting` `-1` or `E_ALL` while testing, in `phpunit.xml`, `php.ini` or CI.

## `warnings-as-errors`

PHPUnit's `failOnWarning`, `failOnNotice` and `failOnDeprecation`, all three (or `failOnAllIssues`), in `phpunit.xml` or
as `--fail-on-*` options.

## `type-checking`

PHPStan or Psalm. Strict mode: PHPStan `level` 8 or higher, or Psalm `errorLevel` 1 or 2.

## `mutation-testing`

Infection (`infection.json5` or `infection.json`). It counts only with a minimum MSI (`--min-msi`, `--min-covered-msi`,
`minMsi` or `minCoveredMsi`). Changes only: `--git-diff-filter` or `--git-diff-lines`.

## `code-formatting`

`php-cs-fixer check` (or `fix --dry-run`), phpcs or `pint --test`.

## `function-limits`

lizard, or PHPMD's `codesize` rule `ExcessiveMethodLength`.

## `static-analysis`

PHPStan, Psalm, PHPMD or Phan.

## `copy-paste-detection`

PMD CPD (`pmd cpd`) or jscpd with a `threshold`.

## `security-scanning`

Psalm's taint analysis (`--taint-analysis`, or `runTaintAnalysis` in `psalm.xml`), or phpcs with phpcs-security-audit;
semgrep failing on findings.

## `dependency-management`

A committed `composer.lock`, unless the package is a `"type": "library"`.

## `dependency-audit`

`composer audit`, or `roave/security-advisories` required where CI installs packages.

## `license`

`license` in `composer.json`.

## `committed-artifacts`

A top-level `vendor/`, `.phpunit.cache/` and `.phpunit.result.cache`.

## `vcs-ignore`

`vendor/`.
