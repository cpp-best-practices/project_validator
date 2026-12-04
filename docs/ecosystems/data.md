# Data

Learn more: [JSON](https://www.json.org/), [TOML](https://toml.io/), [XML](https://www.w3.org/XML/),
[YAML](https://yaml.org/).

Formats: JSON (`.json`, `.jsonc`), TOML (`.toml`), YAML (`.yaml`, `.yml`) and XML (`.xml`, `.xsd`, `.xsl`, `.xslt`),
read in the project and its configuration directories (`.github`, `.gitlab`, `.circleci`, `.buildkite`, `.devcontainer`,
`.vscode`), so a CI workflow is judged as YAML. `--map` lists them under `formats`.

## `data-wellformed`

Every file parses, per format in each unit. Accepted:

- comments and trailing commas in JSON that tools read with comments: `*.jsonc`, `tsconfig*.json`, `jsconfig.json`,
  `devcontainer.json`, `.vscode/*.json`, `pyrightconfig.json`, `turbo.json`, `.luarc.json`, `asv.conf.json`,
  `.eslintrc.json`, `biome.json`, `deno.json`, Nerdbank.GitVersioning's `version.json`;
- any tool's YAML tags (GitLab's `!reference`); YAML is 1.2: a tab is accepted anywhere but in
  indentation (`kind: Service<TAB>`).

A file that does not parse is reported as a template, not failed, when it holds `@NAME@` placeholders, a word of its
name after the first says so (`Dockerfile.template`, `config.tmpl.yaml`, `*.j2`), or a line opens a template block (`{%`
or `{{`). XML external entities are never read.
