---
status: Accepted
dependencies: [adr-0011, adr-0040, adr-0051]
last_verified: 2026-12-24
frame_review: true
---

# ADR-0082: Gate definitions are read from the base ref, not the change under evaluation

## Status

Accepted (2026-12-24)

## Context

The Claude Code team's verification post puts it plainly: "If a change can
modify the check that judges it, the check is broken." Their Code Review reads
`REVIEW.md` from the base branch, never from the pull request (PR). The
investigation record is [R-002](../research/R-002-claude-code-verification-assessment.md)
(mechanism 9, and its open question on hosts and non-GitHub fallbacks).

jig agrees in principle. [ADR-0011](./adr-0011-spec-gate-model.md) says a gate
inside the agent's trust boundary "is satisfiable by the agent", and that real
control is out-of-band, where checks "sit *outside* the agent's trust boundary"
(`adr-0011-spec-gate-model.md:145`, `:152`).
[ADR-0051](./adr-0051-autonomy-governance-plane.md) scaffolds that out-of-band
half: `CODEOWNERS`, a protected-path CI job and a governance doc. But
"out-of-band" has so far meant *runs somewhere else*, not *defined somewhere
the change cannot reach*. Probed 2026-11-21:

- **The governance job is the PR's own copy, run in the PR's tree.**
  `render_governance_workflow()` emits `on: pull_request`
  (`skills/scaffold-init/governance.py:192-193`), so GitHub runs the workflow
  file from the PR's merge commit, and the protected-path list is embedded in
  that file (`:208`). A PR that edits the workflow can drop a path from the list
  or make the job exit 0, and its own check passes (ADR-0051's second kill
  criterion, `adr-0051-autonomy-governance-plane.md:198-200`). The job also
  writes `changed.txt` into the checkout and runs `python3 -` there (`:204-206`,
  `:231`), so a PR that commits a `changed.txt` symlink to `/dev/null`, or a
  root `re.py`, can make it print "No protected paths touched." while editing
  no protected path (reproduced locally;
  [bug 050](../bugs/050-governance-check-runs-in-pr-controlled-workspace.md)).
  Code Owner review, once required, catches a workflow edit (G2); the status
  check branch protection is asked to require catches neither.
- **An armed check cannot pass an approved change** (found 2026-12-21 by this
  ADR's frame review; [bug 049](../bugs/049-armed-governance-check-blocks-owner-approved-changes.md)).
  The job exits 1 on any protected-path hit and takes no approval input
  (`governance.py:232-237`). The arming checklist it ships requires that check
  and forbids bypass, admins included (`governance.py:287-290`). Armed that way,
  no PR that touches a protected path can merge, approved or not: every new ADR
  is blocked. ADR-0051 decided a job that fails such a PR "without owner
  approval" (`adr-0051-autonomy-governance-plane.md:97-98`); the approval half
  was never built.
- **Renames, quoted names and tags escape the check.** The job lists changed
  files with `git diff --name-only origin/<base>...HEAD` (`governance.py:204`).
  That prints only a rename's destination, so moving an ADR out of
  `docs/decisions/` is not flagged (`--no-renames` prints both paths). It
  quotes a name holding a non-ASCII or control character, which the anchored
  matcher then misses (`-z` does not;
  [bug 051](../bugs/051-governance-check-misses-quoted-path-names.md)). Git
  also resolves `origin/main` as a tag before a remote branch, so a pushed tag
  of that name (`fetch-depth: 0` fetches tags) empties the diff; the full
  `refs/remotes/origin/main` does not (all three reproduced with git 2.43;
  [bug 052](../bugs/052-governance-check-diff-base-shadowed-by-tag.md)).
- **The review rubric comes from the working tree.** The `review` block
  that picks the craft / arch / code-health rubric
  ([ADR-0040](./adr-0040-richer-skill-discovery-explicit-candidate-channel.md) D1) is
  read from `<project_dir>/scaffold.json` (`skills/_common/review_config.py:88-92`);
  a relative rubric path resolves in the project tree (`:126-133`), and a bare
  name resolves project scope before user scope (`:117-120`, `:134-136`). With
  no `review` block, the default (scaffold-init writes none, and jig's own
  `scaffold.json` has none), the rubric is the orchestrator's `--richer-skill`
  pick, else jig's baseline (`skills/independent-review/review.py:815-835`;
  ADR-0040 D3), from candidates found in the working tree's skill roots
  (`skills/_common/skill_discovery.py:390-410`). A branch can choose, add or
  edit the rubric that reviews it.
