# Changelog fragments

Each change to the validator adds its CHANGELOG.md entry here, as a file of its own
([#540](https://github.com/cpp-best-practices/project_validator/issues/540)), so that two open pull requests never
edit the same lines of [CHANGELOG.md](../CHANGELOG.md). The release adds them to its section and deletes them (see
CONTRIBUTING.md's [Releasing](../CONTRIBUTING.md#releasing)).

- **The file:** `changelog.d/<slug>.md`, a short name of the change in lower case with hyphens
  (`unread-ci-steps.md`). The pull request's number is not needed: it isn't known before the pull request is opened.
  The release adds the fragments in the order of their file names.
- **What it holds:** one Markdown bullet, in the voice of CHANGELOG.md: a dash and a bold lead, then what the change
  does, its further lines indented by two spaces, wrapped at 120 columns, with no blank line. Link each issue with its
  full address, `[#540](https://github.com/cpp-best-practices/project_validator/issues/540)`. A fragment that is not one
  bullet fails the tests and the release.
- **When:** a pull request that changes `project_validator/` adds a fragment, or CI's `lint` job fails. A change
  with nothing to tell a user (a refactoring, a test) is labelled `no-changelog` instead; the label is read when CI
  starts, so add it before pushing.

An example, `unread-ci-steps.md`:

```markdown
- **Unread CI steps** ([#478](https://github.com/cpp-best-practices/project_validator/issues/478)): `lukka/run-cmake`
  and `actions-rs/cargo` are read as the commands they run.
```

This README is not a fragment.
