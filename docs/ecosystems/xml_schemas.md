# XML schemas

Learn more: [XML Schema](https://www.w3.org/XML/Schema), [XSLT](https://www.w3.org/TR/xslt-30/).

Two formats, by suffix. **XML Schema**: XSD (`.xsd`), RELAX NG (`.rng`, `.rnc`), Schematron (`.sch`), NVDL (`.nvdl`) and
DTDs (`.dtd`, `.ent`). **XSLT**: `.xsl`, `.xslt`. Parse errors are `data-wellformed`'s.

## `schema-validation`

`xmllint --noout --schema <schema> <documents>` (or `--relaxng`, `--schematron`, `--dtdvalid`, `--valid`; xmllint alone
only parses), `jing <schema> <documents>`, onvdl, SchXslt, or the `com.nwalsh.gradle.relaxng.validate` Gradle plugin.

## `tests-run`

XSpec suites (`*.xspec` with an `x:description`), run by `xspec.sh -t` or the XSpec Maven or Ant targets.

## `code-formatting`

`prettier --plugin=@prettier/plugin-xml --check`.

## `schema-declared`

Every XSD declares `targetNamespace`, and every document of a project XSD (its root element is in the schema's
namespace) names the schema's location: `xsi:schemaLocation`, `xsi:noNamespaceSchemaLocation`, or an `<?xml-model
href="…"?>`. Documents under a test directory are only reported. RELAX NG and Schematron schemas are not asked.

## `schema-examples`

xmllint (with a schema) or jing run on an `examples`, `samples`, `valid` or `invalid` directory.

## Not judged

`elementFormDefault` (a choice with a default).
