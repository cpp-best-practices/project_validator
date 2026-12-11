- **Objective-C judged**: Objective-C (`.m`) is judged with C and Objective-C++ (`.mm`) with C++, each by its own
  flags (`CMAKE_OBJC_FLAGS`, `OBJC_EXTENSIONS`, Meson `objc_std`), where the project is C or C++ or its build files
  enable them; the C-family checks no longer skip them. cppcheck and dextool do not count for them.
