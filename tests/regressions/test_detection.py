"""Expected failures for detection bugs the corpus audit found (upstream #182 to #189, #228, #230, #283): which
languages, roles, units and CI jobs the validator sees in a project. Each test asserts the correct behaviour; it starts
passing (an "unexpected success") when the bug is fixed, and its decorator goes."""

from __future__ import annotations

import json
import unittest
from collections.abc import Mapping

from project_validator.checks.committed_artifacts import committed_artifacts
from project_validator.checks.data_wellformed import data_wellformed
from project_validator.checks.schema_declared import schema_declared
from project_validator.checks.static_analysis import static_analysis
from project_validator.checks.tests_run import tests_run
from project_validator.core import Check, Result, Status
from project_validator.facts.auxiliary import STRAY, AuxiliaryCode, Selectors
from project_validator.facts.jobs import Job
from project_validator.facts.roles import fixture_data, role
from project_validator.project_map import ProjectStructure
from project_validator.questions.testing import tests
from tests.layouts.openapi import OPENAPI
from tests.layouts.xml_schemas import XSD
from tests.support import GITHUB_WORKFLOW, ci_jobs, github_job, github_steps, make_context, temp_project

RUST = {
    "Cargo.toml": '[package]\nname = "shop"\nversion = "0.1.0"\n',
    "src/lib.rs": "#[test]\nfn t() { assert!(true); }\n",
}
PYTHON = {"pyproject.toml": "[project]\nname = 'x'\n", "src/x.py": "", "Makefile": "lint:\n\truff check .\n"}
JAVA = {"pom.xml": "<project/>\n", "src/main/java/Main.java": "class Main {}\n"}
MAVEN_TEST_RESOURCE = "src/test/resources/broken.json"
# A `flutter create` output: the pubspec's `flutter:` section and the generated platform runners beside it.
FLUTTER = {
    "pubspec.yaml": "name: shop\nenvironment:\n  sdk: ^3.5.0\ndependencies:\n  flutter:\n    sdk: flutter\nflutter:\n"
    "  uses-material-design: true\n",
    "lib/main.dart": "void main() { assert true; }\n",
    "linux/CMakeLists.txt": "cmake_minimum_required(VERSION 3.13)\nproject(runner LANGUAGES CXX)\n",
    "linux/flutter/generated_plugin_registrant.cc": '#include "generated_plugin_registrant.h"\n',
    "ios/Runner.xcodeproj/project.pbxproj": "// !$*UTF8*$!\n",
    "ios/RunnerTests/RunnerTests.swift": (
        "import XCTest\nclass RunnerTests: XCTestCase { func testExample() { XCTAssertTrue(true) } }\n"
    ),
    "android/app/src/main/kotlin/com/example/shop/MainActivity.kt": "package com.example.shop\nclass MainActivity\n",
}
# http4s's flake: a developer shell for sbt, with no `packages` or `checks` output.
DEV_SHELL_FLAKE = (
    "{\n  outputs = { self, nixpkgs }: let pkgs = nixpkgs.legacyPackages.x86_64-linux; in {\n"
    "    devShell.x86_64-linux = pkgs.mkShell { packages = [ pkgs.cargo ]; };\n"
    "    devShells.x86_64-linux.default = pkgs.mkShell { packages = [ pkgs.cargo ]; };\n  };\n}\n"
)
SHELL_NIX = "{ pkgs ? import <nixpkgs> {} }: pkgs.mkShell { }\n"
# Racket's multi-package convention (typed-racket, koyo, scribble): a meta-package, a -lib and a -test package.
RACKET_PACKAGES = {
    "foo/info.rkt": '#lang info\n(define collection \'multi)\n(define deps \'("foo-lib" "foo-test"))\n',
    "foo-lib/info.rkt": '#lang info\n(define collection "foo")\n(define deps \'("base"))\n',
    "foo-lib/foo.rkt": "#lang racket/base\n(provide total)\n(define (total xs) (apply + xs))\n",
    "foo-test/info.rkt": '#lang info\n(define collection "tests")\n(define pkg-desc "tests for \\"foo\\"")\n',
    "foo-test/foo-test.rkt": "#lang racket/base\n(module+ test\n  (require rackunit foo)\n"
    "  (check-equal? (total '(1)) 1))\n",
}
BARE_XSD = XSD.replace(' xmlns="urn:example:catalog"\n           targetNamespace="urn:example:catalog"', "")
DART_TEST = "import 'package:test/test.dart';\nvoid main() {\n  test('adds', () {});\n}\n"
# h3's 32-bit sanitizer job: clang by `CC`, and gcc only named by the multilib package it installs.
CLANG_MULTILIB = {
    "runs-on": "ubuntu-latest",
    "env": {"CC": "clang"},
    "steps": [
        {"run": "sudo apt-get install gcc-multilib libc6-dev-i386"},
        {"run": "cmake -DCMAKE_C_FLAGS=-fsanitize=address -B build"},
        {"run": "cmake --build build"},
    ],
}


