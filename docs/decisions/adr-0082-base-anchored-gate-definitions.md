---
status: Proposed
dependencies: [adr-0011, adr-0040, adr-0051]
last_verified: 2026-12-21
frame_review: true
---

# ADR-0082: Gate definitions are read from the base ref, not the change under evaluation

## Status

Proposed (2026-11-21)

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

- **The governance job is the PR's own copy.** `render_governance_workflow()`
  emits `on: pull_request` (`skills/scaffold-init/governance.py:192-193`), so
  GitHub runs the workflow file from the PR's merge commit, and the
  protected-path list is embedded in that file (`:208`). A PR that edits the
  workflow can drop a path from the list or make the job exit 0, and its own
  check passes. ADR-0051's second kill criterion names this case ("the agent can
  also edit the workflow", `adr-0051-autonomy-governance-plane.md:198-200`). The
  workflow is a protected path, so a required Code Owner review still catches it
  (GitHub reads `CODEOWNERS` from the base, per Assumptions), but the status
  check that branch protection is asked to require does not.
- **An armed check cannot pass an approved change** (found 2026-12-21 by this
  ADR's frame review; [bug 049](../bugs/049-armed-governance-check-blocks-owner-approved-changes.md)).
  The job exits 1 on any protected-path hit and takes no approval input
  (`governance.py:232-237`). The arming checklist it ships requires that check
  and forbids bypass, admins included (`governance.py:287-290`). Armed that way,
  no PR that touches a protected path can merge, approved or not: every new ADR
  is blocked. ADR-0051 decided a job that fails such a PR "without owner
  approval" (`adr-0051-autonomy-governance-plane.md:97-98`); the approval half
  was never built.
- **Renames escape the check.** The job lists changed files with
  `git diff --name-only origin/<base>...HEAD` (`governance.py:204`). With git's
  default rename detection that prints only a rename's destination, so moving an
  ADR out of `docs/decisions/` is not flagged (git 2.43; `--no-renames` prints
  both paths).
- **Review configuration is read from the working tree.** The `review` block
  that picks the craft / arch / code-health rubric
  ([ADR-0040](./adr-0040-richer-skill-discovery-explicit-candidate-channel.md) D1) is
  read from `<project_dir>/scaffold.json` (`skills/_common/review_config.py:88-92`),
  and a relative rubric path resolves in the project tree (`:126-133`). A branch
  can choose or edit the rubric that reviews it.
- **jig does not run its own plane.** No `CODEOWNERS`, no `jig-governance.yml`,
  and no `protected_paths` in jig's `scaffold.json`.

## Decision Options Considered

### Option A: Status quo — definitions come from the change; CODEOWNERS and branch protection are the backstop
- **Pros:** No change. GitHub reads `CODEOWNERS` from the base branch (an
  assumption, below), so once "Require review from Code Owners" is armed, a PR
  that edits the workflow or a protected file still needs an owner. That is the
  same merge control the Recommended Decision relies on.
- **Cons:** The `jig-governance` report is self-judging: a PR can edit the job
  or its list so the report says nothing protected was touched. The report is
  not the merge control (point 3), but it is what lists a PR's protected-path
  changes for the Code Owner reviewer, and where Code Owner review is not armed
  it is the only out-of-band signal. A report the change can rewrite misleads in
  both cases. The rename hole stays. A branch picks its own reviewer rubric
  silently.

### Option B: Read definitions from the base ref — `pull_request_target` diff-only informational report out-of-band, base-ref read with a notice in-band (recommended)
- **Pros:** GitHub runs the base branch's copy of a `pull_request_target`
  workflow, so both the job and its embedded list come from the base; a PR cannot
  change what reports on it, and a definition change takes effect only after merge.
  It works for fork PRs. The in-band half applies the base config and says when
  the branch modifies it, which is the honest ceiling for a check inside the
  agent's trust boundary (ADR-0011). One `_common` read seam serves review config
  now and spec 127's review rules next.
- **Cons:** **`pull_request_target` runs with the base repository's token and
  any secrets, including for fork PRs.** A job that checks out or runs PR code
  under it hands both to the PR author (the "pwn request" pattern). The job must
  therefore stay diff-only, hold `contents: read` only, reference no secrets, and
  keep PR-controlled strings out of scripts, pinned by a static test, because a
  later well-meaning edit ("also run the linter here") reopens the hole. The PR
  that introduces or upgrades the workflow gets no report from it. GitHub-only.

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
  Option B or to key management a solo maintainer will not keep up. servo's
  freeze hashes are described as "tripwires for honest drift … not a sandbox"
  (R-002) for the same reason.

### Option E: Enforce in hooks
A `PreToolUse` / `PostToolUse` hook refuses edits to definition files.
- **Pros:** No forge dependency.
- **Cons:** Already rejected as ADR-0051 Option C: it violates ADR-0011, and the
  hook runs with the privileges of the agent it governs. It also guards the
  editing session, not the change that reaches review. The refinement-todo
  entry "hard `PreToolUse` gate protecting `docs/decisions/**`" stays deferred
  on its own trigger (the maintainer's "defer 3 for now until we see it
  explicitly hitting ADRs in a recurrent way"); this ADR neither fires nor
  resolves it, and builds the out-of-band control ADR-0011 prefers instead.

### Option F: Option B, but in-band helpers refuse when the branch modifies a definition
- **Pros:** Stronger signal in the session.
- **Cons:** Base-reading already stops the modification from taking effect;
  refusing as well blocks a branch that legitimately proposes a new review config
  from being reviewed at all. An in-band refusal is still satisfiable by the
  agent (ADR-0011). Whether a gate warns or blocks is
  [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md)'s question (off /
  observe / enforce), not this one's.

### Option G: Keep `jig-governance` a required check and make it approval-aware
This fixes the deadlock (bug 049) by turning the check green once the owner
approves: the job reads the PR's review state, or accepts an owner-applied
label.
- **Pros:** One required check carries both the report and the block.
- **Cons:** Reading review state needs `pull-requests: read`, beyond point 3's
  `contents: read`, and the job must re-run when a review is submitted. The
  frame review reports that `pull_request_target` has no review-submitted
  activity type and that `pull_request_review` runs the PR's copy of the
  workflow, which reopens the self-judging hole (unprobed: GitHub docs are
  egress-blocked here). A label can be applied by anyone with triage access,
  including the agent's own identity, so the author can satisfy it. Either way it
  rebuilds what "Require review from Code Owners" already enforces natively from
  the base `CODEOWNERS` (G2). Not chosen: the owner decided on 2026-12-21 that
  the check is informational.

## Recommended Decision

**Option B.** Built by [spec 148](../specs/148-base-anchored-gate-definitions/spec.md).

1. **Principle.** A gate's definition — the data and the job that decide
   pass or fail, or what a report says — is read from the base ref the change
   targets, never from the change. Where a gate cannot read the base, it falls
   back to the working tree and says so. One exception: when the file is absent
   at the base because the branch adds it, and it would judge the change that
   adds it, a consumer may treat it as absent instead of falling back (spec
   127's rules file;
   [148-03](../specs/148-base-anchored-gate-definitions/slice-03-review-config-from-base.md) BR-3).
2. **What counts as a definition, now.** The governance job and its
   protected-path list; the `review.*` config and any in-repo rubric it names.
   Spec 127's review rules will be read the same way. Other gates opt in through
   the same seam when they gain a project-editable definition. `scaffold.json`,
   which holds `protected_paths` and the `review` block, joins
   `governance.PROTECTED_PATHS` (open questions, resolved). So does the
   project's verify skill, `.claude/skills/verify/**` and
   `.agents/skills/verify/**`
   ([ADR-0073](./adr-0073-repo-verify-skill-contract.md) point 8, spec 128-01):
   it is a check definition the project owns. No jig helper reads it, so it is
   protected by path only.
3. **Out-of-band (GitHub).** The scaffolded `jig-governance` workflow triggers on
   `pull_request_target`. It checks out the base side only, reads the PR's head
   commit as data, lists changed paths against the merge base with rename
   detection off, holds `contents: read` only, references no secrets, and passes
   event values to scripts through `env:`. A static test on the rendered YAML
   pins all of this. The governance doc tells adopters never to add a step that
   runs PR code to this workflow, and why.

   **The check reports; it does not block** (owner decision, 2026-12-21). The
   job lists every protected path the PR touches, a rename or deletion by its
   old path, in its log and step summary, with a warning annotation per path
   (G7), and exits 0 whether or not it found one. It exits non-zero only when
   it cannot compute the changed set, so a missing report never reads as a
   clean one. It is not a required status check. The merge control is
   "Require review from Code Owners" with bypass forbidden, which GitHub
   enforces from the base branch's `CODEOWNERS` (G2). The job needs no review
   state, so `contents: read` stays. This fixes bug 049 and drops step 2
   ("Require the `jig-governance` status check to pass") from ADR-0051's arming
   checklist (`governance.py:287`), recorded as an ADR-0051 amendment.

   **What base-anchoring protects now.** Not the merge; Code Owner review does
   that. It protects the report: the job and its list come from the base, so the
   PR they report on cannot narrow the list, drop a path, or make the job print
   "No protected paths touched". The Code Owner reviewer can trust the list of
   what a PR touches. Where Code Owner review is not armed (jig, until its owner
   arms it), the report is the one out-of-band signal, and the PR cannot silence
   it.
4. **In-band (jig helpers).** Helpers read definitions through one `_common`
   seam (base ref by spec 103's integration-base rule; working tree as a stated
   fallback). When the branch modifies a definition, the helper applies the base
   version and tells the orchestrator (stderr) and, for review passes, the
   reviewer (a prompt block). It never refuses. `JIG_BASE_DEFINITIONS=0` restores
   the working-tree read and is recorded as a gate bypass.
5. **Which base.** Definitions are read from the base branch's tip (what will
   judge the change at merge); the changed-path set is computed against the merge
   base. In-band that is spec 103's remote-first ref (a non-own upstream, else
   `origin/main`, else `origin/master`;
   `hooks/scripts/lib/git_freshness.py:117-132`); it never prefers the local
   `main`. servo ADR-0054 reads its freeze anchor local branch first, because
   there the anchor is the developer's own approval commit and should count
   before a push (servo
   `docs/decisions/adr-0054-base-anchored-freeze.md:180-187`). jig's read
   stands in for the forge's merge-time judge, which sees the remote base, and a
   local `main` can hold unpushed definition edits from the same session;
   remote-first reports those as branch modifications instead of applying
   them.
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
  one step.** ADR-0051 decides that a protected-path CI job exists and what it
  protects; it does not fix the trigger. This ADR fixes the trigger and the
  definition source. It also changes the job's role: ADR-0051 has it fail a
  protected-path PR "without owner approval"
  (`adr-0051-autonomy-governance-plane.md:97-98`) and the arming checklist
  requires it; here it reports, and Code Owner review is the control (point 3).
  The owner approved that change on 2026-12-21 (spec 102). It is recorded in
  ADR-0051's `## Amendments`; ADR-0051's original text is unchanged. ADR-0051's
  second kill criterion (the agent edits the workflow,
  `adr-0051-autonomy-governance-plane.md:198-200`) now holds two ways: the
  workflow file is a protected path, so Code Owner review covers it from the
  base `CODEOWNERS`; and the report on that PR comes from the base copy.
