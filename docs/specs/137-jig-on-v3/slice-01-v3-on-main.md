---
status: ready
---

## Slice 137-01 — `v3-poc` is the integration branch

**Goal:** until 3.0, `v3-poc` is where jig's work lands, and it is protected as `main`
would be: every change arrives by a PR that `jig-check` and a code owner passed. `main`
stays v2 and sees no change.

Re-planned on 2026-12-20
([ADR-0086](../../decisions/adr-0086-v3-replaces-v2-on-main-at-3-0.md)). This slice used to
land v3 on `main` beside v2; that landing was built and merged into `v3-poc` (#338) but
never pushed to `main`, and it is reverted here.

**Acceptance Criteria:**

1. `v3-poc` serves only v3 again: the three root marketplaces are `jig-v3` from
   `v3/plugin` as before #338 (the Claude Code entry pins its tag as `ref`), the
   release-please config is v2's as on `main`, and v2's install tests expect `jig-v3` as
   before #338. The root `.plugin/marketplace.json` stays removed: Copilot reads it
   before `.github/plugin/marketplace.json`, which serves the same plugin.
2. The owner has protected `v3-poc` with the settings `adopt` names for a default branch:
   `jig-check` required, code-owner review, branches up to date before merging, and no
   direct pushes. The squash message is the owner's choice: any setting works with jig
   (ADR-0084), and this repo keeps `PR_BODY`.
3. CI runs v3's suite on every PR to `v3-poc` and on each push to it, on each Python
   version in CI's matrix. v2's checks still run on its PRs.
4. `CLAUDE.md`, `AGENTS.md` and `docs/roadmap.md` name `v3-poc` as the branch new work
   goes to until 3.0, and `main` as v2's line, which takes only v2 bug fixes.
5. No spec or ADR number is used twice on `v3-poc`.

### Deviation log

- #338 (merged into `v3-poc`, 2026-12-20) built the old slice 01: v2's marketplaces back
  at the root with `jig-v3` beside them, release-please scoped to skip v3's history, and
  live installs of both plugins side by side on all three hosts. The owner then chose
  ADR-0086, and this slice's re-plan reverts it, keeping the `.plugin` removal and v3's
  tests on pushes (now to `v3-poc`).
- 2026-12-21: AC 2 no longer asks for the `COMMIT_MESSAGES` squash setting. It contradicted
  ADR-0084 (any squash message works), and the owner prefers `PR_BODY`.
- 2026-12-21: AC 2 armed as the `jig-v3` ruleset on `refs/heads/v3-poc` (active): deletion and
  force-push blocked, `jig-check` required with branches up to date, a pull request with
  code-owner review and squash only. The owner is a bypass actor for pull requests only.

**Check:** `python3 -m unittest discover -s v3/tests -q`, v2's CI checks and `jig lint`;
AC 2 is an owner check on GitHub, and the slice stays `ready` until it is recorded.