def _result(check: Check, files: Mapping[str, str]) -> Result:
    """What `check` says of a throw-away project of `files`."""
    with temp_project(files) as root:
        return check.run(make_context(root))


def _structure(files: Mapping[str, str]) -> ProjectStructure:
    """The map of a throw-away project of `files`."""
    with temp_project(files) as root:
        return make_context(root).structure


def _root_unit_languages(files: Mapping[str, str]) -> frozenset[str]:
    [root] = (unit for unit in _structure(files).units if unit.directory == ".")
    return root.languages


def _root_unit_tests(files: Mapping[str, str], language: str) -> tuple[str, ...]:
    """The test files of `language` the root unit of a throw-away project of `files` is said to have."""
    with temp_project(files) as root:
        [answer] = (unit for unit in tests(language, make_context(root).facts).units if unit.unit == ".")
    return answer.definitions()


def _job(files: Mapping[str, str]) -> Job:
    [job] = ci_jobs(files)
    return job


class AuxiliaryLanguageTests(unittest.TestCase):
    def test_a_language_only_in_auxiliary_files_is_not_the_products(self) -> None:
        """A Rust crate with a test fixture in C and a docs theme script is a Rust product: C and JavaScript are
        auxiliary, and tests-run does not fail for them (ripgrep, glib, fmt, ansible community.general)."""
        files = {**RUST, "tests/fixtures/sleeper.c": "int main() {}\n", "docs/theme.js": "x\n"}
        self.assertEqual(_root_unit_languages(files), frozenset({"Rust"}))
        result = _result(tests_run, {**files, **github_job("ubuntu-latest", "cargo test")})
        self.assertNotEqual(result.status, Status.FAIL, result)

    def test_a_language_of_a_few_stray_files_is_auxiliary(self) -> None:
        """A root helper script, a bash completion file or a packaging formula beside a Rust crate is no product
        language (golang-migrate's and dbt-utils' root scripts, busted's completions/bash): a language of at most 3
        files and under 2% of the lines, none in a source folder, is auxiliary by default (upstream #182)."""
        crate = {**RUST, "src/lib.rs": "fn f() { assert!(true); }\n" * 200}
        stray = {**crate, "install.sh": "#!/bin/sh\ncargo install --path .\n", "completions/bash/x": ""}
        self.assertEqual(_root_unit_languages(stray), frozenset({"Rust"}))
        result = _result(tests_run, {**stray, **github_job("ubuntu-latest", "cargo test")})
        self.assertIn("Shell (only in a few stray files)", result.message)

    def test_a_language_of_more_files_or_lines_or_in_a_source_folder_is_the_products(self) -> None:
        crate = {**RUST, "src/lib.rs": "fn f() { assert!(true); }\n" * 200}
        cases = {
            "four files": {f"script{index}.sh": "true\n" for index in range(4)},
            "2% of the lines": {"install.sh": "true\n" * 5},
            "in a source folder": {"src/build.sh": "true\n"},
        }
        for name, scripts in cases.items():
            with self.subTest(case=name):
                self.assertEqual(_root_unit_languages({**crate, **scripts}), frozenset({"Rust", "Shell"}))

    def test_a_stray_language_s_tests_are_auxiliary_too_and_count_for_nothing(self) -> None:
        """Only the product's files are counted: three test scripts beside one root script leave Shell stray, and the
        test scripts are auxiliary with it."""
        crate = {**RUST, "src/lib.rs": "fn f() { assert!(true); }\n" * 200, "install.sh": "true\n"}
        tests = {f"tests/run{index}.sh": "true\n" * 20 for index in range(3)}
        self.assertEqual(_root_unit_languages({**crate, **tests}), frozenset({"Rust"}))
        stray = Selectors.parse((), (), (), {"Shell"})
        self.assertEqual(stray.matching("install.sh", "Shell"), STRAY)
        self.assertEqual(stray.matching("tests/run0.sh", "Shell"), "only in test code")

    def test_a_language_a_build_declares_or_of_the_products_ecosystem_or_alone_is_not_stray(self) -> None:
        crate = {**RUST, "src/lib.rs": "fn f() { assert!(true); }\n" * 200}
        cpp = {"CMakeLists.txt": "project(app CXX)\n", "src/main.cpp": "int f();\n" * 200}
        cases = {
            "declared by a build file": ({**crate, "pyproject.toml": "[project]\nname = 'x'\n", "x.py": ""}, "Python"),
            "of the product's ecosystem": ({**cpp, "helper.c": "int g;\n"}, "C"),
            "the only language": ({"install.sh": "true\n", "config.yaml": "a: 1\n" * 100}, "Shell"),
        }
        for name, (files, language) in cases.items():
            with self.subTest(case=name):
                self.assertIn(language, _root_unit_languages(files))

    def test_primary_keeps_a_stray_language_the_products(self) -> None:
        crate = {**RUST, "src/lib.rs": "fn f() { assert!(true); }\n" * 200, "install.sh": "true\n"}
        with temp_project(crate) as root:
            context = make_context(root, primary=("rust", "shell"))
            self.assertEqual(context.facts.of(AuxiliaryCode)[0].stray, ())

    def test_a_format_only_in_auxiliary_files_is_not_the_products(self) -> None:
        """Notebooks that are a formatter's test inputs are auxiliary, and tests-run does not fail for them (black's
        tests/data/jupyter/*.ipynb)."""
        notebook = '{"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": []}\n'
        files = {**RUST, "tests/data/jupyter/a.ipynb": notebook, **github_job("ubuntu-latest", "cargo test")}
        result = _result(tests_run, files)
        self.assertNotEqual(result.status, Status.FAIL, result)
        self.assertIn("Jupyter (tests only)", result.message)

    def test_editor_settings_files_are_not_sources(self) -> None:
        """Emacs's per-directory settings file beside a Clojure project adds no language (clj-kondo, glib, frog)."""
        settings = {".dir-locals.el": '((nil . ((cider-clojure-cli-aliases . ":test"))))\n'}
        structure = _structure({"deps.edn": "{}\n", "src/a.clj": "(ns a)\n", **settings})
        self.assertEqual(structure.languages, frozenset({"Clojure"}))

    def test_a_style_file_markdownlint_reads_is_not_a_source(self) -> None:
        """The style file `.mdlrc` names is markdownlint's settings in Ruby's syntax, not Ruby code (kubespray)."""
        style = {
            ".mdlrc": 'style "#{File.dirname(__FILE__)}/.md_style.rb"\n',
            ".md_style.rb": "all\nexclude_rule 'MD013'\n",
            "docs/style/rules.rb": "rule 'MD007', :indent => 2\n",
        }
        structure = _structure({"deps.edn": "{}\n", "src/a.clj": "(ns a)\n", **style})
        self.assertEqual(structure.languages, frozenset({"Clojure", "Ruby"}))
        del style["docs/style/rules.rb"]
        structure = _structure({"deps.edn": "{}\n", "src/a.clj": "(ns a)\n", **style})
        self.assertEqual(structure.languages, frozenset({"Clojure"}))