- **jig does not run its own plane.** No `CODEOWNERS`, no `jig-governance.yml`,
  and no `protected_paths` in jig's `scaffold.json`.

## Decision Options Considered

### Option A: Status quo — definitions come from the change; CODEOWNERS and branch protection are the backstop
- **Pros:** No change. GitHub reads `CODEOWNERS` from the base branch (G2), so
  once "Require review from Code Owners" is armed, a PR that edits the workflow
  or a protected file still needs an owner. That is the same merge control the
  Recommended Decision relies on.
- **Cons:** Armed as the governance doc says, the check blocks every
  protected-path PR, approved or not (bug 049). The rename, quoting, tag,
  planted-file and retarget holes stay (bugs 048, 050–053). A branch picks
  its own reviewer rubric silently.

### Option B: Read definitions from the base ref in-band; out-of-band, keep `on: pull_request` and make the report informational and rename-aware (recommended)
- **Pros:** The in-band half applies the base config and says when the branch
  modifies it or the rubric file a pass uses, which is the honest ceiling for a
  check inside the agent's trust boundary (ADR-0011). One `_common` read seam
  serves review config now and spec 127's review rules next. Out-of-band, the
  merge control is Code Owner review, and GitHub reads its definition,
  `CODEOWNERS`, from the base (G2).
  The report changes by its trigger types, its diff line (`-z --no-renames`,
  a NUL-split matcher, the base named in full), its exit status and its
  isolation from the PR's tree, fixing bugs 048–053 with no new token or
  secrets exposure. The upgrade PR runs its new copy and passes (G0).
- **Cons:** The report is the PR's own copy: a PR can edit the job or its list
  so the report omits a path. That is the only way to falsify it (I1), and it
  edits `.github/workflows/**`, an owned path, so GitHub asks the base
  `CODEOWNERS` for review, required or not (G8). A `[skip ci]` head commit
  stops the run instead, which is why the check stays required (G10). The
  report is a reader aid, not a control. GitHub-only, as today.

### Option C: Keep `on: pull_request`, read the list from the base inside the job
The job runs `git show origin/<base>:<definition>` for its list and flags any PR
that edits the workflow.
- **Pros:** No secrets exposure. Simple to render.
- **Cons:** The job's *steps* are still the PR's copy, so a PR can delete the
  base read or the self-check along with everything else. Only the data is
  anchored; the job is not, so the report is no more trustworthy than Option A's.

### Option D: Signed or hashed definitions
Record a hash (or an owner signature) of each definition and verify it at check
time.
- **Pros:** Forge-agnostic; detects tampering offline.
- **Cons:** The expected hash or the key must itself live somewhere the change
  cannot edit, which is the base ref or an out-of-band secret, so it reduces to
  a base-ref read (Option B's in-band half, or Option H) or to key management a
  solo maintainer will not keep up. servo's freeze hashes are described as
  "tripwires for honest drift … not a sandbox" (R-002) for the same reason.

### Option E: Enforce in hooks
A `PreToolUse` / `PostToolUse` hook refuses edits to definition files.
- **Pros:** No forge dependency.
- **Cons:** Already rejected as ADR-0051 Option C: it violates ADR-0011, and the
  hook runs with the privileges of the agent it governs. It also guards the
  editing session, not the change that reaches review. The refinement-todo
  entry "hard `PreToolUse` gate protecting `docs/decisions/**`" stays deferred
  on its own trigger; this ADR neither fires nor resolves it.

### Option F: Option B, but in-band helpers refuse when the branch modifies a definition
- **Pros:** Stronger signal in the session.
- **Cons:** Base-reading already stops a config modification from taking
  effect, and a changed rubric file is flagged to the reviewer; refusing as well
  blocks a branch that legitimately proposes a new review config or skill from
  being reviewed at all. An in-band refusal is still satisfiable by the
  agent (ADR-0011). Whether a gate blocks is
  [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md)'s question (off /
  enforce), not this one's.

