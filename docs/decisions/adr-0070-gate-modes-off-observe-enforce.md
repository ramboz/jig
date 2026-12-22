---
status: Accepted
dependencies: [adr-0011, adr-0013, adr-0014, adr-0055]
last_verified: 2026-12-22
frame_review: true
---

# ADR-0070: Gates resolve off or enforce per gate, and new gates ship off

## Status

Accepted (2026-12-22)

## Context

jig's refusing gates are binary. Each is on by default and has a
deliberate escape: an env var that turns it off for the session. That is the
model [ADR-0011](./adr-0011-spec-gate-model.md) settled: a gate inside the
agent's trust boundary is a deliberateness signal, and real control is
out-of-band (CODEOWNERS, CI, branch protection). [Spec 078](../specs/078-gate-bypass-telemetry/spec.md)
then made the escapes visible by logging a `gate_bypassed` event when a gate
honours its override (`skills/_common/gate_telemetry.py:24-52`), and
`workflow.py gate-stats` counts them (`skills/spec-workflow/workflow.py:3491`).
That sink is `.claude/skill-usage.jsonl`: gitignored (`.gitignore:1`), one per
checkout (`gate_telemetry.py:10-14`, `:38-40`), and content-free by design
(spec 078's non-goal, `docs/specs/078-gate-bypass-telemetry/spec.md:39-42`).
`gate-stats` reads that one file (`workflow.py:3497`).

Probed 2026-11-21 (line numbers re-checked 2026-12-21), jig has ten refusing
gates, plus nudges that never refuse:

- **CLI gates** (a helper raises and exits 2): review-evidence
  (`JIG_REVIEW_EVIDENCE_GATE`; `workflow.py:1168`, `adr.py:933`,
  `review_evidence.py:1011`), scaffold-precondition (`JIG_SCAFFOLD_PRECONDITION`;
  `workflow.py:4814`, `adr.py:675`), start-collision (`JIG_START_COLLISION_GATE`;
  `workflow.py:5553`), cross-ref (`JIG_CROSSREF_GATE` plus `--reopen`;
  `workflow.py:5782`, `land.py:215`), and four bug gates
  (`JIG_BUG_DIAGNOSE_GATE`, `JIG_BUG_MAIN_CHECK_GATE`, `JIG_BUG_CLOSURE_GATE`,
  `JIG_BUG_TEST_GATE`; `bug.py:894-989`).
- **Hook gates** (PreToolUse, exit 2): the conventions spec-gate
  (`JIG_CONVENTIONS_APPROVED=1`; `hooks/scripts/jig-spec-gate.sh:61-81`) and
  secret-scan (`JIG_SECRET_SCAN_APPROVED=1`; `hooks/scripts/jig-secret-scan.sh:31`).
  These are the only two hooks that can block (`docs/architecture.md:185`).
- **Nudges** such as the entry gate, git freshness, boundary-change warn and
  post-edit verify. They inject context or stay silent, never refuse, and
  have an opt-out at most.

The switch has four separate implementations: the shared
`env_gate_enabled` helper (`skills/_common/parsing.py:88-99`), a private copy
in `bug.py` (`_DISABLE_VALUES` at `bug.py:95`, `_gate_enabled` at
`bug.py:216`), and inline literals in the two hooks. They agree today except
secret-scan: bug.py's set equals `ENV_FALSEY`, a test pins the spec-gate's
`1/true/yes/on` to `FRONTMATTER_TRUTHY`
(`skills/_common/test_parsing.py:781-789`), and secret-scan accepts only
`1`. Bypass logging is uneven: the review-evidence gate logs from
`transition` but not from `adr.py accept` or bug evidence; the
scaffold-precondition, bug and secret-scan gates log nothing.

Two gaps follow. First, a gate's mode can only be set per session, by env
var. A project cannot turn one gate on for itself while it ships off for
everyone else, so a new gate either ships enforcing, and its false positives
land on every adopter first, or stays a nudge. Second, `gate-stats` only
counts bypasses. Its own legend says the counts have "no denominator of
respected fires" (`workflow.py:3553-3558`), and the deferred entry
"gate-bypass digest denominator" waits for a maintainer who wants "to make a
keep/retire decision on a gate *from data*" (`docs/refinement-todo.md:156`).

**Who needs this now.** One drafted gate: spec 129-01's
`tests-before-review` check registers on this ADR's resolver, ships `off`,
and runs at `enforce` in jig's own config
(`docs/specs/129-verification-loop-hardening/slice-01-green-tests-before-review.md:86-90`,
`:127-130`). It needs both halves: a per-gate setting, so jig can run it while
adopters do not, and refusals recorded with enough to tell later whether each
stop was needed. Two more are candidates, neither ready.
[ADR-0083](./adr-0083-commit-bound-verification-evidence.md)'s review-freshness
report leaves blocking to this ADR, once its refinement entry's trigger fires
(`adr-0083-commit-bound-verification-evidence.md:252-254`). The post's commit
gate is proposed by no artifact
(`docs/research/R-002-claude-code-verification-assessment.md:174-177`). No
hook-gate candidate exists: the two hook gates already enforce, and the
deferred `docs/decisions/**` hook is parked on recurrence and on what a path
match can catch (`docs/refinement-todo.md:159-160`), not on false positives.

The trigger for deciding now is the Claude Code team's verification post,
read in [R-002](../research/R-002-claude-code-verification-assessment.md)
(item 11). Their commit gate has three modes: "Observe mode will log what
would have been blocked, so that we can review any false positives and ensure
no one is impacted." Enforce blocks, but a commit can carry an explanation
instead of verification; and "If commits have been blocked twice in the
session, the next one will be allowed through so Claude doesn't get stuck."
Item 6 adds: "When a check pulls in a reviewer, it should say why". R-002
rejects "make everything enforcing immediately" for jig
(`docs/research/R-002-claude-code-verification-assessment.md:160-162`).

Two constraints frame the choice. [ADR-0055](./adr-0055-leanness-lens-folds-into-existing-passes.md):
no new gate. This ADR is a mechanism for the gates jig already has and the
ones later specs add. And [ADR-0011](./adr-0011-spec-gate-model.md): modes
change how a gate behaves in process; they do not turn any gate into
human-only control.

## Decision Options Considered

### Option A: Status quo — binary gates, env bypass, bypass log
- **Pros:** No change. Every gate already has a documented deliberate escape
  and the important ones log it.
- **Cons:** No way to run a new gate in one project before it ships.
  `gate-stats` cannot answer keep/retire. A bypass carries no reason and
  covers a whole session. The CLI gates keep two copies of the falsey set,
  one unpinned (`bug.py:95`).

### Option B: Per-gate `off | enforce` through one resolver, new gates shipped `off`, recorded refusals and a reasoned override (recommended)
Every refusing CLI gate resolves `off | enforce` through one shared helper;
the two hook gates keep their env var (§2). The existing env var keeps its
meaning; a project can also set the mode in `scaffold.json`. A gate added
after this ADR ships `off`, and jig runs it at `enforce` in jig's own
`scaffold.json`. Enforce refuses and records the refusal; 129-01's refusals
are lines on the slice record that `gate-stats` later marks `false positive`
or `caught`. A lifecycle transition can pass one named gate with a written
reason kept on the slice or bug record.
- **Pros:** A new gate can be tried in jig without touching adopters. One
  reader of the switch for the eight CLI gates. The refusal counts are the
  denominator 078 deferred. No new gate (ADR-0055). Defaults keep today's
  behaviour exactly.
- **Cons:** A config surface (`gates.<name>.mode`) that a change can edit, so
  it inherits the base-anchoring question [ADR-0082](./adr-0082-base-anchored-gate-definitions.md)
  owns. The hook gates get no config mode (§2). jig's own work pays every
  stop of a gate it is trying, false ones included, and that trial alone
  cannot move a shipped default (§5). 129-01 adds a dated log section to
  committed slice records.

### Option C: One global mode for all gates
A single `JIG_GATE_MODE` (or one `scaffold.json` key) sets every gate at once.
- **Pros:** Smallest surface; one knob to document.
- **Cons:** Too coarse for the rollout it exists for: trying one new gate
  would switch all the others. The post's modes are per gate, and jig's gates
  guard very different things (a secret in a file vs. a missing review).

### Option D: Adopt the post's valves on every gate
Option B plus the anti-stuck valve everywhere: after two refusals in a
session, the next attempt passes.
- **Pros:** No session can loop on a gate.
- **Cons:** Wrong for every gate jig has. The post's gate checks whether a
  step was skipped, and the pass-through is recorded as "none", so it stays
  honest. jig's gates guard things with a remedy in reach: record the review,
  remove the secret, set the approval. A third retry of a stray
  `conventions.md` edit or a secret write is exactly what those gates exist
  to stop. A lifecycle gate that keeps failing is a case for a person (spec
  129's round cap), not for letting it through.

### Option E: Option B plus an `observe` mode (considered, deferred)
A third mode runs the check, lets a violation through and records it, as the
post's commit gate does. Earlier drafts of this ADR chose it.
- **Pros:** The post's own rollout path. On a hook gate it records a write
  without stopping it or telling the agent, which `enforce` cannot do.
- **Cons:**
  - Adopters do not need it. They see the shipped default, `off`, whatever
    mode jig tries a gate in (§3), and their observe lines would no more
    reach jig than their refusals do (§5).
  - On a CLI gate it likely costs what `enforce` costs: jig's operator is
    usually an agent, told by 129-01 AC7 to run the suite green before
    review, so it would likely treat a `would block` note as a refusal
    (Assumptions (c)) and pay the same full run (5,065 tests in about 500 s,
    `docs/specs/118-behavioral-verification-pilot/verification/checks.md:14`).
  - For 129-01, its only consumer, `enforce` records the same lines and
    resolves more of them: an observed line at `→ REVIEWED` stays unresolved
    unless the slice is checked again, while a refusal is retried and the
    retry writes the answer (§1).
  - It needs its own machinery: the note, an observe-log writer, silent hook
    paths, a would-block event at every gate, a DoD exception, two kill criteria.
  - The cases it would protect are covered. A broken or stuck gate, or an
    unrelated red test, stops only jig, which chose the trial: the gate's env
    var at `0` passes one command, logged as a bypass, and `--override`
    passes one transition with a reason (§6).
- **Trigger to revisit:** a hook-gate candidate, such as the deferred
  `docs/decisions/**` hook once its trigger fires. A hook gate is where a
  silent mode would differ from `enforce`.

## Recommended Decision

**Option B.**

1. **Two modes, one meaning each.**
   - `off`: the check does not run; the gate records a `gate_bypassed` event
     (spec 078, unchanged). A gate that is `off` by its own default (§3)
     records nothing: nobody bypassed it.
   - `enforce`: the check runs; a violation is refused (today's behaviour)
     and recorded as a `gate_blocked` event in the 078 sink (one checkout's,
     Context), except 129-01's gate, which writes a line on the slice record
     (below).

   **129-01's refusals are counted on the record.** At both of its check
   points (`review.py implementation`, before it exits without a prompt, and
   `workflow.py transition … REVIEWED`, before it refuses), the gate appends
   a dated `blocked` line to a `## Gate block log` on the slice. The line
   names the site, the mode and its source, the result and, for `stale`, the
   changed paths (129-01 AC9), plus the code identity the check saw (129-01
   AC2). It is committed with the next status change and reaches every
   clone. The paths do not settle whether the stop was needed, because jig's
   suite reads its docs (`scripts/test_readme_status_current.py:30` reads
   `README.md`). A later green run does. The run record is local (129-01
   AC1), so each later check on the slice copies the answer under each open
   line, `- green at <id>`: the line's own identity if a green run of it is
   listed, else the current one if the check is `green` (129-01 AC5).
   `gate-stats` computes the word: the same identity is `false positive`
   (that code was already green; the stop caught nothing), a different one
   `caught` (the code changed before the suite went green), no sub-bullet
   `open` (no green run seen yet, as after a bypass). Nobody types it, and
   every clone computes the same word.

   **The words are estimates, read per line.** Either can be wrong. A change
   made for another reason before the first green run reads `caught`. And
   the identity leaves out the specs tree (129-01 AC2), which jig's suite
   also reads (`scripts/test_board_integrity.py:94-98` fails on a stale
   `docs/specs/README.md`): a red caused by specs-tree content and fixed by
   a specs-only edit is green at the same identity, so it reads
   `false positive` although the stop caught a real red. Putting the specs
   tree in the identity would let every recorded verdict, and each block-log
   line itself, turn a green run stale. So neither count bounds the other:
   `gate-stats --gate` lists the lines with their paths, and promotion is
   the owner's judgement on them (§5).

   No other gate gets the word. Review-evidence and the four bug gates check
   that a required step was done (a review, a diagnosis, a main recheck, a
   closure inventory, a red-then-green regression test); when it was not,
   the stop is right by definition, whatever the step later finds.
   Start-collision and cross-ref can stop wrongly (a dead session's claim),
   but nothing on the record settles which. For these `gate-stats` gives
   refusals beside overrides and bypasses (§5).
2. **One resolver for the CLI gates, fixed precedence.** A shared `_common`
   helper resolves a named CLI gate's mode: the gate's env var, then
   `scaffold.json` `gates.<name>.mode`, then the gate's default. Existing env
   vars keep their meaning (`0/false/off/no` = off) and also accept
   `enforce`. An unrecognised value, `observe` included (Option E), falls
   back to the gate's default with a warning; a typo never turns a gate off.
   Every event records where the mode came from (`env`, `config`, `default`).

   **The two hook gates are unchanged:** approval env var only, no config
   read, no new event. A committed `off` is on-disk state every later
   session inherits; ADR-0011 chose an env var because an agent doing
   unrelated work lacks it and it "leaves no on-disk residue"
   (`adr-0011-spec-gate-model.md:154-157`), and ADR-0013 makes secret-scan
   "overridable by a deliberate env var"
   (`adr-0013-security-floor-policy.md:86-89`). With the spec-gate's check
   import-free by recorded choice (`skills/_common/parsing.py:82-84`,
   `hooks/scripts/jig-spec-gate.sh:56-58`) and no hook-gate consumer
   (Context), a hook-gate config mode waits for `observe`'s trigger (Option
   E; `docs/refinement-todo.md:517-519`).
3. **Defaults keep today; new gates ship `off`.** All eight CLI gates default
   to `enforce`, except bug-diagnose, which keeps its current tier split
   (refuse on `gnarly`, warn on `standard`; `bug.py:894-903`); that warning
   stays a printed warning. A CLI gate added after this ADR ships with default
   `off` unless its spec argues for `enforce` from day one (a security floor
   gate might). Shipped `enforce` would put a new gate's false positives on
   adopters first, the route R-002 rejects. Shipped `off` records nothing
   (§1); `gate-stats` and the gate inventory show it as `off (default)`. jig
   tries its own new gates by setting `gates.<name>.mode` to `enforce` in
   jig's `scaffold.json`, so jig pays the trial's stops and adopters pay none.
   The trial decides jig's own config; the shipped default moves only on a
   transfer argument (§5).
4. **A refusal says why.** Every CLI gate's block names the gate, the rule it
   enforces (ADR or spec), why this case tripped it, the mode and where it
   came from, and the ways forward. That is the post's "it should say why",
   applied to gates. Say-why checks inside existing review passes belong to
   spec 127 ([ADR-0072](./adr-0072-diff-triggered-review-rules.md)); pulling
   in an extra pass or a person stays open (ADR-0072 open question 1).
5. **Promotion is a per-project decision, deliberate and recorded.**
   `gate-stats` reports blocked, bypassed and overridden counts per gate,
   each marked `record` (read from slice and bug records, §1, §6, so the
   same in every up-to-date clone) or `local` (this checkout's sink), and
   lists recent refusals with 129-01's computed words (§1). A project moves
   its own gates between modes by its own config change, recorded as a
   lightweight decision that cites the window it looked at. jig's trial
   evidence (its records and its maintainer's checkout) decides jig's own
   config the same way. It does not by itself move a shipped default to
   `enforce`: a proposal to do so states a transfer argument, and the move
   stays the owner's judgement on it. The argument classes each
   `false positive` and `caught` cause in the lines it cites as
   jig-specific or general, and answers jig's known biases; for 129-01:
   - jig's suite reads its docs (§1): a docs-only `stale` can be `caught` in
     jig and is a `false positive` where the suite does not;
   - 129-01 AC7 points jig's contributors at `tdd.py run .`, so jig's lines
     undercount the `missing` stops of a project whose people, IDE or CI run
     the suite directly;
   - a stop costs jig a full run of about 500 s (Option E); other suites differ;
   - `tdd.py run .` is shown to be the full suite only in jig (129-01 DoR);
   - jig's suite has gone red for its host, not its code (an inherited
     `safe.bareRepository=explicit`, cleared only by an owner-approved
     test-process env entry; `docs/specs/118-behavioral-verification-pilot/verification/checks.md:14-31`).
     A `red` line does not say which (129-01 AC5), and such a stop is passed
     by `=0` or `--override` and stays `open`: a window heavy with `open`
     lines may describe the host, not the gate.
   No channel for adopter evidence exists, and this ADR builds none, so a
   gate may stay `off` for adopters, who can still set it to `enforce`. No
   automatic promotion.
6. **Two valves, scoped.**
   - **Reasoned override** (built now): `workflow.py transition` and
     `bug.py transition` take `--override <gate> --reason "<why>"`, which
     passes one named gate for one transition and appends the reason to the
     record's `## Gate override log`, mirroring the `--release --reason`
     release log (`workflow.py:5908-5915`). `gate-stats` counts overrides
     from these lines, as it counts 129-01's block-log lines (§5); no sink
     event is written, so the 078 sink stays content-free.
   - **Anti-stuck release** (specified, not built): a gate may declare that
     after two refusals in a session the next attempt passes and is recorded.
     Only for session-scoped gates whose refusal means "a step was skipped"
     and whose pass-through is itself recorded (for example, a
     verification stamp of `none`). No current gate qualifies (Option D).
     It is built with its first consumer, naturally a commit or landing gate
     on [ADR-0083](./adr-0083-commit-bound-verification-evidence.md)'s
     verification stamps (Context). R-002 lists that gate as unowned, so the
     consumer is speculative; if one is proposed, it registers with §3's
     default.
7. **Scope.** Modes apply to the CLI gates that can refuse; the hook gates
   keep their env var (§2). Nudges keep their opt-outs and nothing else.
   Host permission floors (Claude `permissions.deny`, Copilot's
   `jig-permissions-floor` hook) are not jig gates in this sense and are
   untouched.
8. **Out-of-band control is unchanged.** Modes are a deliberateness and
   rollout mechanism inside the trust boundary, as ADR-0011 says.

**Relationship to existing records.** Extends ADR-0011's model (the same two
states, now settable per CLI gate and with refusals recorded; the threat
analysis and the out-of-band recommendation stand) and spec 078 (one new
event type, `gate_blocked`, in the same sink; `gate-stats` grows to read
record lines too rather than being replaced). Honours ADR-0055 (no new
gate). The gates owned by ADR-0014, ADR-0016, ADR-0037 and ADR-0058 become
mode-aware with their rules and defaults unchanged; `=0` keeps meaning off,
as ADR-0016 §2 and `docs/workflow.md` state it. ADR-0011's spec-gate and
ADR-0013's secret-scan, and their env-var overrides, are untouched (§2).
**Amends no ADR.** If the owner reads the env vars' new `enforce` word as a
change to ADR-0016's bypass contract, that needs an `## Amendments` entry
with explicit owner approval (spec 102); this ADR does not write one.
[ADR-0060](./adr-0060-unattended-execution-write-boundary.md) (Proposed,
acceptance deferred) is complementary: an unattended executor could set a
gate's env var to `enforce` for its runs, but who owns the hard-deny at the
write boundary stays ADR-0060's decision. [ADR-0082](./adr-0082-base-anchored-gate-definitions.md)
§2 lets other gates opt in to base-ref reads "when they gain a
project-editable definition". The `gates` block is one, so it is read through
that seam once spec 148 builds it, and from the working tree (with
`mode_source` recorded) until then. PR #230's rule states are Open
question 2.

## Consequences

**Becomes easier:**
- A new gate can be run at `enforce` on jig while adopters keep `off`, with
  129-01's refusals written on the record they concern, and jig's own
  config decided from them. 129-01 is the first; the candidates in
  Context and spec 125's deferred items follow if their own triggers fire.
- A project can set one CLI gate's mode in its committed config instead of
  exporting a session-wide env var.
- `gate-stats` gives the data for a keep/retire call in the project it runs
  in: refusals versus bypasses and overrides and, for 129-01's gate, how
  many refusals a later green run marked `caught` or `false positive`. This
  meets the trigger of the "gate-bypass digest denominator" entry.
- Overriding a lifecycle gate leaves a written reason on the record, where
  the reconciliation reviewer sees it, instead of a reasonless session-wide
  env var.

**Becomes harder:**
- `scaffold.json` gains a block that can weaken a gate from inside a change.
  With `scaffold.json` a protected path (Open question 1), lowering a mode
  needs Code Owner review once branch protection is armed; before that the
  protection is inert (ADR-0051). Until then, and until ADR-0082 settles
  base-anchored reads, the mitigation is visibility: every event and record
  line names where its mode came from (`config` here), and `gate-stats`
  prints each gate's current mode.
- Two switch shapes to explain: CLI gates read config, the hook gates only
  their env var (§2). A `gates.conventions` key changes nothing.
- The 078 sink carries two event types instead of one; readers must keep
  filtering by `event`. Lifecycle records gain two optional log sections, and
  `gate-stats` reads them, so each line's prefix and the `green at`
  sub-bullet are a contract; the diagnostics are not.
- Only 129-01's gate gets a computed split, and its words are estimates
  (§1). For every other gate, keep/retire is a judgement on counts.
- jig pays every stop of a gate it is trying, false ones included, and the
  trial may still leave the shipped default `off` (§5). The gate is then
  opt-in for adopters, not a failure.

## Assumptions

<!-- Spec 064-02 / ADR-0020 §1–§2 — grounding-by-probe (risk-gated). -->

- **Grounded (2026-11-21; line numbers re-checked 2026-12-21):** the ten-gate
  inventory, the four switch readers and the uneven bypass logging cited in
  Context; a per-session state file keyed on `session_id` already exists
  (`hooks/scripts/lib/entry_gate.py:272`); `--release --reason` already
  writes a dated log on the slice (`workflow.py:5908-5915`, flag at `:6155`).
- **Refusal evidence reaches whoever decides promotion (grounded for record
  lines, 2026-12-21; not for the sink).** The decider is a project's owner
  for its own config; jig's owner also judges any transfer argument for a
  shipped default (§5). §3, §5 and the kill criterion rest on this.
  - *Probe, record lines:* dated logs that commands append are committed in
    practice: `git grep -c '^## Already tried' -- docs/bugs` finds 49 bug
    records, `'^## Release log'` four (`skills/bug-fix/bug.py:499-504`,
    `:830-837`). `gate-stats` reads them from the tree, so any clone does.
  - *Probe, sink:* gitignored, one per checkout, content-free, read from one
    path (Context): its refusals reach no one outside that checkout, and
    nothing reaches jig from an adopter unless reported (§5), so §5's bias
    list is argued, not measured.
  - *Narrowed (2026-12-22):* a line's paths do not tell a false positive from
    a true one; for 129-01 the identities estimate it (§1), which 125-02's
    scenario checks from a fresh clone of a fixture whose suite reads
    `README.md` as jig's does.
- **Not yet probed, beyond the above.** (a) A refused agent runs the suite
  before it edits on. One that edits first turns a false positive into
  `caught` (§1). (b) A line written at `review.py implementation`, and the
  `green at` under it, reach the commit and leave 129-01's result unchanged
  (§1); 129-01's edge cases and 125-02's scenario check both. (c) An agent
  treats a `would block` note as a refusal (Option E). No jig record probes
  it; it is one reason put to the owner for dropping observe (Open question
  5), and that decision stands either way.
- **Grounded, cross-repo:** servo's oracle-hook already blocks a stop once and
  lets the next through (`servo/skills/oracle-hook/SKILL.md:76`), the same
  shape as the anti-stuck valve.
- **Not re-probed, host-sensitive:** the deferred anti-stuck valve would
  need reliable session ids, which Codex handles degraded
  (`docs/architecture.md:63-64`).
- **Owner call:** whether reasons written to `## Gate override log` in
  committed records are acceptable. The release log sets the precedent.
  129-01's block-log lines keep the owner's 2026-12-21 direction for record
  lines, narrowed on 2026-12-22 (Open question 5).

## Kill criteria

- Six months after 129-01 lands (or after 125-01, if 129-01 has not landed
  by then), no decision cites a gate's `gate-stats` window: no entry in
  `docs/decisions/lightweight-decisions.md`, ADR or spec records a keep,
  relax or retire call on jig's config, or a shipped-default proposal with
  its transfer argument (§5, 125-02 AC5). Then the evidence is not being
  used: drop 129-01's record lines and computed words and keep the resolver
  and the sink counts. 129-01 AC8's own `enforce` setting does not count; a
  recorded call to keep it does. A shipped default that never moves is
  expected (§5), not this criterion. Why six months: at least 13 slices
  reached `DONE` in the three months to 2026-12-21 (`git log` over
  `docs/specs/*/slice-*.md`), so 129-01 gets about 26 slices to check,
  enough for one call either way. Adopters' decisions count if reported.

## Open questions

1. Should the `gates` block join `governance.PROTECTED_PATHS`
   (`skills/scaffold-init/governance.py:60-67`), so lowering a gate's mode
   needs owner review? ADR-0082 asks the same of `scaffold.json` as a whole
   (its open questions); one answer should cover both.
   **Resolved (owner, 2026-12-21):** yes. `scaffold.json` joins
   `governance.PROTECTED_PATHS`, and this one answer also covers ADR-0082's
   matching question. The owner also decided, in the ADR-0082 revision, that
   the governance check becomes informational, so protection here means a
   required Code Owner review, not a failing check. Spec 148-02 adds the path
   (ADR-0082's revision); spec 125 does not.
2. Vocabulary with PR #230 (unmerged; its ADR and spec numbers are
   provisional). Its `enforced` rule state is this ADR's `enforce`. Its
   `advisory` state (report, do not block) has no gate counterpart now that
   `observe` is deferred (Option E); a gate's `off` reports nothing.
   Proposal: keep both vocabularies, share one promotion rule and the
   `gate-stats` report, and let whichever merges second add the mapping to
   the glossary. A rule has no `off`; deleting it is off.
3. Should `review.py check-reviews` honour the resolved mode when CI runs it
   (the deferred "CI consumption of `check-reviews`" entry)? Not decided here;
   `check-reviews` stays a validator that exits 2 when evidence does not clear.
4. Is `--override` needed on `adr.py accept`, `land.py execute`, and
   `workflow.py new`? This ADR limits it to the two lifecycle `transition`
   commands, where a record exists to hold the reason.
   **Resolved (owner, 2026-12-21):** limited to the two lifecycle
   `transition` commands, as drafted. Observe-log lines (§1) follow the same
   scope. The 2026-12-22 answer (question 5) removes observe-log lines.
   129-01's `blocked` lines are written at both of its check points,
   `review.py implementation` included (§1); `--override` stays
   transition-only.
5. Does `observe` earn its place over running a gate at `enforce` in jig's
   own `scaffold.json` while the shipped default stays `off`?
   **Resolved (owner, 2026-12-22):** drop observe. ADR-0070 decides per-gate
   `off | enforce`, resolved from `scaffold.json`, with new gates shipped
   `off`; jig tries a gate at `enforce` in its own config; `gate-stats`
   counts refusals, overrides and 129-01's computed false positives;
   `observe` is considered and deferred until a hook-gate candidate exists
   (Option E). Keeping observe and pausing the ADR were not chosen. This
   supersedes the observe-log scope in question 4's answer.
