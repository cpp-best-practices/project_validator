# JavaScript

Learn more: [JavaScript](https://developer.mozilla.org/en-US/docs/Web/JavaScript).

Recognised by `.js`, `.mjs`, `.cjs` and `.jsx` sources, a `package.json` that names an entry point (`main`, `module`,
`exports`, `bin`) or `deno.json`. Package scripts CI runs (`npm test`, `npm run lint`, Deno tasks) count as CI
configuration.

[TypeScript](typescript.md) is judged separately; `type-checking` does not apply to JavaScript. In a project with
TypeScript sources, JavaScript tool configuration (`eslint.config.js`, `vite.config.mjs`, `.prettierrc.cjs`,
`gulpfile.js`) and a package.json `main` do not make it a JavaScript project.

## `tests-run`

`*.test.*`, `*.spec.*`, `*_test.*`, `__tests__/` or top-level `test/` files run by jest, vitest (or Vite+'s `vp test`),
mocha, ava, borp, qunit, `node --test` (or node running a runner's entry point or the test directory), `deno test`,
`bun test`, playwright or a package script (`npm test`, `nub run test`).

## `fuzz-testing`

Jazzer.js fuzz targets (an exported `fuzz` function, or `it.fuzz(` tests, in `.js`, `.mjs`, `.cjs` or `.ts` files), run
in CI by `npx jazzer <target>` or by `jest` with `JAZZER_FUZZ=1` set in the step or job environment. fast-check tests
alone warn: they are property-based tests.

## `coverage`

c8, nyc, Jest (`--coverage`, or `collectCoverage: true` in its configuration or package.json's `jest`), Vitest
(`--coverage`, or coverage `enabled: true` in its configuration), `deno test --coverage` or
`node --test --experimental-test-coverage`, run directly, through `npx` and other package runners, or through package
scripts. `bun test --coverage` counts lines only. A threshold of 0 (`c8 --check-coverage --lines 0`, Vitest's
`thresholds: { lines: 0 }`, or `100: false`) gates nothing.

## `platform-matrix`

The toolchains are Node.js, Deno or Bun versions. A JavaScript action's self-test (a step `uses: ./`) runs on the Node
its `action.yml` names (`runs.using: node24`).

## `compiler-warnings`

A linter: eslint, `biome lint` / `biome ci`, `deno lint`, or oxlint.

## `warnings-as-errors`

A lint warning fails CI: `eslint --max-warnings 0`, `biome ci` or `--error-on-warnings`, `deno lint`, or
`oxlint --deny-warnings`.

## `mutation-testing`

StrykerJS (`stryker run`, also via `npx` or a package script; settings in `stryker.config.json`, `.js`, `.mjs` or
`.cjs`, or `stryker.conf.json` or `.js`). `stryker run --incremental` counts as running on the changes only.

## `code-formatting`

`prettier --check` (or `-l`; settings in `.prettierrc*`, `prettier.config.*` or package.json's `prettier` key),
`biome format`, `biome check` or `biome ci` (without `--write`), `deno fmt --check`, `dprint check` or `oxfmt --check`,
in CI or the package scripts and Deno tasks it runs. CI enforcement alone passes. A `.prettierignore` matching every
file (`*`) leaves prettier nothing to check, and the result names the pattern.

## `function-limits`

lizard in CI with a length limit, or eslint with `max-lines-per-function` on (not `"off"` or `0`). The rule on but
eslint not run in CI warns.

## `static-analysis`

eslint (or `next lint`, or xo), oxlint, `biome lint` / `check` / `ci` or `deno lint`, in CI, a pre-commit hook CI runs,
or package scripts CI runs.

## `security-scanning`

eslint with `eslint-plugin-security` (or `@microsoft/eslint-plugin-sdl`), run in CI (a setting alone does not count).
CodeQL, GitLab SAST or semgrep count too.

## `dependency-management`

Dependencies in `package.json` (or `imports` in `deno.json`) are locked by a committed `package-lock.json`,
`npm-shrinkwrap.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`, `bun.lockb` or `deno.lock`, libraries included.

## `dependency-audit`

`npm audit` (not `npm audit signatures`), `pnpm audit`, `yarn npm audit` / `yarn audit` or `bun audit`.

## `license`

`license` in `package.json`.

## `committed-artifacts`

`node_modules/`, a top-level `coverage/` and `*.tsbuildinfo` (not `dist/`, which a JavaScript GitHub Action commits).

## `vcs-ignore`

`node_modules/`.
