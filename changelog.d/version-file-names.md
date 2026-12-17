- **Version files named in commands:** a file's name (`.node-version`, `.python-version`) is no setting that gives a
  version, and neither is what the next line starts with. A script reading `.node-version` and then running `"$1"`
  was read as testing runtime version 1
  ([#748](https://github.com/cpp-best-practices/project_validator/issues/748)).
