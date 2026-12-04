# XML schemas

Learn more: [XML Schema](https://www.w3.org/XML/Schema), [XSLT](https://www.w3.org/TR/xslt-30/).

Two formats recognised by suffix. **XML Schema**: XSD (`.xsd`), RELAX NG (`.rng`, compact `.rnc`), Schematron
(`.sch`), NVDL (`.nvdl`) and DTDs (`.dtd`, `.ent`). **XSLT**: `.xsl`, `.xslt`. Parse errors belong to
`data-wellformed` (its parser never fetches external DTDs or entities); XSpec suites (`.xspec`) are XML too.

A CI job works with the ecosystem when it runs xmllint, jing, onvdl, SchXslt or XSpec.

## `schema-validation`

CI validates documents against the schemas: `xmllint --noout --schema <schema> <documents>` (or `--relaxng`,
`--schematron`, `--dtdvalid`, `--valid`; xmllint alone only parses), `jing <schema> <documents>`, onvdl for NVDL,
SchXslt for Schematron, or the `com.nwalsh.gradle.relaxng.validate` Gradle plugin in a build CI runs.

## `tests-run`

XSpec suites (`*.xspec` with an `x:description`), run by `xspec.sh -t` (or the XSpec Maven or Ant targets, e.g.
`mvn test`).

## `code-formatting`

prettier with `@prettier/plugin-xml` (`prettier --plugin=@prettier/plugin-xml --check`).

## `schema-declared`

Every XSD declares `targetNamespace`, and every document of a project XSD names the schema's location on its root:
`xsi:schemaLocation` (`xsi:noNamespaceSchemaLocation` without a namespace), or an `<?xml-model href="…"?>` before it.
A document belongs to a schema when its root element is in the schema's `targetNamespace` (or is a global element of a
schema without one); other XML is not asked. Documents under a test directory are reported, not judged. RELAX NG and
Schematron schemas are not asked.

## `schema-examples`

xmllint (with a schema) or jing run on an `examples`, `samples`, `valid` or `invalid` directory. Warns when CI checks
none.

## Not judged

`elementFormDefault` (a choice with a default). The other checks have no tool for schemas or stylesheets.
