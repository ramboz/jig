---
status: DONE
dependencies: []
last_verified: 2026-12-09
arch_review: true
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
- [ ] All ACs pass; full test suite green (no regressions). **Not met in full, accepted gaps:** AC 7's A-4/A-5/Claude probes were not run and `scripts/run_tests.py` did not finish (see the deviation log).
- [x] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
- [x] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
- [x] Reviewed by `reviewer` subagent. Reviewer prompt built by
      `review.py`.
- [x] Implementation review passed.
- [x] Deviation log produced under this slice heading.
- [x] Reconciliation sweep produced under this slice heading.
- [x] Reconciliation review passed.
- [x] `docs/refinement-todo.md` updated if any decisions were
      deferred during implementation.

### Close-out (post-DONE)

These items can only be ticked AFTER the final `RECONCILED → DONE`
transition. Slice-land's `check_dod` (slice 009-01) excludes them
from the count.

- [x] `docs/specs/README.md` regenerated by `workflow.py status-board`.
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

**Evidence (ACs 4, 5, 7, 8).** Live probes cost about 33 AI credits of the ~60 cap (load check ~6.3, smoke ~26.5).

- **AC 4 (load).** Copilot CLI loaded the `fix` skill and the index; hook cwd is the plugin root and `COPILOT_PLUGIN_ROOT` is set. `$0` in a hook command is `/bin/bash`, so the Copilot hook file uses `python3 "$COPILOT_PLUGIN_ROOT/bin/jig" hook ...` (fixed after the probe).
- **AC 5 (smoke, fixture bug1, more-itertools `chunked_even`, 1m42s).** The agent used the skill, wrote a failing test, fixed the bug and committed with `Jig-Bug`, `Jig-Teeth` and `Jig-Review` trailers. A reviewer `task` subagent was actually invoked (A-7 confirmed). `agentStop` blocked exactly once (`NO_SUBJECT`, before trailers were added) and the agent then complied, so the 8-block cap (A-1) was not reached: the AC's "behaviour at the cap" is met only in the weaker sense "not reached, cap behaviour unobserved". The hook resolved the pinned `jig.base` and `check --pr` returned ok. The smoke ran before the review fixes (stricter teeth naming rule); it was not re-run.
- **AC 7.** Deterministic payload tests cover Claude snake_case, Copilot camelCase (`toolName`/`toolArgs` JSON string, captured shape from the smoke) and batched `toolCalls`. PascalCase `PreToolUse` on Copilot (A-2) is **not confirmed live** (handled by the same normaliser, tested synthetically). **Not run:** Claude live probe, Codex `.agents/skills` file-level probe (A-5), squash-merge sandbox PR (A-4; needs a throwaway GitHub repo, owner approval pending; deterministic `test_squash_copying_trailers` covers only the local squash).
- **AC 8 (size).** v3 added, non-test: **618 lines** (kernel 544 Python lines + launcher, hook/plugin JSON, CI template) plus **122 lines of prose** (`index.md` 46, `fix/SKILL.md` 76); v3 tests are 580 lines, counted apart. v2 replaced: **2296 lines of code** (`bug.py` 1478, `tdd.py` 522, `jig-secret-scan.sh` 209, `jig-spec-gate.sh` 87) and **471 lines of prose** (`skills/bug-fix/SKILL.md`). The 2296 is an upper bound: `tdd.py` also serves the non-bug TDD loop and `jig-spec-gate.sh` is replaced only for its protected-path deny.
- **Mutation evidence.** 17 mutations (covers, stale tree, verdict, teeth.prove, NO_SUBJECT, uncommitted turn, reset-hard pattern, protected path, secret scan, teeth naming rule, test-file regex, commit scan scope, re-pin, batched calls, Jig-Spec rejection, untracked-file scan, frontmatter-only status) each turned its test red; the tree was restored after each.
- **Full-suite note.** `scripts/run_tests.py` did not finish within 28 minutes in this environment (it appears to include live-host smoke tests, which were not run to avoid spending credits). Targeted v2 tests (`test_spec_lint`, `test_validate_manifests`, `test_install_contract`, `test_readme_status_current`, `test_docs_reading_path`) pass. `test_build_host_packages` fails with a stale `hosts/claude/.claude-plugin/plugin.json`, and `test_board_integrity` fails until the board is regenerated; neither touches files this slice changed apart from the board, which is regenerated at close-out. The v3 suite: 65 tests OK.

**Deviations from the planned shape.**