### Option G: Keep `jig-governance` a required check and make it approval-aware
It fixes bug 049 by turning the check green once the owner approves: the job
reads the PR's review state, or accepts an owner-applied label.
- **Pros:** One required check carries both the report and the block.
- **Cons:** Reading review state needs `pull-requests: read`, beyond point 3's
  `contents: read`, and a re-run on each review, whose `pull_request_review`
  trigger also runs the PR's copy (its `GITHUB_SHA` is the merge commit). A
  label can be applied by anyone with triage access, the agent included. Either
  way it rebuilds what Code Owner review already enforces from the base (G2,
  G6, G9). Not chosen (point 3); if G6 or G9's base-change half fails, a
  narrowed form goes to the owner.

### Option H: Option B, with the report moved to `pull_request_target`
GitHub runs the base branch's copy of a `pull_request_target` workflow, so the
PR cannot change the job or list that reports on it.
- **Pros:** The PR cannot rewrite the report on itself.
- **Cons:** **`pull_request_target` runs with the base repository's token and
  any secrets, including for fork PRs.** A job that checks out PR code and
  runs anything from it hands both to the PR author (the "pwn request"
  pattern). Today's job does (bug 050), so point 3's isolation would have to
  hold for good, pinned by a static test a later edit can loosen. The PR that
  switches the trigger runs neither copy on itself, so it gets no report, and
  an adopter who required the old check deadlocks on that PR until they remove
  it. It rests on four more unprobed GitHub behaviours (G1, G3–G5) and needs
  `edited` too (bug 053). It buys little (point 3). Rejected (owner, 2026-12-21).

## Recommended Decision

**Option B.** Built by [spec 148](../specs/148-base-anchored-gate-definitions/spec.md).

1. **Principle.** A gate's definition — the data and the job that decide
   pass or fail — is read from the base ref the change targets, never from the
   change. Where a gate cannot read the base, it falls back to the working tree
   and says so. One exception: when the file is absent at the base because the
   branch adds it, and it would judge the change that adds it, a consumer may
   treat it as absent instead of falling back (spec 127's rules file;
   [148-03](../specs/148-base-anchored-gate-definitions/slice-03-review-config-from-base.md) BR-3).
   The `jig-governance` report (point 3) never fails on content, so it is not
   a gate here and stays on the PR's copy.
2. **What counts as a definition, now.** The `review.*` config, the in-repo
   rubric file a review pass applies, however it was chosen (point 4), and
   `CODEOWNERS`, the out-of-band gate's definition, which GitHub reads from the
   base without jig's help (G2). Spec 127's review rules will be read the same
   way. Other gates opt in through the same seam when they gain a
   project-editable definition. `scaffold.json`, which holds `protected_paths`
   and the `review` block, joins `governance.PROTECTED_PATHS` (open questions,
   resolved). So do `.github/CODEOWNERS` and `docs/CODEOWNERS`, the other
   places GitHub looks for the owner list (G2), so ADR-0051 §1's "`CODEOWNERS`
   itself" (`adr-0051-autonomy-governance-plane.md:93`) holds wherever it
   lives. The project's verify skill ([ADR-0073](./adr-0073-repo-verify-skill-contract.md))
   is not added: protection waits until a consumer scores work with it (owner,
   2026-12-21).
