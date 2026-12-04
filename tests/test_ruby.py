"""The Ruby profile's rules, judged by the generic checks in the Bundler project layout."""

from __future__ import annotations

import unittest

from project_validator.core import Result, Status
from project_validator.ecosystems.ruby import BUNDLE, BUNDLER_PACKAGES, RUBY
from project_validator.ecosystems.ruby.tools import CUCUMBER, RUBY_TESTS
from project_validator.facts import Facts
from tests.support import GITHUB_WORKFLOW, checks_named, github_job, run_as, run_in_layout
from tests.support import command as shell_command

(
    CODE_FORMATTING,
    COMPILER_WARNINGS,
    COVERAGE,
    DEPENDENCY_AUDIT,
    DEPENDENCY_MANAGEMENT,
    FUNCTION_LIMITS,
    LICENSE,
    PLATFORM_MATRIX,
    SECURITY_SCANNING,
    STATIC_ANALYSIS,
    TESTS_RUN,
    TYPE_CHECKING_CHECK,
) = checks_named(
    "code-formatting",
    "compiler-warnings",
    "coverage",
    "dependency-audit",
    "dependency-management",
    "function-limits",
    "license",
    "platform-matrix",
    "security-scanning",
    "static-analysis",
    "tests-run",
    "type-checking",
)
RAKEFILE = {
    "Rakefile": 'require "rubocop/rake_task"\nRSpec::Core::RakeTask.new(:spec)\nRuboCop::RakeTask.new\n'
    "task default: %i[spec rubocop]\n"
}
SPEC = {"spec/app_spec.rb": 'RSpec.describe App do\n  it("adds") { expect(1 + 2).to eq(3) }\nend\n'}

TYPE_HINT = "consider running a type checker in CI: srb tc (Sorbet) or steep check (Steep, with RBS signatures)"
STRICT_HINT = "consider enabling strict mode: # typed: strict files (Sorbet) or D::Ruby.strict in the Steepfile"


def _ci(*steps: str) -> dict[str, str]:
    return github_job("ubuntu-latest", *steps)


class RakeTests(unittest.TestCase):
    def test_the_rakefile_counts_when_ci_runs_rake(self) -> None:
        files = {**RAKEFILE, **SPEC, **_ci("bundle exec rake")}
        self.assertEqual(
            run_as(self, TESTS_RUN, files, RUBY),
            Result.passed(
                "spec/**/*_spec.rb or test/**/*_test.rb files: 1 file(s), run by rspec, rake test or rails test"
            ),
        )
        self.assertEqual(run_as(self, CODE_FORMATTING, files, RUBY), Result.passed("CI enforces the RuboCop style"))
        # Without rake in CI, the Rakefile runs nothing.
        self.assertEqual(
            run_as(self, TESTS_RUN, {**RAKEFILE, **SPEC, **_ci("bundle install")}, RUBY).status, Status.WARN
        )

    def test_ruby_s_runs_the_program_it_names(self) -> None:
        """jekyll's script/cucumber runs `ruby -S bundle exec cucumber`: ruby runs the `bundle` script it finds on
        the PATH, which runs cucumber (#257)."""
        files = {"features/site.feature": "Feature: site\n", **_ci("time ruby -S bundle exec cucumber --color")}
        self.assertEqual(run_as(self, TESTS_RUN, files, RUBY).status, Status.PASS)
        files = {**SPEC, **_ci("jruby -w -I lib -S rspec spec")}
        self.assertEqual(run_as(self, TESTS_RUN, files, RUBY).status, Status.PASS)

    def test_tasks_in_rakelib_count_too(self) -> None:
        files = {"rakelib/lint.rake": "require 'standard/rake'\n", **_ci("rake standard")}
        self.assertEqual(run_as(self, CODE_FORMATTING, files, RUBY).status, Status.PASS)

    def test_autocorrecting_enforces_nothing(self) -> None:
        for command in ("rubocop -A", "standardrb --fix"):
            with self.subTest(command=command):
                self.assertEqual(run_as(self, CODE_FORMATTING, _ci(command), RUBY).status, Status.FAIL)
        self.assertEqual(
            run_as(self, CODE_FORMATTING, _ci("bundle exec stree check lib/**/*.rb"), RUBY).status, Status.PASS
        )

    def test_tests_are_specs_or_minitest_files(self) -> None:
        for path in ("spec/models/user_spec.rb", "test/app_test.rb", "test/unit/test_app.rb"):
            with self.subTest(path=path):
                self.assertEqual(run_as(self, TESTS_RUN, {path: "", **_ci("rails test")}, RUBY).status, Status.PASS)
        self.assertEqual(run_as(self, TESTS_RUN, {"lib/app_spec.rb": ""}, RUBY).status, Status.FAIL)


