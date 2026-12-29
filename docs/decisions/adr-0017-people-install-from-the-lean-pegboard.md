---
status: proposed
---

# ADR-0017: People install jig from the lean pegboard

The owner on 2026-12-29, about the guide `docs/lean/try-it.md`: "we probably don't need this anymore and should rather prepare a new ai-pegboard release for the lean harness on a new branch and install all from there instead".

## Context

[0016](adr-0016-the-plugin-is-called-jig.md) has people follow a new branch `beta` in this repo, and servo would get one too. With hopper and gauge that makes four addresses, and an update in four places.

[ai-pegboard](https://github.com/ramboz/ai-pegboard/tree/lean) now has a branch `lean`, whose marketplace `ai-pegboard-lean` offers all four tools at their newest betas. Tried with Claude Code 2.1.358 on Linux:

- jig 2 stays installed beside it, and can be turned off for one project. 0016 said that this isn't possible, as both marketplaces are called `jig` there.
- Adding a marketplace with a name that somebody already has points that name at the new address, without asking. So the lean one can't be called `ai-pegboard` yet.

## Decision

1. **People install jig from `ai-pegboard-lean`,** and follow the branch `lean` there. It names released versions only, as [0010](adr-0010-how-releases-reach-people.md) asks for.
2. **There is no branch `beta` here.** The marketplace files at the top of this repo stay, for whoever wants jig from here.
3. **The rest of 0016 holds:** the name `jig`, and the old address that goes on offering `jig-lean` at beta.17.

## Replaces

Point 2 of 0016, and its last rejected option, a marketplace of another name. In the [plan 002](../specs/002-plain-name/spec.md), the branch `beta` of step 3, and the addresses in steps 4 and 5.

## Options rejected

- **A branch to follow in each of the four repos.** See above.
- **The lean tools on the pegboard's `main`.** People use jig 2 and the old servo from there for real work.

## Consequences

- When jig 3.0 replaces jig 2, people change over once more, from `ai-pegboard-lean` to `ai-pegboard`.
- After each release of a tool, the pegboard has to be told: its script takes the newest beta.
- Whoever can push to the pegboard's branch `lean` reaches everyone who follows it, so that one has to be protected.
