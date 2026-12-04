# Data

Learn more: [JSON](https://www.json.org/), [TOML](https://toml.io/), [XML](https://www.w3.org/XML/),
[YAML](https://yaml.org/).

Data and configuration formats: JSON (`.json`, `.jsonc`), TOML (`.toml`), YAML (`.yaml`, `.yml`) and XML (`.xml`,
`.xsd`, `.xsl`, `.xslt`). Formats, not languages: no toolchain, test, coverage or dependency check applies, and they
make no language the project's (`--map` lists them under `formats`). Only hygiene is asked.

Data files are read in the project and its configuration directories (`.github`, `.gitlab`, `.circleci`, `.buildkite`,
`.devcontainer`, `.vscode`), so a CI workflow is judged as YAML. Vendored files (`third_party/`, `vendor/`) are not
read.

## `data-wellformed`

Every file parses, judged per format in each unit. Fix or rename what does not. Accepted:

- Comments and trailing commas in JSON that tools read with comments: `*.jsonc`, `tsconfig*.json`, `jsconfig.json`,
  `devcontainer.json`, `.vscode/*.json`, `pyrightconfig.json`, `turbo.json`, `.luarc.json`, `asv.conf.json`,
  `.eslintrc.json`, `biome.json`, `deno.json`, Nerdbank.GitVersioning's `version.json`.
- Any tool's YAML tags (GitLab's `!reference`). YAML is 1.2: a tab is fine except in indentation.
- Deeply nested JSON. XML external entities are never read.

Files over 5 MiB are not parsed, and said so. Test data (`tests/`, `spec/`, `fixtures/`, ...) is reported, not judged.
A file that does not parse is reported as a template, not failed, when it holds `@NAME@` placeholders, when a word of
its name after the first says so (`Dockerfile.template`, `config.tmpl.yaml`, `*.j2`), or when a line opens a template
block (`{%` or `{{` after indentation). A file that parses is data, whatever its name (`*.template.json`).
