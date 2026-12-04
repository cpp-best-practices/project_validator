# Fixing findings

From a report to a fixed project.

1. **Start from the next steps.** Every report lists them, worth the most first, and **where points are lost** says the
   same by cause, with what corrects each ([the score](score.md)).
2. **Read what the check asks.** Each check's name links to [the Checks page](checks.md): when it passes, why it
   matters and what each ecosystem accepts. `project_validator --explain CHECK` prints the same. Each language links to
   its [ecosystem page](ecosystems/): the tools, settings and how CI must run them.
3. **Find where it was found.** A result's details name files and lines, linked in the HTML report and the Markdown.
   The HTML report's facts browser traces each answer to the CI job, command or setting it came from.
4. **Put the gate in place in CI.** A tool that only runs locally, or whose failure cannot fail CI (`|| true`,
   `continue-on-error`), counts for half at most. Rerun with `--compare BEFORE.json` to see what moved
   ([options](usage.md#options)).

## When the report is wrong about the project

- **Code that is not the product** (scripts, examples, docs): name it with `--auxiliary`, or name the product with
  `--primary`. It is still judged, but its failures are warnings.
- **An unknown answer** (`ERROR`): the validator could not read something that decides it, such as a matrix computed
  by an expression or a reusable workflow in another repository (`--fetch-remote` reads those). It is a gap in the
  validator: `--allow-unknown` judges by what could be read, and an issue lets it be fixed.
- **A tool the validator does not know**: a [plugin](plugins.md) can teach it, and an issue can add it for everyone.