class SettingTests(unittest.TestCase):
    def test_simplecov_must_count_branches(self) -> None:
        branch = {".simplecov": "SimpleCov.start do\n  enable_coverage(:branch)\nend\n"}
        # The folder a run of the tests names must be there for it to run any (upstream #575).
        specs = {"spec/models/user_spec.rb": "describe 'user' do\nend\n"}
        for command in ("bundle exec rake", "bin/rails test", "bundle exec rspec spec/models"):
            with self.subTest(command=command):
                result = run_as(self, COVERAGE, {**branch, **specs, **_ci(command)}, RUBY)
                self.assertEqual(
                    result,
                    Result.passed(
                        "branch coverage is reported with SimpleCov",
                        "consider failing CI when branch coverage falls below a threshold",
                    ),
                )
        # SimpleCov starts when the tests run, and counts lines unless told to count branches too.
        lines = {"spec/spec_helper.rb": 'require "simplecov"\nSimpleCov.start\n', **_ci("bundle exec rspec")}
        for files in (branch, {**branch, **_ci("bundle exec rubocop")}, lines):
            with self.subTest(files=files):
                self.assertEqual(run_as(self, COVERAGE, files, RUBY).status, Status.FAIL)

    def test_ruby_warnings_and_a_linter_are_both_needed(self) -> None:
        for files in (
            _ci("RUBYOPT=-w bundle exec rspec", "bundle exec rubocop"),
            {".rspec": "--warnings\n", **_ci("bundle exec rubocop")},
            {"test/test_helper.rb": "$VERBOSE = true\n", **_ci("standardrb")},
        ):
            with self.subTest(files=files):
                self.assertEqual(run_as(self, COMPILER_WARNINGS, files, RUBY).status, Status.PASS)
        missing = run_as(self, COMPILER_WARNINGS, _ci("bundle exec rubocop"), RUBY)
        self.assertEqual(missing.message, "missing Ruby warning settings: Ruby warnings")

    def test_a_disabled_method_length_names_the_setting_and_asks_for_a_limit(self) -> None:
        """sinatra's `.rubocop.yml` turns Metrics/MethodLength off on purpose: still a failure, but the fix is to turn
        it back on with a limit, not to add lizard beside it (upstream #596)."""
        config = {".rubocop.yml": "Metrics/MethodLength:\n  Enabled: false\n"}
        turned_off = (
            ".rubocop.yml turns RuboCop's Metrics/MethodLength off (Metrics/MethodLength.Enabled: false): turn it back"
            " on, with a limit"
        )
        running = run_as(self, FUNCTION_LIMITS, {**config, **_ci("bundle exec rubocop")}, RUBY)
        self.assertEqual(running.status, Status.FAIL)
        self.assertEqual(running.details, (turned_off,))
        not_running = run_as(self, FUNCTION_LIMITS, {**config, **_ci("bundle exec rspec")}, RUBY)
        self.assertEqual(not_running.message, "function length is never limited")
        self.assertEqual(not_running.details[0], turned_off)
        every_metric = run_as(
            self, FUNCTION_LIMITS, {".rubocop.yml": "Metrics:\n  Enabled: false\n", **_ci("rubocop")}, RUBY
        )
        self.assertIn("(Metrics.Enabled: false)", every_metric.details[0])

    def test_method_length_is_limited_by_rubocop_unless_disabled(self) -> None:
        expected = Result.passed("function length is limited with RuboCop's Metrics/MethodLength")
        self.assertEqual(run_as(self, FUNCTION_LIMITS, _ci("bundle exec rubocop --parallel"), RUBY), expected)
        configured = {".rubocop.yml": "Metrics/MethodLength:\n  Max: 20\n"}
        self.assertEqual(
            run_as(self, FUNCTION_LIMITS, {**configured, **_ci("rubocop")}, RUBY),
            Result.passed("function length is limited with RuboCop's Metrics/MethodLength (.rubocop.yml)"),
        )
        self.assertEqual(run_as(self, FUNCTION_LIMITS, configured, RUBY).status, Status.WARN)
        for config in ("Metrics/MethodLength:\n  Enabled: false\n", "Metrics:\n  Enabled: false\n"):
            with self.subTest(config=config):
                files = {".rubocop.yml": config, **_ci("rubocop")}
                self.assertEqual(run_as(self, FUNCTION_LIMITS, files, RUBY).status, Status.FAIL)
        # Standard turns the Metrics cops off.
        self.assertEqual(run_as(self, FUNCTION_LIMITS, _ci("standardrb"), RUBY).status, Status.FAIL)


