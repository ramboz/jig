---
status: Proposed
dependencies: [adr-0040]
last_verified: 2026-12-21
frame_review: true
---

# ADR-0073: A repo-owned verify skill is the run-the-app contract

## Status

Proposed (2026-11-21)

## Context

Investigation record: [R-002](../research/R-002-claude-code-verification-assessment.md)
(mechanism 4, plus the end-to-end half of mechanism 3). The Claude Code team's
post says "Running the app end to end matters more than tests." Its practice is
to "create a skill called verify. Put it in a .claude/skills/ folder in your
repo, as close to the relevant code as you can", so that "Claude knows to use
the verify skill before committing changes." The skill is the smoke-test
harness, so it has to be fast and reliable, and it is where the agent gets its
hands and eyes: a browser over the Chrome DevTools Protocol (CDP), a device
simulator, an API harness. A feature map can double as the agent's rubric.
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

**A consumer is waiting.** servo's `_gather_candidate`
(`ramboz/servo` `skills/eval-authoring/score.py:415-429`) is "a documented,
deliberately-unbuilt seam" that raises `EnvError` rather than score a
placeholder; servo's refinement-todo entry "eval-authoring — candidate-gather
(running the system under test) is unbuilt" (servo
`docs/refinement-todo.md:862`) waits for a first real consumer. servo spec 049
plans to use a project's verify skill there. servo's nearest working shape is
content-fidelity's command source: an argv list, run from the project root,
exit 0 required, stdout as the output, anything else an `EnvError` (servo
`skills/content-fidelity/score.py:125-161`). **Known residual:** the wait is
partly circular. The seam was written to run the system under test on
`case["input"]` (servo `score.py:415-418`), and servo 049-01 drops per-case
input to fit point 3 (049-01 AC2), so 049 shows the contract is usable, not
that it is what the seam was built for; kill criterion 4 and the per-case
open question carry that gap.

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
  fool. servo 049 has nothing to call.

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
  used. One file holds both the agent's know-how and the machine entry point,
  so they cannot drift apart. Gives servo 049 a command without making every
  project write one.
- **Cons:** No single folder reaches all three hosts (see Context). An
  unprefixed scaffolded skill changes the discovery invariant's wording and
  shows up in review candidate lists. Relies on each host loading a SKILL.md
  with one extra frontmatter key (an assumption, below). A description is
  matched against the task ("add a filter"), not the step of committing, so on
  its own it may not get the skill used before a commit — C's con again. A stub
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

**Option D.** It is the only option that gives the agent the know-how on
demand and gives a machine a command, in one file the project owns. A pays the
re-derivation cost on every slice. B pays context on every turn and has
nothing to call. C has the command but not the know-how, and would still need
a skill to get used. E makes jig maintain knowledge that belongs to the
project. D's costs (two possible folders, one unprefixed skill in discovery,
an unprobed frontmatter key) are each small and handled below. D's weak point
is getting used before a commit, so D also takes B's one cheap part — a
one-line primer pointer, not a section — and adds pointers from jig's own
flows that end in a commit (point 2). Neither is a gate, and neither is as
strong as the post's commit gate, which stays unowned (point 5).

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
   at the skill where its own flows reach a commit, before DONE: tdd-loop
   after green, bug-fix before the fix is committed, and spec-workflow's
   closing steps just before `transition … DONE`, the last step where a run
   can still earn point 5's `verify` token (ADR-0083 §4 writes the stamp at
   DONE) and a `verify: fail` can still send the slice back to `IN_PROGRESS`.
   slice-land, whose flow starts after DONE
   (`skills/slice-land/SKILL.md:202-205`), gets none. Each says in one
   sentence to run the project's `verify` skill when the change affects what
   the app does, and that an absent or unfilled skill means `not-run` and
   blocks nothing. The scaffolded primer gets one line saying the same, unless
   128-01's probe shows it adds nothing over the description (a primer line
   costs context every turn).
