---
status: Proposed
dependencies: [adr-0011, adr-0014, adr-0055]
last_verified: 2026-12-21
frame_review: true
---

# ADR-0070: Gates ship with off, observe, and enforce modes

## Status

Proposed (2026-11-21)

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
`bug.py:216`), and inline literals in the two hooks (the spec-gate accepts
`1/true/yes/on`, secret-scan only `1`). Bypass logging is uneven: the review-evidence
gate logs from `transition` but not from `adr.py accept` or bug evidence; the
scaffold-precondition, bug and secret-scan gates log nothing.

Two gaps follow. First, a gate can only be **on or off**. There is no way to
run a check, see what it would have refused, and decide whether it is right
before it starts refusing. So a new gate either ships enforcing (and its false
positives land on whoever hits them first) or stays a nudge. Second,
`gate-stats` only counts bypasses. Its own legend says the counts have "no
denominator of respected fires" (`workflow.py:3553-3558`), and the deferred
entry "gate-bypass digest denominator" waits for a maintainer who wants "to
make a keep/retire decision on a gate *from data*"
(`docs/refinement-todo.md:156`).

**Who needs the middle step.** One drafted gate needs it now: spec 129-01's
`tests-before-review` check registers on this ADR's resolver and wants to
"learn the false-positive rate before refusing"
(`docs/specs/129-verification-loop-hardening/slice-01-green-tests-before-review.md:81-85`,
`:168`). That demand is partly circular: 129-01 runs in observe because this
ADR offers it (its rationale cites ADR-0070, `:168`), and R-002 rejects
enforcing at once by pointing here
(`docs/research/R-002-claude-code-verification-assessment.md:160-162`). So
129-01 shows a gate that can use the middle step, not independent demand for
it; kill criterion 1 tests whether its evidence is ever used. Two more are
candidates, neither ready.
[ADR-0083](./adr-0083-commit-bound-verification-evidence.md)'s review-freshness
report leaves making it block to this ADR, but only once its refinement
entry's incident trigger fires
(`adr-0083-commit-bound-verification-evidence.md:241-244`). The post's commit
gate is proposed by no artifact
(`docs/research/R-002-claude-code-verification-assessment.md:174-177`). The
deferred `docs/decisions/**` hook is not a candidate: it is parked on
recurrence and on what a path match can catch
(`docs/refinement-todo.md:159-160`), not on false positives. Demand from
adopters, to relax an existing gate to `observe` instead of `off`, is
speculative, and jig cannot measure it (kill criterion 1).

The trigger for deciding now is the Claude Code team's verification post,
read in [R-002](../research/R-002-claude-code-verification-assessment.md)
(item 11). Their commit gate has three modes: "Observe mode will log what
would have been blocked, so that we can review any false positives and ensure
no one is impacted." Enforce blocks, but a commit can carry an explanation
instead of verification; and "If commits have been blocked twice in the
session, the next one will be allowed through so Claude doesn't get stuck."
Item 6 adds: "When a check pulls in a reviewer, it should say why". R-002
rejects "make everything enforcing immediately" for jig on these grounds.

Two constraints frame the choice. [ADR-0055](./adr-0055-leanness-lens-folds-into-existing-passes.md):
no new gate. This ADR is a mechanism for the gates jig already has and the
ones later specs add. And [ADR-0011](./adr-0011-spec-gate-model.md): modes
change how a gate behaves in process; they do not turn any gate into
human-only control.

## Decision Options Considered

### Option A: Status quo — binary gates, env bypass, bypass log
- **Pros:** No change. Every gate already has a documented deliberate escape
  and the important ones log it.
- **Cons:** No way to trial a gate before it refuses. `gate-stats` cannot
  answer keep/retire. A bypass carries no reason and covers a whole session.
  Four readers of the switch drift (the bug gates already have their own
  falsey set).

### Option B: Per-gate modes through one resolver, with recorded fires and a reasoned override (recommended)
Every refusing gate resolves `off | observe | enforce` through one shared
helper. The existing env var keeps its meaning and accepts the mode words; a
project can also set the mode in `scaffold.json`. Observe runs the check and
records what it would have refused. Enforce refuses and records the refusal.
A lifecycle transition can pass one named gate with a written reason that is
kept on the slice or bug record.
- **Pros:** New gates can be trialled; existing ones can be relaxed to
  observe instead of off, which still records. The recorded fires are the
  denominator 078 deferred. One reader of the switch for all ten gates. No new
  gate (ADR-0055). Defaults keep today's behaviour exactly.