3. **Out-of-band (GitHub).** The scaffolded `jig-governance` workflow keeps
   `on: pull_request` (owner decision, 2026-12-21), so GitHub runs the PR's own
   copy of it (G0), with `types: [opened, synchronize, reopened, edited]` so a
   base change, which the default types skip, re-runs it against the new base
   ([bug 053](../bugs/053-governance-check-stale-after-base-retarget.md)); a
   title or body edit re-runs it harmlessly. It lists changed paths with
   `git diff --name-only -z --no-renames "refs/remotes/origin/$BASE_REF...HEAD"`
   (`BASE_REF` set from `github.base_ref` in `env:`, not interpolated into the
   shell), so a rename or deletion shows by its old path, no name is quoted,
   and no pushed tag stands in for the base (Context; 148-02 AC2 says why not
   `HEAD^1`). The matcher splits on NUL and escapes control characters, so no
   name can add a log line (one starting `::` is a workflow command). It holds
   `contents: read`, references no secrets and runs no code from the PR's tree
   (bug 050): the diff writes to `$RUNNER_TEMP`, outside the checkout, and the
   matcher runs as `python3 -I` (148-02 DoR). A static test on the rendered
   YAML pins all of this, and the governance doc tells adopters not to move
   the job to `pull_request_target`, and why (Option H).

   **The check reports; Code Owner review blocks** (owner, 2026-12-21 and
   2026-12-22; open questions). The job lists every protected path the PR
   touches, a rename or deletion by its old path, in its log and step summary,
   with a warning annotation per path (G7). It exits 0 whether or not it found
   one, so it never fails an approved change (bug 049), and non-zero only when
   it cannot compute the changed set. It stays a required status check, for
   presence, not content: GitHub starts no run for a `[skip ci]`-style head
   commit, and a required check that never reports holds the PR at
   "Expected" (G10), so a skipped run or a failed diff blocks instead of
   passing unseen. Its job is named `jig-governance` too: a check run appears
   to take its job's name, not the workflow's (G10's probe records it;
   [bug 054](../bugs/054-governance-checklist-names-check-that-never-reports.md)),
   so an adopter who required `protected-paths` swaps it when the upgrade
   lands. The merge control is "Require review from Code Owners", with stale
   approvals dismissed and bypass forbidden, enforced from the base
   `CODEOWNERS` (G2, G6). ADR-0051's arming checklist (`governance.py:286-290`)
   keeps step 2, the required check, and gains "Dismiss stale pull request
   approvals when new commits are pushed", without which an approval outlives
   a later push (G9). Recorded as an ADR-0051 amendment.

   **Why the report is not base-anchored** (owner decision, 2026-12-21). A
   base-side report (Option H) would stop a PR from rewriting the report on
   itself. That adds little:
   - Given the job's trigger and isolation (I1), falsifying the report requires
     editing the workflow, under `.github/workflows/**`, an owned path
     (`governance.py:65`), and GitHub requests Code Owner review from the base
     `CODEOWNERS` on any PR touching an owned path, armed or not (G2, G8). So
     the tamper case is flagged from the base whenever the author is not the
     owner, the setup ADR-0051 §4 requires (`adr-0051-autonomy-governance-plane.md:121-125`).
     Once armed, a skipped run blocks (G10), so skipping does not favour Option H.
   - When the author is the owner, GitHub requests no review (G8), and the
     report is the only signal. But that identity can push to an unprotected
     default branch with no PR, so no report runs at all, as `land.py execute
     --mode direct`, `workflow.py new` reservations and `--push` slice claims
     do (`skills/slice-land/SKILL.md:38-40`, `docs/workflow.md:216-217`), and
     such a push rewrites the base copy a base-side report would read.
     Base-anchoring protects least in the repos most likely to stay unarmed.
   - What is left is a `CODEOWNERS` still naming the placeholder `@OWNER`
     (`governance.py:71`), so no one is requested; its header asks for a real
     owner (`:161-162`). A failing G6 is no case for Option H, whose report
     blocks nothing either; it voids the premise Option G was rejected on (G6).