class RoleBelowSourceRootTests(unittest.TestCase):
    def test_a_test_directory_below_a_source_root_names_the_test_role(self) -> None:
        """Maven's src/test, Go's pkg/**/testdata and vite's src/**/__tests__/fixtures hold tests and their data
        (liquibase, golangci-lint, vite, SchemaStore)."""
        for path in (MAVEN_TEST_RESOURCE, "pkg/x/testdata/bad.json", "src/__tests__/fixtures/x/package.json"):
            with self.subTest(path=path):
                self.assertEqual(role(path), "test")

    def test_a_corpus_is_a_test_suite_s_data(self) -> None:
        """clj-kondo's corpus/ (the code its linter is tested on, compiled .class files too) and Dist-Zilla's
        corpus/dist/ (the distributions its tests build): test data (upstream #235)."""
        for path in ("corpus/acme/core.clj", "corpus/dist/DZT/lib/DZT.pm"):
            with self.subTest(path=path):
                self.assertEqual(role(path), "test")
                self.assertTrue(fixture_data(path))
        result = _result(committed_artifacts, {"deps.edn": "{}\n", "src/a.clj": "(ns a)\n", "corpus/x/A.class": ""})
        self.assertEqual(result.status, Status.PASS, result)

    def test_a_jest_test_directory_is_the_test_role(self) -> None:
        """`__test__/`, the singular jest directory actions/checkout and peter-evans/create-pull-request keep their
        tests in, below a source root too."""
        for path in ("__test__/git-auth-helper.test.ts", "src/__test__/main.test.ts"):
            with self.subTest(path=path):
                self.assertEqual(role(path), "test")

    def test_malformed_test_data_below_a_source_root_is_reported_not_judged(self) -> None:
        """A deliberately broken JSON fixture under src/test/resources is test data and does not fail the project
        (liquibase's invalidChangeLog.xml, golangci-lint's testdata/json/empty.json)."""
        result = _result(data_wellformed, {**JAVA, MAVEN_TEST_RESOURCE: "{\n"})
        self.assertEqual(result.status, Status.PASS, result)


