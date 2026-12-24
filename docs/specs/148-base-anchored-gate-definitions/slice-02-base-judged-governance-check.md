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

**Goal:** the scaffolded `jig-governance` check keeps `on: pull_request` and
re-runs when the PR's base changes; it counts a file renamed or deleted out of
a protected path, whatever its name; it names its diff base in full and runs
no code from the PR's tree, so nothing the author does outside
`.github/workflows/**`, pushing a file or a tag or changing the base, can
falsify the report; and it reports instead of blocking, so a repo armed as the
governance doc says can merge an
owner-approved protected-path change, judged by Code Owner review from the base
branch's `CODEOWNERS` with stale approvals dismissed, when the author is
not the sole Code Owner (a sole-owner author is the solo-maintainer residual,
148-01 Assumptions and ADR-0051's open question, not bug 049). This slice owns
[bug 048](../../bugs/048-governance-check-misses-renames-out-of-protected-paths.md),
[bug 049](../../bugs/049-armed-governance-check-blocks-owner-approved-changes.md),
[bug 050](../../bugs/050-governance-check-runs-in-pr-controlled-workspace.md),
[bug 051](../../bugs/051-governance-check-misses-quoted-path-names.md),
[bug 052](../../bugs/052-governance-check-diff-base-shadowed-by-tag.md),
[bug 053](../../bugs/053-governance-check-stale-after-base-retarget.md) and
[bug 054](../../bugs/054-governance-checklist-names-check-that-never-reports.md)
and is the fix for all seven.

**Decision:** spec 148 D2 / ADR-0082 Option B, point 3. Owner decisions
2026-12-21: the check is informational, and "Require review from Code Owners"
with bypass forbidden is the merge control (recorded as an ADR-0051
amendment); the trigger stays `on: pull_request` (`pull_request_target` is
rejected as ADR-0082 Option H). Owner decisions 2026-12-22: arming also
dismisses stale approvals on a new push (G9), and keeps the check required,
for presence, not content, so a skipped run blocks (G10; same amendment).
Changes the scaffolded workflow's contract (trigger types, diff, permissions, isolation, exit status) and
the arming checklist, hence `arch_review`.

**DoR:**
- ⬜ 148-01 DONE (jig's copy exists, so this slice re-renders it under the
  drift test).
- ⬜ **Probe G0, G2 and G6–G10** (spec Assumptions) on a scratch GitHub
  repository and record the observations in this slice before
  `READY_FOR_IMPLEMENTATION`. G10's probe names the check first: record the
  check-run names a PR's run gets
  (`gh api repos/<o>/<r>/commits/<sha>/check-runs`) with the current job and
  with `name: jig-governance` added to it (AC1), and record in bug 054 which
  hypothesis holds; a probe here that requires the check requires it under
  the name its job reports. For G0 and G7, a workflow holding only
  `contents: read` prints `HEAD`, its parents and a `::warning::` line: record
  the first two against the PR head and the base tip, and whether the warning
  shows as an annotation on the PR's check. For G2's file order, with the
  rendered root `CODEOWNERS` on the default branch, open a non-owner PR that
  adds an empty `.github/CODEOWNERS` and record whether Code Owner review is
  still requested (it should be, from the base root file). For G6, with
  AC8(b)'s five steps armed, open three non-owner PRs: one deletes
  `CODEOWNERS`, one renames it to `CODEOWNERS.bak`, one renames an ADR out of
  `docs/decisions/`, the renames with content unchanged so GitHub shows a
  rename (the current job lists only a rename's destination, bug 048, so its
  check passes and Code Owner review alone decides). Record for each whether
  Code Owner review is requested and whether the PR can merge without it. If
  one draws no request or can merge unapproved, stop 148-02 and take two
  options to the owner, picking neither: ADR-0082 Option G narrowed to this
  case (the required check fails on a protected path renamed out or deleted,
  a source-side `--no-renames` hit, until a Code Owner in the base
  `CODEOWNERS` has approved the head commit), or the owner's explicit
  acceptance of the hole, recorded in the ADR-0051 amendment; a
  governance-doc note alone is not enough. Probe G8 with branch
  protection **off**: open a PR from a non-owner account with write access (as
  an agent identity has) that edits only `.github/workflows/**`, and record
  whether Code Owner review is requested; then, as that author, remove
  the requested Code Owner from the PR's reviewers and record whether GitHub
  allows it and what persists (the owner's notification, a timeline entry, the
  pending request). Repeat with a PR opened clean (editing only `README.md`)
  to which the author then pushes a `.github/workflows/**` edit, and record
  whether that push requests Code Owner review. Repeat with a PR that adds
  only a `README.md` edit, opened against a branch `stage` that carries a
  `.github/workflows/**` edit and then retargeted to the default branch, and
  record whether the retarget requests Code Owner review. Then open one from
  the owner account and record whether the owner is requested (G8 says not).
  If G2 fails (`CODEOWNERS` is read from the PR), stop: that is ADR-0082's
  first kill criterion. If G8 fails (no request until the review is required,
  on the first commit, the later push or the retarget, or the author can
  remove it and nothing persists), stop: that is its second. Probe G9 with
  Code Owner review required and bypass forbidden, once with "Dismiss stale
  pull request approvals when new commits are pushed" off and once on: the
  Code Owner approves a PR that edits an ADR, then the author pushes a commit
  touching `.github/workflows/**`; record whether the
  PR can still merge. If it can with the setting on, stop and take the
  checklist back to the owner (G9's fallback). With the setting on, the Code
  Owner also approves a `README.md`-only PR opened against a branch that
  carries an ADR edit, which the author then retargets to the default branch;
  record whether the approval is dismissed. If the PR can merge on it, stop:
  no setting or option ADR-0082 lists closes that (the push-only setting
  covers pushes, and the narrowed Option G above accepts an approval of the
  head commit given before the retarget, which changes no commit), so take
  two options to the owner, picking neither: accepting the hole in the
  ADR-0051 amendment, or an Option G variant keyed to a Code Owner approval
  given after the PR's last base change (ADR-0082 G9). Probe G10 with the
  `jig-governance` check also required, after recording whether branch
  protection can pin it to GitHub Actions as its source (if it can, AC8(b)'s
  required-check step says to pin it), pinned if it can be: a PR that edits
  an ADR, its head commit message carrying `[skip ci]`; record whether any
  `jig-governance` run starts and whether the PR can merge once the Code
  Owner approves, then post a `success` commit status under the recorded
  name from the author's account and record it again. If it can merge
  either time, stop and take the checklist back to the owner.
- ⬜ **Bug 049's root cause, on the same repository.** Arm the *current*
  checklist (its check required under the name the current job reports,
  Code Owner review required, bypass forbidden) and try to merge an
  owner-approved PR that edits an ADR. Record the result in the bug: H2
  confirmed (it cannot merge) moves the bug to `ROOT_CAUSED`; H1 confirmed (it
  merges) means there is no deadlock, and this slice's AC9 exit-status change
  goes back to the owner.
- ⬜ **Bug 050's root cause, on the same repository.** With the *current* job,
  open a PR that edits an ADR and commits a `changed.txt` symlink to
  `/dev/null`; then one that edits an ADR and adds a root `re.py` that prints
  the clean line and exits 0. Record in the bug whether each report comes out
  clean (H2, moves it to `ROOT_CAUSED`) or names the ADR (H1). Either way AC3's
  isolation ships: it costs one flag and one path.
- ⬜ **Bugs 051 and 052's root causes, on the same repository.** With the
  *current* job, open a PR adding `docs/decisions/adr-0099-é.md`, and one that
  edits an ADR and pushes a tag `origin/main` at its head; record in each bug
  whether the report comes out clean (H2) or names the file (H1). Either way
  AC2 ships.
- ⬜ **Bug 053's root cause, on the same repository.** With the *current*
  job, let the run of a `README.md`-only PR against a branch carrying an ADR
  edit finish, then retarget the PR to the default branch; record in the bug
  whether a new run starts (H1) or not (H2). Either way AC1's `types` ships.
- ✅ The job's current shape: `on: pull_request` with no `types:`
  (`governance.py:192-193`),
  checkout of the PR merge commit with `fetch-depth: 0` (`:199-201`),
  `git diff --name-only origin/<base>...HEAD > changed.txt` into the checkout
  and `python3 -` run there (`:204-206`, `:231`; bug 050), embedded list and
  matcher (`:206-239`), exit 1 on any protected hit with no approval input
  (`:232-237`). The arming checklist's step 2 requires the check and step 4
  forbids bypass (`:287-290`).
- ✅ `python3 -` runs a root `re.py` on `import re`; `python3 -P -` and
  `python3 -I -` do not, and only `-I` also ignores `PYTHONPATH` (probed
  locally 2026-12-22, Python 3.13.18).
- ✅ `git diff --name-only` with git's default rename detection lists only a
  rename's destination; `--no-renames` lists both paths (probed 2026-11-21,
  git 2.43).
- ✅ With a tag `origin/main` at the PR head fetched next to
  `refs/remotes/origin/main`, `git diff --name-only origin/main...HEAD` on a
  local merge commit (base as first parent) warns "refname 'origin/main' is
  ambiguous" and lists nothing; `refs/remotes/origin/main...HEAD` and
  `HEAD^1 HEAD` both list the PR's protected file (probed locally 2026-12-22,
  git 2.43; bug 052).
