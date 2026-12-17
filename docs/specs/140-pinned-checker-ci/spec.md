---
status: DRAFT
---

# Spec 140: a CI option that fetches the checker at a pinned commit (proposed follow-on)

> **Proposed, not committed.** Raised by the owner on 2026-12-17 (relayed from the factory
> coordination session), at lower priority than spec 138 and draft spec 139. Adoption is in
> the [jig-v3 release plan](../../releases/jig-v3.md)'s cutline (scope 4), but the `adopt`
> skill lives in `v3/plugin`, which sits at its 2,000-line cap (`v3/tests/test_size.py`), so
> offering the option there needs the same owner decision as spec 139: raise the guard
> toward the plan's 3K hard stop, or pay for it with cuts. The number is provisional.

## Why

Today `adopt` has the repo commit the plugin directory, and `v3/ci/jig-check.yml` runs the
checker from that directory at the PR base (`.jig-base/$JIG_PLUGIN`). The owner wants a repo
to be able to use jig v3 as an installed plugin with no copy of it in the repo. "Some"
machinery in the repo is fine, but not v2's copy-everything approach. So the committed-plugin
path stays, and a second, documented option is added beside it.

ramboz/hopper is a first consumer: its `.github/workflows/jig-check.yml` is being scaffolded
pinned to v3-poc commit d2ad80b418ca35e295a8e313de58f9a677ab5126.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | A pinned-fetch CI template, and `adopt` offering it beside the committed-plugin one | `v3/ci/`, `v3/plugin/skills/adopt/SKILL.md` |

## Not in scope

- Removing or deprecating `v3/ci/jig-check.yml` or `adopt`'s committed-plugin path.
- Fetching the checker by tag or branch name (mutable). Only a full commit sha.
- `pull_request_target`, for the reason `jig-check.yml` gives.

## Integrity argument (to be checked by review)

- The checker never comes from the PR head: it is checked out from ramboz/jig at a full
  commit sha, into its own directory, with `persist-credentials: false`. This is the same
  property as checking it out from the PR base.
- The residual is the same as today's: a PR can edit the workflow YAML, so it can edit the
  pin. CODEOWNERS on `.github/workflows/` (already in `CODEOWNERS.example`) and the required
  `jig-check` status check close it, as they close it for the base-checkout design.
- The first adoption PR no longer fails closed for want of a base copy, so the "owner
  override" step goes away for this option (it stays for the committed-plugin option).
- `jig lint` runs before `jig check --pr`, as today, because `check` runs the PR's
  `Jig-Teeth` command, which could rewrite the checker's directory.

## Open questions for the owner

1. Is a release tag's commit (named in a comment next to the sha) the pin `adopt` should
   write, or the latest `v3-poc` commit while v3 is in beta?
2. Should CODEOWNERS also name the pin explicitly (it is inside `.github/workflows/`, so it
   is already covered)?
