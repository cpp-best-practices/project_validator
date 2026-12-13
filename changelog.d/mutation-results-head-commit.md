- **Keeping mutation results between pushes**: the hint to run mutation testing on a pull request's changes only adds
  that results kept between pushes need the pull request's head commit, not the merge commit CI checks out, which each
  push replaces.
