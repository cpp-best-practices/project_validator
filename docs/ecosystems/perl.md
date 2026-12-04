# Perl

Learn more: [Perl](https://www.perl.org/).

Recognised by `.pm` modules and distribution build files: `Makefile.PL` (ExtUtils::MakeMaker), `Build.PL`
(Module::Build), `dist.ini` (Dist::Zilla) and `cpanfile`. In a Perl project, `.pl`, `.t` and `.psgi` files are Perl;
POD and XS files belong to the distribution but are not Perl.

## `tests-run`

Test::More or Test2 tests, or scripts printing TAP themselves (`print "1..54\n"`), in `t/*.t` (or `xt/`), run by
`prove`, `make test`, `./Build test`, `dzil test`, `minil test`, `yath test`, a Module::Build action that
`depends_on('test')` (`./Build authortest`), or Devel::Cover's `cover -test`.

## `coverage`

Devel::Cover (statements and branches; conditions are the bonus): `cover -test`, `cover -report` after the tests, or
tests run with `HARNESS_PERL_SWITCHES=-MDevel::Cover`.

## `platform-matrix`

The toolchains are Perl versions: shogo82148/actions-setup-perl's `perl-version`, a `perl:` image, or
`perlbrew install`.

## `compiler-warnings`

Every module, script and `.psgi` starts with `use strict` and `use warnings`, or a module implying them (Moose, Moo,
Mouse, Modern::Perl, Mojo::Base, Test2::V0, Test::Most, Test::Class::Most, `use v5.36`, or a project bundle calling
`strict->import` and `warnings->import`; `use v5.12` implies strict only); and perlcritic runs in CI (or
Test::Perl::Critic in the tests). Modules under `t/`, `xt/`, `corpus/` and `inc/` are exempt.

## `warnings-as-errors`

`use warnings FATAL => 'all'` in the modules, or Test::Warnings (Test::NoWarnings, Test::FailWarnings) in the tests or
a test class under `t/lib` they load.

## `code-formatting`

perltidy `--assert-tidy` or `tidyall --check-only` (`perltidy -b` and `tidyall -a` only rewrite). Settings in
`.perltidyrc`; perltidy has a default without it.

## `static-analysis`

perlcritic (directly, via tidyall, or via a test using Test::Perl::Critic), with the policies in `.perlcriticrc`
(severity 5 without).

## `dependency-audit`

cpan-audit (CPAN::Audit): `cpan-audit deps .`.

## `function-limits`

lizard in CI with a length limit.

## `committed-artifacts`

`blib/` and `MYMETA.*` (MakeMaker or Module::Build), `_build/` (Module::Build), `local/` beside a cpanfile (Carton),
and `cover_db/` (Devel::Cover).

## `license`

dist.ini's `license` (a Software::License name mapped to SPDX: `Perl_5` is `Artistic-1.0-Perl OR GPL-1.0-or-later`).
Without a license file it stands in for one (Dist::Zilla writes LICENSE at build time), with a warning.

## `vcs-ignore`

What the build systems write: `blib/`, `MYMETA.*`, `cover_db/` for MakeMaker; `_build/` too for Module::Build;
`local/` beside a cpanfile. Without a build system, only `cover_db/`.

## Not judged

`hardening`, `compiler-extensions`, `ci-build-types` (interpreted) and `type-checking` (dynamically typed); no known
security scanner, fuzzer or mutation tool reads Perl; Carton's `cpanfile.snapshot` (`dependency-management`) is not
judged yet.