4. **In-band (jig helpers).** Helpers read definitions through one `_common`
   seam (base ref by spec 103's integration-base rule; working tree as a stated
   fallback). When the branch modifies a definition jig reads, the helper applies
   the base version and tells the orchestrator (stderr) and, for review passes,
   the reviewer (a prompt block). It never refuses. `JIG_BASE_DEFINITIONS=0`
   restores the working-tree read and is recorded as a gate bypass.

   For review passes (148-03) jig reads the `review` block from the base. The
   rubric file a pass applies (chosen by the base config, a bare-name lookup or
   the orchestrator's pick) is read by the reviewer from the working tree,
   point 1's stated fallback until a pass can hand it the base copy (open
   questions), so for it the notice is the whole anchor: it fires when that
   skill is in the repository and the branch added or changed it. That covers a
   branch-added skill that is then picked, and one that shadows a configured
   user-scope name. The orchestrator's pick among skills the branch left alone
   is ADR-0040 D3's channel, unchanged and recorded in the verdict's
   `substrate:` (`review.py:850-868`); a team that wants a fixed judge sets
   `review.<category>_skill` at the base. A rubric outside the repository is not
   part of the change.
5. **Which base.** Definitions are read from the base branch's tip (what will
   judge the change at merge); the changed-path set is computed against the merge
   base. In-band that is spec 103's remote-first ref (a non-own upstream, else
   `origin/main`, else `origin/master`;
   `hooks/scripts/lib/git_freshness.py:117-132`), read by its full name
   (`refs/remotes/origin/main`) so a tag cannot shadow it. It never prefers the
   local `main`: jig's read stands in for the forge's merge-time judge, which
   sees the remote base, and a local `main` can hold unpushed definition edits
   from the same session, which remote-first reports as branch modifications.
   (servo ADR-0054 reads no default branch: it pins each run's scoring to
   the commit the run started from; in CI a configured pull-request base
   reports to Code Owner review, as this ADR's point 3 does; servo
   `docs/decisions/adr-0054-run-pinned-oracle.md`.
   Amended 2026-12-24, see Amendments.)
6. **Hosts and forges.** The agent host does not matter for the CI half: the
   workflow is a forge artifact written identically for Claude Code, Codex and
   Copilot CLI scaffolds (`skills/scaffold-init/scaffold.py:4081-4085`). The
   in-band seam is plain git; under Copilot it inherits the existing
   runtime-command-resolution caveat (refinement-todo "Copilot skill-body +
   hook-command `${CLAUDE_PLUGIN_ROOT}` path rewrite"), no worse. On a forge
   other than GitHub jig scaffolds no job, as today (ADR-0051 Assumptions), and
   the governance doc names that forge's own code-owner approval on the target
   branch as the base-anchored control.
7. **jig dogfoods it.** jig carries the plane rendered by `governance.py`,
   drift-tested, with its own CI threshold file added to its protected set (open
   questions, resolved). The report runs on jig's PRs once the workflow is on
   jig's default branch; `CODEOWNERS` stays inert until the owner arms branch
   protection, which this ADR does not decide.

### Relationship to existing ADRs

- **[ADR-0051](./adr-0051-autonomy-governance-plane.md) — extends, and amends
  the arming checklist.** ADR-0051 decides that a protected-path CI job exists
  and what it protects, not its trigger. This ADR keeps `on: pull_request`,
  fixes the diff, and turns a job that fails a protected-path PR "without
  owner approval" (Context) into a required report that never fails on
  content (point 3), recorded in ADR-0051's `## Amendments` (owner, 2026-12-21
  and 2026-12-22; spec 102). Its second kill criterion (the agent edits the
  workflow) holds through Code Owner review: requested from the base (G2, G8),
  required once armed, and required again after a later push or a base change
  (G9; nothing listed here closes the base-change half if its probe fails).
- **[ADR-0011](./adr-0011-spec-gate-model.md) — consistent.** It sharpens
  "out-of-band": outside the agent's trust boundary must also mean outside the
  change. Out-of-band, that is Code Owner review from the base `CODEOWNERS`.
  The in-band half stays a deliberateness signal.
