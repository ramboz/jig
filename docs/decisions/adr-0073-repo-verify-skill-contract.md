---
status: Proposed
dependencies: [adr-0040]
last_verified: 2026-12-21
frame_review: true
---

# ADR-0073: A repo-owned verify skill is the run-the-app contract

## Status

Proposed (2026-11-21)

> **Parked (owner, 2026-12-24).** Not accepted. The eleventh frame review
> ([record](reviews/adr-0073-frame-critique.md), needs-changes) found that
> everything this ADR gives adopters rests on someone filling in the
> scaffolded stub, an assumption it never listed: an unfilled stub only
> reports `not-run` (point 4, every pointer), and 128-01's pre-build probe
> plants an already filled skill, so it cannot see a stub that is never
> filled. jig's own record weakens the problem statement too: since the spec
> 118 pilot, no `DONE` slice has needed runtime proof (the only `DONE` slice
> with a verification scenario is 118-01), and spec 118's real-project review
> of authoring cost has not happened. Written stubs are never updated
> (point 4), so a wrong guess would stay in every adopter's repository. The
> owner parked it: all of spec 128 is `DEFERRED`, and servo spec 049 waits on
> it. 128-01's resolution trigger says what re-opens it. ADR-0083 §4 keeps
> `Verified-by: verify` reserved. The text below is kept as the starting
> point for that revision.

## Context

Investigation record: [R-002](../research/R-002-claude-code-verification-assessment.md)
(mechanism 4, plus the end-to-end half of mechanism 3). The Claude Code team's
post says "Running the app end to end matters more than tests." Its practice is
to "create a skill called verify. Put it in a .claude/skills/ folder in your
repo, as close to the relevant code as you can", so that "Claude knows to use
the verify skill before committing changes." The skill is the smoke-test
harness (fast, reliable) and the agent's hands and eyes: a browser over the
Chrome DevTools Protocol (CDP), a device simulator, an API harness; a feature
map can double as its rubric.
The same post describes a commit gate that blocks a commit when the session
lacked `/code-review` or `/verify` (R-002 mechanism 11,
`docs/research/R-002-claude-code-verification-assessment.md:90-97`), so
"Claude knows to use the verify skill" may rest on that gate, not on the
skill's description.

**What jig has today.** Spec 118 (behavioral-verification pilot, DONE) added an
optional "Verification scenario" section to the slice template
(`templates/docs/specs/slice-template.md:64-87`) with `pass` / `fail` /
`not-run` / `environment-error` outcomes. Its authoring step says "Reuse the
existing test command or project browser/service tools; jig owns neither
execution infrastructure nor credentials" (`skills/spec-workflow/SKILL.md:377-388`),
and its compliance block checks supplied scenarios
(`skills/independent-review/review.py:428-442`). So each slice that needs
runtime proof re-works out how to boot and drive the app, and nothing in the
repository keeps that knowledge between slices. The only per-repo command jig
knows is `.jig/test-command` (`skills/tdd-loop/tdd.py:170-174`), which runs the
unit suite, not the app.

**Spec 118 drew this line on purpose.** Its non-goals read: "no new skill,
lifecycle state, gate, frontmatter field, parser, runner, wiki sync,
authentication system, or universal end-to-end test mandate"
([spec 118](../specs/118-behavioral-verification-pilot/spec.md), Scope). Its
Evaluation section left the next step open: "A later real-project review can
evaluate omitted state rules caught, broken journeys caught, and
authoring/execution cost before considering stronger enforcement." This ADR is
a deliberate revisit of one part of that line: a durable, project-owned home
for *how to run the app*. It does not revisit enforcement.

