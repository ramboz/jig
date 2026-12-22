---
status: Proposed
dependencies: [adr-0014, adr-0016, adr-0051, adr-0055, adr-0082]
last_verified: 2026-11-21
frame_review: true
---

# ADR-0072: Review rules are structured, diff-triggered, and read-only to the reviewer

## Status

Proposed (2026-11-21)

## Context

[R-002](../research/R-002-claude-code-verification-assessment.md) reads the
Claude Code team's verification post against jig. Four of its mechanisms are
about turning past misses into checks a reviewer actually runs:

- **Diff-triggered checklist (R-002 item 7).** Each item has "a trigger that can
  be read from a diff, a check, and the incidents or PRs behind it". Only the
  matching items run, "usually 3 to 10–so nobody has to memorize past outages."
- **Per-area review guidance (item 8).** A `REVIEW.md` tells the one reviewer
  what to watch, and Code Review reads it from the base branch (item 9).
- **Misses become rules (item 13).** Candidate patterns must occur in at least
  two PRs and be identifiable from a diff; three agents try to disprove each
  one; a human approves it in a PR. Replaying bug finders against an incident
  PR separates detectable bugs from undetectable ones. (ADR-0071 turns
  detectability into a person's call per recall case; §6 says how this ADR's
  probe differs from it.)
- **Prune on a routine (item 15).** "Test suites, verification steps and .md
  files only grow if you let them."

**What jig has today.** Every closed bug leaves a lesson: `bug.py transition
<id> DONE` refuses unless `docs/memory/learnings.md` mentions the bug
(`skills/bug-fix/bug.py:1035-1040`; the check is a substring match in
`_learning_recorded`, `bug.py:726-736`). `learnings.md` is now 1,590 lines and
79 `##` entries, 27 of them headed `Bug NNN` or `Bugs NNN` (probed 2026-12-21).
None of it reaches a reviewer. `review.py` mentions memory in two places only:
the prohibition "Do not write to `docs/memory/`" (`skills/independent-review/review.py:151`)
and a pointer to a refinement-todo entry inside the craft output format
(`review.py:940-945`). The entries are prose for people: they carry no trigger,
so there is no cheap way to pick the three that matter for a given diff, and
loading the whole file into every review would break the context-cost model of
[spec 055](../specs/055-context-cost-discipline/spec.md).

Which review passes run is decided by author-set slice flags
(`required_passes`, `skills/_common/review_evidence.py:265-314`, reading
`arch_review:` / `code_health_review:` / `design_review:` through
`_review_flag`, `review_evidence.py:608`). Nothing in the diff itself selects
a check. Compliance and craft always run for a slice
(`review_evidence.py:301-302`). Compliance walks the slice's acceptance
criteria one by one; craft looks at the change as a whole. On the bug path
the always-run passes are `bug-review` and `craft` (`review_evidence.py:335-339`), and only `bug-review`
has a `review.py` builder — bug craft runs the `pr-review` skill directly
(`skills/bug-fix/SKILL.md:343-348`).

**What jig's bug history holds (probed 2026-12-21).** Of 49 bug records, 42
are `DONE`. Each was sorted by what a diff could show of its defect, from its
`## Root cause` and `## Fix` sections and its lesson in `learnings.md`. Those
sections name the file and often quote the line, so the sort did not need the
introducing commit, which only about fifteen records name
([ADR-0071](adr-0071-reviewer-recall-eval.md):62-70). That gap limits the eval
and how §6 splits recurrences (sweep miss, shown and missed, not shown), not
trigger writing.

- **Line-visible (7):** the change added a line a regex can pick out inside a
  path. Bugs 005, 015, 017, 024, 027, 039, 042. Example: 039 and 042 both
  added a gate on `new_status == "<state>"` alone.
- **Path-only (27):** the defect sits in a known file or function, but it is
  an omission or a value read from the wrong source, so no added line marks
  it. Bugs 004, 006, 007, 010, 011, 012, 013, 018, 019, 020, 021, 022, 023,
  025, 026, 028, 031, 032, 033, 034, 036, 037, 038, 040, 041, 045, 046.
- **Not visible in a diff (8):** the cause is outside the repo or outside any
  one change: a host or ecosystem contract, a stale worktree, a claim readers
  inferred across several surfaces. Bugs 001, 002, 003, 009, 014, 030, 035,
  047.

The 27 `Bug NNN` lesson headings cover 28 of these bugs and split 3 / 19 / 6
the same way. The sort is one reader's judgment; the ids are listed so it can
be re-checked.

Recurrences, where two or more bugs share one check (both records read):

