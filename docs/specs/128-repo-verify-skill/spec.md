---
status: DRAFT
skill: scaffold-init
use_cases: [UC-1, UC-5, UC-7, UC-15]
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 128: Repo-verify skill

> Implements [ADR-0073](../../decisions/adr-0073-repo-verify-skill-contract.md)
> (Proposed). Investigation record:
> [R-002](../../research/R-002-claude-code-verification-assessment.md)
> (mechanism 4). **Status: parked (owner, 2026-12-24)** — ADR-0073 is left
> Proposed and unaccepted (see its Status), and every slice is `DEFERRED`;
> 128-01's resolution trigger says what re-opens it. Reserved on 2026-11-21 via `workflow.py new
> --no-push`; the number is provisional until merged.

## Overview

Give every project one place that says how to run the app: a project-owned
skill named `verify` with Boot, Drive, Inspect, Teardown and Known flaky
sections. scaffold-init writes a stub once and never touches it again; jig's
commit-bearing flows (tdd-loop, bug-fix, spec-workflow's closing steps) and
the scaffolded primer point the agent at it before a commit; jig's own
repository gets a filled one; and the slice template and compliance review
point runtime evidence at it. The optional `verify-command:` a machine can
call (ADR-0073 point 3) is not in the stub until servo's real-consumer
trigger fires (ADR-0073 point 4).

Today each slice that needs runtime proof works out from scratch how to boot
and drive the app, inside its optional verification scenario
([spec 118](../118-behavioral-verification-pilot/spec.md)). The only per-repo
command jig knows is `.jig/test-command` (`skills/tdd-loop/tdd.py:170-174`),
which runs unit tests, not the app.

**How this relates to spec 118.** 118's non-goals read: "no new skill,
lifecycle state, gate, frontmatter field, parser, runner, wiki sync,
authentication system, or universal end-to-end test mandate." Its Evaluation
section deferred the next step to "a later real-project review … before
considering stronger enforcement." This spec is a deliberate revisit of one
part of that line, recorded in ADR-0073, and it stays inside the rest:

- **Not a new jig skill.** Nothing is added under `skills/`, to
  `scaffold._TIER_SKILLS`, or to any host package. The stub is a template that
  scaffold-init writes into the project, after which the project owns it.
- **Not a gate.** Nothing refuses a transition, review or commit because the
  skill is missing, unfilled or failing.
- **Not a runner in jig.** jig never runs a project's verify steps; the
  project's agent runs the skill. The one exception is jig's own repository,
  where jig is the project.
- **No new slice frontmatter field and no parser.** 128-03 adds one optional
  line to the scenario body, read by the reviewer and by 149's existing
  scenario reading in the stamp renderer.
- **No mandate.** An unfilled stub reports `not-run`, which spec 118 already
  treats as "not a pass", not as a failure.

**Non-goals.** No commit gate for verify runs. That gate is the strongest
lever on whether the skill gets used before a commit, and it is still unowned
(spec 125 supplies modes only; R-002 open questions); 128-01's pointers are
the cheap substitute. No new stamp writer: ADR-0073 defines what earns
ADR-0083's `Verified-by: verify` token, and 128-03 adds the rule to 149's
renderer, which emits it. No seeding of
existing projects — they copy the template by hand until a `migrate` step is
asked for (ADR-0073 Open questions). No `verify-command:` key, in the stub
or in jig's own skill, and no per-case input for servo: the key waits on
servo's real-consumer trigger (ADR-0073 point 4). No protected-path entry for
the skill: agents keep it current, and servo 049-01's DoR decides protection
before servo scores with it (ADR-0073 Open questions). No Codex or Copilot
run of jig's own verify journey in 128-02 (Claude plugin mode first).

## Assumptions

<!-- Spec 064-02 / ADR-0020 — grounding-by-probe (risk-gated). -->

- **A1 — project-skill folders (grounded in shipped code and the 113-01
  spike, not re-probed).** Claude Code reads `.claude/skills/`, Codex reads
  `.agents/skills/` (`skills/_common/skill_discovery.py:54-74`,
  `skills/scaffold-init/scaffold.py:1352-1353`); Copilot CLI reads
  `.github/skills/`, `.agents/skills/` and `.claude/skills/`
  ([113-01](../113-copilot-third-host/slice-01-copilot-contract-spike.md)
  AC2). So 128-01 writes `.claude/skills/verify/` for Claude and Copilot and
  `.agents/skills/verify/` for Codex.
- **A2 — no unknown frontmatter key yet (not needed).** The stub and jig's
  own skill carry only `name` and `description` (ADR-0073 point 4), so no
  host must load an unknown key. Probing one moves to the later slice that
  adds `verify-command:` (ADR-0073 kill criterion 2).
- **A3 — the discovery invariant is pinned only for the jig copy
  (grounded).** `ScaffoldExclusionInvariantTest`
  (`skills/_common/test_skill_discovery.py:499`) runs
  `scaffold._copy_skills_and_agents`, not `scaffold()`, so a stub written by
  `scaffold()` does not break it; the docstring claim at
  `skill_discovery.py:23-29` does become inaccurate and 128-01 corrects it.
- **A4 — the scaffold contract ignores unprefixed skill folders (grounded).**
  `scripts/scaffold_contract.py:153-156` walks only `jig-*` folders, so
  `verify_install.py --mode scaffold` neither requires nor rejects the stub.
- **A5 — `scripts/` does not ship (grounded).** `claude_install_smoke.py`
  guards that "no dev-only dirs — scripts/docs/tests — leak in" to the Claude
  package, so jig's own journey script in 128-02 is repo-local tooling.
- **A6 — the compliance block has room (grounded).** The current block is 838
  characters (measured 2026-11-21); 118's test bounds it at 1,400 with its
  marker (`skills/spec-workflow/test_behavioral_verification.py:158`).
- **A7 — an agent uses the project skill before committing (unverified).**
  Reported by the post for Claude Code, alongside a commit gate that blocks a
  commit when the session lacked `/verify` (R-002 mechanism 11) and that this
  spec does not build; not probed on any host. A skill description matches
  the task, not the step of committing, so 128-01 adds pointers from the
  commit-bearing flows and runs a use-before-commit probe in its DoR, read
  from traces or the filesystem, before the stub is built: plain and tdd-loop
  arms ask for the commit in a later turn (the cue the description keys on),
  and a bug-fix arm commits on its own with no commit-worded turn. ADR-0073
  kill criterion 3 reads the same probe, re-run after the build.

## Decomposition

**SPIDR (Spike / Paths / Interfaces / Data / Rules).** Three slices, each with
its own observable result:

- **128-01 (Interfaces):** the contract reaches users — scaffold-init writes a
  host-neutral, never-overwritten stub, jig's commit-bearing flows
  and the primer point at it, and discovery treats it as the project's own
  skill.
- **128-02 (Paths):** jig's own happy path — a filled verify skill whose
  command scaffolds a throwaway project and drives real helpers through one
  slice's lifecycle.
- **128-03 (Rules):** the slice template, spec-workflow and the compliance
  review point runtime evidence at the verify skill, and a scenario says
  whether its evidence came through it; the slice also adds the `verify`
  stamp rule to 149's renderer.

No Spike: the open host question (A7) is a probe in 128-01's DoR, not an
investigation. Adding `verify-command:` to the stub is no slice here; it
waits on servo's trigger (ADR-0073 point 4). **Anti-horizontal-phasing:**
128-01 alone gives new projects the skill; 128-02 alone gives jig
contributors a real end-to-end check; 128-03 alone makes existing scenarios
name their source. 128-02 and 128-03 depend on
128-01 only for the contract's shape; 128-03 also depends on 149-03, whose
renderer it extends.

## Slices

- [128-01 — scaffold-writes-verify-stub](slice-01-scaffold-writes-verify-stub.md) — **DEFERRED (parked).** scaffold-init writes a host-neutral `verify` stub once; commit-bearing flows point at it; discovery tiers it as the project's own skill.
- [128-02 — jig-verifies-itself](slice-02-jig-verifies-itself.md) — **DEFERRED (parked).** jig's own verify skill scaffolds a throwaway project and drives real helpers through a slice's lifecycle.
- [128-03 — scenarios-name-the-verify-skill](slice-03-scenarios-name-the-verify-skill.md) — **DEFERRED (parked).** template, spec-workflow and compliance review point runtime evidence at the verify skill.
