- **ESLint rules switched off everywhere**: rules an eslintrc's top-level `rules` (package.json's `eslintConfig` too)
  or a flat-config object without `files` sets to `"off"` or `0` are read as switched off everywhere, priced in
  ESLint's strength like ruff's `ignore`.
