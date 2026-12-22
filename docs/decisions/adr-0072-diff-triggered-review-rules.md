---
status: Proposed
dependencies: [adr-0016, adr-0037, adr-0052, adr-0055]
last_verified: 2026-11-21
frame_review: true
---

# ADR-0072: A bug's first fix searches for the defect's class, not only its own case

## Status

Proposed (2026-11-21)

> **Parked (owner, 2026-12-22).** Not accepted. The fifth frame review
> ([record](reviews/adr-0072-frame-critique.md), needs-changes) found that the class search would have *caught* 0 of jig's 3
> recurrences: 039's author had 042's gate in hand, recorded the premise that
> set it aside (`docs/bugs/039-*:99-103`, `:146-147`), and `bug-review` passed
> it. Today's prompts already ask for sibling sites
> (`skills/bug-fix/SKILL.md:268`, `skills/independent-review/review.py:1108-1109`),
> and 042's record already triages grouped hits (`docs/bugs/042-*:138-148`).
> What this ADR would add is a label and a shape gate, on cost alone. The
> owner parked it: all of spec 127 is `DEFERRED`, and bug-fix is unchanged.
> 127-04's resolution trigger says what re-opens it. The text below is kept
> as the starting point for that revision.

## Context

[R-002](../research/R-002-claude-code-verification-assessment.md) reads the
Claude Code team's verification post against jig. Its items 7, 13 and 15
describe a loop that turns past misses into checks a reviewer runs
(`R-002…:75-78`, `:107-111`, `:114-115`). Each rule has a trigger a diff can
show, one check, and the incidents behind it. Only matching rules reach the
reviewer. A pattern becomes a rule once it occurs in at least two PRs, and the
list is pruned on a routine. Earlier drafts of this ADR built that loop for
jig. jig's own history, below, says the loop would have caught none of its
recurrences. One smaller step would have listed one later bug's site; whether
its author would have seen it is not known.

**What jig has today.** Every closed bug leaves a lesson: `bug.py transition
<id> DONE` refuses unless `docs/memory/learnings.md` mentions the bug
(`skills/bug-fix/bug.py:1035-1040`). No reviewer reads it. Since spec 091
([ADR-0037](adr-0037-bug-fix-repository-closure-evidence.md)), a new standard
or gnarly bug record also needs a `## Repository closure inventory` before
`ROOT_CAUSED → FIXING`: equivalent or convergent logic searched, relevant
history inspected, affected call sites, and a reuse decision
(`bug.py:266-283`). The gate checks that each answer is there and is not a
bare "none found" (`bug.py:678-704`). `bug-review` judges whether the search
was real (`skills/independent-review/review.py:1099-1111`). The prompts ask
whether an implementation of the same contract already exists, which is a
reuse question (`skills/bug-fix/SKILL.md:260-264`). None asks where else the
defect itself might live.

**What jig's history holds (probed 2026-12-22).** By one reader's sort of
jig's 42 `DONE` bugs, three recurrences have two or more bugs sharing one
check (both records read). For each: what did the first fix search, and could
a search at that point have found the later bug?

- **039 → 042.** A transition gate keyed on the target state guards one door.
  042's record names 039
  (`docs/bugs/042-frame-critique-gate-skipped-past-ready-for-review.md:98-99`).
  039's root cause states that class
  (`docs/bugs/039-reviewed-fixing-back-edge-rejected.md:77-82`). Its inventory
  searched the gate by the instance's own literal, `new_status == "FIXING"`,
  and the stale-verdict half more widely (`back-edge`, `reviewed_at`)
  (`039-…:96-98`). 042's gate, `if new_status == "READY_FOR_REVIEW":` in
  `workflow.py`, had been there since 2026-06-08 (`042-…:150-156`). On
  `origin/main@5cdfe032`, the ref 039 was rechecked against,
  `git grep -nE 'new_status\s*==' -- skills/` lists 20 lines in 4 files, and
  `workflow.py:937` is 042's gate. 042 was diagnosed on 2026-11-20, seven
  weeks after 039's fix. 039 came close without that grep: it recorded that
  `workflow.transition` has no ordered table (`039-…:117-121`), and its fix
  exempted the frame-critique stage from the staleness check as "one-time"
  (`:146-147`), an exemption 042's fix relies on (`042-…:156-158`). Its
  inventory passed the gate and `bug-review`
  (`docs/bugs/reviews/bug-039-bug-review.md`), so 042 fits ADR-0037's
  primary-miss criterion, where "one such case is a warning"
  (`adr-0037-…:213-219`).