- **[ADR-0011](./adr-0011-spec-gate-model.md) — consistent.** It sharpens
  "out-of-band": outside the agent's trust boundary must also mean outside the
  change. The in-band half stays a deliberateness signal.
- **[ADR-0040](./adr-0040-richer-skill-discovery-explicit-candidate-channel.md) —
  extends D1.** Changes where the `review` block is read, not its schema or the
  config → pick → baseline precedence.
- **[ADR-0060](./adr-0060-unattended-execution-write-boundary.md) (Proposed) —
  unrelated surface, complementary.** That ADR governs the push / PR boundary
  inside the session; this one governs what judges the PR once it exists.
- **[ADR-0055](./adr-0055-leanness-lens-folds-into-existing-passes.md) —
  consistent.** No new review pass or gate; existing passes gain a notice.
- **[ADR-0022](./adr-0022-pluggable-oracle-boundary.md) C5 — unrelated.** Not
  re-proposed.
- **Siblings from R-002.** [ADR-0083](./adr-0083-commit-bound-verification-evidence.md)
  anchors *what was judged* (a commit); this ADR anchors *what judges*.
  [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md) owns warn vs block
  for jig's in-process gates; the out-of-band check's role is point 3's, as an
  ADR-0051 amendment.
  [ADR-0072](./adr-0072-diff-triggered-review-rules.md) reads its rules through
  point 4's seam. servo ADR-0054 / spec 045 (servo numbering) applies the same
  principle to servo's freeze. PR #230's proposed fix-evidence separation
  (evidence-modifying fixes need owner review, landing in the scaffolded
  `governance.md`) is the same post item from the other side; both edit
  `render_governance_doc`, so reconcile at merge.

