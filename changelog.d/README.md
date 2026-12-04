# Changelog fragments

Each change adds its CHANGELOG.md entry here as a file of its own
([#540](https://github.com/cpp-best-practices/project_validator/issues/540)), so open pull requests never conflict in
[CHANGELOG.md](../CHANGELOG.md). A release moves them into its section (see
[Releasing](../CONTRIBUTING.md#releasing)).

- **File:** `changelog.d/<slug>.md`, a short lower-case name with hyphens. Fragments are added in file-name order.
- **Content:** one Markdown bullet with a bold lead, further lines indented by two spaces, wrapped at 120 columns, no
  blank line. Link issues by full URL. A fragment that is not one bullet fails the tests.
- **When:** every pull request that changes `project_validator/`, or CI's `lint` job fails. A change with nothing to
  tell users is labelled `no-changelog` instead, before pushing (the label is read when CI starts).

Example, `unread-ci-steps.md`:

```markdown
- **Unread CI steps** ([#478](https://github.com/cpp-best-practices/project_validator/issues/478)): `lukka/run-cmake`
  and `actions-rs/cargo` are read as the commands they run.
```

This README is not a fragment.
