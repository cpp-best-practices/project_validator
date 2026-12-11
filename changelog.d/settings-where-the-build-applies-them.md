- **Settings count where the build applies them**: a compiler or lint setting counts in a unit only when every target
  compiling its code gets it through the build's scoping. CMake flags follow directories and `target_link_libraries`
  (an INTERFACE warnings target counts where targets link it), Meson's per target and `declare_dependency`, Cargo's
  `[lints]` per package, MSBuild's per project or `Directory.Build.props` below.
