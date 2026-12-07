---
status: DONE
tier: standard
severity: medium
claimed_by: claude/craft-richer-skill-fixes
regression_test: skills/independent-review/test_review.py::Bug045CraftPassRicherSkillTests
main_repro_checked_at: 2026-12-07
main_repro_ref: origin/main@128b5c7e
main_repro_result: reproduces
red_confirmed_at: 2026-12-07
green_confirmed_at: 2026-12-07
fix_class: structural_fix
security_surface: false
escalated_to:
closure_schema: 1
---

# Bug 045: craft-pass-drops-richer-skill

Reported: observed 2026-12-04 in a downstream project on jig 2.18.0, whose
craft passes for several slices were run by an orchestrator session. The user
has a richer `pr-review` skill installed at user scope (`~/.claude/skills/`).

## Symptom

The user expected every craft pass to apply their user-scope `pr-review` skill.
One slice's craft prompt said "Apply the craft concerns from jig's bundled
`pr-review` SKILL.md baseline", although the orchestrator had passed
`--richer-skill pr-review`. Nothing on stdout or stderr said the pick was
dropped. On the next slice, `review.py candidates pr_review` printed four
"high-confidence" candidates, none of them a PR reviewer: jig's own
`independent-review` and three servo skills. The user's `pr-review` was there,
but only as one name among 122 in `[speculative]`, which the orchestrator
never saw because it cut the output to 30 lines.

## Repro

A hermetic script (fake `HOME` and project in a temp dir; the real `~/.claude`
is never read) installs:

- a user-scope `pr-review` skill, described as "Multi-perspective code review
  for GitHub pull requests. Also use it when the user asks about their PR
  review inbox …";
- plugin-cache skills whose descriptions mention code review only to *exclude*
  it (`Do NOT fire on: "review my PR" / "code review" — out of scope`) or by
  substring accident (`"review this prompt before I let it run"`);
- a jig skill under `~/.claude/plugins/.trash/<id>/jig~g4/skills/`.

It then runs:

```
review.py pr-review --richer-skill pr-review --non-interactive <spec> 099-01 a.py
  → rc=0, prompt = "bundled `pr-review` SKILL.md baseline", stderr empty
review.py candidates pr_review <spec> 099-01 --pass craft
  → [high-confidence] independent-review, servo:agent-loop, servo:autonomy-readiness
    [speculative] pr-review, …
review.py pr-review --richer-skill pr-review …   (after candidates)
review.py record-review … --pass craft --non-interactive
  → substrate: non-interactive, and the sidecar (pick + applied path) is left behind
```

## Evidence