class FlutterScaffoldingTests(unittest.TestCase):
    def test_flutter_platform_directories_are_the_flutter_builds_own(self) -> None:
        """The android/, ios/ and linux/ runners beside a pubspec with a `flutter:` section make the project neither
        C, C++, Swift nor JVM, and add no CMake or Xcode build (dart-lang/http, bloc, drift)."""
        structure = _structure(FLUTTER)
        self.assertEqual(structure.languages, frozenset({"Dart"}))
        self.assertEqual(structure.build_systems, frozenset({"pub"}))


class NixDevShellTests(unittest.TestCase):
    def test_a_dev_shell_is_not_a_nix_build_of_the_product(self) -> None:
        """A flake whose only outputs are devShells, or a lone shell.nix, is a developer environment: the Nix checks
        do not fail a project whose real tests run (http4s, cats, dune)."""
        cases = (
            {"flake.nix": DEV_SHELL_FLAKE, **github_job("ubuntu-latest", "nix develop -c cargo test")},
            {"shell.nix": SHELL_NIX, **github_job("ubuntu-latest", "cargo test")},
        )
        for files in cases:
            with self.subTest(files=sorted(files)):
                result = _result(tests_run, {**RUST, **files})
                self.assertNotEqual(result.status, Status.FAIL, result)


class RacketMultiPackageTests(unittest.TestCase):
    def test_the_test_package_tests_its_siblings(self) -> None:
        """In Racket's X, X-lib, X-test layout the -test package holds the suite CI runs with raco test, so the
        meta-package and the library are tested (typed-racket, koyo, scribble)."""
        ci = github_job("ubuntu-latest", "raco pkg install --auto foo-lib/ foo-test/", "raco test foo-test/")
        result = _result(tests_run, {**RACKET_PACKAGES, **ci})
        self.assertEqual(result.status, Status.PASS, result)


class ContentFormatOwnershipTests(unittest.TestCase):
    def test_a_content_detected_format_belongs_to_the_unit_holding_the_files(self) -> None:
        """An XSD without targetNamespace in a Gradle sub-unit is judged there (docbook); an OpenAPI description in
        a Cabal package is judged there (hledger-web), not reported as "no file to judge" for the root."""
        docbook = {"sub/build.gradle": "plugins { id 'java' }\n", "sub/src/main/java/A.java": "", "sub/a.xsd": BARE_XSD}
        with self.subTest(project="docbook"):
            result = _result(schema_declared, docbook)
            self.assertEqual(result.status, Status.FAIL, result)
            self.assertIn("sub/a.xsd: no targetNamespace", result.details)
        hledger = {
            "cabal.project": "packages: web\n",
            "web/web.cabal": "cabal-version: 3.0\nname: web\nversion: 0.1\nlibrary\n  exposed-modules: W\n",
            "web/src/W.hs": "module W where\n",
            "web/config/openapi.yaml": OPENAPI,
        }
        with self.subTest(project="hledger"):
            result = _result(schema_declared, hledger)
            self.assertEqual(result.message, "1 OpenAPI file declares its version (openapi) and info.version")


class TestUnitRunTests(unittest.TestCase):
    def test_a_test_units_test_run_runs_the_tests_of_every_unit(self) -> None:
        """serde's CI runs `cd test_suite && cargo test`: the workspace's unit of tests, whose tests count for every
        unit when it names none it tests, runs them for every unit (#230). Its clippy run still lints only
        test_suite."""
        lib = "[package]\nname = '{}'\nversion = '0.1.0'\n"
        files = {
            "Cargo.toml": "[workspace]\nmembers = ['serde', 'test_suite']\n",
            "serde/Cargo.toml": lib.format("serde"),
            "serde/src/lib.rs": "",
            "test_suite/Cargo.toml": lib.format("test_suite"),
            "test_suite/tests/test_de.rs": "#[test]\nfn de() { assert!(true); }\n",
            **github_job(
                "ubuntu-latest", "cd test_suite && cargo test", "cd test_suite && cargo clippy -- -D warnings"
            ),
        }
        self.assertEqual(_result(tests_run, files).status, Status.PASS)
        self.assertIn("serde: no static analyzer runs", _result(static_analysis, files).message)
        # serde owns no test of its own: the message says whose they are (tokio's benches, #230).
        self.assertIn(
            "serde: #[test] functions: 1 file(s) in test_suite, run by cargo test", _result(tests_run, files).message
        )


