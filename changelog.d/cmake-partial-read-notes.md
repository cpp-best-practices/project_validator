- **CMake partial reads** ([#852](https://github.com/cpp-best-practices/project_validator/issues/852)): CMake limits
  and unreadable files keep the facts already read and record a `PartlyRead` note; deeply nested `cmake -P` scripts no
  longer crash.