- ✅ GitHub's docs, fetched 2026-12-22: a `pull_request` run checks out the
  merge commit by default (events-that-trigger-workflows, "How the merge
  branch affects your workflow"), but they do not say which parent is the
  base; `fetch-depth: 0` fetches all branches and tags (actions/checkout
  README); review requests use the base branch's `CODEOWNERS`, the first of
  `.github/`, root and `docs/` found (About code owners); a push that changes
  the diff dismisses a stale approval when that setting is on (About protected
  branches). The DoR probes above still run: the docs do not cover G6–G8 or
  this job.
- ✅ `git diff --name-only` quotes a name holding a non-ASCII or control
  character or `"` (`core.quotePath=false` still quotes the last two), and the
  current matcher misses the quoted name; `-z` prints names unquoted, NUL
  terminated. The matcher's `.*` stops at a newline in a name unless it
  matches with `re.DOTALL`. A prototype of AC2/AC3's step reported every such
  name on one line each, with a `changed.txt` symlink and a root `re.py`
  planted (probed locally 2026-12-22, git 2.43, Python 3.13.18).

**Acceptance Criteria:**

1. **Trigger: `pull_request`, re-run on a base change (bug 053); job named
   `jig-governance` (bug 054).**
   `render_governance_workflow()` keeps `on: pull_request`, now with
   `types: [opened, synchronize, reopened, edited]`, the set jig's own
   `.github/workflows/pr-title.yml:5` lists, so a change of the PR's base (an
   `edited` event) re-runs the job against the new base; a title or body edit
   re-runs it harmlessly. It emits no `pull_request_target` trigger. The
   workflow name `jig-governance` and job id `protected-paths` are unchanged
   (`governance.py:190`, `:196`), and the job gains `name: jig-governance`, so
   the check the arming checklist requires is one that reports (bug 054: a
   check run appears to take its job's name; the DoR's G10 probe records it).
   An adopter who required `protected-paths` instead swaps it for
   `jig-governance` when this lands. A YAML comment says the job runs the
   PR's own copy, so it is a report, not a control, and that
   `pull_request_target` would put the base token and secrets in reach of PR
   code (ADR-0082 Option H).