**A machine consumer is planned, not yet real.** servo's `_gather_candidate`
(`ramboz/servo` `skills/eval-authoring/score.py:415-429`) is "a documented,
deliberately-unbuilt seam" whose refinement-todo entry waits for "the first
real eval-authoring consumer that needs to score a live (non-fake)
candidate" (servo `docs/refinement-todo.md:866`). servo spec 049 plans to
use a project's verify skill there, but it was drafted to fit this ADR
(`use_cases: []`, servo `docs/specs/049-verify-skill-candidate-gather/spec.md:4`)
and drops the seam's per-case input (049-01 AC2; servo `score.py:415-418`).
The one real servo eval on record screenshots a served app (servo
`docs/decisions/adr-0005-eval-oracle-component.md:12-24`), which point 3
leaves out. So 049 shows the machine half is usable, not that it is needed.

**Hosts do not share one project-skill folder.** Claude Code reads
`.claude/skills/`, Codex reads `.agents/skills/`
(`skills/_common/skill_discovery.py:54-74`; `skills/scaffold-init/scaffold.py:1352-1353`),
and Copilot CLI reads `.github/skills/`, `.agents/skills/` and `.claude/skills/`
([spike 113-01](../specs/113-copilot-third-host/slice-01-copilot-contract-spike.md) AC2;
[ADR-0061](./adr-0061-copilot-third-host.md)). No single folder reaches all
three, which is R-002's open question for this ADR.

**jig's skill discovery has an invariant a verify stub touches.** Richer-skill
discovery tells jig's own baselines from a team's skills by the `jig-` prefix
([ADR-0040](./adr-0040-richer-skill-discovery-explicit-candidate-channel.md) D2), and the module states
that "every user-facing skill a jig scaffold writes at project scope is `jig-`
prefixed" (`skills/_common/skill_discovery.py:23-29`). A scaffolded,
unprefixed `verify` skill is not a jig baseline — it is the project's own — so
discovery will list it as a review candidate (`enumerate_candidates`,
`skill_discovery.py:390`), tiered `speculative` unless its description hits a
category trigger (`skill_discovery.py:214-233`, `:431-433`).

## Decision Options Considered

### Option A: Status quo — per-slice scenarios only
Keep spec 118's optional scenario as the only home for runtime evidence;
`.jig/test-command` stays the only per-repo command.
- **Pros:** Nothing to build; 118's boundary stays exactly where it is.
- **Cons:** How to run the app is re-derived per slice and lost between
  sessions. Agents fall back to unit tests, which the post says are easier to
  fool.

### Option B: A "How to run the app" section in the scaffolded primer
Add a section to `templates/CLAUDE.md.template` / `AGENTS.md.template`.
- **Pros:** Always loaded, so the agent cannot miss it; no new file kind.
- **Cons:** Costs context on every turn whether or not the turn touches the
  app — the cost spec 055/057 exists to keep down. Two host primers to keep
  aligned. Prose only: nothing a machine (servo) can call. Primers are
  user-edited and template-rendered, so jig cannot add it to existing projects
  without touching user content.

### Option C: `.jig/verify-command`, analogous to `.jig/test-command`
A tracked one-line file holding the command that boots and checks the app.
- **Pros:** Host-neutral, machine-callable, mirrors a shipped convention
  (including the opt-in `{test}` placeholder, `tdd.py:46-47`).
- **Cons:** Holds no judgment. Booting, driving a UI, what to inspect and which
  steps are flaky do not fit in one command line. Nothing tells the agent to
  run it before committing, so it needs a skill or primer line anyway.

### Option D: A repo-owned `verify` skill with an optional machine entry point
A project skill named `verify` whose body says how to boot, drive, inspect and
tear down the app, and whose frontmatter may declare one `verify-command:` for
machines. scaffold-init writes a stub once; from then on the project owns it.
- **Pros:** Matches the post's practice and where hosts already look for
  skills. Loaded on demand by its description, so it costs no context until
  used. One file holds the agent's know-how and the machine entry point, so
  there is one place to look (they are still two checks, point 3). Records
  servo's command without scaffolding it before a real consumer (point 4).
- **Cons:** No single folder reaches all three hosts (see Context). An
  unprefixed scaffolded skill changes the discovery invariant's wording and
  shows up in review candidate lists. The key, once it ships, needs hosts to
  load an extra frontmatter key (Assumptions). A description is matched
  against the task ("add a filter"), not the step of committing, so on its
  own it may not get the skill used before a commit — C's con again. A stub
  nobody fills in is noise.

