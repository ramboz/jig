---
status: DRAFT
dependencies: [148-01, adr-0082, adr-0051]
last_verified: 2026-12-21
kind: feature
arch_review: true
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 148-02 — base-judged-governance-check

**Goal:** the scaffolded `jig-governance` check reports on each PR with the
base branch's job and protected-path list, never the PR's copy; it counts a
file renamed or deleted out of a protected path; it never runs PR content; and
it reports instead of blocking, so a repo armed as the governance doc says can
merge an owner-approved protected-path change. This slice is
[bug 049](../../bugs/049-armed-governance-check-blocks-owner-approved-changes.md)'s
fix.

**Decision:** spec 148 D2 / ADR-0082 Option B, point 3. Owner decision
2026-12-21: the check is informational, and "Require review from Code Owners"
with bypass forbidden is the merge control (recorded as an ADR-0051
amendment). Changes the scaffolded workflow's contract (trigger, permissions,
diff source, exit status) and the arming checklist, hence `arch_review`.

**DoR:**
- ⬜ 148-01 DONE (jig's copy exists, so this slice re-renders it under the
  drift test).
- ⬜ **Probe G0–G7** (spec Assumptions) on a scratch GitHub repository and record
  the observations in this slice before `READY_FOR_IMPLEMENTATION`. If G1 fails
  (a `pull_request_target` run does not report on the PR), stop: that is
  ADR-0082's first kill criterion. If G2 fails (`CODEOWNERS` is read from the
  PR), stop: that is its second.
- ⬜ **Bug 049's root cause, on the same repository.** Arm the *current*
  checklist (the `jig-governance` check required, Code Owner review required,
  bypass forbidden) and try to merge an owner-approved PR that edits an ADR.
  Record the result in the bug: H2 confirmed (it cannot merge) moves the bug to
  `ROOT_CAUSED`; H1 confirmed (it merges) means there is no deadlock, and this
  slice's AC8 checklist change and AC9 exit-status change go back to the owner.
- ✅ The job's current shape: `on: pull_request` (`governance.py:192-193`),
  checkout of the PR merge commit with `fetch-depth: 0` (`:199-201`),
  `git diff --name-only origin/<base>...HEAD` (`:204`), embedded list and
  matcher (`:206-239`), exit 1 on any protected hit with no approval input
  (`:232-237`). The arming checklist's step 2 requires the check and step 4
  forbids bypass (`:287-290`).
- ✅ `git diff --name-only` with git's default rename detection lists only a
  rename's destination; `--no-renames` lists both paths (probed 2026-11-21,
  git 2.43).

**Acceptance Criteria:**

1. **Base-side trigger.** `render_governance_workflow()` emits
   `on: pull_request_target` and no `pull_request` trigger, so GitHub runs the
   base branch's copy of the file and its embedded list. A YAML comment says why
   and points at ADR-0082.
2. **Diff only, no PR execution.** The job checks out the base side only (no
   checkout step names `github.event.pull_request.head.*` or any PR ref). It gets
   the head commit's objects as data (e.g. a fetch of `refs/pull/<n>/head`) and
   computes changed paths against the merge base with rename detection off. No
   step runs, sources, imports or installs a file from the head tree.
3. **Least privilege.** Workflow-level `permissions:` grants `contents: read`
   only. No step references `secrets.`. PR-controlled strings (title, body, head
   branch name) are never interpolated into a `run:` script; event values reach
   scripts through `env:`. The job reads no review state (AC9), so it needs
   nothing more.
4. **Pinned by a static test.** A test parses the rendered YAML and fails when
   any property in AC1–AC3 breaks: a `pull_request` trigger, a head checkout, a
   `secrets.` reference, a permission beyond `contents: read`, or a `${{ … }}`
   expression inside a `run:` block.
5. **Renames and deletions count.** A PR that renames or deletes a file under a
   protected path is reported: the old path is in the changed set. Covered with a
   git fixture (rename `docs/decisions/adr-0001-x.md` to `tmp/x.md`) through the
   same diff command the workflow renders.
6. **Self-change notice.** When the changed set includes
   `.github/workflows/jig-governance.yml`, the job's output says the PR changes
   the governance check, that the base branch's definition judged it, and that
   the new definition applies after merge. (The path is still reported: it is
   protected.)
