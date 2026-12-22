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

**Goal:** the scaffolded `jig-governance` check keeps `on: pull_request`; it
counts a file renamed or deleted out of a protected path; and it reports
instead of blocking, so a repo armed as the governance doc says can merge an
owner-approved protected-path change, judged by Code Owner review from the base
branch's `CODEOWNERS`. This slice is
[bug 049](../../bugs/049-armed-governance-check-blocks-owner-approved-changes.md)'s
fix.

**Decision:** spec 148 D2 / ADR-0082 Option B, point 3. Owner decisions
2026-12-21: the check is informational, and "Require review from Code Owners"
with bypass forbidden is the merge control (recorded as an ADR-0051
amendment); the trigger stays `on: pull_request` (`pull_request_target` is
rejected as ADR-0082 Option H). Changes the scaffolded workflow's contract
(diff, permissions, exit status) and the arming checklist, hence
`arch_review`.

**DoR:**
- ⬜ 148-01 DONE (jig's copy exists, so this slice re-renders it under the
  drift test).
- ⬜ **Probe G0, G2, G6, G7 and G8** (spec Assumptions) on a scratch GitHub
  repository and record the observations in this slice before
  `READY_FOR_IMPLEMENTATION`. Probe G8 with branch protection **off**: open a
  PR from a non-owner account that edits only `.github/workflows/**`, and
  record whether Code Owner review is requested; then open one from the owner
  account and record whether the owner is requested (G8 says not). If G2
  fails (`CODEOWNERS` is read from the PR), stop: that is ADR-0082's first
  kill criterion. If G8 fails (no request until the review is required),
  stop: that is its second.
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

1. **Trigger unchanged.** `render_governance_workflow()` keeps
   `on: pull_request` and emits no `pull_request_target` trigger. The workflow
   name `jig-governance` and job id `protected-paths` are unchanged
   (`governance.py:190`, `:196`), so a check an adopter already requires keeps
   matching. A YAML comment says the job runs the PR's own copy, so it is a
   report, not a control, and that `pull_request_target` would put the base
   token and secrets in reach of PR code (ADR-0082 Option H).
2. **Renames off.** The rendered diff is
   `git diff --name-only --no-renames origin/<base>...HEAD`, so a rename or
   deletion lists its old path. The checkout stays as today (the PR merge
   commit, `fetch-depth: 0`, `governance.py:199-201`).
3. **Least privilege.** Workflow-level `permissions:` grants `contents: read`
   only, and no step references `secrets.`. The job reads no review state
   (AC9), so it needs nothing more. This is the rendered default, not a
   control: a PR can edit both, and that edit touches an owned path (G8).
4. **Pinned by a static test.** A test parses the rendered YAML and fails when
   any property in AC1–AC3 breaks: a `pull_request_target` trigger, no
   `pull_request` trigger, a changed workflow name or job id, a diff command
   without `--no-renames`, a permission beyond `contents: read`, or a
   `secrets.` reference.
5. **Renames and deletions count.** A PR that renames or deletes a file under a
   protected path is reported: the old path is in the changed set. Covered with a
   git fixture (rename `docs/decisions/adr-0001-x.md` to `tmp/x.md`) through the
   same diff command the workflow renders.
6. **Self-change notice.** When the changed set includes
   `.github/workflows/jig-governance.yml`, the job's output says the PR changes
   the governance check, that this report came from the PR's own copy of it,
   and that Code Owner review of that file is what counts. (The path is still
   reported: it is protected.) A test runs the embedded script (extracted as in
   AC7) over a fixture holding that path and checks the notice.
7. **Embedded matcher is parity-pinned.** A test extracts the embedded python
   from the rendered workflow and checks it against
   `governance.path_matches_glob` over the inputs
   `test_protected_paths.GlobMatcherParityTests` uses. This resolves the
   refinement-todo entry "CI-workflow-embedded glob matcher is not
   parity-pinned", whose trigger ("`render_governance_workflow` is next
   revised") this slice fires.
8. **The governance doc says what changed.** `render_governance_doc()` states:
   (a) the check runs the PR's own copy of the workflow, so a PR that edits it
   can change its own report; such a PR touches `.github/workflows/**`, an
   owned path, so GitHub asks the base branch's `CODEOWNERS` for review
   (G2, G8), and that request, not the report, is what the PR cannot change;
   (b) the check is informational: it reports protected-path changes and never
   fails on them, and Code Owner review is the control. The arming checklist
   has three steps: enable branch protection on the default branch; require
   review from Code Owners; do not allow bypassing, admins included. It does not
   ask for `jig-governance` to be a required check, and tells an adopter who
   made it required under the earlier checklist to remove it (the upgrade PR
   itself passes, since it runs its own new copy, G0); (c) do not move this
   workflow to `pull_request_target`: that trigger runs with the base
   repository's token and secrets, including for fork PRs, and this job checks
   out PR code; (d) on a forge other than GitHub jig scaffolds no job, and the
   base-anchored control is that forge's own code-owner approval on the target
   branch; (e) in in-repo mode (ADR-0041) jig's gate code under
   `.claude/skills/**` is in the repository and a branch can edit it; this
   plane does not protect it, and the fix is plugin mode, which keeps that code
   outside the repository; (f) if G6 fails, a rename out of a protected path
   shows only in the report. The "Protected paths" and "INERT UNTIL ARMED"
   sections stop calling the CI job enforcement (`governance.py:257-266`,
   `:274-279`): `CODEOWNERS` enforces once armed, and the report runs from the
   start but never blocks. A test pins (a)–(e), and (f) where it applies, by
   phrase, and fails if the checklist names `jig-governance` as a check to
   require.