- **Cons:** A config surface (`gates.<name>.mode`) that a change can edit, so
  it inherits the base-anchoring question [ADR-0082](./adr-0082-base-anchored-gate-definitions.md)
  owns. Hook gates gain an import of a shared helper, which is a new failure
  mode to guard. More event types in the 078 sink, and observe trials add
  dated lines to committed records.

### Option C: One global mode for all gates
A single `JIG_GATE_MODE=observe` (or one `scaffold.json` key) flips every gate
at once.
- **Pros:** Smallest surface; one knob to document.
- **Cons:** Too coarse for the rollout it exists for: trialling one new gate
  would relax all the others. The post's modes are per gate, and jig's gates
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

## Recommended Decision

**Option B.**

1. **Three modes, one meaning each.**
   - `off`: the check does not run; the gate records a `gate_bypassed` event
     (spec 078, unchanged). A gate that is `off` by its own default (§3)
     records nothing: nobody bypassed it.
   - `observe`: the check runs; a violation is allowed and recorded. Nobody
     is stopped. CLI gates print a one-line `would block` note; hook gates
     stay silent to the agent.
   - `enforce`: the check runs; a violation is refused (today's behaviour) and
     recorded as `gate_blocked` (129-01's gate writes a record line, below).

   **Where a would-block is recorded.** Observe is only useful if its
   evidence reaches whoever decides promotion (§5), so the record goes where
   that person reads:
   - At `workflow.py transition`, `bug.py transition` and `review.py
     implementation` (129-01's first check, before the compliance prompt), a
     would-block is a dated line in a `## Gate observe log` section on the
     slice or bug record, next to the `## Gate override log` (§6). It names
     the gate, the site (the target state, or `implementation`), the mode and
     its source, and the diagnostics a refusal would have printed (artifacts,
     paths and states, never file content). A transition writes it with the
     status change; `review.py implementation` writes it before printing the
     prompt, as `review.py owner-review` already stamps the slice
     (`skills/independent-review/review.py:2240-2253`), and the slice is
     outside 129-01's code identity (129-01 AC2), so the write cannot make
     the run stale. Either way the line is committed with the next status
     change, travels with git to every clone and worktree, and is in front of
     the reconciliation or bug-review reviewer, who reads the record. No sink
     event is written for it. `gate-stats` parses only the line's prefix
     (date, gate, site, mode, source, and 129-01's code identity) and the
     sub-bullet below; the diagnostics are free text, so a gate can add to
     them without a second format. 129-01 writes lines before 125-02 reads
     them, so 125-01 fixes both now.
   - Everywhere else (the two hook gates, and the CLI sites with no slice or
     bug record to write: `workflow.py new`, `adr.py new`, `adr.py accept`,
     `land.py`) a would-block is a `gate_would_block` event in the 078 sink.
     That sink stays local, gitignored and content-free (spec 078). The limit
     is real: those events are seen only in the checkout that wrote them,
     split across clones and worktrees, and carry a reason code and at most a
     path rather than what tripped the gate (a secret-scan would-block names
     the pattern and the file, never the match; spec 078 rules out "the diff,
     secret, or prompt content", `docs/specs/078-gate-bypass-telemetry/spec.md:39-42`,
     not paths). Promoting a gate on that evidence rests on one maintainer's
     checkout and on reproducing each case by hand.

   **Observe changes what an agent does.** Nobody is stopped, but jig's
   operator is usually an agent, and it does what a CLI note says. So a CLI
   would-block, true or false, costs the fix the note names: for 129-01 in
   jig, a full suite run (5,065 tests in about 500 s,
   `docs/specs/118-behavioral-verification-pilot/verification/checks.md:14`).
   That is no more than `enforce` would cost. It is acceptable for an
   opt-in trial because the line is written before the agent acts: the
   record holds every 129-01 would-block, not what is left after the note,
   and a fix after the note shows as a line at the earlier site with none
   at the later one, its word computed like any other (below). A silent
   CLI observe, as the hooks have, would record the same first-site lines
   and give up the cheap fix, so the note stays. The post's "ensure no one
   is impacted" holds only for the hook gates.

   **Where a false positive is counted.** Only where a later fact settles
   it: today, 129-01's gate. The paths on a `stale` line (129-01 AC9) do
   not settle it, because jig's suite reads its docs and a docs-only edit
   can turn it red: `scripts/test_readme_status_current.py:30` reads
   `README.md`, `scripts/test_workflow_contract.py:34-38` reads
   `docs/workflow.md` and three `SKILL.md` files, and about two dozen of the
   44 `scripts/test_*.py` read a tracked `.md` file. A green full run does.
   So each 129-01 line carries the code identity the check saw (129-01
   AC2), and each 129-01 refusal in `enforce` is a `blocked` line too,
   instead of a sink event. The run record lists recent green runs but is
   local and gitignored (129-01 AC1), so each later 129-01 check on the
   slice copies the answer under each open line, `- green at <id>`: the
   line's own identity if a green run of it is listed, else the current one
   if the check is `green` (129-01 AC5). `gate-stats` computes the word:
   the same identity is `false positive` (that code was green; the stop
   caught nothing), a different one `caught` (the code changed before the
   suite went green), no sub-bullet `open`. Nobody types it, and every
   clone computes the same word. Limits: a change made for another reason
   before the first green run also counts as `caught`, so `caught` is a
   ceiling and `false positive` a floor (Assumptions (a)); and in `observe`
   a `→ REVIEWED` line stays `open` unless the slice is checked again (in
   `enforce` the retry checks it).

   No other gate gets the word. Review-evidence and the four bug gates
   check that a required step was done (a review, a diagnosis, a main
   recheck, a closure inventory, a red-then-green regression test); when it
   was not, the stop is right by definition, whatever the step later finds.
   Start-collision and cross-ref can stop wrongly (a dead session's claim),
   but nothing on the record settles which. For these `gate-stats` gives
   fires beside overrides and bypasses, and promotion or relaxing stays the
   owner's judgement on those counts (§5).
2. **One resolver, fixed precedence.** A shared `_common` helper resolves a
   named gate's mode: the gate's env var, then `scaffold.json`
   `gates.<name>.mode`, then the gate's default. Existing env vars keep their
   meaning (`0/false/off/no` = off) and also accept `observe` and `enforce`;
   the hook gates' approval vars (`JIG_CONVENTIONS_APPROVED=1`,
   `JIG_SECRET_SCAN_APPROVED=1`) resolve as `off`. An unrecognised value
   falls back to the gate's default with a warning; a typo never turns a gate
   off. Every event records where the mode came from (`env`, `config`,
   `default`).
3. **Defaults keep today; new gates ship `off`.** All ten gates default to
   `enforce`, except bug-diagnose, which keeps its current tier split (refuse
   on `gnarly`, warn on `standard`; `bug.py:894-903`). That warning stays a
   printed warning plus a sink event; only a gate resolved to `observe`, or
   129-01's in `enforce` (§1), writes record lines, so the defaults change no
   record. A gate added after this ADR ships with default `off` unless its
   spec argues for `enforce` from day one (a security floor gate might).
   `observe` is never a shipped default; a project opts into it by env var or
   config. Why `off`:
   - Shipped `observe` would run a trial every adopter did not choose: notes
     on their commands and lines in their records, for a decision about jig's
     default that rests on jig's data anyway (§5), because adopters' records
     never reach jig. An adopter who does not read them gets a gate that looks
     like it watches and acts as off.
   - Shipped `enforce` puts a new gate's false positives on adopters first:
     the "make everything enforcing immediately" route R-002 rejects
     (`docs/research/R-002-claude-code-verification-assessment.md:160-162`).
   - Shipped `off` claims nothing. It records nothing (§1), and `gate-stats`
     and the gate inventory show it as `off (default)`, so no one mistakes it
     for a gate that is watching.

   jig trials its own new gates by setting `gates.<name>.mode` to `observe`
   in jig's `scaffold.json`, where the would-blocks land on jig's committed
   records. The shipped default then moves by §5.
4. **A refusal says why.** Every block and would-block names the gate, the
   rule it enforces (ADR or spec), why this case tripped it, the mode and
   where it came from, and the ways forward. That is the post's "it should say
   why", applied to gates. Say-why checks inside existing review passes
   belong to spec 127 ([ADR-0072](./adr-0072-diff-triggered-review-rules.md));
   pulling in an extra pass or a person stays open (ADR-0072 open
   question 1).
5. **Promotion is a per-project decision, deliberate and recorded.**
   `gate-stats` reports blocked, would-block, bypassed and overridden counts
   per gate and lists recent fires for false-positive review, with 129-01's
   computed words and their counts (§1). It reads the record lines (§1, §6)
   from the project's slice and bug records, so every up-to-date clone shows
   the same numbers, and the sink events from this checkout only; each count
   says which it is. A project moves its own gates
   between modes by its own config change, recorded as a lightweight decision
   that cites the window it looked at. jig's shipped defaults are jig's
   decision: a new gate's default moves `off → enforce`, or an existing
   default is relaxed, only on jig's dogfood evidence (jig's records and its
   maintainer's checkout), and the decision says that it rests on one
   project's data (jig, a skill pack). jig sees an adopter's would-blocks
   only if the adopter reports them. No automatic promotion.
6. **Two valves, scoped.**
   - **Reasoned override** (built now): `workflow.py transition` and
     `bug.py transition` take `--override <gate> --reason "<why>"`, which
     passes one named gate for one transition and appends the reason to the
     record's `## Gate override log`, mirroring the `--release --reason`
     release log (`workflow.py:5908-5915`). `gate-stats` counts overrides
     from these lines, as it counts observe-log lines (§5); no sink event is
     written, so the 078 sink stays content-free. Hooks keep their approval
     vars.
   - **Anti-stuck release** (specified, not built): a gate may declare that
     after two refusals in a session the next attempt passes and is recorded.
     Only for session-scoped gates whose refusal means "a step was skipped"
     and whose pass-through is itself recorded (for example, a
     verification stamp of `none`). All ten current gates declare it off (see
     Option D). It is built with its first consumer, naturally a commit or
     landing gate on [ADR-0083](./adr-0083-commit-bound-verification-evidence.md)'s
     verification stamps, whose blocking ADR-0083 leaves to this ADR. This
     ADR adds no such gate, and R-002 lists it as unowned, so the consumer
     is speculative; if one is proposed, it registers with §3's default.
7. **Scope.** Modes apply to gates that can refuse. Nudges keep their
   opt-outs and nothing else. Host permission floors (Claude
   `permissions.deny`, Copilot's `jig-permissions-floor` hook) are not jig
   gates in this sense and are untouched.
8. **Out-of-band control is unchanged.** Modes are a deliberateness and
   rollout mechanism inside the trust boundary, as ADR-0011 says. Setting a
   gate to `observe` is as deliberate as setting it to `off` today, and better
   recorded.

**Relationship to existing records.** Extends ADR-0011 (adds an observed
state between "bypassed" and "enforced"; the threat analysis and the
out-of-band recommendation stand) and spec 078 (new event types in the same
sink, which stays local and content-free; `gate-stats` grows to read record
lines too rather than being replaced). Honours ADR-0055 (no new
gate). The gates owned by ADR-0013, ADR-0014, ADR-0016, ADR-0037 and ADR-0058
become mode-aware with their rules and defaults unchanged; `=0` keeps
meaning off, as ADR-0016 §2 and `docs/workflow.md` state it. **Amends no
ADR.** If the owner reads the widened env-var values as a change to
ADR-0016's bypass contract, that needs an `## Amendments` entry with explicit
owner approval (spec 102); this ADR does not write one.
[ADR-0060](./adr-0060-unattended-execution-write-boundary.md) (Proposed,
acceptance deferred) is complementary: an unattended executor could set a
gate's env var to `enforce` for its runs, but who owns the hard-deny at the
write boundary stays ADR-0060's decision. [ADR-0082](./adr-0082-base-anchored-gate-definitions.md)
§2 lets other gates opt in to base-ref reads "when they gain a
project-editable definition". The `gates` block is one, so it is read through
that seam once spec 148 builds it, and from the working tree (with
`mode_source` recorded) until then. PR #230's rule states are the same
posture for model-judged rules (Open question 2).

## Consequences

**Becomes easier:**
- A new gate can be trialled in `observe` on jig, with each lifecycle
  would-block written on the record it concerns, and its shipped default
  moved from that evidence. 129-01 is the first; the candidates in Context
  and spec 125's deferred items follow if their own triggers fire.
- A project adopting jig can run a gate in `observe` instead of turning it
  off, and still see what it would have caught: on its records for lifecycle
  gates, in its own checkout for hook gates.
- `gate-stats` gives the data for a keep/retire call in the project it runs
  in: fires versus bypasses and, for 129-01's gate, how many fires a later
  green run showed were `caught` or `false positive`. This meets the
  trigger of the "gate-bypass digest denominator" entry.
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
- Hook gates import a shared helper. Any import or read failure must fall back
  to `enforce`, today's behaviour, and that needs a test per hook.
- The 078 sink carries three event types instead of one; readers must keep
  filtering by `event`. Lifecycle records gain two optional log sections, and
  `gate-stats` reads them, so each line's prefix and the `green at`
  sub-bullet are a contract; the diagnostics are not (§1).
- Only 129-01's gate gets a computed split, and it leans toward `caught`
  (§1). For every other gate, keep/retire is a judgement on counts.
- A new gate does nothing for adopters until jig moves its default, and a
  gate left `off` with no decision is dead code.
- Observe on a lifecycle gate lets a slice advance without the evidence. The
  review-passed DoD box must not be auto-ticked in that case, or it stops
  meaning "a passing review exists".

## Assumptions

<!-- Spec 064-02 / ADR-0020 §1–§2 — grounding-by-probe (risk-gated). -->

- **Grounded (2026-11-21; line numbers re-checked 2026-12-21):** the ten-gate
  inventory, the three switch readers and the uneven bypass logging cited in
  Context; `scaffold.json` is already read by a hook, fail-open
  (`hooks/scripts/lib/protected_paths.py:74`); a per-session state file keyed
  on `session_id` already exists (`hooks/scripts/lib/entry_gate.py:272`);
  `--release --reason` already writes a dated log on the slice
  (`workflow.py:5908-5915`, flag at `:6155`).
- **Observe evidence reaches whoever decides promotion (grounded for
  lifecycle gates, 2026-12-21; not for the rest).** The decider is a
  project's owner for its own config, and jig's maintainer for jig's shipped
  defaults (§5). §3, §5 and kill criterion 1 rest on this.
  - *Probe, record lines:* commands already append dated logs to committed
    records, and those logs are committed in practice:
    `git grep -c '^## Already tried' -- docs/bugs` finds 49 bug records and
    `'^## Release log'` finds four (`skills/bug-fix/bug.py:499-504`,
    `:830-837`). The reconciliation prompt tells the reviewer to read the
    slice file (`skills/independent-review/review.py:1782-1786`), and the
    bug-review prompt the bug record (`review.py:1080-1084`). Neither prompt
    names a gate log today; 125-01 and 125-03 add that, so the line is read,
    not only present.
  - *Probe, sink:* gitignored, one per checkout, content-free, read from one
    path (Context): hook-gate and record-less would-blocks reach no one
    outside the checkout that wrote them, and adopters' never reach jig.
  - *Narrowed (2026-12-22):* a line does not tell a false positive from a
    true one; for 129-01 the identities on it do (§1). 125-02's scenario
    checks, from a fresh clone of a fixture whose suite reads `README.md` as
    jig's does, that two `stale` lines naming only `README.md` come out
    `false positive` (green at the same identity) and `caught` (red, then
    fixed).
- **Not yet probed, beyond the above.** (a) An agent runs the suite when the
  note or refusal says to, before it edits on. One that edits first turns a
  false positive into `caught`, so the split leans toward promotion (§1).
  Under `enforce` the agent cannot go on until the suite is green, so the
  lean should be smaller there; kill criterion 4 compares the two. No lines
  at all is kill criterion 1. (b) A line written at `review.py
  implementation`, and the `green at` under it, reach the commit and leave
  129-01's result unchanged (§1); 129-01's edge cases and 125-02's scenario
  check both.
- **Grounded, cross-repo:** servo's oracle-hook already blocks a stop once and
  lets the next through (`servo/skills/oracle-hook/SKILL.md:76`), the same
  shape as the anti-stuck valve.
- **Not re-probed, host-sensitive:** Codex runs plugin hook gates only after
  the user trusts them through `/hooks` (`docs/architecture.md:241-243`), and
  its `session_id` handling is recorded as degraded
  (`docs/architecture.md:63-64`). Copilot maps exit 2 to a deny through the
  adapter's `--enforce` mode (`skills/scaffold-init/copilot_hook_adapter.py:94-100`)
  and maps `sessionId` (`:226-227`); neither was run live for this ADR.
  Observe mode exits 0 on every host, so it is host-uniform; enforce keeps
  each host's current semantics. The deferred anti-stuck valve is the part
  that would depend on reliable session ids.
- **Owner call:** whether reasons written to `## Gate override log` in
  committed records are acceptable. The release log sets the precedent.
  Observe-log lines on committed records are the owner's direction
  (2026-12-21).

## Kill criteria

- Six months after 129-01 lands (or six months after 125-01, if 129-01 has
  not landed by then), no decision promotes, demotes or retires a gate citing
  an observe window: no entry in `docs/decisions/lightweight-decisions.md`,
  ADR or spec records one (§5, 125-02 AC5). Then the evidence is not being
  used; collapse back to on/off and keep only the fire counts. Setting
  `observe` in config does not count, because 129-01 AC8 does that by design.
  Why six months: at least 13 slices reached `DONE` in the three months to
  2026-12-21 (`git log` over `docs/specs/*/slice-*.md`), so six months gives
  129-01 about 26 slices to check, each at its compliance prompt and at
  `→ REVIEWED`, enough for one call either way; a longer window lets a quiet
  off stand longer. Adopters' decisions are not counted, because jig cannot
  see them; an adopter who reports a decision made from an observe window
  keeps the modes.
- `observe` is found left on a gate in a real project for weeks with unread
  would-block events, acting as a quiet `off`. Then add an expiry to
  `observe` config, or drop `observe` from the config surface and keep it
  env-only.
- The shared resolver causes a hook gate to block falsely or allow silently in
  practice. Then revert the hook gates to inline checks and keep modes for CLI
  gates only.
- 129-01's gate, promoted on its computed counts, is demoted within six
  months because its `false positive` lines under `enforce` outweigh its
  `caught` (125-02 AC5). Then `observe` did not predict `enforce`: promotion
  stops citing the split and rests on cases reproduced by hand.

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
   provisional). Its `advisory` / `enforced` rule states and this ADR's
   `observe` / `enforce` gate modes describe the same posture (report, do not
   block / block) for different checkers: a rule a reviewer weighs vs. a
   deterministic gate. Proposal: keep both words, share one promotion rule
   and the `gate-stats` report, and let whichever merges second add the
   mapping to the glossary. A rule has no `off`; deleting it is off.
3. Should `review.py check-reviews` honour the resolved mode when CI runs it
   (the deferred "CI consumption of `check-reviews`" entry)? Not decided here;
   `check-reviews` stays a validator that exits 2 when evidence does not clear.
4. Is `--override` needed on `adr.py accept`, `land.py execute`, and
   `workflow.py new`? This ADR limits it to the two lifecycle `transition`
   commands, where a record exists to hold the reason.
   **Resolved (owner, 2026-12-21):** limited to the two lifecycle
   `transition` commands, as drafted. Observe-log lines (§1) follow the same
   scope. This revision supersedes that second sentence in one place:
   `review.py implementation` also writes observe-log lines, on the slice it
   builds the prompt for (§1). `--override` stays transition-only.
5. Should `observe` in config carry a `since:` date so `gate-stats` can flag a
   gate that has been observed for longer than a set window?
6. Should `adr.py accept` in `observe` write its would-block into the ADR it
   accepts, so a frame-flagged ADR accepted without its frame-critique
   verdict leaves a committed trace? This revision keeps it in the local sink
   (§1); the missing verdict file under `docs/decisions/reviews/` is the
   only committed sign.
7. Should the accounting mark each line with a fixed word so `gate-stats
   --gate` can count false positives, not only point to where they are
   judged?
   **Answered by this revision (2026-12-22; not an owner answer):** a word
   computed from code identities, not typed, and only for 129-01's gate
   (§1). This supersedes round 5's answer, a typed word under every gate's
   lines, which nothing checked and which evidence gates cannot use.
8. Should `→ RECONCILED` also resolve 129-01's open lines, so an `observe`
   line at `→ REVIEWED` does not stay `open` (§1; 129-01 AC4 says no)?