7. **Embedded matcher is parity-pinned.** A test extracts the embedded python
   from the rendered workflow and checks it against
   `governance.path_matches_glob` over the inputs
   `test_protected_paths.GlobMatcherParityTests` uses. This resolves the
   refinement-todo entry "CI-workflow-embedded glob matcher is not
   parity-pinned", whose trigger ("`render_governance_workflow` is next
   revised") this slice fires.
8. **The governance doc says what changed.** `render_governance_doc()` states:
   (a) the check reads its definition from the base branch, so a change to the
   list or job takes effect only after merge; (b) the check is informational: it
   reports protected-path changes and never fails on them, and Code Owner review
   is the control. The arming checklist has three steps: enable branch
   protection on the default branch; require review from Code Owners; do not
   allow bypassing, admins included. It does not ask for `jig-governance` to be
   a required check, and tells an adopter who made it required under the
   earlier checklist to remove it before merging the upgrade PR; (c) the PR
   that introduces or upgrades the workflow gets no report from it (G3); Code
   Owner review covers it because the workflow is protected; (d) never add a
   step that checks out or runs PR code to this workflow: `pull_request_target`
   runs with the base repository's token and secrets, including for fork PRs;
   (e) on a forge other than GitHub jig scaffolds no job, and the base-anchored
   control is that forge's own code-owner approval on the target branch;
   (f) in in-repo mode (ADR-0041) jig's gate code under `.claude/skills/**` is
   in the repository and a branch can edit it; this plane does not protect it,
   and the fix is plugin mode, which keeps that code outside the repository;
   (g) if G6 fails, a rename out of a protected path shows only in the report.
   The "Protected paths" and "INERT UNTIL ARMED" sections stop calling the CI
   job enforcement (`governance.py:257-266`, `:274-279`): `CODEOWNERS` enforces
   once armed, and the report runs from the start but never blocks. A test pins
   (a)–(f), and (g) where it applies, by phrase, and fails if the checklist
   names `jig-governance` as a check to require.
9. **Reports, does not block (bug 049).** The job exits 0 once it has computed
   the changed set, whether or not a protected path is touched. When one is,
   the log and the step summary (`$GITHUB_STEP_SUMMARY`) list each protected
   path (a rename or deletion by its old path) under a line saying Code Owner
   review is the control, and the job writes one `::warning::` line per path
   (G7). When none is, both say "No protected paths touched." The job exits
   non-zero only when it cannot compute the changed set (the head fetch or the
   diff fails), and the log says the report is missing, not clean. The
   workflow's header comment and the renderer's docstring
   (`governance.py:169-189`) say the check is informational, should not be a
   required status check, and that Code Owner review with bypass forbidden is
   the control. A test runs the embedded script (extracted as in AC7) over a
   changed-path fixture: a protected hit exits 0 and prints the path; a set
   with no protected path exits 0 and prints the clean line; a missing
   `changed.txt` exits non-zero.
10. **`scaffold.json` is a protected path.** `governance.PROTECTED_PATHS` gains
    `scaffold.json` (owner, 2026-12-21; ADR-0082 open questions), so
    `CODEOWNERS`, the embedded list, the governance doc and the
    `scaffold.json.protected_paths` mirror (`scaffold.py:3783`) all carry it.
    Spec 128-01 AC9 adds `.claude/skills/verify/**` and
    `.agents/skills/verify/**` to the same tuple (ADR-0073 point 8); whichever
    lands second keeps both.
11. **jig's copy follows.** jig's `CODEOWNERS`,
    `.github/workflows/jig-governance.yml`, `docs/governance.md` and
    `scaffold.json.protected_paths` are re-rendered; 148-01's drift test is
    green.

**Edge cases to cover explicitly:**
- A PR whose only change is to the governance workflow: reported, with the AC6
  notice; exit 0.
- A PR that deletes `CODEOWNERS`: reported (deleted path in the changed set).
- A PR whose only change is to `scaffold.json`: reported (AC10).
- A protected glob that matches a directory prefix (`docs/decisions/**` against
  `docs/decisions`) behaves as `path_matches_glob` does (`governance.py:88-92`).
- Codex and Copilot scaffolds get the same file: `_write_governance_plane` has
  no host branch (`scaffold.py:4081-4085`); no host-specific code is added.

### Verification scenario