- **039 → 042, line-visible:** a transition gate keyed on the target state
  guards one door. The two are in different directories, `skills/bug-fix/bug.py`
  and `skills/spec-workflow/workflow.py`. 042's record names 039
  (`docs/bugs/042-frame-critique-gate-skipped-past-ready-for-review.md:99`).
- **018 → 022 → 023, path-only:** `migrate.copy_machinery` takes a
  project-scoped value (mode spellings, docs root, host renderer) from the
  invocation or a default instead of the project. 023 calls itself "the
  second recurrence in the same function" and says the learning written for
  018 "did not stop the next instance a few lines away"
  (`docs/bugs/023-copy-machinery-advisory-host-from-invocation.md:535-541`).
- **028 → 046, path-only:** jig's own `.gitignore` ignores per-checkout state
  that `scaffold-init`'s `_GITIGNORE_RUNTIME_PATTERNS` does not emit
  (`docs/bugs/046-review-record-leaks-skill-inventory.md:57-62`; lesson at
  `learnings.md:1081`). 046 does not name 028; reading both shows it.
- **014 with slices 045-04 and 078-02, not visible:** a shipped surface claims
  more than it covers (`docs/bugs/014-slice-claim-covers-only-in-progress.md:166`).

Same-file clusters are mostly different defects: 003 → 010 in `tdd.py`'s
`_build_command`, 031 → 037 in orient's `--fetch` path, 045 and 046 in
`review.py`'s `_substrate_lines`, 034 → 036 in `scaffold.py`'s Copilot paths, and
014, 031, 037, 038 and 042 across `workflow.py`. A rule carries one check, so
a file cluster is a recurrence only where the check repeats.

**In the three diff-visible recurrences, no later defect arrived in a diff
reviewed after its class was known.** Each was already in the code, or came
in with the first fix:

- 042's gate landed in slice 064-03 on 2026-06-08 (`042-…:152-156`), four
  months before 039 was diagnosed (`039-…:7`).
- 022's defaulted `docs_root` predates 018's fix: spec 084 added it
  (`022-…:116-120`). 023's defect came in with 018's own part-two fix, PR #150
  (`023-…:201-206`). All three were diagnosed on 2026-07-30, so no rule could
  have existed first.
- 046's `.candidates/` ignore line came from slice 096-03, whose craft review
  is dated 2026-07-29 (`docs/specs/096-richer-skill-discovery/reviews/slice-03-craft.md:6`),
  three days before 028 was diagnosed (`028-…:7`).

So a check that reads only later diffs would have caught none of the three.
The step that missed 042 was the search at the first fix. 039's closure
inventory searched for its own instance, `new_status == "FIXING"`
(`039-…:96-97`), not the class. This history is evidence for sweeping today's
code once when a rule is added (§6). It is evidence against injection as the
main payoff: 0 of 3 recurrences took that path. It also does not show that a
trigger selects the class. Globs fitted to the incidents' files select those
incidents by construction, so §2 writes globs for the class instead.

**Constraints this decision must keep.**

- **The reviewer is read-only.** `agents/reviewer.md:4-7` grants only Read,
  Glob and Grep; jig's `CLAUDE.md` says the reviewer "cannot write to memory";
  `review.py`'s `_PROHIBITIONS` (`review.py:144-153`) forbid it. Independence of
  the review is the point of the pattern.
- **The refinement-todo entry "Instrument the review→learnings→clarify loop
  before building it"** (`docs/refinement-todo.md:140-152`) gates a different
  loop: review findings → learnings → a smarter `clarify`. Its trigger is "A
  **spec-level** finding theme recurs across **≥3 distinct specs** AND has no
  existing `learnings.md` entry", and it records "**Count today: 1**". It also
  says "the learnings-*harvest* seam routes through `memory-sync`
  (judgment-gated), **NOT** the read-only reviewer". That trigger has **not**
  fired, and this ADR does not claim it. This decision is owner-directed from
  R-002. It builds the reviewer's *read* path and a harvest that starts from
  bug records the author already writes. It does not build that entry's
  `[spec]`-theme rollup or the clarify grounding pass, and it keeps the entry's
  routing rule: the reviewer never writes.
- **The inbox entry `memory/correction-must-be-read-at-invocation`**
  (`docs/inbox.md:68`, 2026-09-08) asks whether jig's learnings reach the skill
  that needs them, and answers its own design question: "The fix is NOT to
  bloat the hot cache … it is skill-scoped pull at invocation." This decision
  is that pull for one skill, independent review. Recall for other skills stays
  open in that entry.
- **A check the change can edit is broken** (R-002 item 9).
  [ADR-0082](adr-0082-base-anchored-gate-definitions.md) (Proposed) reads gate
  definitions from the base ref. Review rules are gate definitions in that
  sense.
