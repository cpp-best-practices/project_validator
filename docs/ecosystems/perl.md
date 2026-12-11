# Perl

Learn more: [Perl](https://www.perl.org/).

Recognised by `.pm` modules and `Makefile.PL` (ExtUtils::MakeMaker), `Build.PL` (Module::Build), `dist.ini`
(Dist::Zilla) or `cpanfile`. In a Perl project, `.pl`, `.t` and `.psgi` files are Perl.

## `tests-run`

Test::More or Test2 tests, or scripts printing TAP, in `t/*.t` (or `xt/`), run by `prove`, `make test`, `./Build test`,
`dzil test`, `minil test`, `yath test` or `cover -test`.

## `coverage`

Devel::Cover (statements and branches; conditions are the bonus): `cover -test`, `cover -report` after the tests, or
`HARNESS_PERL_SWITCHES=-MDevel::Cover`.

## `platform-matrix`

The toolchains are Perl versions: shogo82148/actions-setup-perl's `perl-version`, a `perl:` image, or `perlbrew
install`.

## `compiler-warnings`

Every module, script and `.psgi` outside `t/`, `xt/`, `corpus/` and `inc/` starts with `use strict` and `use warnings`
or a module implying them (Moose, Moo, Mojo::Base, Modern::Perl, `use v5.36`, ...), and perlcritic runs (or
Test::Perl::Critic in the tests).

## `warnings-as-errors`

`use warnings FATAL => 'all'` in the modules, or Test::Warnings (Test::NoWarnings, Test::FailWarnings) in the tests.

## `code-formatting`

`perltidy --assert-tidy` or `tidyall --check-only`; `.perltidyrc`.

## `static-analysis`

perlcritic (directly, via tidyall or Test::Perl::Critic); policies in `.perlcriticrc` (severity 5 without).

## `copy-paste-detection`

PMD CPD (`pmd cpd`) or jscpd with a `threshold`.

## `dependency-audit`

`cpan-audit deps .`.

## `function-limits`

lizard.

## `committed-artifacts`

`blib/`, `MYMETA.*`, `_build/` (Module::Build), `local/` beside a cpanfile, and `cover_db/`.

## `license`

dist.ini's `license` (a Software::License name mapped to SPDX). Without a license file it stands in for one, with a
warning.

## `vcs-ignore`

Those of the above the project's build systems write; `cover_db/` always.

## Not judged

`hardening`, `compiler-extensions`, `ci-build-types`, `type-checking`; security scanning, fuzzing and mutation testing
(no known tool); `dependency-management` (Carton's `cpanfile.snapshot` is not judged yet).