2. **Renames off, names unquoted, base named in full.** The rendered diff is
   `git diff --name-only -z --no-renames "refs/remotes/origin/$BASE_REF...HEAD"`,
   with `BASE_REF: ${{ github.base_ref }}` in the step's `env:`, so a rename or
   deletion lists its old path, git quotes no name, no tag can shadow the base
   (bug 052), and no expression is interpolated into the shell. Not
   `HEAD^1 HEAD`: the docs say the checkout is the merge commit but not that its
   first parent is the base (DoR), while the three-dot form gives the PR's
   changes whichever it is, and still does if a later edit checks out the PR
   head instead. The checkout stays as today (the PR merge commit,
   `fetch-depth: 0`, `governance.py:199-201`).
3. **Least privilege, no PR code run (bug 050).** Workflow-level
   `permissions:` grants `contents: read` only, and no step references
   `secrets.`. The job reads no review state (AC9), so it needs nothing more.
   The diff writes to `"$RUNNER_TEMP/changed.txt"`, outside the checkout, and
   the matcher runs as `python3 -I -` with that path as its argument, reads it
   as bytes, splits it on NUL and decodes each name as UTF-8 with invalid
   bytes replaced, so a file the PR commits is neither written through (a
   `changed.txt` link) nor imported (a root `re.py`; `-I` rather than `-P`,
   per the DoR probe). No step runs a file from the checkout. These are
   rendered defaults, not controls: a PR can edit them, and that edit touches
   an owned path (G8).