class TestUnitCreditTests(unittest.TestCase):
    """A unit of tests counts for the units it tests (upstream #230): those it depends on by path, and the unit it is
    in; for every unit only when it says neither."""

    def test_a_test_crate_counts_for_the_crates_it_depends_on(self) -> None:
        """tokio's tests-integration depends on tokio by path: its tests are tokio's, not the benches' nor another
        crate's."""
        lib = "[package]\nname = '{}'\nversion = '0.1.0'\n"
        files = {
            "Cargo.toml": "[workspace]\nmembers = ['tokio', 'benches', 'other', 'tests-integration']\n",
            **{f"{name}/Cargo.toml": lib.format(name) for name in ("tokio", "benches", "other")},
            **{f"{name}/src/lib.rs": "" for name in ("tokio", "benches", "other")},
            "tests-integration/Cargo.toml": lib.format("ti") + "\n[dependencies]\ntokio = { path = '../tokio' }\n",
            "tests-integration/tests/a.rs": "#[test]\nfn a() { assert!(true); }\n",
            **github_job("ubuntu-latest", "cargo test --workspace"),
        }
        places = {place.unit: place.result.status for place in _result(tests_run, files).places}
        self.assertEqual(places, {"tokio": Status.PASS, "other": Status.FAIL, "tests-integration": Status.PASS})

    def test_a_test_project_inside_a_unit_counts_for_that_unit(self) -> None:
        """hledger-web/test/browser's Playwright specs test hledger-web, not the root package (hledger)."""
        files = {
            "app.cabal": "name: app\n",
            "static/root.js": "",
            "web/web.cabal": "name: web\n",
            "web/static/app.js": "",
            "web/test/browser/package.json": json.dumps({"name": "e2e", "devDependencies": {"@playwright/test": "1"}}),
            "web/test/browser/a.spec.js": "test('a', () => { expect(1).toBe(1) })\n",
        }
        self.assertEqual(_root_unit_tests(files, "JavaScript"), ())


class TestsCountedPerUnitTests(unittest.TestCase):
    def test_a_unit_reports_only_the_test_files_it_owns(self) -> None:
        """The root unit, which owns no tests, has none: a child package's test files are its own (bloc, drift,
        Pluto.jl). (A separate test project's tests count for the units it tests: see `TestUnitCreditTests`.)"""
        dart = {
            "tool/gen.dart": "void main() { assert true; }\n",
            "packages/a/pubspec.yaml": "name: a\nenvironment:\n  sdk: ^3.5.0\n",
            "packages/a/lib/a.dart": "",
            "packages/a/test/a_test.dart": DART_TEST,
        }
        self.assertEqual(_root_unit_tests(dart, "Dart"), ())


class JobAttributionTests(unittest.TestCase):
    def test_a_job_is_c_cxx_only_when_it_compiles_c_or_cxx(self) -> None:
        """A job that runs `make lint` in a Python project, or the devenv CLI, is not a C or C++ job; a job that
        compiles nothing has no compiler (compose-spec, country-codes, devenv, dbt-utils, every JVM project)."""
        cases = (
            {**PYTHON, **github_job("ubuntu-latest", "make lint")},
            {**RUST, "flake.nix": DEV_SHELL_FLAKE, **github_job("ubuntu-latest", "devenv shell -- cargo test")},
            {**JAVA, **github_steps("uses: actions/setup-java@v4", "run: mvn test")},
        )
        for files in cases:
            job = _job(files)
            with self.subTest(workflow=files[GITHUB_WORKFLOW]):
                self.assertFalse({"C", "C++"} & job.ecosystems)
                self.assertEqual(job.compilers, frozenset())
        # A job that only checks the project out builds nothing at all, so it is no job (#489).
        self.assertEqual(ci_jobs({**PYTHON, **github_steps("uses: actions/checkout@v4")}), ())

    def test_a_clang_job_installing_gcc_multilib_is_clang_only(self) -> None:
        """h3's sanitizer jobs set CC=clang and install gcc-multilib for 32-bit libraries: clang builds, gcc does
        not, so gcc gets no sanitizer credit (uber/h3)."""
        workflow = {GITHUB_WORKFLOW: json.dumps({"jobs": {"build": CLANG_MULTILIB}})}
        job = _job({"CMakeLists.txt": "project(h C)\n", "src/h.c": "", **workflow})
        self.assertEqual(job.compilers, frozenset({"clang"}))
