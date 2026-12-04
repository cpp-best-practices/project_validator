# PHP

Learn more: [PHP](https://www.php.net/).

Recognised by `.php` sources and Composer (`composer.json`). Composer scripts CI runs (`composer test`) count as CI
configuration.

## `tests-run`

`*Test.php` files with PHPUnit or Pest tests, run by phpunit, pest, paratest, `php artisan test` or `composer test`. A
`--filter` matching no test name (`--filter NoSuchTest`) runs no test.

## `coverage`

PHPUnit (or Pest, ParaTest) with `--path-coverage` (or `pathCoverage="true"` in its configuration, with a report):
branch and path coverage, which also earns the path bonus. Line coverage alone does not count.

## `platform-matrix`

The toolchains are PHP versions.

## `compiler-warnings`

`error_reporting` `-1` or `E_ALL` while testing, in `phpunit.xml`, `php.ini` or CI.

## `warnings-as-errors`

PHPUnit's `failOnWarning`, `failOnNotice` and `failOnDeprecation` (or `failOnAllIssues`), in phpunit.xml or as
`--fail-on-*` options. All three are needed; the failure names those missing.

## `type-checking`

PHPStan or Psalm. Bonus for strict mode: PHPStan `level` 8 or higher (configuration or `--level`), or Psalm
`errorLevel` 1 or 2.

## `mutation-testing`

Infection (`infection` or `vendor/bin/infection`, also via a Composer script; settings in `infection.json5`,
`infection.json`, or either with `.dist`). `--git-diff-filter` or `--git-diff-lines` counts as running on the changes
only.

## `code-formatting`

`php-cs-fixer check` (or `fix --dry-run`), phpcs or `pint --test`. CI enforcement alone passes; phpcbf and
`php-cs-fixer fix` only rewrite files.

## `function-limits`

lizard in CI with a length limit, or PHPMD with the `codesize` rule `ExcessiveMethodLength`, named on the command line
or in its rule set (`phpmd.xml`, or the one the command names) and not excluded.

## `static-analysis`

PHPStan, Psalm, PHPMD or Phan.

## `security-scanning`

Psalm's taint analysis (`--taint-analysis`, or `runTaintAnalysis` in `psalm.xml`), or phpcs with
phpcs-security-audit, run in CI (a setting alone does not count). GitLab SAST or semgrep count too; CodeQL does not
analyse PHP.

## `dependency-management`

A committed `composer.lock` for dependencies in `composer.json` (other than `php` and extensions), unless it is a
`"type": "library"`.

## `dependency-audit`

`composer audit`, or `roave/security-advisories` required where CI installs packages (`composer install` or
`update`).

## `license`

`license` in `composer.json`.

## `committed-artifacts`

A top-level `vendor/`, `.phpunit.cache/` and `.phpunit.result.cache`.

## `vcs-ignore`

`vendor/`.
