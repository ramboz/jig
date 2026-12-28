---
status: accepted
---

# ADR-0003: Four short skills; the rest is left to the host, to other tools, or out

## Context

jig once had about twenty skills and many guards for work done side by side. In a trial of small tasks, with one branch and one session, what the guards
are for never came up, and together they were most of its size. So they were dropped by argument and the owner's word, not because they were shown to be useless.

## Decision

- **The skills are `spec`, `build`, `fix` and `decide`.** Open questions are a step in `spec`, and writing the test first is a step in `build` and `fix`. The tests cover the edge cases that the
  report or the criteria name, not only the one that was reproduced.
- **Left to others:** reviews of code, design and security to the host's own review tools, code health to the project's linters, landing to git and GitHub.
- **Left out:** reserving numbers for specs and decisions, claims on slices, fetching at the start of a session, a setting that names other skills, a gate on how a spec is framed, a review step
  for the owner, and skills that explain terms, elicit a vision or give a briefing.
- **What takes their place:** `jig lint` finds a number that is used twice, and one of the two gets a new number. A stale branch shows at the merge. The host picks skills by their description. The owner
  reviews on GitHub.

## Options rejected

- **Take the guards along.** Together they bring back the size and the overhead that went.
- **Fetch at the start of a session.** It adds the network as a way for each session to fail.

A skill that is missed can come back by adding one file.
