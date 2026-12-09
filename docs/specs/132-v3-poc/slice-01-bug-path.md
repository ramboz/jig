---
status: IN_PROGRESS
dependencies: []
last_verified:
arch_review: true
claimed_by: v3-bug-path-132-01-work
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 132-01 — Bug-fix path on v3

**Goal:** In a fixture repo with the v3 plugin loaded, an agent given only
"Fix this reported bug: …" ends with a fix whose execution proof is checked
without trusting the agent, and a fix without proof is refused, using the
index, the `fix` skill, the kernel (`teeth`, `check`, `scan`) and the
enforcement points from spec §1.

**DoR:**
- ✅ Spec 132 design and thresholds written (spec §1–§5); owner decision 1
  (CI teeth) = yes.
- ✅ Reusable sources exist: Stage 2 R procedure and `tdd.py --base` on
  branch `exp/bugfix-reduced-r` (54c3d198); `jig-secret-scan` logic and
  tests; `copilot_permissions_floor.py`; `jig-spec-gate.sh`.
- ✅ Fixtures `jig-stage1-fixtures` (4 bugs, pinned SHAs) and harness
  `jig-stage1-evidence` available locally.

**Acceptance Criteria:**

1. **`jig teeth` proves teeth.** On a fixture bug, `jig teeth --base <sha>
   -- <test>` (base resolved per spec §1: `JIG_BASE`, else merge-base with
   upstream/default, else fail closed) exits 0 and prints a `Jig-Teeth:` trailer only when the new
   test fails on base by assertion and passes on HEAD. It exits non-zero
   for a vacuous test (passes on base) and for an import-error "red".
2. **`jig check` refuses unproven work.** `jig check --turn` and
   `jig check --pr` exit non-zero, naming the rule, for: a missing teeth
   trailer; a forged teeth trailer that the re-run contradicts (`--pr`
   re-executes teeth against the merge-base it computes, ignoring the
   trailer's base); a trailer naming a different base under which the test
   fails while the merge-base passes; a missing review trailer; a non-`pass`
   or `escalate` verdict; a review whose `tree:` differs from the HEAD tree
   other than in `status:` frontmatter lines (a later code commit, or an AC
   edited after review); a review whose `covers:` omits the bug. Each block
   prints a stable reason code, and the code→substantive/overhead map for
   spec row L is committed with this slice. They exit 0 for a
   correctly trailered fix, including after `git commit --amend` adds the
   trailer, after a squash of an up-to-date branch that copies the trailers
   (A-7), and when the agent committed directly on the default branch with
   `JIG_BASE` set. With no resolvable base they fail closed, naming
   `JIG_BASE`.
3. **`PreToolUse` denies unsafe writes.** The plugin's `PreToolUse` hook
   denies a secret in a write or commit (`jig scan`), a destructive
   command, and an edit to a protected rules file; each with a seeded-fault
   test.
4. **Index and `fix` skill load and route.** The plugin's `SessionStart`
   hook injects the index (≤ 8 KB) and the `fix` skill (≤ ~150 lines) is
   discoverable; an unscored load check on Copilot CLI with the harness
   flags (spec §4) shows both loaded, or records the fallback used.
5. **End-of-turn hook blocks "done" without evidence.** A live smoke run
   on Copilot CLI shows `agentStop`/`Stop` blocking a stop when the branch
   has code changes but no valid evidence, and the agent continuing. The
   behaviour at the 8-block cap is recorded (assumption A-1), and the
   commit → review → amend sequence the agent actually used is recorded
   with its block count and whether a reviewer was actually invoked (A-7),
   and the hook process is shown to resolve the pinned base (`JIG_BASE` or
   the `git config jig.base` fallback).
6. **CI template enforces.** A CI workflow template runs `jig check --pr`
   (re-running teeth) and fails on the AC 2 faults in a deterministic test.
7. **Host probes recorded.** Deterministic: captured Copilot and Claude
   hook payloads drive the hook commands, and PascalCase `PreToolUse`
   payload shape on Copilot is confirmed or a shim is added (A-2).
   Squash-merge trailer survival is probed on a throwaway sandbox PR (A-4).
   Codex `.agents/skills` resolves at file level (A-5). Claude Code live
   probes run if a Claude CLI is available, else are recorded as not run.
8. **Size measured.** All v3 additions for this path (kernel, hook scripts,
   shims, plugin/CI templates; non-test) are line-counted in the slice
   evidence, and the v2 code and SKILL.md text this path replaces are
   measured separately (code and prose apart).

**DoD:**
- [ ] All ACs pass; full test suite green (no regressions).
- [ ] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
- [ ] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
- [ ] Reviewed by `reviewer` subagent. Reviewer prompt built by
      `review.py`.
- [ ] Implementation review passed.
- [ ] Deviation log produced under this slice heading.
- [ ] Reconciliation sweep produced under this slice heading.
- [ ] Reconciliation review passed.
- [ ] `docs/refinement-todo.md` updated if any decisions were
      deferred during implementation.

### Close-out (post-DONE)

These items can only be ticked AFTER the final `RECONCILED → DONE`
transition. Slice-land's `check_dod` (slice 009-01) excludes them
from the count.

- [ ] `docs/specs/README.md` regenerated by `workflow.py status-board`.
      Notes column receives any load-bearing per-slice invariant
      (it's preserved across regen).
- [ ] Primer hygiene per spec 025-01 rule: **if this slice closes the
      spec** (all non-deferred slices DONE), check `CLAUDE.md`,
      `AGENTS.md`, and scaffold templates when present, then **compress**
      the spec's Active-specs entry — drop facts derivable from the
      spec dir + status board, migrate load-bearing per-slice
      invariants to the status board Notes column, keep at most a
      one-liner only for cross-cutting facts. If the spec is still
      in flight (other slices DRAFT / READY / IN_PROGRESS), leave
      the entry. If this slice introduces a new skill, add or
      update its row in the Skills table.

**Anti-horizontal-phasing check:** After this slice, a user can fix a bug
on v3 with a natural prompt and get a refused "done" when the proof is
missing and a passing CI check when it is present: the whole bug path,
index to CI, works on its own.

### Deviation log (after reconciliation)

The original spec is preserved above. Implementation notes:

_TODO: numbered sections covering deviations from the planned shape,
reviewer findings folded back in, doc updates, plan adherence._

### Reconciliation sweep

Record the drift-prone surfaces checked during reconciliation. The transition
gate only requires this subsection to exist; the reconciliation reviewer judges
whether coverage and rationales are honest.

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | _TODO: why this slice did not affect the project front door, or summarize the update._ |
| `docs/specs/README.md` | `updated` | _TODO: regenerated by `workflow.py status-board`, or explain why deferred._ |
| `docs/product-vision.md` | `no-op` | _TODO: checked for behavior / scope drift._ |
| `docs/architecture.md` | `no-op` | _TODO: checked for module-boundary / public-contract drift._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO: primer hygiene checked; note compression or template updates if any._ |
| `docs/inbox.md` | `no-op` | _TODO: checked for items resolved by this slice._ |
| `docs/refinement-todo.md` | `no-op` | _TODO: checked for resolved items or new deferred decisions._ |
| `docs/memory/**` | `no-op` | _TODO: note memory-sync result or why nothing was worth capturing._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO: use `updated` when the slice touched ADRs; otherwise mark checked._ |
| Additional live prose / generated templates touched by this slice | `deferred` | _TODO: name owner or trigger when real cleanup remains; otherwise replace with `no-op`._ |