- **[ADR-0040](./adr-0040-richer-skill-discovery-explicit-candidate-channel.md) —
  extends D1.** Changes where the `review` block is read, not its schema or the
  config → pick → baseline precedence (D3); a D3 pick the branch added or
  changed gets the point 4 notice.
- **[ADR-0060](./adr-0060-unattended-execution-write-boundary.md) (Proposed) —
  unrelated surface, complementary.** That ADR governs the push / PR boundary
  inside the session; this one governs what judges the PR once it exists.
- **[ADR-0055](./adr-0055-leanness-lens-folds-into-existing-passes.md) —
  consistent.** No new review pass or gate; existing passes gain a notice.
- **[ADR-0022](./adr-0022-pluggable-oracle-boundary.md) C5 — unrelated.** Not
  re-proposed.
- **Siblings from R-002.** [ADR-0083](./adr-0083-commit-bound-verification-evidence.md)
  anchors *what was judged* (a commit); this ADR anchors *what judges*.
  [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md) owns off vs enforce
  for jig's in-process gates; [ADR-0072](./adr-0072-diff-triggered-review-rules.md)
  reads its rules through point 4's seam. servo ADR-0054 / spec 045 (servo
  numbering) applies the same principle to servo's freeze. PR #230's proposed
  fix-evidence separation (evidence-modifying fixes need owner review, landing
  in the scaffolded `governance.md`) is the same post item from the other
  side; both edit `render_governance_doc`, so reconcile at merge.

## Consequences

**Becomes easier:**
- A rename or deletion out of a protected path shows in the `jig-governance`
  report by its old path, and nothing the author does outside
  `.github/workflows/**`, pushing a file, a name or a tag or changing the
  base, can falsify it (bugs 050–053, I1).
- A repo armed as the governance doc says can merge an owner-approved
  protected-path change whose author is not the sole Code Owner (bug 049). A
  sole-owner author still cannot (no self-approval, no bypass), the
  solo-maintainer residual (148-01 Assumptions; ADR-0051's open question,
  `adr-0051-autonomy-governance-plane.md:214-216`). jig's dogfood, often
  sole-owner, is most exposed: G8 requests no one; the report is the only signal.
- A branch's edit to its `review` block does not apply to its own review, and
  a rubric file it added or changed is flagged to the reviewer, however the
  rubric was chosen (point 4).
- jig feels its own governance plane, including its noise, before adopters do.

**Becomes harder:**
- Changing a review config now takes two steps: the owner approves and merges
  it (Code Owner review, where it is a protected path), then it applies to
  later changes. Testing a new review config on a branch needs
  `JIG_BASE_DEFINITIONS=0`.
- A green `jig-governance` check no longer means no protected path was touched,
  and a PR can change its own report by editing the workflow (point 3).
- `scaffold.json` is now protected, so every scaffold upgrade PR is reported and
  needs Code Owner review.
- A push after approval dismisses it (G9), so a fix-up commit to an approved
  protected-path PR needs a fresh Code Owner review.

## Assumptions

