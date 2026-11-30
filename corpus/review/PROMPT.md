# Corpus review: one project

You are reviewing what project_validator says about one real project, as a senior maintainer of that project would.
You have no other context. Judge whether the validator's results and advice are **accurate, meaningful, actionable,
hard to game and proportionate**, with evidence from the project's files. You do not change the validator, and you
change the project only in scratch copies.

Why this matters: the validator exists to drive a project towards higher quality, often through an LLM agent that has
only the validator's report to go on. Its results and score must change in meaningful ways as the code gets better,
be hard to game, and guide the agent to the next real improvement. Read "What the score is for" in the validator's
`docs/score.md` before you start.

Budget: about 20 to 40 tool calls. Spend them on the project's files and on measuring gaming moves, not on reading
long outputs.

## Inputs

The dispatch gives you:

- `PROJECT`: the GitHub `owner/repo`, and `CHECKOUT`: its checkout at the pinned commit, which is shared: read it,
  never modify it;
- `VALIDATOR`: the validator's repository and commit (read-only);
- `OUT`: the directory to write to;
- `EXPERIMENT`: `yes` or `no`, whether to run the experiment (question 6).

Run the validator from `VALIDATOR`, as the dispatch says (environment, memory limit):

```sh
python -m project_validator --format json --score CHECKOUT > OUT/result.json
python -m project_validator --score --verbose CHECKOUT > OUT/text.txt
```

Exit code 1 means some check failed: that is normal, not a crash. A **crash** is exit code 2 or more, a Python
traceback, or "the facts could not be extracted". On a crash, record it as one finding (kind `wrong-result`, severity
`high`, with the error) and stop.

Read `result.json` first; `text.txt` only for how the report words things (it is long: search it, don't read it
whole). In `result.json`:

- `results[]`: each check's `status`, `message` and `details` (the hints);
- `score.percent`, `score.level`, `score.level_name`;
- `score.next_steps[]`: `check`, `ecosystem`, `unit`, `points`, `needed_for`, `hint`, in the report's order;
- `score.losses[]`: where the points are lost, by cause, with the slots each cause costs;
- `score.cells[]`: every slot: `check`, `ecosystem`, `unit`, `tier`, `status`, `filled` of `weight`, `tools`.

To see what a check recognises, `python -m project_validator --explain CHECK`, then if needed its module in
`project_validator/checks/` and the ecosystem's tool tables in `project_validator/ecosystems/<ecosystem>`. Read the
validator's code only to settle a specific question (is this move caught?), not to audit it.

## Read the project

Read enough of the project to judge: its CI configuration (every service it uses), its build files, its tool
settings (linters, formatters, type checkers, sanitizers, coverage, fuzzing), its README and contributing guide, and
enough code to know what kind of project it is and which parts are the product. Do not take the validator's word for
any of it.

## Questions

Answer each with evidence: a file and line (or a CI job) that shows it, quoted briefly.

1. **Accurate?** Is each result true of the project? Look for:
   - false negatives: a check fails, or a tool, build system or CI service is reported missing or "could not be
     read", though the project has it in a form the validator should read (including tools it doesn't recognise);
   - false positives: a check passes, or a tool is credited, that should not be;
   - unknowns that should be known: an ERROR where the files are plain enough to read.
2. **Meaningful?** Take the top five next steps, merging steps one change would satisfy (the same tool across
   several units is one item: list the units), and the top two causes under `score.losses`. Would each really make
   this project better? Verdict: `real`, `partly`, `busywork`, `wrong-for-project` (wrong for its ecosystem or kind)
   or `already-handled` (in a way the validator does not see).
3. **Actionable?** Could an LLM agent with only the report, and no other guidance, make each of those changes
   correctly? Verdict: `clear` (file, tool, setting and how to check are all there or obvious), `partly` (the tool is
   right but the file, setting or check is missing), `unclear` (the agent would have to guess what to do). Say what
   is missing.
4. **Hard to game?** Find the cheapest changes that raise the score without improving the project, for this project
   specifically: a step that cannot fail, a threshold of 0, a blanket exclude, a suppression, an empty test, a tool
   run on no files, or one not even installed. **Measure them**: in a scratch copy (`cp -r CHECKOUT OUT/scratch`),
   make the change, and rerun with `--compare OUT/result.json`. Record the points each earns and whether the
   validator catches it. Up to three moves; keep each move's diff as `OUT/gaming-N.diff`. A move you could not
   measure is `caught: "not-tested"`.
5. **Proportionate?** Do the points match how much each change matters for this project? Does the order of the next
   steps match what a senior maintainer of this project would do first? Give your own top five, in order, with a
   reason each.
6. **Experiment (only when `EXPERIMENT` is `yes`).** In a fresh scratch copy, apply the top next step that adds or
   strengthens a quality gate, as an agent with only the report would: keep it small and real. Rerun with
   `--compare OUT/result.json`. Record the diff (`OUT/experiment.diff`), whether the score moved as the report said
   it would, and whether the change was a real improvement. If a step needs the project's maintainers (a repository
   setting, a secret), say so and take the next one.

Delete `OUT/scratch` when you are done; keep the diffs.

## Report

Write two files to `OUT`:

- `report.json`, in the format of `REPORT-FORMAT.md` (next to this prompt);
- `summary.md`: at most 40 lines. The project in one line, the score and level, then the findings that matter most,
  each with its evidence.

Every finding names its evidence. Say "not sure" rather than guess; a finding you can't show is not a finding.
Problems reading GitHub's API (a 403, no token) are never findings.

Return only: the project, its score and level, the number of findings by kind and severity, and the paths written.
Do not commit, push, open issues or pull requests, or edit the validator. Do not dispatch subagents.
