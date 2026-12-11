- **A root package's lints are its own**: `unsafe_code` forbidden in the root `Cargo.toml`'s `[lints.rust]` covers
  that crate only, no longer every member; `[workspace.lints]` inherited per member is the build-wide form.