- **GitHub behaviour** (G1 and G3–G5 went with Option H). GitHub's docs state
  G2, G9 for a push and the merge-commit checkout (148-02 DoR cites them);
  148-02's DoR probes all of these on a scratch repository before the build:
  - **G0** — for `pull_request`, GitHub runs the workflow file as it is in the
    PR (its merge commit). The Context's first bullet rests on it, and so does
    the upgrade path: the PR that brings the reporting job runs that job;
  - **G2** — GitHub reads `CODEOWNERS` from the PR's base branch, the first
    of `.github/CODEOWNERS`, `CODEOWNERS` and `docs/CODEOWNERS` it finds. This
    is load-bearing: Code Owner review is the merge control;
  - **G6** — GitHub requests Code Owner review for a PR that renames or deletes
    a file out of an owned path (it matches the old path), the only merge
    control on it once armed. If a probed rename or deletion draws no request
    or merges unapproved, 148-02 stops and the owner chooses: Option G
    narrowed to a protected path renamed out or deleted (the required check
    fails on it until a Code Owner in the base `CODEOWNERS` has approved the
    head commit), or accepting the hole in the ADR-0051 amendment;
  - **G7** — `::warning::` lines from a job holding only `contents: read` show
    as annotations on the PR's check. If not, the report is the log and step
    summary only;
  - **G8** — GitHub requests review from the owners in the base `CODEOWNERS`
    on any PR that touches an owned path, in its first commit, a later push or
    a base change (once it is out of draft), whether or not "Require review
    from Code Owners" is on, and never requests the PR's own author. Point 3's
    case for not base-anchoring the report rests on it, and on the author not
    being able to remove that request without trace on an unarmed repo;
  - **G9** — a Code Owner approval survives later pushes on GitHub's
    defaults; with "Dismiss stale pull request approvals when new commits are
    pushed" on, a push that changes the diff, or a change of the PR's base,
    dismisses it until a Code Owner approves again. Point 3 rests on it. If
    either does not, arming goes back to the owner. "Require approval of the
    most recent reviewable push" covers a push; no setting or option listed
    here covers a base change (G6's narrowed Option G accepts an approval of
    the head commit given before a retarget, which changes no commit), so the
    owner would choose between accepting that hole in the ADR-0051 amendment
    and an Option G variant keyed to a Code Owner approval given after the
    PR's last base change, which the `edited` run can see;
  - **G10** — GitHub starts no `pull_request` run for a PR whose head commit
    message carries `[skip ci]`, `[no ci]`, a `skip-checks: true` trailer or a
    like string, and a required check that never reports holds the PR at
    "Expected": it cannot merge, and a commit status the author posts under
    the check's name does not release it, the check pinned to GitHub Actions
    if the probe finds it can be. Point 3's required check rests on it.
- **I1** — with `edited` in the trigger's `types`, the diff base named in
  full, the diff NUL-separated under `$RUNNER_TEMP` and the matcher run as
  `python3 -I` (point 3), what the report lists changes only with the PR's
  commits, its base (changing it re-runs the job) or an edit to the job, under
  the owned `.github/workflows/**`. Nothing else the author pushes, names and
  tags included, falsifies it, short of a direct push to the base (point 3's
  no-PR case); a skip string in the head commit stops the run, which the
  required check turns into a block (G10). 148-02 tests it (AC4, AC9 and
  verification steps 7, 9 and 10).
