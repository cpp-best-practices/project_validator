- **ESLint path switch-offs**: rules an eslintrc `overrides` entry or a flat-config object with `files` sets to `"off"`
  or `0` are read as switched off for those paths, so they weaken ESLint like ruff's `per-file-ignores`; test idioms
  switched off for test paths still cost nothing.