1. No "already fixed on main" teeth leg; the base is the merge-base only.
2. `jig check` re-runs the `Jig-Teeth` command against its own computed base and ignores the base in the trailer. The command must name a changed test file (`TEETH_VACUOUS`; stem substring match, a known weak heuristic). Exit code 1 counts as an assertion failure, so runtime errors such as `AttributeError` count; `ImportError` text is classified as a collection error even for an assertion.
3. A reviewed-tree mismatch gives `REVIEW_STALE`, except when only frontmatter `status:` lines of `docs/specs/**.md` differ. Any rename or other non-modify change there counts as stale.
4. `SessionStart` pins `jig.base` (and `jig.base-branch`) in repo git config. This goes beyond the spec (harness sets it); it falls back to `HEAD` when no base resolves, so the local turn gate does not fail closed there, and an agent can change the pin. Re-pinned only when our own pin is stale for the branch. CI is the real anchor (`jig check --pr`, fails closed with `NO_BASE`).
5. `Jig-Spec` is deferred to slice 132-02 (`NO_SUBJECT` today). `jig lint` and `jig status` are not built. `NO_SUBJECT`, `UNCOMMITTED`, `TRAILER_MALFORMED`, `TEETH_ENV`, `TEETH_NO_TESTS` are extra codes beyond AC 2's list; the code → substantive/overhead map is `v3/plugin/jig/reasons.py` (row L artifact, test-guarded).
6. Secret scan covers staged changes, tracked changes on `commit -a`, and untracked files when the command runs `git add`. Files created by shell and committed via `git -C`/pathspec commits are not seen. Destructive patterns are heuristic (`+refspec` pushes, `git clean -fdx` not covered); protected-file edits via shell redirects are not blocked.
7. Stop hook: fails open on unexpected errors; timeout 600 s equals the two 300 s teeth legs, so a host kill lets the stop through; no `stop_hook_active` guard on Claude; base run uses a fresh worktree without untracked dependencies (JS repos may see `TEETH_ENV` or collection errors); a killed run can leave a stale worktree (`git worktree prune`).
8. CI template runs the checker from the PR head, so a PR could edit it; documented POC risk. Template sets `permissions: contents: read` and checks out the PR head sha, not the merge commit.
9. `teeth.prove` copies every changed test file into the base worktree (not only the named one), and `gitx.trailers` takes the newest value of each `Jig-*` key over base..HEAD, so the Bug, Teeth and Review trailers may come from different commits (the spec's "latest Jig-Review" rule still holds).
10. "Code" for `check` means any changed path that is not `*.md` and not under `docs/` (`gitx.is_code`). A change touching only docs or markdown, including non-markdown files under `docs/`, needs no evidence. Known POC gap; spec §1 does not define "code".
11. Base fallback goes beyond spec §1: after `JIG_BASE`, `jig.base` and `@{upstream}` it also tries `origin/HEAD`, `origin/main`, `origin/master`, then local `main`/`master`; and a pinned ref is reduced to its merge-base with HEAD rather than used as-is. Local `main` can be stale.
12. Hook payload tests use synthetic payloads except the camelCase shape captured in the smoke run.

**Reviewer findings folded back.** Round 1 (all three needs-changes): CI head ref, teeth must name a changed test, `Jig-Spec` skipping teeth, stale pin across branches, per-leg timeout, batched payloads, `rm` flags, vacuous tests. Round 2: untracked-file scan (with a test that no longer registers the file with `add -N`), frontmatter-only status exemption, unused import, quoted plugin root, `assert` to `ValueError`, CI permissions. Round 3: compliance, craft and arch pass. One round-3 nit (bytecode files making `--turn` see UNCOMMITTED) was fixed.

### Reconciliation sweep

Record the drift-prone surfaces checked during reconciliation. The transition
gate only requires this subsection to exist; the reconciliation reviewer judges
whether coverage and rationales are honest.

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | v3 lives under `v3/` on the POC branch; the v2 front door is unchanged. |
| `docs/specs/README.md` | `updated` | Regenerated by `workflow.py status-board` at the end of this slice (commit after the REVIEWED/RECONCILED/DONE transitions). |
| `docs/product-vision.md` | `no-op` | Checked; the slice stays within the POC scope in the spec. |
| `docs/architecture.md` | `no-op` | v2 module boundaries untouched; v3 is POC-only (spec §6) and not described there. |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | Spec 132 is still in flight; no primer change. |
| `docs/inbox.md` | `no-op` | Checked; nothing resolved. |
| `docs/refinement-todo.md` | `updated` | Added a deferred entry for the open probes and kernel limits (owner approval or slice 132-03 go/no-go). |
| `docs/memory/**` | `no-op` | Nothing durable beyond the deviation log. |
| `docs/decisions/README.md` / ADR index | `no-op` | No ADRs touched. |
| Additional live prose / generated templates touched by this slice | `no-op` | None beyond `v3/`. Note: `git diff main...HEAD` is noisy because local `main` is stale relative to `v3-poc`; the slice's own changes are `v3/`, `docs/specs/132-v3-poc/` and `docs/refinement-todo.md`. |
| Open live probes (A-2, A-4, A-5, Claude) | `deferred` | Tracked in `docs/refinement-todo.md`; trigger: owner approval of a throwaway sandbox repo or slice 132-03. |

## Amendments

- **2026-12-13 (owner-approved) — AC 5's smoke block was a subagent's, not the main
  agent's.** The deviation log's AC 5 entry above says "`agentStop` blocked exactly once
  (`NO_SUBJECT`, before trailers were added) and the agent then complied", which reads as
  the main agent being blocked. [Slice 132-03](slice-03-comparison.md) (Judging phase, P1)
  found that this block carries `parentToolCallId` and the code-review agent id: it was the
  reviewer subagent's stop. So this smoke run did not show AC 5's main-agent half (a stop
  blocked without evidence, and the agent continuing). 132-03's forced P1 probe later did:
  the main-agent stop block fired live, though as a soft block (9 blocks, then the run's
  `--max-autopilot-continues 8` limit ended the session; the host's 8-block cap, A-1, was
  not isolated). Blocking subagent stops was a hook defect, fixed by
  [133-03](../133-v3-build-out/slice-03-skip-subagent-stops.md). Original prose preserved
  above.