- The in-band seam assumes a base ref is usually resolvable in a working
  checkout (spec 103's rule, point 5). Where it is not, the fallback is the
  working tree, stated aloud.

## Kill criteria

- **GitHub reads `CODEOWNERS` from the PR, not the base** (G2 fails): nothing
  in this design stops a PR that removes its own owner; revisit the
  informational model, weighing Options G and H. **An armed repo merges a file
  renamed or deleted out of an owned path unapproved** (G6 fails): 148-02
  stops for the owner's choice (G6).
- **GitHub does not request Code Owner review until that review is required**
  (G8 fails on a first commit, a later push or a base change): on an unarmed
  repo, a PR can edit the workflow, the one way to falsify its own report
  (I1), or skip the run (G10), and nothing flags it; so too if the author can
  remove the request with nothing left. Revisit Option H, weighing its token
  and secrets exposure against that gap and probing whether its runs skip too.
- **The in-band notice fires on most branches in jig or an adopter** without
  catching a real self-modification: it has become noise and should be narrowed
  (for example to the `review` block only) before anything builds on it.

## Open questions

- Should `scaffold.json` join `PROTECTED_PATHS`? It holds `protected_paths` and
  the `review` block, both definitions, but every scaffold upgrade PR would then
  need owner review.
  **Resolved (owner, 2026-12-21):** yes, the same answer as ADR-0070 Q1, whose
  `gates` block also lives in `scaffold.json`. 148-02 adds it; scaffold upgrade
  PRs are reported and need Code Owner review (Consequences).
- Which trigger should the `jig-governance` report use, now that it only
  reports: `pull_request_target` (Option H) or `on: pull_request`?
  **Resolved (owner, 2026-12-21):** plain `on: pull_request`, with
  `--no-renames`, exit 0, and not a required check (point 3). This supersedes
  the previous draft's `pull_request_target`, now rejected as Option H.
- Which settings should arming require, given that a Code Owner approval
  survives later pushes on GitHub's defaults (G9)?
  **Resolved (owner, 2026-12-22):** a fourth step, "Dismiss stale pull request
  approvals when new commits are pushed", in the checklist and the ADR-0051
  amendment (point 3, G9). "Require approval of the most recent reviewable
  push" was considered and is not required: it can block a solo owner on
  their own PRs.
  **Resolved (owner, 2026-12-22):** once a `[skip ci]` head commit was found
  to drop a non-required check without trace (G10), a fifth step: require the
  `jig-governance` check, green whenever it can report (point 3). This
  supersedes "not a required check" above; a doc-only note was not chosen.
- In in-repo mode the gate *code* (`.claude/skills/**`) is in the project and
  editable by a branch. Protect it, or accept that plugin-only mode is the
  answer? The same question applies to jig's own CI thresholds, such as the
  routing-eval floor `MIN_RANK1_RATE` (`scripts/skill_routing.py:59`), which
  `ci.yml` reads from the PR.
  **Resolved (owner, 2026-12-21):** protect jig's own CI threshold files:
  `scripts/skill_routing.py` holds both routing floors (`:59-60`) and is their
  single source (`scripts/ci_check.py:40-45`), so it joins jig's protected set
  (148-01); `ci.yml`'s literal copy of the floor (`.github/workflows/ci.yml:61`)
  is already under `.github/workflows/**`. For in-repo installs, do not protect
  `.claude/skills/**`: the governance doc names plugin mode
  ([ADR-0041](./adr-0041-scaffold-defaults-to-plugin-mode.md)) as the fix,
  since the gate code then lives outside the repository (148-02).
  **Resolved (owner, 2026-12-21):** the project's verify skill is not
  protected for now. This supersedes the earlier answer (ADR-0073 point 8)
  that added `.claude/skills/verify/**` and `.agents/skills/verify/**` to
  point 2: protection waits until a consumer scores work with the verify
  skill.
- Should a review pass materialize the base copy of an in-repo rubric for the
  reviewer, instead of only warning? For a bare name the same question is
  whether to resolve it against the base, skipping a project-scope skill the
  base lacks, instead of flagging the shadow.
- Is a portable `governance.py check-diff --base <ref>` worth shipping for
  non-GitHub CI? Not until a non-GitHub adopter asks.
- Which other files count as jig's CI thresholds? Seen besides the routing
  floors: `ruff.toml` (the code-health floor config) and the primer caps
  `MAX_LINES` / `MAX_BYTES` (`scripts/test_lean_primer.py:40-41`). 148-01's DoR
  asks the owner to confirm the list.
- Is a green check with a report enough for reviewers to notice it? Failing
  on a hit with no approval input brings back bug 049. If jig's own use
  (148-01) shows the report being missed, a PR comment is the next step, and
  it needs `pull-requests: write`, beyond point 3's `contents: read`.

## Amendments

### 2026-12-24 — servo ADR-0054 no longer reads the default branch

Point 5's parenthetical contrasted this ADR's remote-first base with servo
ADR-0054, which then took "the later of the local and `origin/<name>`
merge-bases". After its tenth frame review, servo's owner redesigned that
anchor: work starts on a branch, so the default branch holds no approval when
branch runs score. ADR-0054 then anchored to the oracle's approval commit,
named by a local git ref; after eight more frame reviews the owner replaced
that too. servo ADR-0054 (Accepted 2026-12-24) now keeps the runner from writing
its oracle at launch and pins each run's scoring to the commit the run started
from; in CI a configured pull-request base reports to Code Owner review,
mirroring this ADR's point 3; its file and spec 045 were renamed to
`run-pinned-oracle`. The parenthetical is corrected inline. This ADR's
decision is unchanged: jig's base stays remote-first.
Approved by the owner, 2026-12-24.