### Option E: Per-host artifacts rendered by jig
jig renders and maintains a Claude skill, a Codex skill and a Copilot skill
(or slash commands) from one source, as it does for its own packages.
- **Pros:** Each host gets its native shape; jig can update them.
- **Cons:** The content is the project's knowledge, not jig's, so jig
  regenerating it would overwrite the owner's edits or need a merge story.
  Three files to keep aligned for what is the same text. More machinery than
  the problem needs.

## Recommended Decision

**Option D.** It gives the agent the know-how on demand and records a command
a machine may call, in one file the project owns; the stub ships the know-how
now and the command once a real consumer needs it (point 4). A pays the
re-derivation cost on every slice. B pays context on every turn and has
nothing to call. C has the command but not the know-how, so it needs a skill
anyway; C beside a prose skill would serve about as well (kill criterion 2's
fallback), since D's one file is a convenience, not a guarantee the two agree
(point 3). E makes jig maintain knowledge that belongs to the project. D's
weak point is getting used before a commit, so D also takes B's one cheap
part — a one-line primer pointer, not a section — and adds pointers from
jig's own flows that end in a commit (point 2). Neither is a gate, and
neither is as strong as the post's commit gate, which stays unowned
(`R-002:174-177`).

1. **The contract is a project skill named `verify`.** It lives in the project
   scope of the host the project uses: `.claude/skills/verify/SKILL.md` (read
   by Claude Code and Copilot CLI) or `.agents/skills/verify/SKILL.md` (read by
   Codex and Copilot CLI). Its bytes are host-neutral — no plugin-root
   variables, no `jig:` skill names, no host primer names — so a project on
   two hosts keeps one copy and links the second folder to it. jig does not
   sync them. Machine consumers look in project scope only, `.claude/skills/`
   then `.agents/skills/`; a user-scope `verify` skill is never this repo's.