- **No new pass or gate.** [ADR-0055](adr-0055-leanness-lens-folds-into-existing-passes.md)
  folds new lenses into existing passes, and
  [ADR-0056](adr-0056-adversarial-register-quarantine.md) keeps the
  flaw-hunting register inside the review passes.

**Adjacent in-flight work.** Open PR #230 proposes stable ids, MUST/SHOULD
severity and an advisory → enforced promotion state for the rules in
`docs/conventions.md`, rendered into the review passes. Its spec and ADR
numbers are provisional and collide with `main`, so this record cites it by PR
number. Both proposals give rules ids and a two-step lifecycle; they differ in
what the rules are and who may change them (see Recommended Decision §7).

## Decision Options Considered

### Option A: Status quo — prose learnings, flag-selected passes
- **Pros:** No change. `learnings.md` stays a free-form record for people, and
  the →DONE learning gate already guarantees a lesson exists for every bug.
- **Cons:** Lessons never reach the reviewer, so the same class of miss can
  pass review again. Passes are selected by what the author remembered to flag,
  not by what the diff touches. Nothing prunes.

### Option B: Hand the reviewer `learnings.md` (whole, or by keyword search)
- **Pros:** No new artifact; every lesson is reachable.
- **Cons:** 1,590 lines per review is the context cost spec 055 exists to
  avoid. Keyword search over prose is noisy and is not "readable from a diff".
  Many entries are process gotchas that no diff check can catch. A lesson gives
  no single question to answer, so findings stay vague.

### Option C: Per-directory `REVIEW.md` files, read from the base ref (the post's shape)
- **Pros:** Guidance sits next to the code it covers, and code owners own their
  area. If a team also uses Anthropic's Code Review, that tool reads a file of
  the same name.
- **Cons:** The trigger is implicit (the directory), so there is no diff-pattern
  trigger and no provenance field unless jig imposes a schema on a file another
  tool also reads with its own expectations. `scaffold-init` writes only under
  the docs root (`layout.docs_root`, ADR-0033), so it would have to start
  writing into source directories. Selection, base-ref reads, linting and
  pruning all become directory walks. A class that spans directories, like
  039 → 042, needs a copy of the guidance in each.

### Option D: One structured rules file in the memory layer, diff-triggered, written only by `memory-sync` (recommended)
- **Pros:** Per-area scoping comes from path-glob triggers, so one file gives
  the post's per-area effect without scattering files. That fits jig's
  history: 34 of 42 DONE bugs sit in a known path, and only 7 also leave a
  line a regex can match (Context). Each entry carries the
  post's three parts (trigger, check, provenance), so a check always says why it
  is there. The file can be read from the base ref, linted, and pruned in one
  place. Candidates come from bug records, which `bug-fix` already requires; the
  reviewer only reads; promotion goes through `memory-sync` and a human-reviewed
  PR. It rides existing passes (craft, `bug-review`), so no new gate.
- **Cons:** A new file and a format to keep honest. Rules are injected into a
  prompt, so an ignored rule fails silently unless something tests it (§6's
  applied-check probe, and recurrences while a rule is active). A bar of two
  occurrences means a one-off incident never becomes a rule. 8 of 42 DONE bugs
  are not visible in any diff; rules do not reach them. Injection reaches only
  code a later diff adds, and none of Context's three recurrences came that
  way, so a rule pays first through the sweep when it is added (§6).

### Option E: Fold incident rules into `docs/conventions.md` (PR #230's tagged rules)
- **Pros:** One rule home with one id scheme. PR #230 would already render the
  rules into the review passes.
- **Cons:** Conventions are project rules about how to build. They are
  protected behind the spec-gate (ADR-0011), edited only with owner approval,
  and rendered every time. Incident rules are narrow, diff-scoped and
  frequently pruned. Putting them behind the spec-gate makes every new rule a
  conventions edit, and rendering them all every time defeats the trigger.
  PR #230 is also unmerged.

### Option F: Let the reviewer propose or write rules from its own findings
- **Pros:** Rules would be harvested at the moment of the miss.
- **Cons:** It breaks the read-only reviewer invariant and the refinement-todo
  entry's explicit routing ("NOT the read-only reviewer"). A reviewer that
  writes the rules it is later judged by is the feedback path the independent
  review exists to avoid. Rejected.

## Recommended Decision

**Option D.** The bug history in Context shapes five parts of it:

- **Paths carry most rules (§2).** `Paths` is required and `Diff` only
  narrows, because 27 of the 42 bugs are path-only and the 7 line-visible
  ones each sit in a known path too. The regex grammar and the
  both-must-match rule shrink to "a regex narrows a path rule".
- **A new rule is swept over today's code once (§6).** In each of the three
  recurrences the later defect was already in the code, or came in with the
  first fix, so injection alone would have caught none of them.
