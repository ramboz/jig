---
status: READY_FOR_IMPLEMENTATION
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by:
---

## Slice 133-05 — Destructive patterns and CODEOWNERS

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §2 destructive and protected rows.

**Goal:** Close the two named destructive-command gaps and put the protected file under server-side review.

**Acceptance Criteria:**

1. `git push` with a `+refspec` argument (for example `git push origin +main`) is denied like `--force`.
2. `git clean` with any force flag (`-f`, `-ff`, `--force`, or a bundle containing `f` such as `-fd`, `-xfd`) is denied.
3. `git push origin main`, `git clean -n`, `git clean --dry-run` and `git push origin main && echo +1` are still allowed (tests). Delete refspecs (`:main`, `--delete`) are not covered; record that as accepted residual risk beside AC5.
4. `v3/ci/CODEOWNERS.example` lists `/docs/conventions.md`.
5. Shell-redirect edits of protected files stay allowed in-session; this is the accepted risk in ADR-0076 §2.
6. Kernel growth ≤ 6 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Patterns, tests and the CODEOWNERS line form one guard change.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
