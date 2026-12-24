---
status: DRAFT
skill: scaffold-init
use_cases: [UC-17, UC-7, UC-20]
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 148: Base-anchored gate definitions

> Implements [ADR-0082](../../decisions/adr-0082-base-anchored-gate-definitions.md)
> (Accepted 2026-12-24). Investigation record: [R-002](../../research/R-002-claude-code-verification-assessment.md).
> **Status: recorded, not yet built** — the ADR is Accepted, so 148-01 can
> move past DRAFT through the normal review.

## Overview

The Claude Code team's rule (R-002, mechanism 9): "If a change can modify the
check that judges it, the check is broken." Their Code Review reads `REVIEW.md`
from the base branch, never from the pull request (PR). jig has three places
where the change under evaluation supplies the definition that judges it:

1. **The scaffolded governance check judges a PR with the PR's own copy.**
   `governance.render_governance_workflow()` emits `on: pull_request`
   (`skills/scaffold-init/governance.py:192-193`), so GitHub runs the workflow
   file from the PR's merge commit. The protected-path list is embedded in that
   same file (`governance.py:208`). A PR that edits
   `.github/workflows/jig-governance.yml` can drop `docs/decisions/**` from the
   list, or make the job exit 0, and its own check goes green. The workflow file
   is a protected path, so owner review still catches it **once Code Owner review
   is required** — but the `jig-governance` status check, the part ADR-0051 asks
   branch protection to require, is self-judging. This is the case ADR-0051's
   second kill criterion names ("the agent can also edit the workflow",
   `docs/decisions/adr-0051-autonomy-governance-plane.md:198-200`).
   A second hole, probed 2026-11-21 with git 2.43: the job's
   `git diff --name-only origin/<base>...HEAD` (`governance.py:204`) lists only
   the destination of a rename, so a PR that moves an ADR out of
   `docs/decisions/` is not flagged (`--no-renames` lists both paths). It also
   quotes a non-ASCII or control-character name (`core.quotePath`), which the
   matcher then misses (`-z` prints names unquoted; bug 051). And git resolves
   the short name `origin/<base>` as a tag first, so a pushed tag `origin/main`
   empties the diff; `refs/remotes/origin/main` does not (bug 052). Both
   probed 2026-12-22. And by GitHub's documented defaults a bare
   `on: pull_request` starts no run when the PR's base changes, so a result
   computed against the old base stays on the head commit (bug 053).