class SecurityAndTypingTests(unittest.TestCase):
    def test_bundler_audit_audits_the_gems(self) -> None:
        for command in ("bundle audit check --update", "bundle exec bundler-audit"):
            with self.subTest(command=command):
                self.assertEqual(run_as(self, DEPENDENCY_AUDIT, _ci(command), RUBY).status, Status.PASS)

    def test_brakeman_or_rubocop_security_cops(self) -> None:
        result = run_in_layout(self, "Bundler Ruby", SECURITY_SCANNING, _ci("bundle exec brakeman"))
        self.assertEqual(result, Result.passed("CI scans the code for security problems with brakeman"))
        rubocop = run_in_layout(self, "Bundler Ruby", SECURITY_SCANNING, _ci("bundle exec rubocop"))
        self.assertEqual(rubocop, Result.passed("CI scans the code for security problems with RuboCop Security cops"))
        autocorrect = run_in_layout(self, "Bundler Ruby", SECURITY_SCANNING, _ci("bundle exec rubocop -A"))
        self.assertEqual(autocorrect.status, Status.WARN)

    def test_sorbet_or_steep_type_check_and_strict_sigils_are_the_bonus(self) -> None:
        sorbet = {"lib/app.rb": "# typed: strict\nmodule App; end\n", **_ci("bundle exec srb tc")}
        self.assertEqual(
            run_as(self, TYPE_CHECKING_CHECK, sorbet, RUBY),
            Result.passed("Sorbet runs; strict mode bonus: Sorbet (lib/app.rb)"),
        )
        lax = {"Steepfile": "target :lib do\nend\n", **_ci("steep check")}
        self.assertEqual(
            run_as(self, TYPE_CHECKING_CHECK, lax, RUBY),
            Result.passed("Steep (Steepfile) runs", STRICT_HINT),
        )

    def test_reek_is_static_analysis(self) -> None:
        self.assertEqual(run_as(self, STATIC_ANALYSIS, _ci("bundle exec reek"), RUBY), Result.passed("Reek runs"))