3. **Machine entry point (optional):** frontmatter `verify-command:` holds one
   command line, split the way `.jig/test-command` is (`shlex.split`,
   `tdd.py:413`), run from the repository root. It runs unattended, because
   servo scores with no agent present (servo
   `docs/decisions/adr-0032-design-eval-capture-providers.md:187-190`): it
   boots and tears down what it needs itself, uses no prompt, agent or MCP
   tool, and exits on its own within minutes; a run a consumer stops at its
   time limit (servo 049-01 AC2: 180 s) could not run. The body's Drive steps
   may use the agent's tools; the command may not. Its result is a line on
   stdout, not the exit status: the last stdout line that starts `verify:`.
   `verify: pass` with exit `0` is a pass; `verify: fail` is read as a check
   that ran and failed, whatever the exit status; anything else — no such line,
   another value, or `verify: pass` with a non-zero exit — means the check
   could not run (spec 118's `environment-error`). stdout and stderr are the
   evidence. Absent or empty means `not-run`, never pass. A consumer must not
   pass extra arguments unless a later revision of this contract says how
   (see Open questions).
   **Why a line, and where ADR-0068's ambiguity remains.**
   [ADR-0068](./adr-0068-no-per-framework-runner-adapters.md) keeps exit `1`
   as red although a crash also exits 1, because runners use it and a marker
   line would need a wrapper around each (`adr-0068:140-145`). A
   verify-command is a project script, so it can print the line: one doing
   its own checks prints none when it crashes, and `make`'s exit 2 on a
   failed recipe needs no wrapper. The commonest script, though, wraps a
   runner (Playwright, Cypress, jest; spec 118 says to reuse them,
   `skills/spec-workflow/SKILL.md:377-388`) that exits 1 for a failed test
   and its own crash alike. So the stub tells it to check what it can first
   (the app boots, a health check passes, the browser or tool is present) and
   exit with no result line if not. After that, a crash inside the runner
   still prints `verify: fail`, and the line cannot tell it from a failed
   check. servo 049-01 AC3 scores it 0.0. That is acceptable after the
   pre-check: it fails closed (a 0.0 can stop a gate, never pass one), if
   servo keeps the run's output with the score so its loop is not sent after
   a silent zero (servo `docs/decisions/adr-0005-eval-oracle-component.md:128`).
4. **Ownership:** scaffold-init writes the stub once, only when no `verify`
   skill exists in either project folder, and never overwrites or updates it —
   not on `--force` re-scaffold, not on `migrate copy-machinery`. jig ships the
   stub as a template, never as a loadable skill in any host package, and it
   is not in `scaffold._TIER_SKILLS`. Until it is filled in, the stub
   tells the agent to report runtime verification as `not-run`. Because a
   written stub is never updated, its shape is fixed only after 128-01's
   use-before-commit probe (Assumptions). The project's agents fill it in and
   keep it current like any other project file (128-03 AC2); it is not a
   governance-protected path for now (Open questions).
5. **Not a gate.** Nothing in jig refuses a transition, review or commit
   because the skill is missing, unfilled or failing. Spec 118's scenario and
   compliance block may name it as the way evidence was produced
   ([spec 128](../specs/128-repo-verify-skill/spec.md) slice 03). Whether a
   verify run becomes a gate input is decided by
   [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md), not here.
   **The strongest lever is unowned.** The post's commit gate (Context) is
   the likeliest reason the skill gets used, and no promoted artifact proposes
   it (R-002 open questions, `R-002:174-177`). This ADR does not either;
   point 2's pointers are a cheap, weaker substitute until someone owns it.
   **What earns the `verify` stamp token.**
   [ADR-0083](./adr-0083-commit-bound-verification-evidence.md) §4 reserves
   `Verified-by: verify` for this ADR to define. It is earned by a slice
   verification scenario whose `Produced via:` line names the `verify` skill,
   with every step `pass` and a recorded revision equal to the commit
   `Verified-at` names. That means "run on the same base", not "run on the
   final code": `Verified-at` is HEAD at DONE (ADR-0083 §4) and jig's work is
   committed with its DONE (ADR-0083 option H-7's pros), so an edit after the
   run, such as a review fix, still earns the token; a run on an older base
   does not. The scenario's dirty-change identity is not compared, because
   spec 118's template leaves its shape to prose
   (`templates/docs/specs/slice-template.md:76-78`). A scenario produced any
   other way earns ADR-0083's `scenario` token, not `verify`. Slice 128-03
   adds the rule to spec 149's renderer, which already reads scenarios.
   **What an edit to the skill can change.** The skill is not protected
   (point 4), so one change can edit the skill and the scenario it produced
   and still earn `verify` (R-002 mechanism 9). That is acceptable while the
   stamp is a record, not a gate (ADR-0083 point 6), and nothing scores or
   gates work with the skill (Open questions).
6. **Discovery:** the stub is a genuine project skill, not a jig baseline.
   ADR-0040 D2's rule is unchanged (`jig-` prefix = jig baseline); the module
   docstring's "every skill a scaffold writes is `jig-` prefixed" is corrected
   to name the one user-owned exception.
7. **jig dogfoods it.** jig's own repository gets a filled `verify` skill whose
   command scaffolds a throwaway project from the working tree and drives
   jig's real helpers through a slice's lifecycle — what "run the app" means
   for a plugin.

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
in it. [ADR-0082](./adr-0082-base-anchored-gate-definitions.md) owns how a check
definition is read and checked; its point 2 lets other gates opt in "when they
gain a project-editable definition". This ADR does not opt the skill in: no
jig helper reads it, and nothing scores or gates work with it yet. When
protection is revisited it takes R-002 mechanism 9's shape, a read from the
base, never the change (`R-002:84-87`), which servo spec 049 leaves to servo
spec 045 (servo `docs/specs/049-verify-skill-candidate-gather/spec.md:55-66`).

## Consequences

**Becomes easier:**
- An agent is pointed at one place that says how to run the app, from the
  flows that end in a commit, with one primer line at most in every turn's
  context.
- A slice's verification scenario can point at the skill instead of
  re-describing boot and drive steps.
- servo 049 has a command to call, and a documented `not-run` when a project
  has none.
- jig itself gets checked by running jig, not only by its unit tests.
- Agents keep the skill current as scenarios find new boot, drive or flaky
  steps (128-03 AC2), with no owner-review step in the way.

**Becomes harder:**
- scaffold-init writes one file it never maintains; an owner who deletes it
  gets it back on a `--force` re-scaffold.
- Review candidate lists show `verify` as a speculative candidate.
- Multi-host projects link two folders by hand.
- A verify-command must run unattended, check what it can before calling a
  runner, and end by printing a result line; one that only sets an exit
  status, or waits on the agent or a prompt, reads as could-not-run, and a
  crash inside a wrapped runner still reads as `fail` (point 3).
- Existing projects get no stub automatically; they copy the template until a
  `migrate` step is asked for.
- Until protection is revisited, a change can edit the skill that produced
  its own `verify` evidence (point 5); review of that change is the only
  check.
- Three jig skill bodies (tdd-loop, bug-fix, spec-workflow) and both primer
  templates each carry one more sentence to keep true.

## Assumptions

- **Hosts load a SKILL.md with an extra top-level key.** Partial evidence
  only: jig's Codex and Copilot packages already carry `user-invocable: true`
  (`hosts/codex/plugins/jig/skills/tdd-loop/SKILL.md:11`,
  `hosts/copilot/.github/skills/tdd-loop/SKILL.md:11`), and Copilot's builtin
  skills use that key too (spike 113-01 AC2). No host was probed with an
  arbitrary unknown key; spec 128-01's readiness requires that probe.
- **Project-skill folders per host** come from jig's shipped discovery code
  and the 113-01 spike (`copilot skill --help`, CLI 1.0.84), not a fresh probe.
- **Agents use a project `verify` skill before a commit when its description
  and jig's pointers (point 2) say to.** Reported by the post for Claude Code,
  where it may rest on the commit gate this ADR leaves out (Context); not
  probed for any host. Because point 4 makes a wrong stub permanent in
  adopting projects, 128-01 runs a use-before-commit probe ahead of the stub:
  a task that names the change but not the commit (asked for in a later
  turn), in plain sessions and through tdd-loop, so the description gets no
  cue and point 2's pointers are exercised. Use is read from the session
  trace or the filesystem, never from the agent's report
  (`docs/memory/learnings.md:247-281`).
- **Scripts follow the stub's comment, and crashes past its pre-check are
  rare.** A catch-all that prints `verify: fail` on any error, or a runner
  wrapper with no pre-check, brings ADR-0068's ambiguity back for every
  environment failure. A script that never prints a result line, or leans on
  an app the agent already booted, fails safe (could-not-run). A crash inside
  a runner after the pre-check still reads `fail` (point 3). 128-01's
  wrapped-runner fixture and 128-02's journey exercise the result rule; kill
  criterion 4 fires on a misclassified run or a common residual.
- **servo 049 can work with a whole-app command** (no per-case input). servo
  049-01 is drafted to point 3: one no-argument `verify-command:` from the two
  project folders, `verify: fail` scored as a failed check and every
  could-not-run an `EnvError`. Not yet built, so still unverified in use, and
  for a `verify: fail` it keeps only the result line and exit code (049-01
  AC3), not the output point 3 needs.

## Kill criteria

- Projects leave the stub unfilled: if the first three projects that adopt it
  show no filled Boot section after their first five `DONE` slices, stop
  writing the stub and keep the contract as documentation.
- A host refuses to load the SKILL.md with `verify-command:` and nesting it
  under `metadata:` does not fix it: move the command to `.jig/verify-command`
  (Option C) and keep the skill for the prose.
- Agents on a host don't use the filled skill before committing. Signal:
  128-01's use-before-commit probe, run before the build and re-run on the
  shipped stub and pointers (128-01 verification scenario). Threshold:
  on a host, the plain sessions (best arm) or the sessions run through
  tdd-loop fall under 3 of 5 using the skill before their commit. Then the
  skill is the wrong carrier on that host: revisit B or C there, or take the
  result to whoever picks up the commit gate.
- Point 3 misclassifies runs, or servo 049-01 cannot work with it. Signal:
  128-01's wrapped-runner fixture, 128-02's journey (missing `git`, a crash,
  the mutations), and servo 049-01's tests and first real runs. From a
  command that follows the stub's comment, one could-not-run its pre-check
  covers read as `fail`, one failed check read as could-not-run, or more than
  2 of servo's first 10 `verify: fail` rows whose kept output shows a runner
  crash: fix point 3 and the stub before more projects adopt it (point 4
  never updates a written stub). servo fails it when closing its gap needs
  input no opt-in extension can express without every project implementing it.

## Open questions

- **One file across hosts, or one per host?** (R-002.) This ADR leans to one
  file in the scaffolding host's folder plus a documented link for a second
  host. Should scaffold-init write both folders when a project declares two
  hosts?
  **Resolved (owner, 2026-12-21):** one file in the scaffolding host's folder
  plus a documented link for a second host; scaffold-init does not write both.
- **Top-level `verify-command:` or `metadata.verify-command`?** The open
  Agent Skills format is understood to allow a free-form `metadata` map (not
  verified here); every jig SKILL.md uses flat keys. Decided by the 128-01
  host probe.
  **Resolved (owner, 2026-12-21):** decided by the 128-01 host probe, as
  drafted.
- **Per-case input, a served app or a URL for servo.** Out of scope here:
  servo 049-01 needs none of them, but servo design-eval would. An opt-in
  `{input}` placeholder mirroring `.jig/test-command`'s `{test}`
  (`tdd.py:46-47`, bug 021) would keep per-case input optional. Not built
  until a servo spec asks.
- **Is the verify skill a protected check definition?** A change that edits
  the skill can change the check that judges it (R-002 mechanism 9). Belongs to
  ADR-0082's scope.
  **Resolved (owner, 2026-12-21):** not protected for now — supersedes the
  earlier answer; agents keep the skill current. Protection is revisited when
  a consumer scores work with the verify skill (e.g. servo spec 049's
  candidate gather), at which point it is read from the base.
  Why: protection puts every fill-in and update under a don't-self-edit rule
  (`hooks/scripts/lib/protected_paths.py:117-123`,
  `skills/scaffold-init/governance.py:153-154`), and it guards little while
  the skill is not a gate (point 5) and no jig helper reads it.
- **Existing projects.** A `migrate` step that seeds the stub, mirroring
  `seed-decisions`, once someone asks.
- **What field signal replaces the probe?** The probe is a few synthetic
  sessions. Nothing spec 128 builds sees pre-commit use in real sessions;
  an observe-mode log from a commit gate (ADR-0070) would, once someone owns
  that gate.
