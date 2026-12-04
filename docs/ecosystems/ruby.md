# Ruby

Learn more: [Ruby](https://www.ruby-lang.org/).

Recognised by `.rb` sources and Bundler (`Gemfile`). The Rakefile counts as CI configuration when CI runs rake.

## `tests-run`

`spec/**/*_spec.rb` or `test/**/*_test.rb` files run by rspec, `rake test` / `spec`, `rails test` (or a `test:*` task
other than `test:prepare`, also through `bin/rails`), `ruby test/test_x.rb`, the Rakefile's test tasks when CI runs
rake, or the project's own runner script (a suffix-less Ruby script requiring `minitest/autorun`, `test/unit` or
`rspec/autorun`); or Cucumber features (`features/**/*.feature`) run by `cucumber`.

## `coverage`

SimpleCov with `enable_coverage :branch` (in `.simplecov` or a test helper), with CI running the tests (`rspec`,
`rake`, `rails test`, also through `bundle exec`).

## `platform-matrix`

The toolchains are Ruby versions and implementations.

## `compiler-warnings`

Warnings on while testing (`ruby -w`, `RUBYOPT=-w`, `$VERBOSE = true`, RSpec's `--warnings` / `config.warnings`, or a
test task's `warning = true`) and RuboCop or Standard running.

## `type-checking`

Sorbet (`srb tc`) or Steep (`steep check`). Bonus for strict mode: `# typed: strict` sigils, or `D::Ruby.strict` in a
Steepfile.

## `mutation-testing`

mutant (`mutant run`, also via `bundle exec`; settings in `.mutant.yml`, `mutant.yml` or `config/mutant.yml`).
`mutant run --since <revision>` counts as running on the changes only.

## `code-formatting`

RuboCop (without `-a` or `-A`), Standard (without `--fix`) or `stree check`, run directly, through `bundle exec`, or
as a Rakefile task (`RuboCop::RakeTask`, `standard/rake`) that CI runs. CI enforcement alone passes.

## `function-limits`

lizard in CI with a length limit, or RuboCop with `Metrics/MethodLength` on (the default; `Enabled: false` on the cop
or the `Metrics` department turns it off). Standard turns Metrics cops off. A `Max` of 1000 or more
(`policy/thresholds.toml`) counts as not enforced.

## `static-analysis`

RuboCop or Standard (not autocorrecting, run directly or as a Rakefile task), or Reek. An `AllCops: Exclude:` in
`.rubocop.yml` matching every file (`['**/*']`) leaves RuboCop nothing to check, for formatting, analysis and function
length alike.

## `security-scanning`

brakeman, or RuboCop (its Security cops are on by default), run in CI (a setting alone does not count). CodeQL, GitLab
SAST or semgrep count too.

## `dependency-management`

A committed `Gemfile.lock` for the `Gemfile` (or gemspec) dependencies, unless the project is a gem (has a gemspec).

## `dependency-audit`

bundler-audit.

## `license`

The gemspec's `license` or `licenses`.

## `committed-artifacts`

`.bundle/`, `*.gem`, and a top-level `coverage/` or `pkg/`. A committed `vendor/bundle/` is reported by
`dependency-management`.

## `vcs-ignore`

`.bundle/` or `vendor/bundle/`.