2. **Body sections:** Boot, Drive, Inspect, Teardown, Known flaky, and an
   optional Feature map. The description says when to use it: before
   committing a change that affects what the app does, when asked to verify,
   smoke-test or run the app, and when a slice's verification scenario needs
   runtime evidence. The description avoids review-category phrases, so
   discovery tiers it `speculative` for every review category.
   **Pointers, not only the description** (Option D's cons): jig also points
   at the skill before its own flows commit the work: tdd-loop after green,
   bug-fix before the fix is committed, and spec-workflow's "Closing the
   slice" before step 2, "Commit the work" (`skills/spec-workflow/SKILL.md:900`).
   slice-land, whose flow starts after DONE (`skills/slice-land/SKILL.md:202-205`),
   gets none. Each says in one sentence to run the project's `verify` skill
   when the change affects what the app does, and that an absent or unfilled
   skill means `not-run` and blocks nothing. The scaffolded primer gets one
   line saying the same, unless 128-01's probe shows it adds nothing over the
   description (a primer line costs context every turn).
3. **Machine entry point (optional; not in the stub yet, point 4):**
   frontmatter `verify-command:` holds one command line, split the way
   `.jig/test-command` is (`shlex.split`, `tdd.py:413`), run from the
   repository root. It runs unattended, because servo scores with no agent
   present (servo `docs/decisions/adr-0032-design-eval-capture-providers.md:187-190`):
   it boots and tears down what it needs itself, uses no prompt, agent or MCP
   tool, and exits on its own within minutes; a run a consumer stops at its
   time limit (servo 049-01 AC2: 180 s) could not run. The body's Drive steps
   may use the agent's tools and the command may not, so they are two checks
   sharing a file: the pointers (point 2) send the agent to run the skill and
   the `verify` token (point 5) reads that run; servo scores the command
   alone. The command's result is a line on stdout, not the exit status: the
   last stdout line that starts `verify:`. `verify: pass` with exit `0` is a
   pass; `verify: fail` is read as a check that ran and failed, whatever the
   exit status; anything else — no such line, another value, or
   `verify: pass` with a non-zero exit — means the check could not run (spec
   118's `environment-error`). stdout before that line is the observation:
   what the command's Inspect step saw (the text or output the app produced),
   which a consumer may judge, as servo 049 does. Runner and boot logs go to
   stderr. A consumer keeps a tail of both with every score, and before it
   scores a `verify: fail` runs the command once more: a `verify: fail` that
   does not repeat is could-not-run, never a pass. A fault that comes and
   goes (a test timeout under load, a browser crash) then reads as
   could-not-run; so does an intermittent real bug, which fails closed.
   Absent or empty means `not-run`, never pass. A consumer must not pass
   extra arguments unless a later revision of this contract says how (see
   Open questions).
   **Why a line, and wrapped runners.**
   [ADR-0068](./adr-0068-no-per-framework-runner-adapters.md) keeps exit `1`
   as red although a crash also exits 1, because runners use it and a marker
   line would need a wrapper around each (`adr-0068:140-145`). A
   verify-command is a project script, so it can print the line. The
   commonest one wraps a runner (Playwright, Cypress, jest; spec 118 says to
   reuse them, `skills/spec-workflow/SKILL.md:377-388`) that exits 1 for a
   failed test and its own crash alike. So such a script checks first what a
   runner would file as failed tests (the app boots, a health check passes,
   the browser or tool is present), and prints `verify: fail` only when the
   runner's own results report (JUnit XML, or its JSON reporter) records at
   least one failed test. A failed pre-check, no report, zero tests run, or
   only runner errors print no line: could-not-run, servo's `EnvError`.
   **The residual, and servo ADR-0005 clause 5.** A fault the runner files as
   a failed test after the pre-check on both runs (an environment broken the
   same way twice) still prints `verify: fail`, which servo 049-01 AC3 scores
   0.0 with its tail kept. Clause 5 (Accepted) makes the scorer's own
   failures `env_error`, since a 0.0 "would look like a genuine quality
   failure and mislead the loop" (servo
   `docs/decisions/adr-0005-eval-oracle-component.md:128-133`); its reason
   covers the candidate's run too. The rule meets it for every fault the
   pre-check, the report or the repeat can show; the rest can still mislead
   the loop, as can a pass from a script that logs to stdout (judged on its
   logs). The kept tail shows both to a reader without making the score
   right. ADR-0005 is not amended; kill criterion 4 counts both.
4. **Ownership:** scaffold-init writes the stub once, only when no `verify`
   skill exists in either project folder, and never overwrites or updates it —
   not on `--force` re-scaffold, not on `migrate copy-machinery`. jig ships the
   stub as a template, never as a loadable skill in any host package, and it
   is not in `scaffold._TIER_SKILLS`. Until it is filled in, the stub
   tells the agent to report runtime verification as `not-run`. Because a
   written stub is never updated, its shape is fixed only after 128-01's
   use-before-commit probe (Assumptions), and it carries only the prose half
   (point 2): no `verify-command:` key or comment, so nothing unvalidated is
   frozen. When servo's trigger fires ("the first real eval-authoring
   consumer that needs to score a live (non-fake) candidate", servo
   `docs/refinement-todo.md:866`), a later scaffold version adds the key, with
   a short comment stating point 3, to new stubs; written stubs stay
   untouched. A missing key already reads `not-run`, so that is additive, like
   `{input}` (Open questions). Until then a project may add the key by hand.
   The project's agents fill the stub in and keep it current like any other
   project file (128-03 AC2); it is not a governance-protected path for now
   (Open questions).