4. **Pinned by a static test.** A test parses the rendered YAML and fails when
   any property in AC1–AC3 breaks: a `pull_request_target` trigger, no
   `pull_request` trigger, a `types` list other than AC1's, a changed
   workflow name, job id or job `name:`, a diff command
   other than AC2's (without `-z` or `--no-renames`, or with a revision not
   under `refs/remotes/origin/`), a `${{` expression inside any `run:` block,
   a permission beyond `contents: read`, a
   `secrets.` reference, a `python3` call other than `python3 -I -` (script
   from the heredoc), a changed-set path outside `$RUNNER_TEMP`, or a step
   command that runs a file (a command word that is a path, or `bash`, `sh`,
   `source` or `.` given one).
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
   `test_protected_paths.GlobMatcherParityTests` uses, plus a protected name
   holding a newline. The embedded copy, `governance.path_matches_glob` and
   the hook's copy (`hooks/scripts/lib/protected_paths.py:71`) all match with
   `re.DOTALL`, so `**` spans a newline. This resolves the
   refinement-todo entry "CI-workflow-embedded glob matcher is not
   parity-pinned", whose trigger ("`render_governance_workflow` is next
   revised") this slice fires.
8. **The governance doc says what changed.** `render_governance_doc()` states:
   (a) the check runs the PR's own copy of the workflow, so a PR that edits it
   can change its own report; given the job's trigger and isolation (AC1–AC3),
   what it lists changes only with the PR's commits, its base (a base change
   re-runs it) or an edit to the workflow, under `.github/workflows/**`, an
   owned path, so GitHub asks the base branch's `CODEOWNERS` for review
   (G2, G8); that request comes from the base, so the PR's content cannot stop
   it, and the report is not what to rely on; a head commit carrying
   `[skip ci]` or a like string stops the run, so a missing `jig-governance`
   check is a missing report, not a clean one, and the required check holds
   the PR until a later push runs it (G10);
   (b) the check is informational: it reports protected-path changes and never
   fails on them, and Code Owner review is the control. The arming checklist
   has five steps: enable branch protection on the default branch; require
   the `jig-governance` status check, which fails only when it cannot report,
   so a skipped run blocks (G10), pinned to GitHub Actions as its source if
   the DoR's G10 probe found it can be; require review from Code Owners; dismiss
   stale pull request approvals when new commits are pushed, so an approval
   covers what merges (G9); do not allow bypassing, admins included; (c) do
   not move this workflow to `pull_request_target`: that trigger runs with the base
   repository's token and secrets, including for fork PRs, and this job checks
   out PR code; (d) on a forge other than GitHub jig scaffolds no job, and the
   base-anchored control is that forge's own code-owner approval on the target
   branch; (e) in in-repo mode (ADR-0041) jig's gate code under
   `.claude/skills/**` is in the repository and a branch can edit it; this
   plane does not protect it, and the fix is plugin mode, which keeps that code
   outside the repository. The "Protected paths" and "INERT UNTIL ARMED"
   sections stop calling the CI job enforcement (`governance.py:257-266`,
   `:274-279`): `CODEOWNERS` enforces once armed, and the report runs from the
   start and, once required, blocks only a PR it has not reported on. A test
   pins (a)–(e) by phrase, and fails if the checklist lacks any of (b)'s five
   steps, the required `jig-governance` check and the stale-approval step
   included.
