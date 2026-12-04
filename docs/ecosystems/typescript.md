# TypeScript

Learn more: [TypeScript](https://www.typescriptlang.org/).

Recognised by `.ts`, `.mts`, `.cts` and `.tsx` sources (`.d.ts` included), or `deno.json`. Everything but
`type-checking` works as for [JavaScript](javascript.md). Package scripts CI runs (`npm test`, `npm run typecheck`,
Deno tasks) count as CI configuration. JavaScript tool configuration (`eslint.config.js`, `vite.config.mjs`) does not
make the project a JavaScript one too.

## `tests-run`

`*.test.*`, `*.spec.*`, `*_test.*`, `__tests__/` or top-level `test/` files run by jest, vitest, mocha, ava, borp,
`node --test` (or node running a runner's entry point or the test directory), `deno test`, `bun test`, playwright or a
package script (`npm test`, `nub run test`).

## `fuzz-testing`

Jazzer.js fuzz targets (an exported `fuzz` function, or `it.fuzz(` tests, in `.js`, `.mjs`, `.cjs` or `.ts` files) run
in CI by `npx jazzer <target>`, or by `jest` with `JAZZER_FUZZ=1` in the step or job environment. fast-check tests
alone warn: they are property-based tests.

## `coverage`

c8, nyc, Jest (`--coverage`, or `collectCoverage: true` in its configuration or package.json's `jest`), Vitest
(`--coverage`, or coverage `enabled: true` in its configuration), `deno test --coverage` or
`node --test --experimental-test-coverage`, run directly, through `npx` or another package runner, or through package
scripts. `bun test --coverage` counts lines only.

## `platform-matrix`

The toolchains are Node.js, Deno or Bun versions.

## `compiler-warnings`

eslint, `biome lint` / `biome ci`, or `deno lint`.

## `warnings-as-errors`

`eslint --max-warnings 0`, `biome ci` or `--error-on-warnings`, or `deno lint`.

## `type-checking`

`tsc` (usually `tsc --noEmit`), `vue-tsc`, `deno check` or `deno test`, also through package scripts. Bonus for strict
mode: `"strict": true` or `@tsconfig/strictest` (or another strict published base) in `tsconfig.json`, or Deno
(strict by default).

## `mutation-testing`

StrykerJS (`stryker run`, `npx stryker run` or a package script; settings in `stryker.config.json`, `.js`, `.mjs` or
`.cjs`, or `stryker.conf.json` or `.js`). `stryker run --incremental` counts as running on the changes only.

## `code-formatting`

`prettier --check` or `-l` (settings in `.prettierrc*`, `prettier.config.*` or package.json's `prettier` key),
`biome format`, `biome check` or `biome ci` (without `--write`), `deno fmt --check`, `dprint check` or
`oxfmt --check`, in CI or the package scripts and Deno tasks it runs. CI enforcement alone passes.

## `function-limits`

lizard in CI with a length limit, or eslint with `max-lines-per-function` on (not `"off"` or `0`). The rule on but
eslint not run in CI warns.

## `static-analysis`

eslint (or `next lint`, or xo), oxlint, `biome lint` / `check` / `ci` or `deno lint`, in CI, a pre-commit hook CI runs,
or package scripts CI runs.

## `security-scanning`

eslint with `eslint-plugin-security` (or `@microsoft/eslint-plugin-sdl`) configured and run in CI. CodeQL, GitLab SAST
or semgrep count too.

## `dependency-management`

`package.json` dependencies (or `deno.json` `imports`) locked by a committed `package-lock.json`,
`npm-shrinkwrap.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`, `bun.lockb` or `deno.lock`, libraries included.

## `dependency-audit`

`npm audit` (not `npm audit signatures`), `pnpm audit`, `yarn npm audit` / `yarn audit` or `bun audit`.

## `license`

`license` in `package.json`.

## `committed-artifacts`

`node_modules/`, a top-level `coverage/` and `*.tsbuildinfo` (not `dist/`, which a JavaScript GitHub Action commits).

## `vcs-ignore`

`node_modules/`.
