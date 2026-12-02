# Project reports

Reports on an opt-in list of open-source projects. Every night, each project with a new commit is scored by the latest
validator with `--score` (see [docs/score.md](../docs/score.md)), every project is scored each week, and the results
are published to the [project site](https://cpp-best-practices.github.io/project_validator/project-reports/):
- a page per project that leads with where it loses points and its next steps, then its history, every gate and its
  full HTML report;
- an index of the reports;
- a badge per project;
- `data/latest.json`, every project's numbers for anyone to use: the `project-reports` JSON format, in the
  `{"format", "version", "project-reports": [...]}` envelope every JSON output has, with the score's version as
  `score_version`; its schema is
  [`project_validator/schemas/project-reports.schema.json`](../project_validator/schemas/project-reports.schema.json).

The design is upstream issues
[#295](https://github.com/cpp-best-practices/project_validator/issues/295) and
[#455](https://github.com/cpp-best-practices/project_validator/issues/455).

The reports are for each project to see where it stands and what to do next. They are not a competition: the index
has no rank or position, and each row's change is the project's own since its last report.
- **The index** is sorted by name, and can be sorted by any column: name, language, kind, size, score and the change
  since the last report.
- **Tabs filter it** by language, by kind and by size, to find projects:
  - **kind** is what the entry declares: a `library`, an `application` or a `tool`;
  - **size** is the product's lines of code, as the validator counts them (tests, tooling, vendored code and data
    formats apart): small under 10,000 lines, medium under 100,000, large above.

**100% means every quality gate that applies to the project is in place**, and complementary tools earn extra credit
above it. Every project is scored by the same validator version on the same night, and the page prints the scoring
version. The score measures tooling coverage, not code quality.

## Badge

Each project's page shows its badge and the Markdown for it. The endpoint is

```text
https://cpp-best-practices.github.io/project_validator/project-reports/badges/OWNER--REPO.json
```

shown with `![project_validator score](https://img.shields.io/endpoint?url=...)`. The pages and badges moved here
from an earlier address with no redirects: a badge that still points at the old address needs this URL.

## Adding your project's report

Open a pull request that adds an entry to [`projects.toml`](projects.toml):

```toml
[[project]]
name = "owner/repo"            # on GitHub
language = "Rust"              # an ecosystem label of the support matrix
kind = "library"               # library, application or tool
consent = "https://github.com/owner/repo/issues/123"   # the maintainers' approval
# optional:
# branch = "main"              # else the default branch
# auxiliary = ["scripts/"]     # as --auxiliary takes them
# exclude = ["testdata"]       # as --exclude takes them
# license = "MIT"              # when GitHub can not tell which it is
```

An entry needs the project's agreement:
- a pull request by one of its maintainers, linking to itself or to the maintainer's comment;
- or a link to their approval in an issue or comment.

The seed entries (`consent = "seed"`) are well-known projects listed without asking, one per language, labelled as
seeds until a maintainer confirms them. Only the seed list is seeded: an entry anyone else adds needs its maintainers'
consent, and the check fails a new entry that says `consent = "seed"`.

## Removing your project's report

Maintainers can remove their project's report at any time, seed or not:
- [open a removal
  request](https://github.com/cpp-best-practices/project_validator/issues/new?template=project-report-removal.yml), and it
  is removed with no questions asked;
- or open a pull request that deletes the entry from `projects.toml`.

Its pages, badge and history leave the site with the next run.

The `project-reports-check` workflow checks each entry the pull request adds or changes:
- it is a public, unarchived repository;
- its licence is one GitHub recognises as OSI-approved;
- it is no larger than 2 GB;
- its language is a known language, and its kind a known kind;
- it has consent (a link, never `"seed"` for an entry the seed list did not hold);
- it is not already listed.

It then scores the project. The `project-reports-comment` workflow posts the preview on the pull request: the score,
the gates in place, and the top next steps, so the submitter sees the project's report before it joins.

## Every night

The `project-reports` workflow runs at 03:17 UTC. On weeknights and Saturdays it scores only the projects with
something new: a commit at the head of the branch since the last score (asked with `git ls-remote`), no result yet,
or a result of an earlier score version. On Sundays, and on demand, it scores every project, so that the validator's
own changes reach them all. A night with nothing new records nothing.

1. **Score.** One job per project to score. Each job:
   - shallow-clones the head of the branch;
   - runs every check with `--allow-unknown`, recording how many checks needed it, which are validator gaps;
   - scores the project.

   These jobs have a read-only token and no secrets. Evaluating an untrusted repository is safe, because the validator
   only parses build files and never runs the project's code. `--build` stays off. A project that can not be fetched
   is recorded, unscored, with why.
2. **Record.** Adds the night to the `project-reports-data` branch:
   - `latest/` holds each project's last full results;
   - `previous/` holds the ones before those;
   - `reports/` holds each project's full HTML report, tonight's only;
   - `history/` holds one line per night per project.

   The branch is one commit, replaced each night, so the reports never grow its history; `history/` keeps every
   night's numbers. This is the only job that can write, and it writes only to that branch.
3. **Publish.** Calls the `pages` workflow, which builds the documentation site with the project reports
   (`tests/build_site.py --project-reports DATA`) and deploys it.

A project whose score changes without a new commit was changed by the validator. Its change since the last report says so. A crash, or
a check judged only with `--allow-unknown`, on a project reported on is a validator bug to file, just as the corpus is
used.

## Running it locally

```sh
python -m project_reports matrix --changed out/data             # the projects with something new since out/data
python -m project_reports evaluate out/results                  # every project (and its HTML report); or: ... uber/h3
python -m project_reports record out/results out/data --date 2026-11-18
python tests/build_site.py out/site --project-reports out/data  # the site, project reports included
python -m project_reports check --base old-projects.toml --out preview.md
```