- **Candidates are written on the later bug (§3).** In both named recurrences
  the second bug's diagnosis recognised the first (042 → 039, 023 → 018). The
  first bug's author cannot know a class will recur.
- **Line-matched rules go first under the cap (§4).** A path rule on a large
  file (`workflow.py` is 6,486 lines) is shown on most changes to it.
- **Pruning reads recurrences, not citation rates (§6).** A working rule and an
  ignored one both go uncited, so "shown but never cited" cannot be a reason
  to remove one.

1. **Home.** Active review rules live in one file, `<memory>/review-rules.md`,
   where `<memory>` is `project_layout.memory_dir` (`docs/memory/` by default).
   The file holds only **active** rules. `scaffold-init` emits it empty, with a
   format header, from `templates/docs/memory/review-rules.md.template`.
2. **Entry contract.** One `## <id>` section per rule. Two of the seed rules
   from Context's recurrences, one line-visible and one path-only:

   ```markdown
   ## gate-keyed-on-target-state

   - **Paths:** `skills/**/*.py`
   - **Diff:** `new_status\s*==`
   - **Check:** Does a transition gate fire on the target state alone, so another edge can enter or skip that state ungated?
   - **Provenance:** bug 039; bug 042; learning "Bug 042: a gate keyed on a target state guards one door, not the room"
   - **Added:** 2026-12-21

   ## scaffold-ignores-runtime-state

   - **Paths:** `.gitignore`
   - **Check:** Does an ignore line cover per-checkout state that scaffolded projects also write, and if so is it in `scaffold.py`'s `_GITIGNORE_RUNTIME_PATTERNS`?
   - **Provenance:** bug 028; bug 046; learning "Bug 028: a list the source repo maintains for itself won't reach generated projects unless the generator emits it"
   - **Added:** 2026-12-21
   ```

   Each seed also gets the `Sweep` and `Probe` lines below when 127-01 runs
   them. The checks do not say "new", so the same question works on the
   sweep's existing lines and on a diff.

   The first matches the line that introduced each defect: `new_status == "FIXING"` in
   `bug.py` (`docs/bugs/039-reviewed-fixing-back-edge-rejected.md:52-54`) and
   `if new_status == "READY_FOR_REVIEW":` in `workflow.py` (`042-…:152-156`).
   The second fires on the change that added the `.candidates/` ignore line
   (`.gitignore:47-51`, spec 096-03), which is where bug 046's scaffold gap
   came from. Swept today, the first lists 20 lines in 4 files: 11 in
   `workflow.py`, 5 in `bug.py`, 2 in `adr.py` and 2 in `test_workflow.py`.
   The second lists one file of 23 entries (probed 2026-12-21).

   - `id`: a kebab-case slug, unique in the file. Slugs, not numbers, so two
     branches adding rules do not collide on a counter.
   - **Trigger**: `Paths` is required: globs in the grammar of
     `governance.path_matches_glob` (`skills/scaffold-init/governance.py:77`).
     A rule that applies anywhere uses `**`. `Diff` is optional: a Python regex
     that must match an added line in a file the globs match. The trigger is
     readable from a diff by construction, because it can only test paths and
     added lines.
   - **Globs name the class, not the incidents' files.** 039 and 042 sat in
     two directories. 042's closure inventory names a third gate site in
     `adr.py` (`042-…:139-141`), and ADR-0023 plans a third `transition`
     (`adr-0023-lifecycle-family-spine.md:151-152`). A list of the incidents'
     files would miss the next one. Where a class glob is wide, a `Diff`
     narrows it. The regex keys on the name both incidents used, so a gate
     written another way needs its own rule.
   - `Check`: one question, at most 200 characters.
   - `Provenance`: at least **two distinct occurrences** (`bug NNN`, `PR #N`,
     `spec NNN-NN`), plus optional `learning "<heading>"` references that point
     the reviewer to the full lesson. Learning references do not count toward
     the two.
   - `Added`: an ISO date.
   - `Sweep`: the result of §6's promotion sweep, as
     `<date> <n> hits, <k> defects`. Required.
   - `Probe` (optional): the result of §6's applied-check probe, as
     `<date> raised <k>/<n>, without rule <b>/<n>, clean flagged <j>/<m>`.

   A lint in `memory.py` enforces this contract. The occurrence bar is part of
   the file contract, so it holds however a rule got there.

   **How a path-only rule differs from Option C.** Both scope a check by where
   the change lands. A rule's trigger is an explicit glob list, so it can name
   one file (`.gitignore`) or a class across directories (`skills/**/*.py`),
   and a `Diff` can narrow it. A rule is one question with its
   incidents and the two-occurrence bar, not guidance for a whole area. All
   rules sit in one memory-layer file that is read from the base, linted and
   pruned in one place, and `scaffold-init` writes nothing into source
   directories. Option C's costs came from the directory-per-file shape, not
   from path scoping. A glob list fitted to the incidents' files would bring
   back Option C's cross-directory cost, which is why globs name the class.
