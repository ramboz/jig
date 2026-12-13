---
status: DRAFT
---

# Spec 137: jig on v3, v2 removed, 3.0 released

> Scope 5 of the [jig-v3 release plan](../../releases/jig-v3.md). Drafted on a branch off
> `v3-poc` (98e48259).

## Why

[ADR-0075](../../decisions/adr-0075-v3-poc-go-no-go.md) accepted v3's direction,
[ADR-0076](../../decisions/adr-0076-v3-architecture.md) decided its architecture, and
specs 133 to 136 built it out on the `v3-poc` branch. What is left of the release is for
v3 to replace v2 on `main` and ship as 3.0. The release plan fixes one constraint: v2
stays usable on `main` until 3.0.

Three things gate v2's removal:

- **ADR-0075's removal gates:** the A-4 squash-merge trailer probe and one live CI run
  with `jig-check` required and CODEOWNERS on. Slice 132-07 ran both; both passed.
- **The release check's dogfood rule:** jig's own work runs on v3 for at least one
  release cycle before v2's machinery is deleted.
- **The release check's comparison rule:** the v2-removal comparison scores test breadth
  (ADR-0076 §5).

The first is met. This spec does the rest in order: put v3 on `main` beside v2, move
jig's own work to it, review the cycle, then remove v2 and release 3.0.

`main` is still v2 2.18.1 (6ec0d264). `v3-poc` is 113 commits ahead and `main` has no
commit of its own since, so landing v3 is a fast-forward in git. It is not one in
effect: release-please, Copilot's marketplace lookup and the `jig-check` lint each react
to v3's files on `main` (slices 01 and 02 say how).

## Scope

| # | Slice | Depends on |
|---|---|---|
| 01 | [v3 on `main` beside v2](slice-01-v3-on-main.md) | — |
| 02 | [jig's own work on v3](slice-02-jig-on-v3.md) | 01 |
| 03 | [Cycle review and the removal decision](slice-03-cycle-review.md) | 02, then one release cycle |
| 04 | [v2 machinery removed](slice-04-v2-removed.md) | 03 (the owner's "remove") |
| 05 | [Docs and decisions describe v3](slice-05-docs-and-decisions.md) | 04 |
| 06 | [3.0 released](slice-06-release.md) | 05 |

Each slice that changes code ends with `python3 -m unittest discover -s v3/tests -q`
green, the size guard (133-01) included. Until slice 04, v2's CI must stay green too.
Slices 03 and 06 end in owner checks: they stay `ready` until the owner has done them.

## Not in scope

- New v3 features. A gap the cycle finds becomes its own spec or bug; slice 03 lists them.
- Closing Codex's named parity gaps (slice 132-05). The release plan keeps Codex parity
  variable.
- Updating the ai-pegboard hub catalog, which points at v2's host paths. That happens in
  its own repo after slice 06.
- Adopting v3 in other repos. Each owner runs `adopt` (slice 133-10).

## Assumptions

- `main` gets no new v2 work during this spec except v2 bug fixes, which still release as
  2.18.x.
- From slice 02 on, the owner's own sessions in this repo load the v3 plugin, not v2. That
  is the owner's setup; no slice can check it.
- Repo settings (required check, code-owner review, up-to-date branches, the squash
  message) are owner-only and set by hand, as `adopt` says.
- `docs/conventions.md` changes only with the owner's explicit approval.

## Open questions

1. **What counts as one release cycle?** Recommended: from slice 02's merge to the next
   v3 pre-release tag cut from `main` (for example `v3.0.0-rc.1`), with at least three
   spec slices or bug fixes merged through `jig-check` in between. Work on `v3-poc` since
   beta.1 would not count: it ran without the required check, CODEOWNERS or v2 alongside,
   which is what the cycle tests.
2. **What form does the v2-removal comparison take?** Recommended: slice 03's review of
   the cycle's merged work against v2-era work on one rubric, plus a count of incidents
   where a protection v3 dropped would have mattered. A fresh blinded run like slice
   132-03 (876 credits) only if the owner wants a scored number.
3. **Where does the plugin live after removal: `v3/plugin` or the repo root?**
   Recommended: the root. 3.0 is a major version, the one time an install path can
   change, and `ramboz/jig` then installs the plugin as it does for v2. Recorded with
   `decide` before slice 04 starts.
4. **How are 3.x versions cut: release-please, as v2's are, or hand tags, as the betas
   were?** Recommended: release-please, with 3.0.0 forced by a `Release-As` footer, so
   3.x fixes follow the flow v2 uses.
5. **What happens to v2 after 3.0?** Recommended: frozen at its last tag and installable
   by that ref, with no maintenance branch.
