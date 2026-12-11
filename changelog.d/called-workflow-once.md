- **A called workflow is read once**: a workflow that runs before merge on its own, called by another without inputs
  (a release workflow calling CI), no longer adds a second copy of its jobs.