3. **Candidates live where the evidence is.** A bug record's `## Learning`
   section may carry an optional `**Review rule candidate:**` block with the
   same fields (id, Paths, optional Diff, Check) plus `Seen in:` references to
   earlier occurrences. The author writes it when the diagnosis finds an
   earlier bug of the same class, as 042's did for 039 and 023's did for 018.
   The closure inventory's "Relevant history inspected" search is where that
   shows up. Such a block meets the bar at once. When the class matches an
   active rule, the block uses that rule's id, which records a recurrence
   while the rule is active (§6). `bug.py transition <id> DONE` validates the
   block's shape when it is present and refuses a malformed one. It checks
   shape, never quality, like the other teeth gates (ADR-0016). It writes
   nothing to `docs/memory/`. A candidate is never injected into a review.
4. **Selection and injection.** `review.py` reads `review-rules.md` **from the
   base ref** through ADR-0082's `_common` seam (spec 148-03: `resolve_base`,
   `read_at_base`, `modified_on_branch`), so a branch's edit to the rules never
   changes which rules judge it.
   - **Branch edits the file:** the base rules apply, and the prompt says the
     branch edits them, as 148-03 does for review config.
   - **File absent at the base:** no rules apply. A rules file the branch adds
     takes effect after merge. This is 148-03's choice for a `review` block the
     branch adds (its BR-3), not the seam's working-tree fallback for a missing
     file (148-03 AC5). Here the whole file is the definition, so that fallback
     would let the branch judge itself.
   - **No base resolves, or not a git repository:** there is no diff to select
     against, so the prompt says rules are unavailable and why.
   - **Under the seam's deliberate bypass (`JIG_BASE_DEFINITIONS=0`):** the
     working-tree copy is read, as for every base-anchored definition.

   It selects the rules whose trigger matches the diff from the merge base
   with that base: committed and uncommitted tracked changes, plus untracked
   files that are not ignored. It injects at most **10**: rules whose `Diff`
   matched first, then by occurrence count, then id. It names any overflow by
   id. The cap bounds prompt size; it is not a filter. Injection goes into the **craft** prompt for slices and the
   **`bug-review`** prompt for bugs. Those are the `review.py`-built passes that
   run on every slice and every bug. Each injected rule shows its check and its
   provenance, so the reviewer sees why the check is there (R-002 item 6: "When
   a check pulls in a reviewer, it should say why"). A finding raised from a
   rule carries a `[rule:<id>]` tag. Rules change neither the verdict rule
   (ADR-0014 §3: a matched rule is not a blocker by itself) nor which passes
   run (author flags still decide that).
5. **The reviewer only reads.** The reviewer's tools, prohibitions and prompt
   contract are unchanged. The rules file is written only through
   `memory-sync`: by `memory.py` (which owns `docs/memory/`), or by a person
   hand-writing an entry in that routine (§6). The reviewer and `bug.py` never
   write it. The file joins
   `governance.PROTECTED_PATHS` (`governance.py:60-67`) next to
   `docs/conventions.md`, so a promotion or a removal is a PR the file's code
   owner approves. This is the post's "a human approves it in a PR", made real
   once branch protection is armed (ADR-0051).
6. **Promotion and pruning go through `memory-sync`.**
   - `memory.py` lists candidates across bug records with their distinct
     occurrences, and promotes a candidate into an active entry only when it
     meets the two-occurrence bar and lints clean. A candidate whose id is
     already active is listed as a recurrence of that rule, not promoted.
   - **Promotion sweep.** When a rule is added, by promotion or as a seed,
     `memory.py rules-sweep <id>` runs its trigger once over the tracked
     files, counting every line as added. It lists the hits: each matching
     line for a `Diff` rule, each matching file for a path-only one. The
     promoter answers the check against each hit and files each real defect
     as a bug, or fixes it in the same PR. The result goes on the rule's
     `Sweep` line, and `rules-promote` will not write a rule without one. The
     sweep runs once per rule. It is not a standing gate and never runs at
     review. In Context's recurrences it is the step that could have found
     042's gate and 046's ignore line, which sat in the code for months.
     023's defect came in with 018's own fix, which only that fix's review
     could see.
   - **Applied-check probe (jig repo).** Before a rule is promoted in jig, and
     once for each seed rule, the promoter runs the reviewer three times on
     diffs that match the rule's trigger. One diff re-adds the incident's
     defect to the current code; it is reviewed with the rule shown and again
     without it. The third run is a clean edit with the rule shown (for
     `gate-keyed-on-target-state`, the fixed edge-keyed gate at `bug.py:916`).
     The result goes on the rule's `Probe` line. This tests the load-bearing
     assumption that a reviewer acts on a check it is shown, and that it would
     not have raised the defect anyway (Assumptions; kill criterion 1). It
     does not test whether the class's next instance will come in a diff at
     all: the probe makes that diff itself, and in Context none did. Kill
     criterion 5 reads that. The probe runs by hand until spec 126's harness
     can script it, and adopters need not run it. It replaces the post's
     three disproving agents: the structural bar, the probe and human
     approval do the same job without a new adversarial pass (ADR-0055,
     ADR-0056).
     - It is not ADR-0071's detectability call. That call is a person's
       judgment, made when a recall case is confirmed in spec 126-01, of
       whether a reader of the diff could find the defect at all (`detectable`,
       or `cross-slice` / `spec-level` / `latent-environment`). The probe asks
       a narrower question: whether a reviewer who is *shown* a rule's check
       raises it, and whether one who is not shown it does too.
     - It is not ADR-0071's eval either. Rules come from the same bugs as that
       eval's cases. Barring frozen test-set bugs from rule provenance would
       cost a two-bug rule its bar about eight times in nine when both bugs
       are eligible cases, since the planned 1:2 tuning:test split puts two
       thirds of them in the test set (ADR-0071:358-363). With those bugs
       allowed, the eval's rules arm can score a rule only on cases the rule
       does not cite (spec 126-02 AC9). That arm stays a secondary `k/n`
       signal and is no kill criterion here.
   - **Seed rules.** Historic lessons become rules by hand-writing an active
     entry with its occurrences (§2), not by adding candidate blocks to closed
     bug records. Amending a closed record needs owner approval (ADR-0010,
     spec 102). jig's own file starts with the three diff-visible recurrences
     in Context: `gate-keyed-on-target-state` (039, 042),
     `copy-machinery-reads-project-values` (018, 022, 023) and
     `scaffold-ignores-runtime-state` (028, 046). Each is swept and probed
     when it is written.
   - `record-review` stamps each craft and `bug-review` verdict with
     `review_rules:` (the ids shown, `none`, or `unavailable (<reason>)`). Like
     ADR-0083's stance, `none` is a recorded value. When ADR-0083's prompt-time
     capture (spec 149-02) exists, the ids are captured there when the prompt
     is built. This extends the ADR-0014 §2 verdict schema with one optional
     field, the way `substrate:` did.
   - `memory.py` reports, per rule, how often it was shown and cited, its
     sweep and probe results and its recurrences. It lists each citation with
     its record. A citation shows a rule caught something. No citation shows
     nothing: a rule that works and a rule that is ignored both go uncited
     until a diff brings the class back. So the report never proposes removal
     for being quiet. It proposes:
     - **Remove** when none of the rule's globs matches a tracked file, or a
       provenance bug record or learning heading no longer exists.
     - **Revise** when the class recurred in code added while the rule was
       active. A recurrence is a bug diagnosed after the rule's `Added` date
       that carries a candidate with the rule's id (§3). The report reads the
       bug's introducing change (ADR-0071's `introduced_by:`). If that
       change's review or commit predates `Added`, the defect was in the code
       when the rule was swept. The report lists it as a *sweep miss* and
       proposes no revision, because neither the check nor the trigger had a
       chance. Otherwise it says whether that change's review showed the
       rule. *Shown and missed* points at the check; *not shown* points at the
       trigger. With no introducing change on record, it says so.
   - The `memory-sync` session-end routine puts the proposals in front of the
     owner, who keeps, rewords or removes each rule. Removal is a reviewed
     edit, and git history is the audit trail. Nothing is deleted
     automatically.
