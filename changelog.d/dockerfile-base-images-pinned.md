- **Dockerfiles' base images are pinned as actions are** (#689): `action-pinning` passes a digest, warns on a version
  tag, and fails no tag or `latest`, filling in global `ARG` defaults. Dockerfiles in configuration folders
  (`.devcontainer/`) are read for `dependency-updates` too.
