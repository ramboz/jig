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

1. `git push` with a `+refspec` argument (for example `git push origin +main`) is denied like `--force`, including when global options sit between `git` and the subcommand (`git -C d push origin +main`, `git -c x=y push ...`), using the same option-skipping prefix as `COMMIT_RE`. The prefix is applied to every `DESTRUCTIVE` git pattern, so the existing `--force` and `reset --hard` denies also hold with global options; tests pin `git -C d push --force` and `git -C d reset --hard`.
2. `git clean` with any force flag (`-f`, `-ff`, `--force`, or a bundle containing `f` such as `-fd`, `-xfd`) is denied, including with global options (`git -C d clean -fd`); a test pins both.
3. `git push origin main`, `git clean -n`, `git clean --dry-run` and `git push origin main && echo +1` are still allowed (tests). Delete refspecs (`:main`, `--delete`) are not covered; record that as accepted residual risk beside AC5.
4. `v3/ci/CODEOWNERS.example` lists `/docs/conventions.md`.
5. Shell-redirect edits of protected files stay allowed in-session; this is the accepted risk in ADR-0076 §2. CODEOWNERS protects only when "Include administrators" is on or a second owner exists. Under the solo setup in `v3/ci/README.md` (admins not enforced) the owner's login, which the agent uses, can skip review and the required check via `gh pr merge --admin` and via a direct `git push origin main` (still allowed by AC3). Record both as accepted residuals in this slice and in the ADR-0076 §2 row, and add one line to `v3/ci/README.md` saying solo setups get no protection for the protected files without "Include administrators".
6. Kernel growth ≤ 10 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Patterns, tests and the CODEOWNERS line form one guard change.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
