# Status

**Now:** step 0 is running, together with what doesn't depend on it: step 1, jig 160-01 to 03, servo 055-01 and 02. Next: servo 055-03, then step 3.

| Step | State | Evidence |
|---|---|---|
| 0. Walls | in progress | |
| 1. Fresh documents | in progress | |
| 2. jig and servo | in progress | |
| 3. Review and hopper | spec written | hopper spec 004, 53bf714 |
| 4. Demo repo | not started | |
| 5. hopper builds hopper | not started | |
| 6. Ready for own projects | not started | |

## Paid runs

Limit $50. Used so far: $0. The comparison before this, about $22, doesn't count.

| Date | Run | Cost |
|---|---|---|

## Choices made without the owner

- **A slice names what it builds on** with `needs: 001-01` in its frontmatter. jig had no key for it, and hopper has to know what can go on
  when something is stuck.
- **A slice whose title starts with "Fix" is a bug fix.** hopper titles its pull request `fix: …`, so servo asks for the proof.
- **hopper calls `servo check --static` before it pushes**, instead of having a second secret scan of its own.
- **hopper's log is in the shared `.git` folder** of the project, so it can't be committed and needs no ignore rule.

## Known not to work

None yet.
