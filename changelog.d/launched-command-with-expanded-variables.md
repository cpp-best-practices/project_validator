- **Launched commands with expanded variables**: a launcher's command (`env PATH=... cmake ${OPTIONS}`) is followed
  when its variables expand to more words than the line has, so libgit2's `-DENABLE_WERROR=ON`, passed through a
  composite action's input, counts.
