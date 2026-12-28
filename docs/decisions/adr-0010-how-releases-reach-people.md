---
status: accepted
---

# ADR-0010: Projects follow a branch that names the newest release; 3.0 replaces jig 2 on `main` in one step

## Context

A version number in every project means an edit in every project for each release, and a project that lags keeps old faults. And people with jig 2 use `main`, so nothing half-ready may appear there.

## Decision

1. **A project follows a branch, not a version.** That branch moves only forward, from one release to the next, so nobody gets work that isn't released. Each release keeps its own tag, which doesn't move, and new content always has a new version.
   A fixed version stays possible, to hold a release back, or for a project whose owner doesn't control jig's repo.
2. **A branch that people follow keeps the name of the plugin, of the marketplace and the path.** A new name starts a new branch to follow.
3. **A bad release is followed by a new one.** The branch doesn't go back.
4. **The new jig replaces jig 2 on `main` in one step, as 3.0.** Until then `main` gets only fixes for jig 2, the betas are tagged on their own branch, and what lands holds nothing of jig 2. A project with jig 2 needs a way over first. The
   owner decides when, after trying it.

## Options rejected

- **A fixed version in every project, or a bot that raises it.** Both mean a change in each project for each release.
- **Follow the branch where the work is done.** People would run what isn't released. Between a new version and its tag, the marketplace file names a tag that doesn't exist yet, so an install fails.
- **A tag that moves.** git refuses to fetch it.
- **jig 2 and 3 side by side on `main`.** The new one would be there before it can replace the old, and the repo would hold both.

## Consequences

Whoever can push to the branch reaches everyone who follows it, so it has to be protected.