7. **Coexistence with PR #230.** Conventions (`docs/conventions.md`) are
   protected rules about how the project builds, authored under the spec-gate
   and rendered by kind of artifact. Review rules are narrow, incident-derived,
   selected by the diff, and pruned on a routine. The two files stay separate,
   with separate id namespaces. A review rule that turns out to apply to every
   change of a kind is a candidate convention: it moves to `conventions.md`
   through the spec-gate and is removed from `review-rules.md`. A rule never
   lives in both. If PR #230's per-rule fire counts land in `workflow.py
   gate-stats`, §6's report should feed the same surface rather than add a
   second one.

   **A rule may not contradict a convention; the convention wins.** A lint
   cannot see a conflict, so two people check for one: the promoter in
   `memory-sync`, and the code owner in the PR. A rule that contradicts a
   convention is not promoted, and an active one found to conflict is
   removed. If the incidents show the convention itself is wrong, the fix is
   a conventions change through the spec-gate with owner approval. A rule may
   follow once nothing conflicts. The injected section tells the reviewer the
   same: where a shown rule and `docs/conventions.md` disagree, apply the
   convention and report the conflict as a finding. An earlier draft of this
   ADR used an example that broke this. It flagged `python3 - <<` in hook
   scripts, which `docs/conventions.md:41` prescribes.

**Relationship to existing ADRs.** This ADR supersedes nothing.
- **Extends** ADR-0014 (one optional verdict field; gate rule unchanged) and
  ADR-0016 (an optional block on the bug →DONE edge, shape-checked).
- **Extends** ADR-0051's protected-path list by one entry.
- **Depends on** ADR-0082 for the base-ref read.
- **Uses** ADR-0071's `introduced_by:` field and harness when present (§6),
  and ADR-0083's prompt-time capture when present.
- **Does not use** ADR-0070's `observe` mode. A promoted rule is injected from
  the start (Open questions).
- **Conforms to** ADR-0055 and ADR-0056 (no new pass; checks stay inside
  review passes) and ADR-0011 (promotion is a deliberate act; the real control
  is PR review).
- **Unrelated to** ADR-0022 C5 (servo oracle boundary). It does not reopen it.

## Consequences

**Becomes easier:**
- A lesson from a closed bug can reach the next review of a diff that touches
  the same area, without anyone remembering it and without loading
  `learnings.md`.
- Each check says why it exists, and the reviewer can open the linked learning
  for detail.
- When a rule is added, its class is swept over today's code once. That is
  where the later defects in Context's three recurrences were.
- A rule whose paths are gone, or whose class got through while it was
  active, shows up in the session-end report, so pruning is a routine, not an
  archaeology project. A quiet rule is left alone.

**Becomes harder:**
- One more memory file, with a lint and a template to keep in step.
- Bug authors who want a rule must name the paths where the class can occur,
  plus a regex when the defect leaves a line. Some lessons cannot be expressed
  that way (8 of 42 DONE bugs), and those stay prose in `learnings.md`.
- A path-only rule on a large file is shown on most changes to it, and the
  reviewer has to answer it each time.
- Promoting a rule costs one sweep: someone reads its hits once and acts on
  any real defect. In jig it also costs one probe (three reviewer runs).
- Promotion and removal now need code-owner review once governance is armed.
- Prompt size grows by up to 10 rules on a matching diff. No rule matched means
  no change to the prompt.

## Assumptions

<!-- Spec 064-02 / ADR-0020 §1–§2 — grounding-by-probe (risk-gated). -->

- **Grounded (probed 2026-12-21):** the line references in Context; the
  `learnings.md` counts; the bug-history sort and recurrences, from each
  DONE record's `## Root cause` and `## Fix`; the fact that `scaffold-init` emits any
  `templates/docs/**/*.md.template` (`skills/scaffold-init/scaffold.py:3978-3993`);
  and that `memory.py summary` counts only glossary and learnings headings
  (`skills/memory-sync/memory.py:533-553`), so a new memory file does not
  disturb it.