5. **Not a gate.** Nothing in jig refuses a transition, review or commit
   because the skill is missing, unfilled or failing. Spec 118's scenario and
   compliance block may name it as the way evidence was produced
   ([spec 128](../specs/128-repo-verify-skill/spec.md) slice 03). Whether a
   verify run becomes a gate input is decided by
   [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md), not here.
   **What earns the `verify` stamp token.**
   [ADR-0083](./adr-0083-commit-bound-verification-evidence.md) §4 reserves
   `Verified-by: verify` for this ADR to define. It is earned by a slice
   verification scenario whose `Produced via:` line names the `verify` skill,
   with every step `pass` and a recorded revision equal to `Verified-at` or
   its first parent. spec-workflow commits the work, then transitions DONE
   (`skills/spec-workflow/SKILL.md:900-901`), so `Verified-at` (HEAD at DONE,
   ADR-0083 §4) is the work commit and a run before it records its parent.
   The token means the skill passed in the working tree the work commit was
   made from: an edit after the run, such as a review fix, still earns it
   unless a commit lands in between (a multi-commit slice); then re-run.
   The scenario's dirty-change identity is not compared, because spec 118's
   template leaves its shape to prose
   (`templates/docs/specs/slice-template.md:76-78`). A scenario produced any
   other way earns ADR-0083's `scenario` token, not `verify`. Slice 128-03
   adds the rule to spec 149's renderer, which already reads scenarios.
   **What an edit to the skill can change.** The skill is not protected
   (point 4), so one change can edit the skill and the scenario it produced
   and still earn `verify` (R-002 mechanism 9). That is acceptable while the
   stamp is a record, not a gate (ADR-0083 point 6), and nothing scores or
   gates work with the skill; servo 049-01's DoR decides protection before
   servo scores with it (Open questions).
6. **Discovery:** the stub is a genuine project skill, not a jig baseline.
   ADR-0040 D2's rule is unchanged (`jig-` prefix = jig baseline); the module
   docstring's "every skill a scaffold writes is `jig-` prefixed" is corrected
   to name the one user-owned exception.
7. **jig dogfoods it.** jig's own repository gets a filled `verify` skill whose
   journey script scaffolds a throwaway project from the working tree and
   drives jig's real helpers through a slice's lifecycle — what "run the app"
   means for a plugin. Like the stub, it has no `verify-command:` yet.

**Relationship to existing decisions.** Spec 118's closed record is not
amended ([ADR-0010](./adr-0010-amendment-scope-records-vs-live-prose.md),
[spec 102](../specs/102-amendment-authorization-guardrail/spec.md)); this ADR
records the revisit. Against 118's non-goals: jig still adds no skill of its
own, no lifecycle state, gate, slice frontmatter field or parser, and no
mandate; jig runs no project's command (only jig's own, in its own repo). The
new thing is a scaffolded file the project owns. ADR-0040 is extended, not
superseded (point 6). [ADR-0011](./adr-0011-spec-gate-model.md)'s
deliberateness posture is unchanged (point 5). ADR-0083 (Proposed) is a
consumer: this ADR fills the one value it left open, and changes nothing else
in it. [ADR-0082](./adr-0082-base-anchored-gate-definitions.md) point 2 lets
other gates opt in "when they gain a project-editable definition"; this ADR
does not opt the skill in, since no jig helper reads it (Open questions).

## Consequences

**Becomes easier:**
- An agent is pointed at one place that says how to run the app, from the
  flows that end in a commit, at a cost of at most one primer line a turn.
- A slice's verification scenario can point at the skill instead of
  re-describing boot and drive steps.
- servo has a recorded command contract to build to once a real consumer
  needs a live candidate; a project without the key reads `not-run`.
- jig itself gets checked by running jig, not only by its unit tests.
- Agents keep the skill current as scenarios find new boot, drive or flaky
  steps (128-03 AC2), with no owner-review step in the way.

**Becomes harder:**
- scaffold-init writes one file it never maintains; an owner who deletes it
  gets it back on a `--force` re-scaffold.
- Review candidate lists show `verify` as a speculative candidate.
- Multi-host projects link two folders by hand.
- A project that declares a verify-command takes on point 3 (unattended,
  observation on stdout, logs on stderr, a result line, a wrapped runner's
  pre-check and report); a fault the runner files as a failed test still
  reads as `fail`. Stubs written before the key ships never gain it (point 4).
