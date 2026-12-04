# The tooling score

The console and HTML reports always show the score; `--score` adds it to the plain text, Markdown and JSON outputs.
It never changes the statuses or the exit code by itself. This is score **version 13** (upstream #295).

> **87% · 41 of 47 gates in place**

## What the score is for

The score counts the quality gates that keep code from getting worse, so the way to raise it is to put gates in place
and keep them on. It must be hard to game: a gate that cannot fail, a rule turned off or a tool that reaches no code
earns less than the real gate. It measures whether the gates are in place, not the code itself.

## 100% means every gate is in place

A **slot** is one check's result for one language in one unit (one of the `places` in `--format json`); a check of the
whole project (licence, CI) is one slot. The score is the weighted share of slots filled: a pass fills its slot, a
warning (in place but not enforced) half, a fail nothing, and a skip is no slot. An error (not known) fills only what
the runs that were read earn, so deleting a workflow that could not be read never raises the score.

Weights:

- **Priority**: gates that find defects weigh more (see [Priority](#priority)).
- **Size**: a language's slots weigh its share of its unit's product lines, and a unit's slots its share of the
  project's, each at least 10%. Test, tooling, example and vendored code count for no language's size.
- **Auxiliary code** (what `--auxiliary` names) weighs half, and is not asked for product-only gates such as
  coverage, fuzzing and sanitizers.
- **Not scored**: `status-badges`.
- **Defects the validator finds itself** (`data-wellformed`, `repository-hygiene`, `committed-artifacts`,
  `large-files`, `ci-current`) only take points away: passing, they are no slot.

The numbers are in `project_validator/policy/score.toml`.

## Priority

A check's priority multiplies its slots' weight. Every check in no group weighs 1.

| Group | Weight | Checks |
| --- | --- | --- |
| finds defects | 2 | `ci-present`, `tests-run`, `static-analysis`, `compiler-warnings`, `warnings-as-errors`, `coverage` |
| hardens | 1.5 | `type-checking`, `sanitizers`, `fuzz-testing`, `mutation-testing`, `dependency-audit`, `security-scanning` |
| no defects | 0.5 | `code-formatting`, `vcs-ignore`, `license` |

## Strength

A tool's **strength**, from 0 to 1, is 1 less the weights of what its configuration turns off and the density of the
suppressions in the code:

| Turned off in the configuration | Everywhere | In one file |
| --- | --- | --- |
| Everything (clang-tidy's `-*`, `-w`) | the tool counts as not run | 0.5 |
| A diagnostic that finds bugs (`bugprone-*`, `-Wconversion`), no reason given | 0.25 | 0.05 |
| The same, with a comment saying why on its line or the line above | 0.12 | 0.02 |
| A lint rule that finds no bugs (naming, line length) or formatting | 0 | 0 |

A comment in the product's code (`NOLINT`, `# noqa`, `eslint-disable`, ...) that turns off a bug-finding rule, or
names none, weighs 0.02 per thousand lines of the tool's languages (0.005 with a reason after it); one that turns off
only rules that find no bugs weighs nothing. Comments weigh at most 0.5 together, and at most 0.8 of turning the same
rule off: code that needs a rule off is
cheapest in one small, well-tested place. Which diagnostics find bugs is in `policy/diagnostics.toml`; the weights in
`policy/strength.toml`. A slot is filled as far as its strongest tool is strong, and a gate counts only when that tool
is at least half strong.

## Extra credit

In `static-analysis`, `security-scanning`, `dependency-audit`, `fuzz-testing`, `sanitizers`, `type-checking` and
`compiler-warnings`, a second distinct tool in a slot earns a quarter of a slot more, a third a tenth. Tools of one
family (ruff and flake8) count once. Extra credit is shown but held until every slot is filled, so above 100% always
means every gate is in place.

## Where points are lost

Every report splits what the score lacks of 100% by cause, with what corrects each: gates that fail, answers not
known, gates not enforced (`|| true`, `continue-on-error`, a pipe without `pipefail`), tools that reach only part of
the code, tools weakened by what is turned off, and defects the validator found.

## Next steps

Every unfilled slot is a next step with the points it is worth, most first, its hint fitted to the project's own files
and tools (`policy/hints.toml`): `coverage (C++ in lib): +4.2 points; consider measuring branch coverage in CI: gcovr
--xml, llvm-cov report`.

## Gates

`--require CHECK[,CHECK...]` fails the run unless every slot of those checks is in place; `--min-completeness PERCENT`
fails it unless that share of the gates is. A slot is in place when it passes with its strongest tool at least half
strong. A required check that applies nowhere is met, and one `--only` or `--skip` leaves out is a usage error. A run
below a floor exits 1 and says why on stderr.

## Since an earlier score

`--compare BEFORE.json` says what changed since an earlier `--format json --score` run, slot by slot:

```text
Since before.json: 87% → 84% (-3 points)
Regressions:
  - sanitizers (C++): pass → fail, -4.6 points; no longer runs ASan
Gains:
  - static-analysis (C++): warn → pass, +1.6 points; now runs cppcheck
```

A slot regresses when it fills less, is no longer known, no longer runs a tool it ran, or is new and not filled.
`--no-regression` fails the run on any regression. Scores of different versions are not compared.

## JSON

With `--format json --score`, `score` sits beside `results`: the percent, every slot (`cells`) with its weight, fill
and strength, the `next_steps` and the `losses`. With `--compare`, `compared` holds the regressions and gains. The
schema is `project_validator/schemas/results.schema.json`.