## Consequences

**Becomes easier:**
- The `jig-governance` report cannot be narrowed or silenced by the PR it
  reports on, including by editing the check or renaming a protected file away.
- A repo armed as the governance doc says can merge an owner-approved
  protected-path change: the check reports, and Code Owner review decides
  (bug 049).
- A branch cannot quietly choose its own review rubric; the reviewer is told
  when it tries.
- Spec 127 gets a ready read path for its rules file.
- jig feels its own governance plane, including its noise, before adopters do.

**Becomes harder:**
- Changing a definition now takes two steps: the owner approves and merges it
  (Code Owner review, where the definition is a protected path), then it
  applies to later changes. Testing a new review config on a branch needs
  `JIG_BASE_DEFINITIONS=0`.
- The workflow carries a security constraint every future editor must keep;
  the static test is the guard, and it must not be loosened casually.
- The PR that switches an adopter from `on: pull_request` gets no report (G3).
  Code Owner review still covers it, since the workflow is a protected path, and
  no owner override is needed because the check is not required. An adopter who
  made `jig-governance` required under the old checklist must remove it from
  the required checks first; until then that PR, like every protected-path PR,
  cannot merge (bug 049).
- A green `jig-governance` check no longer means no protected path was touched.
  Readers open the report; branch protection is what blocks.
