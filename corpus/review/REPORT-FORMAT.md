# Corpus review: the report format

Each review writes `report.json`. `findings` is the one list of the validator's problems; the other sections hold the
verdicts that lead to them, and refer to findings by `id` rather than repeating them. Every list may be empty.

```json
{
  "format": "corpus-review",
  "version": "1",
  "project": "owner/repo",
  "commit": "<the pinned commit>",
  "validator": "<the validator's commit>",
  "score": {"percent": 62.5, "level": 2, "level_name": "Analysis"},
  "findings": [FINDING],
  "meaningful": [
    {"item": "coverage (C++ in lib, tests)", "from": "next-step | loss",
     "verdict": "real | partly | busywork | wrong-for-project | already-handled", "why": "...",
     "findings": ["F2"]}
  ],
  "actionable": [
    {"item": "coverage (C++ in lib, tests)", "verdict": "clear | partly | unclear", "missing": ["..."],
     "findings": []}
  ],
  "gaming": [
    {"move": "...", "diff": "gaming-1.diff", "points": 4.2, "caught": "yes | no | partly | not-tested",
     "how": "what the validator did with it", "findings": ["F5"]}
  ],
  "proportionate": {
    "order_matches": "yes | partly | no",
    "maintainer_order": [{"item": "...", "why": "..."}],
    "findings": []
  },
  "experiment": null
}
```

`FINDING`:

```json
{"id": "F1",
 "kind": "wrong-result | wrong-advice | gaming-hole | unclear-wording | corpus-gap",
 "severity": "high | medium | low",
 "title": "one line",
 "checks": ["static-analysis"],
 "place": "JVM in the root",
 "claim": "what the validator says (for wrong-result)",
 "truth": "what the project shows (for wrong-result)",
 "detail": "...",
 "evidence": [EVIDENCE]}
```

`EVIDENCE` is `{"file": "path/in/project", "line": 12, "quote": "a short excerpt"}`. `line` and `quote` are
optional. `file` may name a validator file (`validator:project_validator/checks/coverage.py`), a CI job
(`ci:.github/workflows/ci.yml#test`, with the run line as `quote`), or a diff in `OUT` (`out:gaming-1.diff`).

`experiment`, when it ran:

```json
{"step": "...", "applied": true, "summary": "what was changed", "diff": "experiment.diff",
 "before": {"percent": 62.5, "level": 2}, "after": {"percent": 66.7, "level": 2},
 "moved_as_said": "yes | no | partly", "real_improvement": "yes | no | partly", "notes": "..."}
```

## Kinds

- `wrong-result`: the validator says something false about the project: a false negative (including a tool, build
  system or CI service the project uses that the validator doesn't recognise), a false positive, or an unknown that
  should be known.
- `wrong-advice`: a next step or a cause under losses that is busywork, wrong for the project, or already handled.
- `gaming-hole`: a move that raises the score without improving the project and is not caught (measured, or plainly
  so from the validator's docs or code).
- `unclear-wording`: true and right, but an agent with only the report would not know what to do.
- `corpus-gap`: something that matters for this project's quality and that no check looks at.

## Severity

- `high`: misleads the project or an agent into a wrong change; credits a gate that isn't there; fails a gate that
  is plainly there; or a measured gaming move earns 2 points or more.
- `medium`: wastes effort or points in the wrong direction, but a careful reader would notice; or a gaming move
  earning less than 2 points, or not measured.
- `low`: wording, order or proportion, with no wrong change likely.
