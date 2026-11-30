# Reviewing the corpus with agents

The corpus recording (`python -m corpus record`, see [../README.md](../README.md)) shows *what* the validator says
about real projects and what changed between branches. It cannot say whether that is *right*. A review asks one agent
per project to judge the validator's results and advice as a senior maintainer of that project would: are they
accurate, meaningful, actionable, hard to game and proportionate? The agent backs every answer with evidence from the
project's files and with gaming moves measured on a scratch copy.

The latest results are in [results-2026-11.md](results-2026-11.md).

## Files

- [PROMPT.md](PROMPT.md): the instructions each agent gets, the same for every project.
- [REPORT-FORMAT.md](REPORT-FORMAT.md): the `report.json` each agent writes, with the finding kinds and severities.
- `sample-YYYY-MM.txt`: the projects reviewed in that round, one per line. `experiment` after a name means the agent
  also applied the top next step and measured the result.
- `results-YYYY-MM.md`: that round's summary, with the issues filed from it.

## Running a review

1. **Choose the sample.** Spread it across ecosystems, sizes and quality, and include a few projects from earlier
   rounds so the rounds can be compared. Write it as a new `sample-YYYY-MM.txt`. Pick about one project in five for
   the experiment.
2. **Fetch the checkouts**: `python -m corpus fetch NAME…` (the cache is about 9 GB for the whole corpus).
3. **Dispatch one agent per project.** Give each one PROMPT.md and these inputs:
   - `PROJECT`: the `owner/repo`;
   - `CHECKOUT`: its checkout in the cache, which is shared and read-only;
   - `VALIDATOR`: a checkout of this repository at the commit under review, also read-only, with the environment to
     run it in;
   - `OUT`: `OUT/<owner>--<repo>`, the directory the agent writes to;
   - `EXPERIMENT`: `yes` or `no`.

   Limit each validator run's memory (for example `ulimit -v 8000000`) so one runaway project cannot take the machine
   down ([#469](https://github.com/cpp-best-practices/project_validator/issues/469)). Agents keep their scratch copies
   inside their own `OUT`, so they can run in parallel.
4. **Count**: `python -m corpus review OUT` prints the findings by kind and severity and by check, the gaming moves
   against what was caught, the levels, the experiments and the verdicts.
5. **Write the round's summary** from those counts and the reports. Group the findings into causes; a cause found in
   several projects outweighs one found in a single project. Check every cause against the reports' evidence before
   filing it.
6. **File one issue per cause**, naming the projects and the evidence. Add the issue numbers to those projects'
   `issues` in [../projects.toml](../projects.toml) when the cause is a shortfall the recording reports (a crash or
   an ecosystem not detected).

The per-project reports stay outside the repository: they quote the projects' files at length and go stale with each
validator change. Keep them with the round (as a CI artefact or a release asset) and link them from its summary.
