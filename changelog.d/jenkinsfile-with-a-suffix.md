- **Jenkinsfiles named with a suffix:** a root file named `Jenkinsfile` and a suffix after `.`, `_` or `-`
  (`Jenkinsfile_develop`, `Jenkinsfile.release`) is Jenkins configuration, as `Jenkinsfile` is. A project with only
  such files was told that it has no CI
  ([#764](https://github.com/cpp-best-practices/project_validator/issues/764)).