- Existing projects get no stub automatically; they copy the template until a
  `migrate` step is asked for.
- A change can edit the skill that produced its own `verify` evidence (point 5).
- Three jig skill bodies (tdd-loop, bug-fix, spec-workflow) and both primer
  templates each carry one more sentence to keep true.

## Assumptions

- **Hosts load a SKILL.md with an extra top-level key** (once the key ships).
  Partial evidence only: `user-invocable: true` in jig's Codex and Copilot
  packages (`hosts/codex/plugins/jig/skills/tdd-loop/SKILL.md:11`) and
  Copilot's builtins (spike 113-01 AC2). Kill criterion 2 probes it.
- **Project-skill folders per host** come from jig's shipped discovery code
  and the 113-01 spike (`copilot skill --help`, CLI 1.0.84), not a fresh probe.
- **Agents use a project `verify` skill before a commit when its description
  and jig's pointers (point 2) say to.** Reported by the post for Claude Code,
  where it may rest on the commit gate this ADR leaves out (Context); not
  probed for any host. Because point 4 makes a wrong stub permanent, 128-01
  probes it ahead of the stub: plain and tdd-loop arms ask for the commit in
  a later turn, the cue the description keys on (the tdd-loop arm shows use
  through tdd-loop only); a bug-fix arm commits on its own with no
  commit-worded turn, Option D's feared case. Use is read from traces or the
  filesystem, never the agent's report (`docs/memory/learnings.md:247-281`).
- **Scripts follow point 3, and runners seldom file environment faults as
  failed tests** (once a project declares the key). A catch-all
  `verify: fail`, or a wrapper keyed on the runner's exit status, brings
  ADR-0068's ambiguity back; a script that prints no line fails safe; one
  that logs to stdout is judged on its logs. The rate of each is unknown
  (kill criterion 4).
- **servo 049 can work with a whole-app command** (no per-case input). servo
  049-01 is drafted to point 3 (AC2-AC3), not to a real project (Context).
  Not built, so unproven; it waits on the same servo trigger as the key.

## Kill criteria

- Projects leave the stub unfilled: if the first three projects that adopt it
  show no filled Boot section after their first five `DONE` slices, stop
  writing the stub and keep the contract as documentation.
- A host refuses to load a SKILL.md with `verify-command:` and nesting it
  under `metadata:` does not fix it (probed by the slice that adds the key,
  point 4): move the command to `.jig/verify-command` (Option C) and keep the
  skill for the prose.
- Agents on a host don't use the filled skill before committing. Signal:
  128-01's use-before-commit probe, run before the build and re-run on the
  shipped stub and pointers (128-01 verification scenario). Threshold:
  on a host, the plain sessions (best arm), the tdd-loop sessions or the
  bug-fix sessions fall under 3 of 5 using the skill before their commit.
  Then the skill is the wrong carrier on that host: revisit B or C there, or
  take the result to whoever picks up the commit gate.
- Point 3 misclassifies runs, or servo 049-01 cannot work with it. Read only
  once the key ships (point 4); if servo's trigger never fires, no stub
  carries the key and there is nothing to read. Signals: the key slice's
  wrapped-runner fixture, servo 049-01's tests, and servo's first 10
  `verify: fail` and first 10 `verify: pass` rows from real projects, each
  marked by hand from its kept tail (049-01 AC3): a fail row as a real failed
  test or a fault the runner filed as one (a browser or worker crash,
  connection refused, the app exiting); a pass row's judged stdout as an
  observation or a log (a score under the eval's frozen `threshold` is a
  quality finding only over an observation). An unclear tail counts as a
  fault or a log. A failed pre-check or a report with no failed test read as
  `fail`, or a failed check read as could-not-run, from a command that
  follows point 3: fix point 3 and the stub's comment before more projects
  adopt it. More than 2 of 10 fail rows faults: first check that the
  consumer ran the repeat; if it did, take the count to the owner with the
  options not chosen (an ADR-0005 exception for verify rows, or dropping the
  machine half). More than 2 of 10 pass rows logs: take the count to the
  owner with the stdout option not chosen (Open questions). servo fails it
  when closing its gap needs input no opt-in extension can express without
  every project implementing it. servo's 300 s whole-oracle limit times out
  a slow failing run or several verify cases as `env_error`, which fails
  safe (servo `skills/quality-gate/gate.py:79`).

