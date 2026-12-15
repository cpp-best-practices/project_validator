- **A CTest fuzz test's time reads its CMake variables** (#692): `-max_total_time=${FUZZ_RUNTIME}` shows the value the
  build settles in the jobs running it (a cache default, unless a job's configure sets it with `-D`), not the
  variable's name.
