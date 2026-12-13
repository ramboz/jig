---
status: DRAFT
---

## Slice 137-02 — jig's own work on v3

**Goal:** new work in this repo goes through v3's skills, and `jig-check` checks every PR
to `main`, while v2 still ships from the same tree. Merging this slice starts the release
cycle (spec open question 1).

The `jig-check` job lints the whole tree, and jig's v2 corpus fails v3's lint 39 times
today: 18 specs with no slice file, 15 slices with a v2-only status, 4 files with bad
frontmatter and 2 slices with no numbered ACs. Mapping the statuses now would break v2's
`spec_lint` and board check, which must stay green until v2 is removed. The corpus is
mapped in slice 04; this slice has to keep both checkers green until then.

**Acceptance Criteria:**

1. The repo has `.github/workflows/jig-check.yml` (from `v3/ci/`, `JIG_PLUGIN` set to
   the v3 plugin's path) and `.github/CODEOWNERS` naming the owner, set up by following
   the `adopt` skill. Any `adopt` step that did not fit this repo is written down as a
   gap in `adopt` (its own bug), not worked around silently.
2. `jig-check` passes on `main` and on a PR with v3 trailers while jig's v2 corpus stays
   as it is. v2's `spec_lint` and board check also still pass. No v2 status is mapped to
   a v3 one in this slice.
3. `jig-check` blocks a PR that flips a slice to done without `Jig-Spec` and `Jig-Review`
   trailers, and a code PR with no `Jig-Spec` or `Jig-Bug` subject. Each is shown by one
   live PR, closed unmerged.
4. A release-please release PR and a docs-only PR either pass `jig-check`, or the owner
   override for them is written in `CONTRIBUTING.md`.
5. `CLAUDE.md` and `AGENTS.md` route new specs, bugs, reviews and decisions to v3's
   `spec`, `build`, `fix`, `review` and `decide` skills. Neither tells an agent to run
   v2's `workflow.py`, `bug.py`, `review.py`, `adr.py` or `land.py` for new work.
6. The owner has set the repo settings `adopt` names: `jig-check` required, code-owner
   review, branches up to date before merging, and the squash default message on
   `COMMIT_MESSAGES`. The release plan records the date and the merge commit that start
   the cycle.

**Check:** `python3 -m unittest discover -s v3/tests -q` and v2's CI checks; ACs 3 and 6
are live checks on GitHub.