## Open questions

- **Accept, revise the stub's unfilled rule, or park?** **Resolved (owner,
  2026-12-24):** park it — leave this ADR Proposed and unaccepted, with the
  finding recorded under Status, and set all of spec 128 `DEFERRED`. Not
  chosen: an unfilled stub that the agent fills from what it just ran, or a
  pre-build probe of filling an unfilled stub.

- **One file across hosts, or one per host?** (R-002.) Should scaffold-init
  write both folders when a project declares two hosts?
  **Resolved (owner, 2026-12-21):** one file in the scaffolding host's folder
  plus a documented link for a second host; scaffold-init does not write both.
- **Top-level `verify-command:` or `metadata.verify-command`?** The open
  Agent Skills format is understood to allow a free-form `metadata` map (not
  verified here); every jig SKILL.md uses flat keys.
  **Resolved (owner, 2026-12-21):** decided by the host probe, as drafted;
  since 2026-12-23 that probe runs in the slice that adds the key (below).
- **Per-case input, a served app or a URL for servo.** Out of scope: servo
  049-01 needs none, servo design-eval would. An opt-in `{input}` placeholder
  like `.jig/test-command`'s `{test}` (`tdd.py:46-47`, bug 021) would keep
  per-case input optional; not built until a servo spec asks.
- **Is the verify skill a protected check definition?** A change could edit
  the check that judges it (R-002 mechanism 9); ADR-0082's scope.
  **Resolved (owner, 2026-12-21):** not protected for now — supersedes the
  earlier answer; agents keep the skill current. Protection is revisited when
  a consumer scores work with the verify skill (e.g. servo spec 049's
  candidate gather), at which point it is read from the base.
  Why: protection puts every fill-in and update under a don't-self-edit rule
  (`hooks/scripts/lib/protected_paths.py:117-123`,
  `skills/scaffold-init/governance.py:153-154`), and it guards little while
  the skill is not a gate (point 5) and no jig helper reads it. The revisit
  is servo 049-01's DoR item, decided before 049-01 leaves DRAFT (servo
  `docs/specs/049-verify-skill-candidate-gather/slice-01-verify-candidate-gather.md:30-37`).
- **Existing projects.** A `migrate` step that seeds the stub, mirroring
  `seed-decisions`, once someone asks.
- **What field signal replaces the probe?** The probe is a few synthetic
  sessions; nothing spec 128 builds sees pre-commit use in real sessions. A
  commit gate's refusal counts (ADR-0070) would, once someone owns that gate.
- **How does a wrapped runner's crash avoid reading as 0.0?** (servo ADR-0005
  clause 5; the runner exits 1 for a failed test and a crash alike.)
  **Resolved (owner, 2026-12-22):** the runner's own report decides `fail`,
  and servo keeps the output tail on a `verify: fail` row (point 3, with its
  named residual). ADR-0005 is not amended; the machine half stays.
- **What is a verify command's stdout for?** servo 049 judges it (049-01 AC2).
  **Resolved (owner, 2026-12-22):** stdout = observation (point 3); a
  consumer may judge it, and servo 049 keeps judging it. Not chosen: stdout
  as evidence only, with servo scoring verify rows pass/fail.
- **What does the stub carry while point 3 has no real consumer?** (Context.)
  **Resolved (owner, 2026-12-23):** prose stub now, key later (point 4);
  point 3 stays the contract, and a project may add the key by hand before
  servo's trigger fires. Not chosen: the key now, with a time-bounded kill
  criterion.