9. **Reports, does not block (bug 049).** The job exits 0 once it has computed
   the changed set, whether or not a protected path is touched. When one is,
   the log and the step summary (`$GITHUB_STEP_SUMMARY`) list each protected
   path (a rename or deletion by its old path) under a line saying Code Owner
   review is the control, and the job writes one `::warning::` line per path
   (G7). When none is, both say "No protected paths touched." The job exits
   non-zero only when it cannot compute the changed set (the diff fails), and
   the log says the report is missing, not clean. The workflow's header comment
   and the renderer's docstring (`governance.py:169-189`) say the check is
   informational, runs the PR's own copy, should not be a required status
   check, and that Code Owner review with bypass forbidden is the control. A
   test runs the embedded script (extracted as in AC7) over a changed-path
   fixture: a protected hit exits 0 and prints the path; a set
   with no protected path exits 0 and prints the clean line; a missing
   `changed.txt` exits non-zero.
10. **`scaffold.json` is a protected path.** `governance.PROTECTED_PATHS` gains
    `scaffold.json` (owner, 2026-12-21; ADR-0082 open questions), so
    `CODEOWNERS`, the embedded list, the governance doc and the
    `scaffold.json.protected_paths` mirror (`scaffold.py:3783`) all carry it.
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
rendered workflow merged to its default branch. Step 4 runs first, with branch
protection off; the other steps run with it armed by AC8's checklist: Code
Owner review required, bypass forbidden (admins included), and
`jig-governance` **not** a required check. PRs are opened by one account;
`CODEOWNERS` names a second account the owner controls, so the author is never
its own Code Owner. No secrets configured.

**Invocation:** open each PR below; read the `jig-governance` check result, log
and step summary, and the PR's merge box (whether Code Owner review is
requested, and whether the PR can merge).

**Preserved behavior:** a PR touching no protected path still passes and
merges without Code Owner review.

**Code revision / dirty-change identity:** the jig commit whose
`render_governance_workflow()` produced the file, recorded with the run links.

| Step | AC | Expected | Observed | Outcome | Evidence |
|------|----|----------|----------|---------|----------|
| 1 | AC1, AC3, AC9 | PR editing an ADR: the check passes; log, step summary and one warning annotation name the ADR; the log's token permissions are `contents: read`; the PR cannot merge until the Code Owner approves, then it merges (bug 049 fixed) | | not-run | |
| 2 | AC1, AC6 | PR that removes `docs/decisions/**` from the workflow's list **and** edits an ADR: the report comes from the PR's copy (G0): it names the workflow with the self-change notice and omits the ADR; Code Owner review is requested; the PR cannot merge until the Code Owner approves | | not-run | |
| 3 | AC5 | PR renaming an ADR to `tmp/`: the report names the old path; record whether Code Owner review was requested (G6) | | not-run | |
| 4 | AC1, G8 | Branch protection off: PR whose only change makes the workflow print the clean line: the check shows "No protected paths touched" (the PR's copy ran, G0); Code Owner review is still requested (G8) | | not-run | |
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

**Anti-horizontal-phasing check:** after this slice, a rename or deletion out
of a protected path shows in an adopter's `jig-governance` report, a PR that
edits the check to change its own report still draws Code Owner review, and a
repo armed as the governance doc says can merge an owner-approved
protected-path change.

### Deviation log (after reconciliation)

The original slice is preserved above. Implementation notes:

_To be written at reconciliation._

### Reconciliation sweep

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | _TODO at reconciliation._ |
| `docs/specs/README.md` | `updated` | _TODO: regenerated by `workflow.py status-board`._ |
| `docs/product-vision.md` | `no-op` | _TODO at reconciliation._ |
| `docs/architecture.md` | `updated` | _TODO: the "Autonomy governance plane" section calls the job "a `pull_request` job" that flags a diff "so owner review is required" (`docs/architecture.md:414-415`); say it reports, counts renames, and that Code Owner review is the control._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO: the Governance-plane hot-cache line may gain "check reports; Code Owner review is the control"._ |
| `docs/inbox.md` | `no-op` | _TODO at reconciliation._ |
| `docs/refinement-todo.md` | `updated` | _TODO: mark "CI-workflow-embedded glob matcher is not parity-pinned" RESOLVED (AC7)._ |
| `docs/memory/**` | `no-op` | _TODO: the rename hole and bug 049's deadlock are learnings candidates._ |
| `docs/bugs/049-armed-governance-check-blocks-owner-approved-changes.md` | `updated` | _TODO: Fix, Regression test and Proof point at this slice; closed via `bug.py`._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO at reconciliation._ |
| Additional live prose / generated templates touched by this slice | `no-op` | _TODO at reconciliation._ |
