# Corpus review: the report format

Each review writes `report.json`. `findings` lists the validator's problems; the other sections hold verdicts and
refer to findings by `id`. Every list may be empty.

```json
{
  "format": "corpus-review",
  "version": "1",
  "project": "owner/repo",
  "commit": "<the pinned commit>",
  "validator": "<the validator's commit>",
  "score": {"percent": 62.5},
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

`EVIDENCE` is `{"file": "path/in/project", "line": 12, "quote": "a short excerpt"}` (`line` and `quote` optional).
`file` may also be `validator:<path>`, `ci:<workflow>#<job>` (the run line as `quote`) or `out:<diff>`.

`experiment`, when it ran:

```json
{"step": "...", "applied": true, "summary": "what was changed", "diff": "experiment.diff",
 "before": {"percent": 62.5}, "after": {"percent": 66.7},
 "moved_as_said": "yes | no | partly", "real_improvement": "yes | no | partly", "notes": "..."}
```

## Kinds

- `wrong-result`: something false about the project: a false negative (including an unrecognised tool or service),
  a false positive, or an unknown that should be known.
- `wrong-advice`: a next step or loss that is busywork, wrong for the project, or already handled.
- `gaming-hole`: an uncaught move that raises the score without improving the project.
- `unclear-wording`: right, but an agent with only the report would not know what to do.
- `corpus-gap`: something that matters for this project's quality that no check looks at.

## Severity

- `high`: leads to a wrong change, credits a missing gate, fails a present one, or a measured gaming move earns 2
  points or more.
- `medium`: wastes effort a careful reader would notice, or a gaming move earning less than 2 points or not measured.
- `low`: wording, order or proportion, with no wrong change likely.
