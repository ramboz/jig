---
status: proposed
---

# ADR-0090: jig guides the agent; servo judges the work

## Context

Two tools gate the same work today. jig checks trailers, reviews and test proof in hooks and in CI; servo gates with an
oracle and its own hooks. Each has had to be taught about the other. On 2026-12-25 the owner approved a leaner plan for
both, to be built if a comparison held up.

It did, on a small scale (`ramboz/hopper`, branch `claude/exciting-ride-2m5xz3`, `bench/lean/results/`). A 12-line page of
rules, one line per decision and one skill, with a fresh review, built ten slices in a row as correctly as jig v3 and
servo v1 did, for $4.44 against $6.39. Asked for something that goes against a decision, it stopped and proposed a new one in
5 of 5 tries. Today's stack built it 5 times, then refused to accept it.

## Decision

1. **jig only guides.** One hook, at session start, loads the working rules, the decisions in force and the open slices.
   Four skills (`spec`, `build`, `fix`, `decide`) say how to work. `jig status` and `jig lint` stay.
2. **jig blocks nothing.** The Stop and PreToolUse hooks, `jig check`, `jig teeth`, `jig base` and `jig tag` go. Proof that a
   bug's test fails on the old code, the secret scan and the review become servo's check on the pull request.
3. **No commit trailers.** What a change claims is read from its files: a slice set to `done`, a test that fails on the old code.
4. **A conflict with a decision stops the work.** The agent writes the replacement it proposes, and only the owner accepts it.

## Options rejected

- **Keep jig v3 and trim it.** The parts that cost the most, the hooks, trailers and base pins, are the parts to trim.
- **Keep jig's checker beside servo's.** Two gates on one pull request are what this removes.
- **No jig at all.** Plain Claude Code built the ten slices as well, but stopped at the contradiction in only 2 of 5 tries.

## Consequences

- A project with jig and without servo has guidance and no gate.
- Nothing stops a secret from being written, or a force-push or `rm -rf`, inside a session. The host's permissions,
  branch rules and GitHub's push protection have to do that. servo sees a secret only after it was pushed.
- If accepted, this replaces ADR-0076 sections 1 to 4 and 7, the rows on review and teeth in its section 8, ADR-0085, and what
  ADR-0084 says of trailers. It replaces the half of ADR-0087 on CI, as jig has no check to follow; the plugin keeps its channel.
  ADR-0086 stands, but the review of the release cycle no longer decides when v2 goes: the owner does, after the pilot.
  ADR-0079 was never accepted and is dropped.
  ADR-0080 (work across several repos) is parked until the single-repo path works. ADR-0081's limit of 3,000 lines becomes
  700. ADR-0088 and ADR-0089 stand. The work is on `v3-lean`, not `v3-poc`.
- The evidence is one small project, one model and one contradiction. The index of decisions was not shown to be needed.