- `scaffold.json` is now protected, so every scaffold upgrade PR is reported and
  needs Code Owner review.
- The in-band notice does not stop the reviewer from reading an edited in-repo
  rubric file; it only makes the edit visible (open question below).

## Assumptions

- **GitHub behaviour, unprobed here** (docs were egress-blocked, again on
  2026-12-21; spec 148-02's DoR probes them on a scratch repository; labels
  match spec 148's):
  - **G0** — for `pull_request`, GitHub runs the workflow file as it is in the
    PR (its merge commit) — the premise of the Context's first bullet;
  - **G1** — a `pull_request_target` workflow runs the file from the base side,
    and its result shows on the PR against the head commit (it no longer needs
    to be selectable as a required check);
  - **G2** — GitHub reads `CODEOWNERS` from the PR's base branch. This is now
    load-bearing: Code Owner review is the merge control;
  - **G3** — a PR that switches the trigger from `pull_request` to
    `pull_request_target` runs neither on itself, so it gets no report;
  - **G4** — `refs/pull/<n>/head`, fork PRs included, is fetchable with
    `contents: read`;
  - **G5** — for a PR targeting a non-default branch, which branch's copy of
    the workflow runs is unknown; if it is the default branch's, point 5's
    "base" means the default branch for that job;
  - **G6** — GitHub requests Code Owner review for a PR that renames or deletes
    a file out of an owned path (it matches the old path). If not, a rename out
    of a protected path shows only in the report, and the governance doc says
    so;
  - **G7** — `::warning::` lines from a job holding only `contents: read` show
    as annotations on the PR's check. If not, the report is the log and step
    summary only.
- The in-band seam assumes a base ref is usually resolvable in a working
  checkout (spec 103's rule: a non-own upstream, `origin/main`, `origin/master`).
  Where it is not, the fallback is the working tree, stated aloud.

## Kill criteria

- **A `pull_request_target` run does not report on the PR** (G1: its result
  does not show on the PR's head commit): Option B's out-of-band half has no
  reader. Fall back to Option C and label it honestly as data-only anchoring;
  Code Owner review stays the control.
- **GitHub reads `CODEOWNERS` from the PR, not the base** (G2 fails): Code
  Owner review is self-judging, and nothing in this design stops a PR that
  removes its own owner. Revisit the informational model; Option G is the first
  alternative to weigh.
- **An adopter needs the governance job to run PR code** (build, test): do not
  relax point 3; split that work into a separate `pull_request` workflow. If that
  split proves unworkable for real adopters, revisit.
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
  since the gate code then lives outside the repository (148-02). The
  project-owned verify skill under `.claude/skills/verify/**` is still
  protected (point 2): it is the project's own check definition, not jig's gate
  code ("from then on the project owns it",
  `adr-0073-repo-verify-skill-contract.md:118`), so plugin mode is no fix for
  it.
- Should a review pass materialize the base copy of an in-repo rubric for the
  reviewer, instead of only warning?
- Is a portable `governance.py check-diff --base <ref>` worth shipping for
  non-GitHub CI? Not until a non-GitHub adopter asks.
- Which other files count as jig's CI thresholds? Seen besides the routing
  floors: `ruff.toml` (the code-health floor config) and the primer caps
  `MAX_LINES` / `MAX_BYTES` (`scripts/test_lean_primer.py:40-41`). 148-01's DoR
  asks the owner to confirm the list.
- Is a green check with a report enough for reviewers to notice it? The job's
  exit status can only pass or fail the check, and failing would bring back
  bug 049 for anyone who requires it. If jig's own use (148-01) shows the report
  being missed, a PR comment is the next step, and it needs
  `pull-requests: write`, which point 3 rules out today.