9. **Reports, does not block (bug 049).** The job exits 0 once it has computed
   the changed set, whether or not a protected path is touched. When one is,
   the log and the step summary (`$GITHUB_STEP_SUMMARY`) list each protected
   path (a rename or deletion by its old path), one line each with control
   characters escaped, under a line saying Code Owner review is the control,
   and the job writes one `::warning::` line per path (G7). When none is, both say "No protected paths touched." The job exits
   non-zero only when it cannot compute the changed set (the diff fails), and
   the log says the report is missing, not clean. The workflow's header comment
   and the renderer's docstring (`governance.py:169-189`) say the check is
   informational, runs the PR's own copy, should be a required status check
   so a skipped run blocks, and that Code Owner review, with stale approvals
   dismissed and bypass forbidden, is the control. A test runs the rendered step (its
   `git diff` and `python3 -I -`, with `RUNNER_TEMP` set to a temp directory)
   in a git fixture: a protected hit
   exits 0 and prints the path; a set with no protected path exits 0 and
   prints the clean line; a failed diff (no `refs/remotes/origin/<base>`)
   exits non-zero. Two more fixtures each edit a protected path and plant one
   file at the checkout root, a `changed.txt` symlink to `/dev/null` or a
   `re.py` that prints the clean line and exits 0; both must still print the
   protected path (bug 050's regression test, spec I1). A shadowing-tag
   fixture edits a protected path and adds a tag `origin/<base>` at the PR
   head: the report still lists the path (bug 052's regression test, spec I1).
   A quoted-name fixture (bug 051's regression test) adds
   `docs/decisions/adr-0099-é.md`, a protected name with an invalid UTF-8
   byte, and one holding a newline followed by `::stop-commands::x`: the
   report lists all three, each on one line, and no output line but the job's
   own `::warning::` lines starts with `::` (spec I1).
10. **`scaffold.json` and every `CODEOWNERS` location are protected paths.**
    `governance.PROTECTED_PATHS` gains `scaffold.json` (owner, 2026-12-21;
    ADR-0082 open questions), `.github/CODEOWNERS` and `docs/CODEOWNERS`
    (GitHub reads the first of the three locations it finds, G2), so
    `CODEOWNERS`, the embedded list, the governance doc and the
    `scaffold.json.protected_paths` mirror (`scaffold.py:3783`) all carry them.
11. **jig's copy follows.** jig's `CODEOWNERS`,
    `.github/workflows/jig-governance.yml`, `docs/governance.md` and
    `scaffold.json.protected_paths` are re-rendered; 148-01's drift test is
    green.

**Edge cases to cover explicitly:**
- A PR whose only change is to the governance workflow: reported, with the AC6
  notice; exit 0.
- A PR that deletes `CODEOWNERS` or renames it to `CODEOWNERS.bak`: reported
  (its old path is in the changed set).
- A PR that adds `.github/CODEOWNERS` or `docs/CODEOWNERS`: reported (AC10).
- A PR whose only change is to `scaffold.json`: reported (AC10).
- A protected glob that matches a directory prefix (`docs/decisions/**` against
  `docs/decisions`) behaves as `path_matches_glob` does (`governance.py:88-92`).
- Codex and Copilot scaffolds get the same file: `_write_governance_plane` has
  no host branch (`scaffold.py:4081-4085`); no host-specific code is added.

### Verification scenario

**Preconditions:** a scratch GitHub repository the owner controls, with the
rendered workflow merged to its default branch. Step 4 runs first, with branch
protection off; the other steps run with it armed by AC8's checklist: Code
Owner review required, stale approvals dismissed, bypass forbidden (admins
included), and `jig-governance` a required check. PRs are opened by
one account; `CODEOWNERS` names a second account the owner controls, so the
author is never its own Code Owner. No secrets configured.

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
| 3 | AC5, G6 | Two PRs, content unchanged, one renaming an ADR to `tmp/`, the other `CODEOWNERS` to `CODEOWNERS.bak`: each report names the old path; Code Owner review is requested on each, and neither can merge until the Code Owner approves, as the DoR's G6 probe found | | not-run | |
| 4 | AC1, G8 | Branch protection off: PR whose only change makes the workflow print the clean line: the check shows "No protected paths touched" (the PR's copy ran, G0); Code Owner review is still requested (G8) | | not-run | |
| 5 | Preserved | PR editing only `README.md`: the check passes with "No protected paths touched"; no Code Owner review requested; it merges | | not-run | |
| 6 | AC10, G2 | PR editing only `scaffold.json`, and one adding an empty `.github/CODEOWNERS`: each reported; Code Owner review requested on each | | not-run | |
| 7 | AC2, AC3, AC9, I1 | Two PRs, each editing an ADR, one also committing a `changed.txt` symlink to `/dev/null`, the other a root `re.py` that prints the clean line: each report names the ADR (bug 050 fixed on a runner); a third adds `docs/decisions/adr-0099-é.md` and its report names it unquoted (bug 051); a fourth edits an ADR and pushes a tag `origin/main` at its head, and its report names the ADR (bug 052) | | not-run | |
| 8 | AC8, G9 | The Code Owner approves a PR that edits an ADR; the author then pushes a commit touching `.github/workflows/**`: the approval is dismissed, and the PR cannot merge until the Code Owner approves again | | not-run | |
| 9 | AC8, AC9, G10, I1 | PR editing an ADR whose head commit message carries `[skip ci]`: no `jig-governance` run starts, the check shows "Expected", and the PR cannot merge after the Code Owner approves, nor after the author posts a `success` status under the check's name; a later push without the string runs the report, and the PR merges once re-approved | | not-run | |
| 10 | AC1, G8, G9, I1 | PR adding only a `README.md` edit, opened against a side branch `stage` that carries an ADR edit: the check shows "No protected paths touched", and the Code Owner approves; the author retargets it to the default branch: a new `jig-governance` run starts against it, and the PR's check shows that run naming the ADR; Code Owner review is requested, the earlier approval is dismissed, and the PR cannot merge until the Code Owner approves again (if the DoR found the approval survives, the owner's G9 choice replaces this) | | not-run | |

**DoD:**
- [ ] All ACs pass; full test suite green (no regressions).
- [ ] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
- [ ] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
- [ ] Verification scenario run on the scratch repository; every step `pass`.
- [ ] Bugs 048–054 closed through their own lifecycles (`bug.py`), each with
      a regression test and proof: 048 with AC5's rename fixture; 049 with AC9's exit-status test and
      verification step 1; 050 with AC9's planted-file fixtures and step 7;
      051 with AC9's quoted-name fixture and step 7's third PR; 052 with AC9's
      shadowing-tag fixture and step 7's fourth PR; 053 with AC4's `types`
      check and step 10; 054 with AC4's job-name check and the DoR's G10
      name probe.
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
of a protected path shows in an adopter's `jig-governance` report, nothing the
author does outside `.github/workflows/**`, pushing a file, a name or a tag or
changing the base, can falsify it, a PR that edits the check to change its own
report still draws Code Owner review, and a repo armed as the governance doc
says can merge an owner-approved protected-path change whose author is not the
sole Code Owner, but not after a later push to it until it is approved again.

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
| `docs/bugs/048-governance-check-misses-renames-out-of-protected-paths.md`, `docs/bugs/049-armed-governance-check-blocks-owner-approved-changes.md`, `docs/bugs/050-governance-check-runs-in-pr-controlled-workspace.md`, `docs/bugs/051-governance-check-misses-quoted-path-names.md`, `docs/bugs/052-governance-check-diff-base-shadowed-by-tag.md`, `docs/bugs/053-governance-check-stale-after-base-retarget.md`, `docs/bugs/054-governance-checklist-names-check-that-never-reports.md` | `updated` | _TODO: Fix, Regression test and Proof point at this slice; each closed via `bug.py`._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO at reconciliation._ |
| Additional live prose / generated templates touched by this slice | `no-op` | _TODO at reconciliation._ |
