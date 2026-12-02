# Ruby

Learn more: [Ruby](https://www.ruby-lang.org/).

Recognised by `.rb` sources and Bundler (`Gemfile`). The Rakefile counts as CI configuration when CI runs rake.

## `tests-run`

`spec/**/*_spec.rb` or `test/**/*_test.rb` files run by rspec, `rake test` / `spec`, `rails test` (or a `test:*`
task but `test:prepare`, through the app's `bin/rails` too) or ruby running a
test file (`ruby test/test_x.rb`), or by the Rakefile's test tasks when CI runs rake, or by the project's own runner
script (a Ruby script without a suffix that requires `minitest/autorun`, `test/unit` or `rspec/autorun`: puma's
`test/runner`); or Cucumber features (`features/**/*.feature`) run by `cucumber`.

## `coverage`

SimpleCov with `enable_coverage :branch` (in `.simplecov` or a test helper), when CI runs the tests (`rspec`, `rake`,
`rails test`, also through `bundle exec`).

## `platform-matrix`

The toolchains are Ruby versions and implementations.

## `compiler-warnings`

Ruby's warnings are on while testing (`ruby -w`, `RUBYOPT=-w`, `$VERBOSE = true`, RSpec's `--warnings` /
`config.warnings`, or a test task's `warning = true`, in the test helpers or the Rakefile) and RuboCop or Standard runs.

## `type-checking`

Sorbet (`srb tc`) or Steep (`steep check`). Strict mode is a bonus: Sorbet's `# typed: strict` sigils, or
`D::Ruby.strict` in a Steepfile.

## `mutation-testing`

mutant (`mutant run`, also as `bundle exec mutant run`; settings in `.mutant.yml`, `mutant.yml` or
`config/mutant.yml`). `mutant run --since <revision>` counts as running on the changes only.

## `code-formatting`

RuboCop (without `-a` or `-A`), Standard (without `--fix`) or `stree check`, run directly, through
`bundle exec`, or as the Rake task a Rakefile defines (`RuboCop::RakeTask`, `standard/rake`) when CI runs it or the
default task that depends on it. They have a default style, so CI enforcement alone passes.

## `function-limits`

lizard runs in CI with a length limit, or RuboCop runs with `Metrics/MethodLength` on (it is on by default;
`Enabled: false` on the cop or on the `Metrics` department turns it off). Standard turns the Metrics cops off. A `Max`
of 1000 lines or more (`policy/thresholds.toml`) lets every method through: the cop is in place but not enforced.

## `static-analysis`

RuboCop or Standard (without autocorrecting, run directly or as the Rake task a Rakefile defines), or Reek.
`AllCops: Exclude:` in `.rubocop.yml` keeps every cop off the files it matches; one that matches every file
(`['**/*']`) leaves RuboCop nothing to check, for formatting, analysis and function length alike.

## `security-scanning`

brakeman, or RuboCop linting, whose Security cops are on by default. In CI, where the tool runs (a setting alone, which
nothing CI runs reads, does not count); CodeQL, GitLab SAST or semgrep count too.

## `dependency-management`

Gems in the `Gemfile` (or a gemspec's dependencies) are locked by a committed `Gemfile.lock`, unless the project is a
gem (has a gemspec).

## `dependency-audit`

bundler-audit.

## `license`

The gemspec's `license` or `licenses`.

## `committed-artifacts`

`.bundle/`, `*.gem`, and a top-level `coverage/` or `pkg/`. A committed `vendor/bundle/` is reported by
`dependency-management`.

## `vcs-ignore`

`.bundle/` or `vendor/bundle/`.
