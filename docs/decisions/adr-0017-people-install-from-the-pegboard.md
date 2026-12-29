---
status: accepted
---

# ADR-0017: People install jig from the pegboard for the betas, which follows the branch `beta`

The owner on 2026-12-29: "I think what I want is a "beta" branch on jig/servo/etc. And a beta branch on pegboard that points to those, and people can just install all the betas for the complete harness from there. and once in a while, I make proper releases and update the main pegboard"

## Context

[0016](adr-0016-the-plugin-is-called-jig.md) gives jig a branch `beta` to follow, and people were to add this repo's own marketplace from it. With servo, hopper and gauge that makes four addresses, and an update in four places.

Tried with Claude Code 2.1.358 on Linux:

- If a marketplace names a branch and no commit, and the branch moves to a new version, `claude plugin marketplace update` and `claude plugin update` bring that version.
- From a marketplace of another name, the new jig can be installed beside jig 2, which can then be turned off for one project. 0016 said that this isn't possible, as both marketplaces are called `jig` there.

## Decision

1. **The branch `beta` of this repo moves only from release to release,** as 0016 says. servo, hopper and gauge have one too.
2. **People install from the branch `beta` of [ai-pegboard](https://github.com/ramboz/ai-pegboard/tree/beta).** Its marketplace `ai-pegboard-beta` offers these four branches, and names no versions.
3. **Proper releases go to the pegboard's `main`,** when the owner makes one.
4. **The marketplace files at the top of this repo stay,** for whoever wants jig alone from here. No guide sends people to them.

## Replaces

In 0016, the last rejected option, a marketplace of another name. In the [plan 002](../specs/002-plain-name/spec.md), the addresses in steps 4 and 5. The rest of both holds, also the old address that goes on offering `jig-lean` at beta.17.

## Options rejected

- **A marketplace in each of the four repos.** See above.
- **A pegboard that names the versions of the betas.** It would have to be changed after each release of each tool.

## Consequences

- Whoever can push to a branch `beta` reaches everyone who follows it, so these branches have to be protected.
- For a proper release, people change over once more, from `ai-pegboard-beta` to `ai-pegboard`, or stay with the betas.