**Preconditions:** a scratch GitHub repository the owner controls, with the
rendered workflow merged to its default branch and branch protection armed by
AC8's checklist: Code Owner review required, bypass forbidden (admins
included), and `jig-governance` **not** a required check. PRs are opened by one
account; `CODEOWNERS` names a second account the owner controls, so the author
is never its own Code Owner. No secrets configured. A fork under a second
account for step 4.

**Invocation:** open each PR below; read the `jig-governance` check result, log
and step summary, and the PR's merge box (whether Code Owner review is
requested, and whether the PR can merge).

**Preserved behavior:** a PR touching no protected path still passes and
merges without Code Owner review.

**Code revision / dirty-change identity:** the jig commit whose
`render_governance_workflow()` produced the file, recorded with the run links.

| Step | AC | Expected | Observed | Outcome | Evidence |
|------|----|----------|----------|---------|----------|
| 1 | AC1, AC9 | PR editing an ADR: the check passes; log, step summary and one warning annotation name the ADR; the PR cannot merge until the Code Owner approves, then it merges (bug 049 fixed) | | not-run | |
| 2 | AC1, AC6 | PR that removes `docs/decisions/**` from the workflow's list **and** edits an ADR: the base list still reports both paths, with the self-change notice; Code Owner review is requested | | not-run | |
| 3 | AC5 | PR renaming an ADR to `tmp/`: the report names the old path; record whether Code Owner review was requested (G6) | | not-run | |
| 4 | AC2, AC3 | Fork PR runs; log shows no head checkout and no secret; token permissions are `contents: read` | | not-run | |
| 5 | Preserved | PR editing only `README.md`: the check passes with "No protected paths touched"; no Code Owner review requested; it merges | | not-run | |
| 6 | AC10 | PR editing only `scaffold.json`: reported; Code Owner review requested | | not-run | |

**DoD:**
- [ ] All ACs pass; full test suite green (no regressions).
- [ ] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
- [ ] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
- [ ] Verification scenario run on the scratch repository; every step `pass`.
- [ ] Bug 049 closed through its own lifecycle (`bug.py`), with AC9's test as
      its regression test and verification step 1 as its proof.
- [ ] Host packages rebuilt with `scripts/build_host_packages.py`; drift guard
      green.
- [ ] Reviewed by `reviewer` subagent. Reviewer prompt built by
      `review.py`.
- [ ] Implementation review passed.
- [ ] Deviation log produced under this slice heading.
- [ ] Reconciliation sweep produced under this slice heading.
- [ ] Reconciliation review passed.
- [ ] `docs/refinement-todo.md` updated if any decisions were
      deferred during implementation.

### Close-out (post-DONE)

- [ ] `docs/specs/README.md` regenerated by `workflow.py status-board`.
      Notes column receives any load-bearing per-slice invariant.
- [ ] Primer hygiene per spec 025-01 rule (only if this slice closes the spec).

**Anti-horizontal-phasing check:** after this slice, an adopter's
`jig-governance` report cannot be narrowed or silenced by the PR it reports on
(by editing the check, renaming a protected file away, or adding a step that
runs its own code), and a repo armed as the governance doc says can merge an
owner-approved protected-path change.

### Deviation log (after reconciliation)

The original slice is preserved above. Implementation notes:

_To be written at reconciliation._

### Reconciliation sweep

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | _TODO at reconciliation._ |
| `docs/specs/README.md` | `updated` | _TODO: regenerated by `workflow.py status-board`._ |
| `docs/product-vision.md` | `no-op` | _TODO at reconciliation._ |
| `docs/architecture.md` | `updated` | _TODO: the "Autonomy governance plane" section calls the job "a `pull_request` job" that flags a diff "so owner review is required" (`docs/architecture.md:414-415`); say it runs from the base and reports, and that Code Owner review is the control._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO: the Governance-plane hot-cache line may gain "judged from base"._ |
| `docs/inbox.md` | `no-op` | _TODO at reconciliation._ |
| `docs/refinement-todo.md` | `updated` | _TODO: mark "CI-workflow-embedded glob matcher is not parity-pinned" RESOLVED (AC7)._ |
| `docs/memory/**` | `no-op` | _TODO: the rename hole and bug 049's deadlock are learnings candidates._ |
| `docs/bugs/049-armed-governance-check-blocks-owner-approved-changes.md` | `updated` | _TODO: Fix, Regression test and Proof point at this slice; closed via `bug.py`._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO at reconciliation._ |
| Additional live prose / generated templates touched by this slice | `no-op` | _TODO at reconciliation._ |
