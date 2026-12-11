- **nox environment guards**: a `session.run` behind an `if` reading the environment (`os.environ.get("CI")`,
  `"CI" in os.environ`, a module-level name set from one) counts only where the nox command's environment meets it,
  and is unknown where that is not settled, as Ruby's guards are.