- **Sibling draft, not built:** spec 148-03 (DRAFT) defines the seam §4 uses.
  `resolve_base` is spec 103's base rule. `read_at_base` returns the text, its
  source (`base` or `working-tree`), the ref, and a fallback reason.
  `modified_on_branch` counts commits, uncommitted edits and untracked files
  against the merge base. If 148-03 changes that contract, §4 follows it.
- **Unverified, load-bearing:** a reviewer applies injected checks, including
  under a richer user-installed craft skill whose rubric "supersedes the
  baseline buckets" (`review.py:1005`, `:1171`), and would not raise the same
  defect without them. §6's applied-check probe tests this with and without
  the rule; kill criterion 1 reads it.
- **Grounded:** jig's history holds classes that clear the two-occurrence
  bar: three diff-visible recurrences in 42 DONE bugs (Context). That is the
  base rate for kill criterion 3.
- **Unverified, and history leans against it:** a class's next instance
  comes in a later diff, where injection can see it. In Context's three
  recurrences none did: each later defect was already in the code, or came
  in with the first fix. Kill criterion 5 ends injection if a year of live use
  shows no such catch. Kill criterion 2 watches the other failure, a shown
  rule that misses.
- **Unverified, new (the promotion sweep, §6):** a person who reads a rule's
  hits once finds the class's live instances. The hit lists are short for
  the seeds: 20 lines for `gate-keyed-on-target-state` with its class glob,
  one 23-entry file for `scaffold-ignores-runtime-state` (§2, probed
  2026-12-21). A path-only rule's hits are whole files, so its read is
  longer. 127-01 runs the three seed sweeps. 127-02's DoR reads them before
  the sweep becomes part of promotion. Afterwards, 127-03 lists each
  recurrence that predates its rule as a sweep miss.
