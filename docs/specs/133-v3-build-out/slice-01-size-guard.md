---
status: DONE
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified: 2026-12-09
---

## Slice 133-01 — Size guard

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) § Consequences (appetite).

**Goal:** The test suite fails if v3 grows past the release plan's appetite, so later slices cannot drift into v2-sized overhead.

**Acceptance Criteria:**

1. A new test counts lines of every regular non-test file under `v3/plugin` (hidden folders such as `.claude-plugin/` included, `__pycache__` excluded) and fails above 2,000. 2,000 is ADR-0076's all-files measure of the release plan's ~2K appetite, stricter than its 3K hard stop on purpose; raising it needs an ADR-0076 amendment.
2. The same test fails when any `v3/plugin/skills/*/SKILL.md` is longer than 150 lines.
3. The failure message names the file or total and the limit.
4. The test reads sizes only; it does not pin any SKILL.md text (release plan no-go).

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** One test file; the guard is usable by every later slice as soon as it lands.

**DoD:**

- [x] Acceptance criteria met, with the test or probe evidence named.
- [x] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [x] Fresh review recorded; `check-board` clean.

### Deviation log (after reconciliation)

The original slice text is preserved above. Implementation notes:

**Evidence.** `v3/tests/test_size.py` (2 tests): `test_plugin_within_appetite` runs the guard on the real `v3/plugin` (1,199 lines, four SKILL.md files, all ≤ 76 lines; AC 1, 2); `test_failure_names_total_and_skill` builds a synthetic tree to prove the failure path: the hidden folder counts, `__pycache__` does not, both messages name the file or total and the limit (AC 3), and the limits are inclusive. The test reads line counts only (AC 4). Full suite: 127 tests OK. Fresh Opus 5.5 compliance and craft reviews: pass (recorded under `reviews/`). Reconciliation round 1 returned needs-changes on status claims (board not yet regenerated, files list); fixed and re-run with a fresh reviewer; the round-1 verdict was not saved as a file (the recorded file is the round-2 pass, git history has no round-1 copy).

**Deviations from the planned shape.**

1. Symlinks are not counted: "regular file" is read as `is_file()` and not a symlink. Not documented in the test.
2. No test-file filter: AC 1 says "non-test", but `v3/plugin` holds no tests (they live in `v3/tests`), so none is applied. If tests ever land under the plugin they would count toward the limit.
3. The synthetic test asserts message order (total first, then skills); a reordering of `size_problems` would need the test updated.
4. Reviewer nits folded back: assert that `v3/plugin` exists (otherwise a rename would pass vacuously); `tempfile` import at module level.

### Reconciliation sweep

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | v3 lives under `v3/` on the POC branch; the v2 front door is unchanged. |
| `docs/specs/README.md` | `updated` | Regenerated with `workflow.py status-board .` at RECONCILED and again at DONE; `check-board` clean at each step. |
| `docs/product-vision.md` | `no-op` | Checked; no positioning change. |
| `docs/architecture.md` | `no-op` | v2 module boundaries untouched; v3 is not described there. |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | No primer change. |
| `docs/inbox.md` | `no-op` | Checked; nothing resolved. |
| `docs/refinement-todo.md` | `no-op` | Nothing deferred. |
| `docs/memory/**` | `no-op` | Nothing durable beyond this log. |
| `docs/decisions/README.md` / ADR index | `no-op` | No ADRs touched; limits follow ADR-0076 as written. |
| `v3/README.md` | `no-op` | Checked; it does not describe the test list. |
| Additional live prose / generated templates | `no-op` | This slice adds `v3/tests/test_size.py`, `reviews/slice-01-compliance.md` and `reviews/slice-01-craft.md` (plus the reconciliation review file) and edits this slice file and the board. The sweep covers only this slice's changes, not the earlier commits on the `v3-poc` branch. |

## Amendments

**2026-12-17** — AC 1's 2,000-line limit is now 2,100 by [ADR-0077](../../decisions/adr-0077-raise-v3-plugin-line-cap.md)
(the owner's decision, the ADR-0076 amendment this AC asks for). The test and its measure are
otherwise unchanged.
