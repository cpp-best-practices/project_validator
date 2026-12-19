- **CMake's `test` target runs CTest**
  ([#798](https://github.com/cpp-best-practices/project_validator/issues/798)): `make test`, `ninja test`,
  `make -C build test` and `ninja -C build test` in a build tree the job configures with CMake are credited to
  CTest, while Meson's `ninja test` stays Meson's.