- **Corrections:** the first frame review grouped verifiable recurrences by file
  (for example `workflow.py`: 014, 026, 031, 037, 038, 042). Those are mostly
  different defects, and 026's fix is in `skills/spec-workflow/SKILL.md`, not
  `workflow.py` (`docs/bugs/026-grounding-rule-misses-reconciliation.md:111-114`).
  Only clusters where the check repeats are counted as recurrences. The
  second said each later defect was in the code when the first bug was
  fixed. 023's came in with 018's own fix (`023-…:201-206`), so the sweep
  does not reach it either (§6).
- **Unverified, external:** Anthropic's Code Review reads `REVIEW.md` (R-002
  item 9), but its expected structure is not known here. That is one reason
  jig does not claim the filename.

## Kill criteria

- **Reviewers do not apply shown checks, or do not need them.** Across
  active rules' `Probe` lines (§6), the reviewer raised the rule on fewer
  than half of the diffs that re-add the defect, or flagged clean diffs as
  often as defective ones, or raised the defect as often without the rule as
  with it. Then stop injecting and keep the file as reference only. The
  probe's defective diff is made for the test, so passing this does not show
  that real instances come in diffs; kill criterion 5 reads that.
- **Shown rules miss more than they catch.** Within a year of 127-03 landing,
  recurrences whose introducing review showed the rule (shown and missed,
  §6) outnumber findings raised from rules (`[rule:<id>]` citations). Then
  drop injection. Both counts record events, so a quiet file does not fire
  this. Sweep misses are not counted: the rule did not exist when those
  defects came in.
- No candidate reaches the two-occurrence bar within six months of 127-02
  landing. Then the harvest is dead weight; stop accepting candidate blocks.
  The 42 DONE bugs span about six months (2026-06-29 to 2026-12-08) and hold
  three diff-visible recurrences, so a dead harvest would be a real change.
- Typical slices routinely hit the 10-rule cap. Then triggers are too broad,
  and the trigger grammar needs rethinking before more rules are added.
- **Injection catches nothing the sweep could not.** Twelve months after
  127-03 lands, at least three rules have each been active for six months,
  and no `[rule:<id>]` finding has flagged a line its reviewed change added
  and led to a fix in that change. Then stop injecting. Keep the promotion
  sweep, which reaches the code that exists when a rule is added, and keep
  the file as reference. Silence counts here and not in §6's pruning: one
  quiet rule shows nothing, but a year with no forward catch across several
  rules is the null result for injection itself. The owner reads the
  citations in 127-03's report, which lists each with its record. Whether a
  plain review would have raised the same finding is not in the records;
  kill criterion 1's run without the rule is the check on that.

## Open questions

- Should a matched rule be able to *require* a pass or a person (for example,
  pull in the arch pass)? The post's item 6 implies checks can pull in
  reviewers, and ADR-0070 §4 and spec 125 point here for it. This ADR
  answers it for a check inside an existing pass, with its reason shown;
  requiring an extra pass or a person stays open, and pass selection stays
  flag-driven.
  **Resolved (owner, 2026-12-21):** left open. This ADR does not decide it.
- Should a newly promoted rule start in ADR-0070's `observe` mode (stamped but
  not injected) until its shown rate is known?
  **Resolved (owner, 2026-12-21):** no. A promoted rule is injected from the
  start; the two-occurrence bar is the filter. Nothing here depends on
  `observe`, which ADR-0070's revision makes a project opt-in, not the
  shipped default.
- Besides bug records, should candidates come from reverts or maintainer
  rejections? A review-corpus harvest stays gated by the refinement-todo entry
  above.
- Are the pruning thresholds right (draft: a 90-day window; shown at least 5
  times with 0 citations)?
  **Resolved (owner, 2026-12-21):** superseded. This revision drops the
  shown-versus-cited thresholds. §6 proposes removal only for dead paths or
  dead provenance, and a revision when the class recurs while the rule is
  active.
- For teams that also use Code Review, is an export of matched rules into a
  `REVIEW.md` worth offering?
- A path-only rule on a large file is shown on most changes to it, and class
  globs (§2) widen that further; today a `Diff` is the only narrowing. If
  kill criterion 4 fires, is a narrower trigger worth adding, such as
  matching the enclosing function named in a diff hunk header?
- Is one run of each probe diff enough, or does the probe need repeat runs
  (ADR-0071's open question on repeats)?
- Should `bug-fix`'s closure inventory search for the class, not the
  instance, at the first fix? 039's searched for `new_status == "FIXING"`
  (`039-…:96-97`) and missed 042's gate. That is ADR-0037's surface. This
  ADR's sweep runs only once a class has two occurrences.