2. **Review configuration is read from the working tree.**
   `review_config._raw_review_block` reads `<project_dir>/scaffold.json`
   (`skills/_common/review_config.py:88-92`), and a relative rubric path resolves
   inside the project tree (`review_config.py:126-133`). A branch can repoint its
   own craft / arch / code-health rubric, or edit the in-repo rubric it already
   points at, and the review that judges the branch uses the edited version.
   With no `review` block, the default (scaffold-init writes none; nor does
   jig's `scaffold.json`), the rubric is the orchestrator's `--richer-skill`
   pick (else jig's baseline) from candidates found in the working tree's skill
   roots (`skills/independent-review/review.py:815-835`,
   `skills/_common/skill_discovery.py:390-410`; ADR-0040 D3), so a branch can
   add the skill that is then picked to review it.
3. **jig does not run its own governance plane.** jig has no `CODEOWNERS` and no
   `jig-governance.yml` (`.github/workflows/` holds only `ci.yml`,
   `pr-title.yml`, `release.yml`), and its `scaffold.json` has no
   `protected_paths` key, so the `jig-boundary-change-warn` hook jig registers for
   itself (`.claude/settings.json:69`) reads `[]`
   (`hooks/scripts/lib/protected_paths.py:74-80`) and never fires. "We dogfood
   the workflow we build" does not yet hold for this part.

A fourth problem was found by ADR-0082's frame review on 2026-12-21:
[bug 049](../../bugs/049-armed-governance-check-blocks-owner-approved-changes.md).
The job exits 1 on any protected-path hit and takes no approval input
(`governance.py:232-237`), and the arming checklist it ships requires that
check and forbids bypass, admins included (`governance.py:287-290`). Armed as
documented, no PR that touches a protected path can merge, approved or not.
The owner decided on 2026-12-21 that the check becomes informational and Code
Owner review is the control (D2). Once the check is not a control, point 1's
self-judging copy no longer decides a merge, so D2 keeps `on: pull_request`
and closes point 1's other holes. A fifth, which D2 also closes, was
found on 2026-12-22: [bug 050](../../bugs/050-governance-check-runs-in-pr-controlled-workspace.md).
The job writes `changed.txt` into the PR's checkout and runs `python3 -` there
(`governance.py:204-206`, `:231`), so a committed `changed.txt` symlink or a
root `re.py` can falsify the report without touching a protected path.

## Decisions

- **D1 — A gate's definition comes from the base ref the change targets**
  (ADR-0082). "Definition" means the data and job that decide pass/fail: the
  `review.*` config, the in-repo rubric file a review pass applies (configured,
  bare-name resolved or picked; the reviewer reads it from the working tree, so
  148-03 flags a branch change to it), and (later) spec 127's review rules.
  After D2 the governance report never fails on content, so it is not one; the
  out-of-band gate is Code Owner review, whose `CODEOWNERS` GitHub reads from
  the base (G2). `scaffold.json`, which holds `protected_paths` and
  the `review` block, joins `governance.PROTECTED_PATHS` (owner, 2026-12-21;
  148-02), and so do `.github/CODEOWNERS` and `docs/CODEOWNERS`, the other
  places GitHub looks for the owner list (G2).
- **D2 — Out-of-band (GitHub): `on: pull_request`, renames counted,
  informational.** The scaffolded job keeps `on: pull_request`, so it runs the
  PR's own copy (G0), adds `edited` to its `types` so a base change re-runs it
  (bug 053), and its diff gains `-z --no-renames` and names its base in full
  (`refs/remotes/origin/<base>`, read from an env var). It holds
  `contents: read` and no secrets, pinned by a static test. It reports
  protected-path changes and exits 0 whenever it can compute them. It stays a
  required status check, for presence, not content, so a run GitHub skips for
  a `[skip ci]` head commit blocks instead of vanishing (owner, 2026-12-22;
  G10). "Require review from Code Owners" with bypass forbidden is the merge
  control (owner decision, 2026-12-21; recorded as an ADR-0051 amendment), and
  arming dismisses stale approvals on a new push, so an approval covers what
  merges (owner, 2026-12-22; G9). The job runs no code from the PR's tree
  (`python3 -I`, changed set under `$RUNNER_TEMP`; bug 050), so a PR can
  rewrite its own report only by editing `.github/workflows/**`, an owned
  path, which draws a Code Owner review request from the base (G8); 148-02
  tests that isolation (I1). `pull_request_target` is rejected: it puts the
  base token and secrets in reach of PR code for little gain (ADR-0082
  Option H, owner 2026-12-21). 148-02 owns and fixes bugs 048–054.
- **D3 — In-band (jig helpers): read from base, warn, never refuse.** A local
  helper runs inside the agent's trust boundary (ADR-0011), so the honest ceiling
  is to apply the base definition and make a modification visible. Turning the
  warning into a refusal is spec 125's job (gate modes), not this spec's.
- **D4 — jig dogfoods the generated plane; arming stays the owner's call.** jig's
  copy is rendered by `governance.py` and drift-tested, not hand-written, and
  its protected set adds jig's own CI threshold files, starting with
  `scripts/skill_routing.py` (owner, 2026-12-21). Branch protection is a
  server-side setting no slice here changes.

**Non-goals.** Arming branch protection on jig. In-process hook enforcement
(rejected in ADR-0051 Option C; the deferred "hard `PreToolUse` gate protecting
`docs/decisions/**`" entry in `docs/refinement-todo.md` is untouched — see
ADR-0082). Binding review evidence to a commit (spec 149). Off / enforce gate
modes (spec 125). The review-rules file itself (spec 127, which reuses
148-03's read path). An approval-aware required check (ADR-0082 Option G),
unless 148-02's G6 probe fails and the owner picks a narrowed one. A
base-side `pull_request_target` report (ADR-0082 Option H). Protecting the
project's verify skill: that waits until a consumer scores work with it
(owner, 2026-12-21; ADR-0082 point 2). Protecting the gate code under
`.claude/skills/**` in in-repo mode: the governance doc names plugin mode as
the fix instead (148-02 AC8; ADR-0082 open questions, resolved 2026-12-21). A
job for non-GitHub forges.

## Assumptions

<!-- Spec 064-02 / ADR-0020 — grounding-by-probe (risk-gated). -->

- **Probed 2026-11-21 (jig `deb5eca`):** the Overview's file and line citations;
  `_write_governance_plane` overwrites its three files and is host-agnostic,
  called on both the with-machinery and plugin-only paths
  (`skills/scaffold-init/scaffold.py:3241-3244`, `:3555-3577`, `:4075-4079`);
  `render_codeowners` already takes `owner` (`governance.py:140`) but the CLI has
  no flag for it (`governance.py:468`); host packages carry copies of
  `governance.py` and `review_config.py` under `hosts/{claude,codex,copilot}/`;
  spec 103's base-resolution rule lives in `hooks/scripts/lib/git_freshness.py:117`
  (`resolve_target`), and hook libs may import `_common`
  (`hooks/scripts/lib/entry_gate.py`).
- **GitHub behaviour, probed in 148-02's DoR** (G1 and G3–G5 went with
  ADR-0082 Option H). GitHub's docs, reachable on 2026-12-22, state G2 with
  its file order, G9 for a push, and the merge-commit checkout (148-02 DoR
  cites them):
  - **G0** — for `pull_request`, GitHub runs the workflow file as it is in the
    PR (its merge commit). Overview point 1 rests on this, and so does the
    upgrade path: the PR that brings the reporting job runs it, so a
    `jig-governance` check an adopter already requires passes on that PR.
  - **G2** — GitHub reads `CODEOWNERS` from the PR's base branch, the first of
    `.github/CODEOWNERS`, `CODEOWNERS` and `docs/CODEOWNERS` it finds.
    Load-bearing since D2: Code Owner review is the merge control.
  - **G6** — GitHub requests Code Owner review for a PR that renames or deletes
    a file out of an owned path (it matches the old path): once armed, the
    only merge control on it. If not, 148-02 stops at its DoR and the owner
    chooses between a narrowed ADR-0082 Option G and accepting the hole
    (ADR-0082 G6).
  - **G7** — `::warning::` lines from a job holding only `contents: read` show
    as annotations on the PR's check.
  - **G8** — GitHub requests review from the owners in the base `CODEOWNERS`
    on any PR that touches an owned path, in its first commit, a later push or
    a base change (once it is out of draft), whether or not "Require review
    from Code Owners" is on, and never requests the PR's own author. D2's case
    for keeping `on: pull_request` rests on it. Also unverified: whether the
    author can remove that request on an unarmed repo, and what persists if
    so.
  - **G9** — on GitHub's defaults a Code Owner approval survives later pushes;
    with "Dismiss stale pull request approvals when new commits are pushed"
    on, a push that changes the diff, or a change of the PR's base, dismisses
    it, and the PR cannot merge until a Code Owner approves again. D2's merge
    control rests on it (if not: ADR-0082 G9; no listed setting covers a base
    change).
  - **G10** — GitHub starts no `pull_request` run for a PR whose head commit
    message carries `[skip ci]`, `[no ci]`, a `skip-checks: true` trailer or a
    like string, and a required check that never reports holds the PR at
    "Expected", even if the author posts a commit status under its name (the
    name 148-02's DoR records, bug 054; the check pinned to GitHub Actions if
    it can be). D2's required check rests on it.
- **Tested, not asserted (148-02):** **I1** — with `edited` in the trigger's
  `types`, the diff base named in full, the changed set NUL-separated under
  `$RUNNER_TEMP` and the matcher run as `python3 -I`, what the report lists
  changes only with the PR's commits, its base (changing it re-runs the job)
  or an edit to the job, under the owned `.github/workflows/**`. Nothing else the
  author pushes, names and tags included, falsifies it, short of a direct push
  to the base branch (which opens no PR); a skip string stops the run, which
  blocks (G10). D2 rests on it. 148-02's AC4 pins the properties, AC9 plants
  a `changed.txt` symlink, a root `re.py`, names git would quote and a tag
  shadowing `origin/<base>`, and verification steps 7, 9 and 10 repeat that,
  a `[skip ci]` head commit and a retarget on a runner.
- **Unverified, jig-specific:** turning on the in-boundary nudge in jig (148-01
  AC3) may be noisy, because jig edits `docs/decisions/**` on most specs. If it
  is, that is a finding about the nudge's wording for every adopter, recorded in
  `docs/inbox.md`, not a reason to keep jig off its own plane.

## Decomposition

SPIDR axes: **Paths** (out-of-band CI vs in-band helper) and **Interfaces**
(scaffold output, a `_common` read seam). Three slices:

- **148-01 (Interfaces):** jig carries the governance plane `scaffold-init`
  writes, rendered by `governance.py`, drift-tested, and widened by jig's CI
  threshold files. No behaviour change for adopters beyond `--owner` and
  `--extra-path` CLI flags.
- **148-02 (Paths — out-of-band):** the scaffolded `jig-governance` check
  keeps `on: pull_request`, re-runs on a base change, counts renames, names
  its diff base in full, runs no code from the PR's tree (bugs 050–053), and
  reports instead of blocking, with an arming checklist that still requires
  it, green on content (bug 049), and dismisses stale approvals.
  `scaffold.json` joins `PROTECTED_PATHS`. Re-renders jig's copy, so it
  depends on 148-01.
- **148-03 (Paths — in-band):** `review.py` reads `review.*` config from the
  base ref and warns when the branch modifies it or the rubric a pass applies,
  through a shared `_common` seam spec 127 reuses. Independent of 148-01/02.

**Anti-horizontal-phasing.** 148-01 alone puts jig's own PRs under the same
signal adopters get. 148-02 alone puts a rename out of a protected path in an
adopter's report, and lets a repo armed as documented merge an
owner-approved protected-path change whose author is not the sole Code Owner
(bug 049). 148-03 alone keeps a branch's `review` block edit off its own
review and flags a rubric the branch added or changed. None is an
internal-only layer.

## Slices

- [148-01 — dogfood-governance-plane](slice-01-dogfood-governance-plane.md) — jig's own `CODEOWNERS`, `jig-governance.yml`, `docs/governance.md` and `protected_paths` (plus its CI threshold files), rendered by `governance.py` and drift-tested.
- [148-02 — base-judged-governance-check](slice-02-base-judged-governance-check.md) — `on: pull_request` informational job, re-run on a base change (`edited`), rename-aware (`--no-renames`), diff base named in full, least-privilege, isolated from the PR's tree (bugs 050–053), statically pinned; arming checklist keeps it required, green on content (bug 049); `scaffold.json` and all three `CODEOWNERS` locations protected; embedded-matcher parity test.
- [148-03 — review-config-from-base](slice-03-review-config-from-base.md) — `review.*` config read from the base ref through a shared `_common` seam, with a warning when the branch modifies it or the rubric a pass applies.
