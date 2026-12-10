---
status: DONE
kind: spike
dependencies: [132-01]
last_verified:
claimed_by:
---

## Slice 132-07 — A-4 squash probe and live CI gate

**Question:** Do v3 evidence trailers (`Jig-Bug:`, `Jig-Teeth:`, `Jig-Review:`) survive a real GitHub squash merge, and does a live `jig-check` required status check plus CODEOWNERS block a bad PR? (ADR-0075 kill criterion A-4 and v2-removal gate 2.)

**Time-box:** one throwaway private repo, about 20 credits. Used: one session.

**Goal:** Record, per squash-message setting, whether trailers stay the last paragraph and `jig check` still validates the squashed commit; record a live pass and fail CI run.

**DoR:** 132-01 done (trailers and `jig check --pr` exist).

**Acceptance Criteria:**

1. Each valid `squash_merge_commit_message` / `squash_merge_commit_title` pair is squash-merged for real and its result recorded.
2. `jig check` is run on the squashed commit on `main`, and tree binding is recorded.
3. One PR that should pass and one that should fail run live CI with `jig-check` required, and the merge outcome of each is recorded.

**Findings:**

Fixture repo: `ramboz/jig-v3-a4-probe` (throwaway, private; the owner can delete it). It holds `calc.py`, one unittest, `v3/plugin` copied from this tree, `v3/ci/jig-check.yml` as `.github/workflows/jig-check.yml` and `.github/CODEOWNERS` from `CODEOWNERS.example` with `@ramboz`. Fix commit: `mul` returned `a + b`; the fix and its test were committed, then `python3 v3/plugin/bin/jig teeth -- python3 -m unittest -q tests/test_calc.py` printed the `Jig-Teeth:` line (a command without the test file name is refused as vacuous), and trailers plus a `Jig-Review: pass tree:<HEAD^{tree}>` line were added with `git commit --amend`. `jig check --pr` was ok locally; live CI on [PR 1](https://github.com/ramboz/jig-v3-a4-probe/pull/1) passed ([run 48440448957](https://github.com/ramboz/jig-v3-a4-probe/actions/runs/48440448957)).

**A-4 per setting** (same one-commit PR each time; main reset to the base `c08cb84760db` between runs; check run as `JIG_BASE=c08cb84760db python3 v3/plugin/bin/jig check --pr` on the squash commit):

| message / title | PR | trailers kept as last paragraph | `jig check` on squash |
|---|---|---|---|
| COMMIT_MESSAGES / COMMIT_OR_PR_TITLE (the default) | [#2](https://github.com/ramboz/jig-v3-a4-probe/pull/2) → `31c40b12` | yes (body is the commit body) | ok |
| COMMIT_MESSAGES / PR_TITLE | [#3](https://github.com/ramboz/jig-v3-a4-probe/pull/3) → `c4b513b5` | yes | ok |
| PR_BODY / PR_TITLE | [#5](https://github.com/ramboz/jig-v3-a4-probe/pull/5) → `417eed95` | **no**, body is the PR description | BLOCK NO_SUBJECT |
| BLANK / PR_TITLE | [#7](https://github.com/ramboz/jig-v3-a4-probe/pull/7) → `4f869a40` | **no**, body is empty | BLOCK NO_SUBJECT |

GitHub rejects the other pairs (HTTP 422: PR_BODY and BLANK only combine with PR_TITLE; COMMIT_MESSAGES combines with either title). Multi-commit PR with COMMIT_MESSAGES: [#8](https://github.com/ramboz/jig-v3-a4-probe/pull/8) (two commits, trailers on the last, [run 48441229947](https://github.com/ramboz/jig-v3-a4-probe/actions/runs/48441229947)) → `f585155f`: the body is `* <subject>` per commit and the last commit's trailers form the final paragraph, so `jig check` was ok. Not probed: trailers on a non-last commit of a multi-commit PR (GitHub puts that commit's body mid-message, so they would likely not be the last paragraph).

**Tree binding:** the squash commit's tree equalled the PR head tree in every run (`373b4517…` before and after), so the tree-bound `Jig-Review` still validated. A squash of a PR that is behind `main` would produce a different tree; CI binds the review to the PR head, and the merged-main check was only run here on an up-to-date branch.

**Gate 2 (live CI with the required check).** Branch protection on `main`: required status check `jig-check`, 1 approving review, "Require review from Code Owners", admins not enforced. Private repos on a free plan cannot have branch protection (HTTP 403), so the repo was made public for this step only (it holds no secrets) and set back to private afterward.

- Fail: [PR 9](https://github.com/ramboz/jig-v3-a4-probe/pull/9), the fix without trailers: `jig-check` failed ([run 48441391020](https://github.com/ramboz/jig-v3-a4-probe/actions/runs/48441391020), `BLOCK NO_SUBJECT`). With only the check required (review rule off), `gh pr merge 9 --squash` was refused: "base branch policy prohibits the merge", state BLOCKED.
- Pass: [PR 10](https://github.com/ramboz/jig-v3-a4-probe/pull/10), with trailers: `jig-check` passed ([run 48441394678](https://github.com/ramboz/jig-v3-a4-probe/actions/runs/48441394678)); with the code-owner rule on, state was BLOCKED / REVIEW_REQUIRED even with green CI, and with only the check required it was CLEAN and merged (`12803d53`).
- Solo owner: code-owner review blocks a solo merge, because the author cannot approve their own PR. Fix: merge with `--admin` (admins are not enforced), or add a second code owner. The `--admin` merge itself was not exercised; the refusal message offers it.
- Not tested: editing the workflow or plugin in a PR to weaken the gate (CODEOWNERS covers it by design; not exercised).

**Outcome:** A-4 **passes** for the default squash setting (COMMIT_MESSAGES) and its PR_TITLE variant, including multi-commit PRs whose last commit carries the trailers; the tree hash is preserved so the review stays valid. It **fails** for PR_BODY and BLANK, which drop the commit message. E1 is still met because CI checks evidence on the PR head before merge, which is the only point the check needs it; the fix is a setting, not code: keep the repo on COMMIT_MESSAGES (and say so in `v3/ci` docs and `jig-check.yml` comments). If an org forces PR_BODY or BLANK, put the three trailers in the PR description as its last paragraph. Gate 2: the required `jig-check` blocks the bad PR and passes the good one live; a solo owner needs an admin merge or a second code owner. Residual: trailers on a non-last commit of a multi-commit PR, and a PR behind main (tree changes on squash), are not probed.
