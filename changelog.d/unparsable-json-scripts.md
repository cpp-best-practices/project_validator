- **Unparsable JSON task files are unknown**: a `package.json`, `composer.json`, `deno.json`, nx `project.json` or
  `nx.json` that does not parse makes the scripts, tasks and targets CI runs from it unknown, not missing; without CI,
  such a manifest may hold the `check` script, so its local-checks job is unknown.