class DependencyTests(unittest.TestCase):
    def _run(self, files: dict[str, str]) -> Result:
        return run_in_layout(self, "Bundler Ruby", DEPENDENCY_MANAGEMENT, files)

    def test_an_application_locks_its_gems(self) -> None:
        gems = {"Gemfile": 'source "https://rubygems.org"\ngem "rack"\n'}
        self.assertEqual(
            self._run(gems),
            Result.warned("dependencies are declared in Gemfile (Bundler) but not locked", BUNDLER_PACKAGES.lock_hint),
        )
        locked = self._run({**gems, "Gemfile.lock": "GEM\n"})
        self.assertEqual(
            locked, Result.passed("dependencies are declared in Gemfile (Bundler) and locked in Gemfile.lock")
        )

    def test_a_gem_need_not_lock(self) -> None:
        gemspec = {"app.gemspec": 'Gem::Specification.new { |s| s.add_dependency "rack" }\n'}
        self.assertEqual(self._run(gemspec), Result.passed("dependencies are declared in app.gemspec (Bundler)"))
        self.assertEqual(self._run({}), Result.passed("no dependencies are declared"))

    def test_the_gemspec_licenses_are_a_choice(self) -> None:
        mit = "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
        files = {"LICENSE": mit, "app.gemspec": 's.licenses = ["MIT", "Ruby"]\n'}
        result = run_in_layout(self, "Bundler Ruby", LICENSE, files)
        self.assertIn("app.gemspec declares MIT OR Ruby", result.details[0])
        self.assertEqual(
            run_in_layout(self, "Bundler Ruby", LICENSE, {**files, "app.gemspec": "s.license = 'MIT'\n"}).status,
            Status.PASS,
        )
        self.assertEqual(
            run_in_layout(self, "Bundler Ruby", LICENSE, {**files, "app.gemspec": "s.licenses = []\n"}).status,
            Status.PASS,
        )
        # A gemspec that names no license declares nothing to compare.
        unnamed = {**files, "app.gemspec": "s.name = 'app'\n"}
        self.assertEqual(run_in_layout(self, "Bundler Ruby", LICENSE, unnamed).status, Status.PASS)

    def test_installed_gems_and_packages_are_outputs(self) -> None:
        self.assertEqual(BUNDLE.artifact(".bundle/config"), ".bundle/")
        self.assertEqual(BUNDLE.artifact("app-0.1.0.gem"), "app-0.1.0.gem")
        self.assertIsNone(BUNDLE.artifact("lib/coverage/report.rb"))

    def test_the_platform_matrix_counts_ruby_versions_and_implementations(self) -> None:
        files = {
            GITHUB_WORKFLOW: """\
                jobs:
                  test:
                    runs-on: ${{ matrix.os }}
                    strategy:
                      matrix:
                        os: [ubuntu-latest, macos-latest]
                        ruby: ["3.4", jruby-10.0]
                    steps:
                      - uses: ruby/setup-ruby@v1
                        with:
                          ruby-version: ${{ matrix.ruby }}
                """
        }
        self.assertIn("2 Ruby version(s) (3.4, jruby-10.0)", run_as(self, PLATFORM_MATRIX, files, RUBY).message)


class RubyTestRunnerClaimTests(unittest.TestCase):
    def test_runners_and_test_files_are_test_runs(self) -> None:
        for line in (
            "rspec",
            "m test/models/user_test.rb",
            "turbo_tests",
            "parallel_rspec spec",
            "rails test",
            "ruby -Itest test/models/user_test.rb",
            "ruby test/test_user.rb",
        ):
            with self.subTest(line=line):
                run = RUBY_TESTS.claims(shell_command(line), Facts())
                self.assertIsNotNone(run)
                self.assertFalse(run and run.heuristic)

    def test_the_apps_rails_binstub_runs_the_tests(self) -> None:
        """railsdevs.com's CI runs `bin/rails test` and `bin/rails test:system` (upstream #482)."""
        for line in ("bin/rails test --fail-fast", "./bin/rails test:system", "rails test:all"):
            with self.subTest(line=line):
                self.assertIsNotNone(RUBY_TESTS.claims(shell_command(line), Facts()))
        self.assertIsNone(RUBY_TESTS.claims(shell_command("bin/rails test:prepare"), Facts()))

    def test_cucumber_runs_the_features(self) -> None:
        self.assertIsNotNone(CUCUMBER.claims(shell_command("cucumber --format progress"), Facts()))
        self.assertIsNone(CUCUMBER.claims(shell_command("rspec"), Facts()))

    def test_rake_test_and_spec_are_heuristic_test_runs(self) -> None:
        for line in ("rake test", "rake spec", "rake test TEST=test/x_test.rb"):
            with self.subTest(line=line):
                run = RUBY_TESTS.claims(shell_command(line), Facts())
                self.assertTrue(run and run.heuristic)

    def test_lookalikes_are_not_test_runs(self) -> None:
        for line in (
            "rails server",
            "rails",
            "ruby script.rb",
            "ruby -Ilib lib/user.rb",
            "node test/test_user.rb",
            "python test/test_user.rb",
            "rake build",
            "rake",
            "rspec-queue",
        ):
            with self.subTest(line=line):
                self.assertIsNone(RUBY_TESTS.claims(shell_command(line), Facts()))