- The downstream session's transcript shows the sequence. The orchestrator read
  an earlier slice's craft record (`prompt_source: review.py pr-review
  --richer-skill pr-review`, `substrate: non-interactive`), and 6 seconds later
  built the next craft prompt with `--richer-skill pr-review --non-interactive`
  and no `candidates` step. That earlier record's sidecar shows the richer skill
  *was* applied (`pick: pr-review`, `applied_path: …/pr-review/SKILL.md`). Only
  the record said otherwise.
- `_validate_pick_against_sidecar` returns `None` with no sidecar (`review.py`
  ~L785-790), and the builder silently takes the baseline branch.
- The AC6 fail-fast in `_run_pass_with_selection` is skipped whenever
  `--non-interactive` is set (`review.py` ~L2493), even with a named pick that
  can only be validated against a sidecar.
- `_substrate_lines` returns `non-interactive` (~L866) *before* it looks at the
  sidecar (~L869), so observable evidence of a shown-and-picked selection is
  overwritten by a caller declaration, and the sidecar is never consumed.
- `_classify_for_category` (`skill_discovery.py` ~L227-237) uses bare substring
  tests over the whole description: negated mentions count as triggers;
  `"review this pr"` matches "review this **pr**ompt"; and one incidental
  marker anywhere (`"inbox"` in "PR review inbox") demotes a description whose
  first sentence is "Multi-perspective code review for GitHub pull requests".
- `is_jig_baseline_path` (~L127) needs an exact `jig` path segment, so jig
  skills under Claude Code's `jig~g4` / `jig~g2` plugin directories (including
  `.trash`) are offered back as candidates. `_default_claude_admin_roots` globs
  `.trash` too.
- `_format_candidates` prints full multi-line descriptions, then one speculative
  name per line (126 lines in the field case), so any `head` hides the
  speculative tail.

## Hypotheses

- [ ] H1: `--richer-skill pr-review` collides with jig's bundled `pr-review`
  and resolves to it. Falsify by checking how the pick is resolved. It is
  looked up in the sidecar and takes the shown candidate's stored path, never
  a name. The sidecars from the field case point at the user-scope path.
  Falsified.
- [ ] H2: `candidates` doesn't scan user-scope skills. Falsify with
  `scope_roots`: it includes `~/.claude/skills`, and the field sidecar lists
  the user's skill. Falsified.
- [ ] H3: the read-only reviewer can't apply a richer skill handed over by path.
  Falsify via the field transcripts: three reviewer subagents Read the user's
  SKILL.md when its path was in the prompt (one also read 17 reference files).
  Falsified.
- [x] H4 (leading): the selection channel loses the pick silently. With
  `--non-interactive` a named pick bypasses the fail-fast and is dropped with
  no notice. `record-review --non-interactive` stamps records that hide a real
  selection, so they read as a template for skipping `candidates`. And
  `candidates` itself misranks: false-positive tiering, leaked jig copies, and
  output that invites truncation. Confirm with the hermetic repro above.

## Root cause

The candidate channel (spec 096-03/05, ADR-0040 D3) has four defects that
compound:

1. **Silent pick drop.** A named `--richer-skill` that cannot be validated
   (no sidecar, off-list, vanished or baseline path) degrades to the baseline
   with no notice. The fail-fast does not cover `--non-interactive` plus a named
   pick, a combination that can never validate without a sidecar. ADR-0040 says
   an off-list pick is rejected "recording the rejection". Nothing was recorded.
2. **Declaration beats observation in `substrate:`.** `_substrate_lines`
   honours `--non-interactive` before the sidecar, so a shown-and-picked
   selection is recorded as `non-interactive`, and the sidecar survives. ADR-0040
   calls `substrate:` "derived … from observable state", with `non-interactive`
   as the one caller declaration for when *nothing* was shown.
3. **Tiering is lexically naive.** Matching is substring-over-whole-description:
   no word boundaries, no negation handling, and markers are not scoped to the
   sentence that holds the trigger.
4. **Discovery leaks jig's own skills and buries the useful entries.** Baseline
   exclusion misses `jig~<suffix>` plugin directories and scans `.trash`. The
   print format pushes the speculative tail past any truncation.

These are all the causes: the field sequence used every path the repro
exercises, and the code paths above are the only writers of the prompt's
richer-skill paragraph (`build_pr_review_prompt` / `build_arch_review_prompt`
/ `build_code_health_review_prompt` all route through `_resolve_richer_for_pass`,
enumerated by `grep -n "_resolve_richer_for_pass(" skills/independent-review/review.py`).

## Repository closure inventory

**Equivalent / convergent logic searched:** `grep -rn` over `skills/` for
`_resolve_richer_for_pass`, `_validate_pick_against_sidecar`, `non_interactive`,
`enumerate_candidates`, `_classify_for_category`, `is_jig_baseline_path`,
`_default_claude_admin_roots`, `_format_candidates`, `substrate_anomaly`, and
`shown_candidates`. Also `review_config.configured_skill` (config resolution,
which uses `resolve_skill_path_any_host` without baseline exclusion, by
design) and the generated host copies under `hosts/copilot/.github/skills/`.

**Relevant history inspected:** `git log --oneline -- skills/_common/skill_discovery.py`
and `git log -S'_substrate_lines' -- skills/independent-review/review.py` each
return a single squash commit, `86632257` (spec 096, PR #194). It covers
096-02 (baseline exclusion; the `plugins/`-anchored `jig` test was added after
a false positive), 096-03 (candidates, tiering, fail-fast) and 096-05
(substrate). No later commit touched these paths. The original tiering
was recall-oriented on purpose. ADR-0040 D3: precision governs the anomaly
only, never the pick. So this fix keeps the full printed set and changes only
classification and layout.

**Affected call sites:** `_run_pass_with_selection` (pr-review / arch-review /
code-health passes); `_resolve_richer_for_pass` (three prompt builders);
`_substrate_lines` (called by `record_review`); `enumerate_candidates` (only
`run_candidates`); `is_jig_baseline_path` (callers: `enumerate_candidates`,
`resolve_skill_path(exclude_jig_baselines=True)`, `_validate_pick_against_sidecar`); `parse_skill_frontmatter` (only `enumerate_candidates`, found with `grep -rn parse_skill_frontmatter skills scripts`); `_format_candidates` (only `run_candidates`);
`substrate_anomaly` consumers (`check-reviews` advisory, `workflow.py`
status-board audit). The `hosts/copilot` copies are regenerated by
`scripts/build_host_packages.py`.

**Reuse decision:** reuse every existing seam. Validation moves into one
function, `_check_pick`, which returns the applied path or the reason it was
rejected. `_validate_pick_against_sidecar` (and so `_resolve_richer_for_pass`)
returns its path, and the warning prints its reason, so the two cannot drift.
The refusal goes beside the existing fail-fast. The substrate order is changed
in place. Tiering stays in `_classify_for_category`. Exclusion stays in
`is_jig_baseline_path`. No new module.

## Fix class

structural_fix

## Fix

All of it stays inside ADR-0040 D3: the full recall set is still printed and
recorded in the sidecar, either tier is still pickable, and precision still
governs the anomaly only.

1. **Pick drop is loud** (`review.py` `_run_pass_with_selection`). A named
   `--richer-skill` with `--non-interactive`, no config and no sidecar exits 2.
   The message names `candidates` and the config key, and says that without a
   shown list `--non-interactive` takes `--richer-skill none`. Any other named
   pick that resolves to the baseline prints `warning: --richer-skill '<name>'
   was not applied (<reason>)` on stderr. The reason comes from `_check_pick`,
   the same function that decides the pick. The prompt still builds, so a bad
   pick never blocks review (ADR-0040 D3/AC4). The fail-fast message now puts
   `candidates` first and offers `--non-interactive` with `none` for CI. The
   `--non-interactive` help says the same. (A named pick with
   `--non-interactive` *and* a sidecar is still accepted and validated: the
   sidecar decides `substrate:`, so the declaration does no harm there.)
2. **Observation beats declaration** (`_substrate_lines`). The sidecar is
   consumed and stamped `shown` *before* `--non-interactive` is considered.
   `non-interactive` now means "declared, and nothing was shown", which is what
   ADR-0040's table says it means. A named pick that did not validate is
   recorded as `applied_skill: none` plus `rejected_pick: <name>`, so the
   record no longer says a rejected skill was applied. That is ADR-0040 D3's
   "recording the rejection", made durable.
3. **Tiering** (`skill_discovery._classify_for_category`).
   - *Segmentation* (`_segments`). Lines are joined into logical lines, so a
     hard-wrapped description reads as prose: a new logical line starts only
     at a bullet or after a blank line, and a line after a `…:` header joins
     it. A literal (`|`) description now keeps its blank lines
     (`parse_skill_frontmatter`, whose only caller is `enumerate_candidates`),
     so prose after a blank line does not join the last bullet. Bullet
     markers, numbered ones included, are stripped before the sentence split,
     and the split skips `e.g.`, `i.e.` and `vs.`. `;` is not a sentence
     boundary.
   - *Negation* (`_affirmative_segments`), narrow on purpose. A *forward* cue
     (a negated use verb from an explicit list: "do not use", "don't fire",
     "never invoke"; "not (meant) for"; "is not a") voids its sentence from
     the cue on, so "Code review for diffs, not for docs" keeps its trigger. A
     *whole-clause* cue ("out of scope", "not in scope", "separate workflow")
     voids only its `;`-clause, so "Code review for PRs; style nits are out of
     scope" keeps its trigger. That is a deliberate trade: a `;`-list that
     ends in such a cue keeps its earlier items (see Known limits). A `…:`
     header negated by either kind of cue voids the bullets under it.
   - *Triggers* match on word boundaries, with common suffixes allowed.
     `design document`, `design documentation` and `review changeset` were
     added to win back forms the old substring test caught.
   - *Markers.* An incidental marker in the headline demotes the skill.
     Elsewhere it voids its own sentence, and demotes the skill only when the
     headline names no trigger.
4. **Exclusion** (`is_jig_baseline_path`, `_default_claude_admin_roots`).
   `jig~<suffix>` plugin directories count as jig, and roots under
   `plugins/.trash/` are skipped.
5. **Output** (`_format_candidates`). A summary line with both counts comes
   first. High-confidence descriptions are collapsed onto one line, and the
   speculative names share one line. The closing instruction allows a clearly
   best speculative pick.
6. **Docs** (`spec-workflow/SKILL.md` craft-pass guidance and recipe). Read
   the whole `candidates` output, never `| head` it; a speculative pick is
   fine when it is clearly best; act on a `warning:`; `--non-interactive` is
   CI-only; never copy flags from an earlier verdict record.

## Call-site closure

**Disposition per affected site:**

- `_run_pass_with_selection` — **changed** (refusal, warning, message);
  covered by `Bug045CraftPassRicherSkillTests` and the existing
  `CandidateChannelTests` (AC3–AC7 still green).
- `parse_skill_frontmatter` — **changed** (a `|` block keeps blank lines).
  Its only caller is `enumerate_candidates`; the existing parser tests still
  pass, and `test_prose_after_a_blank_line_does_not_join_the_last_bullet`
  covers the change.
- `_resolve_richer_for_pass` / `_validate_pick_against_sidecar` — **changed
  inside, same contract**. The validator now returns `_check_pick`'s path,
  checking the same things in the same order. The three prompt builders that
  call the resolver are unchanged. Each rejection reason is covered:
  `test_unvalidated_named_pick_warns_on_stderr`,
  `test_vanished_pick_warns_with_its_reason`,
  `test_baseline_pick_warns_with_its_reason`. (The "no `candidates` list"
  reason is reachable only through a malformed sidecar or a race, since the
  refusal and the fail-fast run first.) Both `--non-interactive` branches
  that are *not* refused are covered:
  `test_named_pick_with_non_interactive_and_a_sidecar_is_validated` and
  `test_named_pick_with_non_interactive_and_config_is_not_refused`.
- `_substrate_lines` — **changed** (branch order; `rejected_pick`). Covered by
  `test_non_interactive_record_with_picked_sidecar_records_shown`,
  `test_rejected_pick_is_recorded_as_rejected` and
  `test_applied_pick_has_no_rejected_line`; the existing
  `SubstrateRecordAndConsumerTests` still pass (`non-interactive` with no
  sidecar is unchanged). Bug 046 changes the same function's `shown` and
  `config` branches; see its closure.
- `enumerate_candidates` / `_classify_for_category` — **changed**. Covered by
  `Bug045TieringTest` (unit) and the CLI tiering tests. The existing 096-03
  spike regressions (`morning-github` speculative, `review-pr-deep`
  high-confidence) still pass.
- `is_jig_baseline_path` — **changed**. Its other callers
  (`resolve_skill_path(exclude_jig_baselines=True)` and
  `_validate_pick_against_sidecar`) gain the same `jig~` coverage, which is
  intended. A `jigsaw`-style name is still not a baseline
  (`Bug045PluginExclusionTest`).
- `_default_claude_admin_roots` — **changed** (`.trash` skipped). It also feeds
  `resolve_skill_path` for config resolution (`review_config`), and that is
  intended: a trashed plugin is not installed.
- `_format_candidates` — **changed**. The one existing assertion on the old
  `- <name>` speculative bullet (`test_speculative_printed_as_names_only`) was
  updated to the new one-line layout; its invariant (names only, no
  description) is kept.
- `substrate_anomaly` and its consumers — **left alone** by this bug (bug
  046 fixes its `plugin:skill` name split). The anomaly gets more precise
  because the high-confidence tier no longer holds negated or substring
  matches. A rejected high-confidence pick now reads as declined
  (`applied_skill: none`), which is what happened.
- `hosts/*` generated copies — **regenerated** by
  `scripts/build_host_packages.py`. `--check` reports in sync.

## Known limits

Tiering stays lexical by design (ADR-0039/0040: precision governs tiering and
the anomaly, never the pick, and a demoted skill can still be picked). Cases
it still gets wrong include:

- a forward cue before a trigger in one sentence, `;` included ("Not for
  docs; code review only." reads as negated);
- a `;`-list that ends in a whole-clause cue keeps its earlier items
  (`"code review"; "review my PR" — out of scope.` reads as high-confidence),
  the price of clause scoping;
- an incidental marker in a headline that also names the category ("Code
  review that summarizes findings by severity." is speculative);
- a real reviewer whose headline names no trigger but whose description
  mentions a marker ("Reviewer for GitHub PRs. Runs a code review and
  summarizes findings." is speculative);
- prose that follows a bullet list with no blank line between them joins the
  last bullet, and is dropped with it under a negated header;
- un-bulleted lines after a negated `…:` header join it until a blank line or
  a sentence end, so following prose with neither is voided too ("Do NOT
  fire on:" / `"lint this"` / "Code review for PRs." on three lines, or a
  second "Fire on:" header on the next line, is speculative);
- an un-bulleted item that ends a sentence under a negated header leaves the
  header's sentence no longer ending in `:`, so the bullets after it are not
  voided (`Do NOT fire on:` / `chatter.` / `- "code review"` is
  high-confidence);
- trigger forms outside the list and its suffixes.

The CLI tests fake `HOME`, but enumeration still scans the Codex admin default
`/etc/codex/skills`, which no CLI flag overrides. This predates the bug. The
CLI tests that assert exact counts or lists (the candidates summary line and
`Bug046ReviewRecordSkillInventoryTests`) therefore skip when that directory
has any entry or cannot be read; the others run everywhere.

## Note for the owner

`rejected_pick` is a new record field, and the `--non-interactive` refusal is
a new exit path. Both extend ADR-0040 D3 and spec 096-03/05 without changing
any rule they state. Whether to amend those closed texts is the owner's call
(spec 102). This record does not amend them.

## Already tried

## Regression test

`skills/independent-review/test_review.py::Bug045CraftPassRicherSkillTests`
(CLI, fake `HOME`: refusal, warning and each of its reasons, a clean CI
path, fail-fast wording, substrate order, the recorded rejection, tiering of a
user reviewer, negated/substring mentions, `jig~`/`.trash` exclusion, compact
output that survives `head -n 12`). The unit-level
companions are `skills/_common/test_skill_discovery.py::Bug045TieringTest` and
`::Bug045PluginExclusionTest`.

## Proof

Red was witnessed by `bug.py transition 045 FIXING` (2026-12-07). The repro
script, re-run after the fix:

```
A. pr-review --richer-skill pr-review --non-interactive (no candidates)
   → rc=2, "--richer-skill 'pr-review' cannot be applied … Run `review.py
     candidates …` first, or set `review.pr_review_skill` in scaffold.json.
     Without a shown list, --non-interactive (CI, no orchestrator) takes
     `--richer-skill none`."
B. candidates → "1 high-confidence, 42 speculative" (10 lines in all);
   [high-confidence] pr-review; servo:* speculative; jig~g4 copy absent
C. pick + record-review --non-interactive → substrate: shown,
   applied_skill: pr-review, shown_candidates: [pr-review:high-confidence];
   no leftover sidecar
```

Against the reporting machine's real skill set (read-only enumeration, 109
skills once `.trash` is skipped), re-run after the review fixes: `pr_review`
high-confidence = the user's `pr-review` only, `arch_review` = the user's
`arch-review` only, `code_health` = none, and no jig copies.

## Learning

Recorded in `docs/memory/learnings.md` under "Bugs 045 and 046: a record that hides an observation becomes the template for the next mistake".

## Main recheck

- 2026-12-07 - `origin/main@128b5c7e` -> reproduces: hermetic repro (fake HOME): pr-review --richer-skill pr-review --non-interactive with no sidecar exits 0 with the baseline prompt and empty stderr; candidates tiers the user-scope pr-review speculative and three negated/substring matches high-confidence; record-review --non-interactive stamps non-interactive over a picked sidecar and leaves it behind