- **028 → 046.** jig's own `.gitignore` ignored per-checkout state that
  `scaffold-init`'s `_GITIGNORE_RUNTIME_PATTERNS` did not emit
  (`docs/bugs/046-review-record-leaks-skill-inventory.md:57-62`). 028 predates
  the inventory and has no `closure_schema:` marker. Its fix did compare jig's
  `.gitignore` with what the scaffolder emits, and picked the list by hand
  (`docs/bugs/028-scaffold-gitignore-runtime-state.md:104-116`). The line 046
  is about was not on `main` yet. 028's fix shipped in 2.10.0 on 2026-08-03
  (`CHANGELOG.md:207`, `:229`). The spec 096 PR that added
  `docs/specs/*/reviews/.candidates/` (#194) shipped in 2.12.0 on 2026-08-12
  (`CHANGELOG.md:166`, `:174`). 096's earlier PR, `a268e00`, was docs only. So
  a search at 028's fix finds nothing for 046.
- **018 → 022 → 023.** `migrate.copy_machinery` takes a project-scoped value
  from the invocation or a default instead of the project
  (`docs/bugs/023-copy-machinery-advisory-host-from-invocation.md:535-541`).
  None of the three has an inventory. All three were diagnosed and fixed on
  2026-07-30 (their frontmatter), and 023's defect came in with 018's own fix,
  PR #150 (`023-…:201-206`). No earlier search had anything to gain.

So, by jig's history:

- **A class search at the first fix would *list* the later bug's site in 1 of
  3** (039 → 042). Listing is not catching: 039's author may not have taken
  that hit for an instance (Assumptions).
- **The rules loop catches 0 of 3.** A rule needs two occurrences, so it
  exists only once the second bug is diagnosed. For 039 → 042 and 028 → 046,
  that second bug is the instance the rule would catch. For 018 → 022 → 023,
  all three were found the same day.
- **028 → 046 is reached by neither:** its sibling merged after the first
  fix, and it was the second occurrence (Open questions).

**Constraints this decision must keep.**

- **ADR-0037's split.** The gate checks presence and shape; `bug-review`
  judges quality (`adr-0037-…:63-83`). Bug 005 is why: a shape check must not
  pose as the quality judge (`adr-0037-…:72-75`).
- **Accounting, not widening.** Call-site closure lets a site be left alone
  with a reason (`skills/bug-fix/SKILL.md:286-291`). A class search can find
  instances the fix does not touch.
- **Closed records stay closed.** Amending a `DONE` record needs owner
  approval (ADR-0010, spec 102). Nothing is backfilled.
- **No new pass or gate**
  ([ADR-0055](adr-0055-leanness-lens-folds-into-existing-passes.md)).
- **This ADR adds to ADR-0037's surface. It does not edit ADR-0037.**

## Decision Options Considered

### Option A: Status quo — the inventory searches as the author frames it
- **Pros:** No change.
- **Cons:** 039 stated its class and searched widely, but searched its gate
  only by the literal and missed 042's gate (Context). The record shows the
  terms searched, not the hits or why each was set aside, so `bug-review`
  cannot see a dismissal.

### Option B: The first fix searches for the defect's class and records it (recommended)
- **Pros:** It is cheap: it rides an existing record, gate and review pass,
  with no new file, pass, reviewer change or base-ref read. It runs right after
  the root cause, when the author knows the class best. The record shows how
  each hit was triaged, so `bug-review` can test a dismissal, not only the
  search.
- **Cons:**
  - History supports it weakly: the search would list a later bug's site in
    1 of 3, and whether its author would see it is unverified (Assumptions).
  - One more answer per standard or gnarly bug, with a triage of its hits.
    ADR-0037 warns against meeting misses with more prose fields
    (`adr-0037-…:216-219`); kill criterion 3 holds this ADR to that.
  - The class is the author's framing. Stated too narrowly, it is the
    instance again, and only `bug-review` can tell.
  - It reads the base at fix time. A sibling on an open branch, or one written
    later, is out of reach (028 → 046), and so is a defect the fix itself adds
    (023).
  - It is a name search, so a sibling written another way escapes it
    (ADR-0037's residual gap, `adr-0037-…:136-143`).

### Option C: R-002's review-rules loop (deferred)
- **Pros:** Once a rule exists, it reaches code that a later diff adds, which
  Option B cannot. Each check carries its incidents.
- **Cons:** 0 of 3 by jig's history (Context). It is a large build: a rules
  file and its lint, injection into the craft and `bug-review` prompts read
  from the base ref through spec 148-03's unbuilt seam, candidate blocks on the
  bug `→ DONE` edge, promotion with a sweep, and pruning. Its triggers are
  unsettled too: most of jig's bugs leave no added line a regex can match
  (27 of 42 by the earlier draft's sort), and a path-only rule that names a
  class, such as 018 → 022 → 023's, either fits its incidents' files,
  selecting them by construction, or matches most diffs. Deferred, not
  rejected (below).

## Recommended Decision

**Option B.** It is a cheap change with weak support in jig's history. It is
tested forward, and the kill criteria drop it, or make it advisory, if it
catches nothing.

1. **The prompt.** A new standard or gnarly bug record's `## Repository
   closure inventory` gains a fifth prompt, `**Class searched:**`, answered
   before `ROOT_CAUSED → FIXING`. It has three parts:
   - **The class:** one sentence naming what another instance would share,
     not this instance's own values. For 039: "a transition gate keyed on the
     target state alone".
   - **The search:** the terms or pattern, and the paths searched. The paths
     cover where the class can occur, not only the touched file. For 039:
     `git grep -nE 'new_status\s*==' -- skills/`.
   - **What it found:** the hit count; each hit that is another instance, as
     `path:line`; and every other hit in a group, with one reason the group's
     hits are not instances. For 039, abridged: 20 hits in 4 files;
     `workflow.py:937`, which keys the frame-critique gate on
     `READY_FOR_REVIEW`, is an instance; `bug.py:897` is this bug; `bug.py`'s
     other 4 sit behind `_ORDERED_TRANSITIONS`, so their states cannot be
     skipped.

   One reason per group, not per hit: hits are set aside on a few shared
   premises, and a premise is what `bug-review` can test. With every hit
   listed or grouped, a hit reached and set aside differs from one never
   reached.
2. **Instances go through the existing accounting.** Each instance found is
   listed under `Affected call sites`, and `## Call-site closure` accounts for
   it before `→ REVIEWED`: fixed in this change, or left alone with a reason.
   A real defect left alone names the bug filed for it. The fix need not widen
   (ADR-0037).
3. **The gate checks shape only.** `bug.py transition <id> FIXING` refuses a
   record whose class answer is missing or a bare negative, with the same
   floor as the equivalent-logic answer (`_is_bare_negative`,
   `bug.py:668-675`). It does not judge the class. `JIG_BUG_CLOSURE_GATE=0`
   bypasses it, as it does the rest of the inventory.
4. **`bug-review` judges the class and the triage.** The repository-closure
   item of the `bug-review` prompt also asks:
   - Is the class wider than this instance? Would the search list a sibling
     written for another state, value or file?
   - Do the searched paths cover where the class can occur?
   - Is each instance accounted for in `## Call-site closure`, and does each
     group's reason hold for every hit in it?

   A search that repeats the instance's own literal is a finding.
5. **Compatibility by marker.** New records carry `closure_schema: 2`. Records
   marked `1`, and unmarked legacy records, keep today's gates. No closed
   record is amended.

**Deferred: the review-rules loop (Option C).** Spec 127-01 to 127-03 keep its
draft, parked as `DEFERRED`; the design is in this file's git history.
**Resolution trigger:** either (a) a later bug shares the class of a
`closure_schema: 2` bug, and its defect came in a change merged after that
bug's class search ran, so no search at the fix could reach it (028 → 046's
shape); or (b) class searches list a live instance on at least 3 of the first
20 `closure_schema: 2` bugs to reach `DONE`, so their classes look worth
keeping as standing checks. Re-opening takes a new ADR, or a revision of this
one. It must first settle how a path-only rule names a class without matching
most diffs, and whether one occurrence is enough for a rule: at two, no rule
would have existed for 028 → 046 either.

**Relationship to existing ADRs.** This ADR supersedes nothing.
- **Extends** ADR-0037: one more inventory prompt, under its gate model,
  bypass and marker-keyed compatibility. ADR-0037 is not edited.
- **Extends** ADR-0016's bug lifecycle: one more answer at
  `ROOT_CAUSED → FIXING`.
- **Uses** ADR-0052's enumeration standard for a "nothing else found" answer,
  as the inventory already does.
- **Conforms to** ADR-0055 (no new pass or gate) and ADR-0010 / spec 102
  (closed records stay closed).
- The deferred loop would depend on ADR-0014, ADR-0051 and ADR-0082 (through
  spec 148-03). This decision does not.

## Consequences

**Becomes easier:**
- A first fix asks where else its defect lives while the author knows the
  defect best, and the record shows what was searched and why each hit was
  set aside.
- `bug-review` gets a concrete search to press on, not only a reuse answer.
- A sibling found at the fix becomes a fix or a filed bug, not a later report.

**Becomes harder:**
- One more answer per standard or gnarly bug, triage included, and three more
  questions in `bug-review`.
- A second marker value that the gate and its tests must keep apart.
- A class search can turn up instances that widen a bug's scope. The
  accounting rule lets them be filed instead.
- Lessons still do not reach later reviews. A sibling written after the fix
  gets no check until the deferred loop's trigger fires.

## Assumptions

<!-- Spec 064-02 / ADR-0020 §1–§2 — grounding-by-probe (risk-gated). -->

- **Grounded (probed 2026-12-22):** the recurrences, their timing and what
  each search lists, from the bug records, `CHANGELOG.md` and `git grep` on
  `5cdfe032`; ADR-0037's prompts and gate (`bug.py:266-283`, `:678-704`).
- **Unverified, load-bearing:** an author who has just found a root cause can
  state its class widely enough that a name search reaches its siblings.
  039's root cause names its class outright, a gate "bound to the *target*"
  (`039-…:77-82`), and one regex searches it. Kill criteria 1 and 2 read
  whether this holds in general.
- **Unverified, load-bearing:** an author, or `bug-review`, will take a listed
  hit for an instance. A replay that knows the answer cannot show this
  (`adr-0037-…:181-183`), and 039's record cuts against it: its author was
  that close to 042's gate (Context, `039-…:117-121`, `:146-147`) and did not
  flag it, whether it was judged safe or never weighed. The bet is the group
  reason: 039 could not have set `workflow.py`'s hits aside on an ordered
  table, as `bug.py`'s can be, so its dismissal would have stated a premise
  `bug-review` could test. Kill criteria 2 and 3 read whether that is enough.
- **Unverified:** `bug-review` can tell a class from a restated instance from
  the record alone. Kill criterion 1 samples the same records for the same
  thing.

## Kill criteria

- **Vacuity (watch first).** ADR-0037's vacuity check
  (`adr-0037-…:193-203`), applied to this prompt. Sample the first 20
  `closure_schema: 2` records that reach `DONE`. If most class answers search
  only the instance's own literal, or only the touched file, or set hits aside
  with reasons that would fit any hit, the prompt is paperwork: drop it and
  return to ADR-0037's four prompts.
- **No finds.** If none of those 20 lists a live instance (one accounted for
  in `## Call-site closure` as fixed or filed), make the prompt advisory: the
  template keeps it and the gate stops requiring it. In the 12 `DONE` records
  that carry an inventory (034–047), a class search would have listed one
  live instance (039's), so a null over 20 can happen by chance. Advisory is
  a cheap reversal.
- **A second miss.** A sibling that existed when its first fix ran, and that
  the recorded class covers, is later reported as its own bug. That is
  ADR-0037's primary-miss case again, on a record that answered this prompt.
  The triage says which part failed: a sibling in a group was reached and
  set aside, and one in no group was never reached. Either way, follow
  ADR-0037's re-shape toward capability (`adr-0037-…:216-219`), not another
  prompt. A sibling that arrived after the fix is not this miss; it is the
  deferred loop's trigger (a).

## Open questions

- **Accept, probe first, or park?** **Resolved (owner, 2026-12-22):** park
  it — leave this ADR Proposed and unaccepted, with the finding recorded
  under Status, and set 127-04 `DEFERRED` like 127-01 to 127-03. No bug-fix
  change now.
- Should a matched rule be able to *require* a pass or a person (for example,
  pull in the arch pass)? The post's item 6 implies checks can pull in
  reviewers, and ADR-0070 §4 and spec 125 point here for it. With the rules
  loop deferred, this ADR answers no part of it.
  **Resolved (owner, 2026-12-21):** left open. This ADR does not decide it.
- Should a newly promoted rule start in ADR-0070's `observe` mode (stamped but
  not injected) until its shown rate is known?
  **Resolved (owner, 2026-12-21):** no. A promoted rule is injected from the
  start; the two-occurrence bar is the filter. Since the Shape answer below,
  no rule is promoted; this answer carries to the deferred loop.
- The earlier draft's other questions (candidate sources besides bug records,
  pruning thresholds, a `REVIEW.md` export, narrower triggers, repeat probe
  runs) move with the deferred loop. The owner's 2026-12-21 answer on pruning
  thresholds was "superseded".
- **Shape.** Build R-002's review-rules loop, or only the step jig's history
  supports? By the draft's own history the loop would have caught none of the
  three recurrences.
  **Resolved (owner, 2026-12-21):** shrink it. This ADR decides only that
  bug-fix's closure inventory searches for the defect's class at the first
  fix and records what it searched and found. The rules file, injection,
  promotion sweep and pruning are deferred with a resolution trigger. The
  answer counted 2 of 3 recurrences for the class search; Context's check
  finds the search would list a later bug's site in 1 of 3 (046's line
  reached `main` after 028's fix), and not that it would be recognised.
- Should a first fix also leave a class-level check for code not yet written?
  028 → 046 is that shape: a test that each per-checkout line in jig's
  `.gitignore` is emitted or named as excluded could have failed once spec
  096's PR met 028's fix on `main`. Not every class has a cheap test, and
  this is one case.
