---
status: accepted
---

# ADR-0001: jig guides the agent, servo judges the work

## Context

An earlier jig had many scripts, checks and hooks that refused work. A few short skills did as well in a comparison, at less cost.
Later a page of rules, the list of decisions and one skill built ten slices as correctly as the full set of checks, for $4.44 against $6.39.
Asked for something that goes against a decision, that small guide stopped in 5 of 5 tries. This was one small project and one model.

## Decision

1. **jig only guides.** One hook, at the start of a session, gives the rules, the decisions in force and the open slices. Four skills say how to work.
   `jig status` and `jig lint` read the files.
2. **jig blocks nothing.** Proof that a bug's test fails on the old code, the scan for secrets and the review are servo's, on the pull request.
3. **What a change claims is read from its files,** never from commit messages: a slice set to `done`, a test that fails on the old code. Whether
   work has landed is judged the same way, by what the files on the main branch contain.
4. **A slice that goes against a decision stops.** The agent writes the replacement it proposes, and only the owner accepts it.

## Options rejected

- **Trim the old checks.** The parts that cost the most are the ones to trim.
- **A second check in jig, beside servo's.** Two gates on one pull request are what this removes.
- **No jig.** Plain Claude Code built the slices as well, but stopped at the contradiction in only 2 of 5 tries.
- **Lines in commit messages that say what was proven or reviewed.** A squash merge loses them, and people forget them.

## Consequences

A project with jig and without servo has guidance and no gate. Nothing in jig stops a secret from being written or a destructive command from
running. The host's permissions, branch rules and GitHub's push protection have to do that. servo sees a secret only after it was pushed.
