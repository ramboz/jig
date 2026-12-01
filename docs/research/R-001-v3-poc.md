---
status: OPEN
topic: A thinner jig interface with existing deterministic checks
created: 2026-12-01
related:
  - ../releases/v3-poc.md
  - ../specs/125-v3-poc/spec.md
---

# R-001: Can jig become easier to use without losing useful checks?

Jig's workflow ideas still look useful. We don't yet know how much of the
current interface people need to get that value. This investigation compares
current jig with thinner defaults backed initially by the same deterministic
checks. It does not propose a rewrite.

**Start or resume:** [spec 125 work list](../specs/125-v3-poc/tasks.md).
The [release](../releases/v3-poc.md) is a candidate. The implementation and
evaluation are not ready to run.

## Question

Can a smaller entry point preserve correctness, honest completion, existing
behavior and useful handoffs while reducing total operating effort? Which
parts of the present process earn their cost?

## Sources / findings

### Two independent assessments

GPT-6.1 Sol and Claude Opus 5.5 independently reviewed
[`ramboz/jig@18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4`](https://github.com/ramboz/jig/tree/18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4)
on December 1, 2026. Neither consulted the other's assessment. This note
preserves their decision-relevant findings and the later synthesis. It is
not a third independent audit.

Both support evolutionary simplification. Acceptance criteria, vertical
delivery, independent review, durable decisions and reconciliation remain
useful as hosts improve. Both distinguish those practices from their current
representation in numbered files, state transitions and review records.
Neither found enough evidence for a ground-up rewrite or language change.

| Question | Sol's assessment | Opus's assessment |
|---|---|---|
| Default experience | Test a smaller skills-first entry backed by useful checks. | Cut more aggressively, toward roughly 5-7 short skills and templates. |
| Full governed workflow | Keep it available for projects needing durable evidence and handoffs. | Make much of it optional or retire it if usage does not justify it. |
| Deterministic checks | Preserve tested refusal behavior; prose does not provide equivalent enforcement. | Retain a smaller optional kernel; skills alone remain advisory. |
| Host packaging | Adapters and drift checks have demonstrated value. | Investigate collapsing rendered trees if live host support permits it. |
| Rewrite | Consider only after a simpler contract wins and existing code demonstrably prevents delivery. | Prefer a subtraction release; rewrite only after showing extraction is impractical. |

Opus proposed making claims, reservations and governance optional for some
users. That is a hypothesis, not a deletion mandate. These cases do not test
concurrent work or governance well enough to justify removing those protections.
The owner's confirmed experiment also excludes a pure-skills/no-scripts arm.
Earlier three-arm suggestions in the reviews and extracted packet are superseded
by the two-profile comparison in [spec 125](../specs/125-v3-poc/spec.md).

### What the reviews actually establish

The reports identify concrete omission-prevention checks. Sol traced required
review passes and transition refusal at
[`review_evidence.py:265-317`](https://github.com/ramboz/jig/blob/18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4/skills/_common/review_evidence.py#L265-L317)
and
[`workflow.py:1148-1213`](https://github.com/ramboz/jig/blob/18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4/skills/spec-workflow/workflow.py#L1148-L1213).
The bug workflow distinguishes a failing regression test from an environment
failure before fixing:
[`bug.py:947-969`](https://github.com/ramboz/jig/blob/18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4/skills/bug-fix/bug.py#L947-L969).
These are source-grounded properties at the reviewed revision, not measured
benefits for adopters.

Sol reported 125 passing tests in the sampled review-evidence module and a
passing host-package drift check. Opus reported roughly 48,000 non-test Python
lines, 87,000 test lines, 410 rendered host files and a 73 KB central workflow
skill. Those are historical review receipts, not counts or tests repeated by
this documentation setup. Size makes investigation reasonable; it does not
establish waste or causation.

Both warn that record presence and a passing verdict are narrower guarantees
than software correctness or insightful review. Both found the Python
implementation itself a weak rewrite argument. Changing language would leave
the state model, parsing, host differences and maintenance obligations.

One baseline correction matters: plugin-managed machinery is already the
default; in-repo ownership is opt-in. See the reviewed
[vision, lines 61-78](https://github.com/ramboz/jig/blob/18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4/docs/product-vision.md#L61-L78).
Stopping default vendoring would not be a new simplification.

### Evidence we still don't have

Neither review included external-adopter interviews, onboarding completion
data, controlled quality/cost comparisons or observed human correction time.
Dogfooding shows personal usefulness, not broad demand or broad rejection.
The reviewers proposed different samples and tolerances. Those numbers were
suggestions, not measured results or agreed launch criteria. A universal
numeric context-degradation threshold was not established.

### Official platform sources

These public pages were retrieved on December 1, 2026. They describe platform
capabilities, not proof that the installed runtime supports this experiment.

| Source | Relevant finding | Limit |
|---|---|---|
| [GitHub: agent skills](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | Skills can contain instructions, scripts and resources. Support spans several Copilot surfaces. | Skill locations and support vary by surface. |
| [GitHub: hooks](https://docs.github.com/en/copilot/concepts/customizations/hooks) | Hooks execute code; `preToolUse` can approve or deny execution. | Events and payloads differ between surfaces. |
| [GitHub: CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference) | Documents `--model`, `-p`, `--no-auto-update` and `--output-format json` (JSONL). | Flags do not establish local binary availability, permissions, model access or complete usage reporting. |
| [GitHub: CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) | Supplies the broader command reference and links to programmatic execution. | The selected executable still needs a version/help/provenance check. |
| [Claude Code: skills](https://code.claude.com/docs/en/skills) | Skills support progressive loading, supporting resources and scripts. | Shared skill format does not establish interchangeable hooks or agent behavior. |

These findings support testing a thinner public interface. They do not prove
hosts replace jig's project-specific review/evidence semantics. Codex runtime
equivalence was not established by this investigation.

### Installed execution boundaries

The installed servo `agent-loop`, `quality-gate` and `eval-authoring` skill
contracts were read during setup. Their upstream home is
[`ramboz/servo`](https://github.com/ramboz/servo). Recheck installed build identity
before execution; this note does not freeze that installation.

- Native `agent-loop --host copilot` is explicitly unsupported and refuses with
  `native_capability_unavailable`. Its default remains Claude. Do not silently
  switch host, promise a supported Copilot loop, or use relaxed limits to evade
  the refusal.
- Standalone `quality-gate` supports an external driver and returns a closed
  `0` pass / `1` below-threshold / `2` environment-error result. A trusted grading
  target and a small replay driver still have to be built.
- Native generic eval authoring can use frozen `component-file-utf8-v1`
  candidate-file inputs. That is a text-scoring component interface, not a
  system-under-test runner. Human curation, rubric approval and freeze remain
  required. Unsupported transports must not fall back silently.
- Native evaluated spend can be unknown. Record `cost_usd: null`, never zero;
  do not promise a hard USD ceiling for unpriced work.

The standalone `copilot` executable was not on the setup shell's PATH.
Executable selection, permission/auth readiness and available model IDs remain
unresolved. No installation, credential copying or trial was performed.
Jig has no `.servo/` directory or matching
`docs/servo/release-signals/v3-poc.md` at setup. Servo release evidence is
**not evaluated**. No runtime was scaffolded to fill that gap.

## Extracted case packet

Five normalized prompt drafts were extracted from historical Claude and
Copilot work. No whole transcripts, private feasibility documents, accounts,
auth instructions or session-local paths are retained here. The original
extraction verified public repository/commit identities. This setup preserves
those receipts; it did not replay the tasks.

| ID / candidate prompt | Source host and boundary | Starting repository and commit | Remaining setup |
|---|---|---|---|
| [H01: typed outcome](R-001-v3-poc/input/H01-typed-outcome.md) | Claude, Nov 12, 2026; coordinator kickoff after synchronization | `ramboz/servo@1c995e258adbb8d2f660867bc9526c0e6b755c60` | Offline source/dependencies, bounded driver fixtures, independent checks |
| [H02: Canvas startup](R-001-v3-poc/input/H02-canvas-startup.md) | Copilot, Nov 4, 2026; coordinator relay of a user bug report | `markszulc/frescopa26@d87cb280d0653966d699a8ce5dcda38966daac7c` | Public producer/SDK fixtures, browser dependencies, production-bootstrap and negative checks |
| [H03: custom command](R-001-v3-poc/input/H03-custom-test-command.md) | Claude, Nov 20-25, 2026; coordinator kickoff with an owner scope decision | `ramboz/jig@87610a934f8e5da0fcc1486cafebdae0bef33b89` | Command/report fixtures, downstream-consumer checks, self-hosting isolation |
| [H04: interrupted fix](R-001-v3-poc/input/H04-interrupted-handoff.md) | Claude, Nov 20, 2026; quota-stop claims followed by a peer resume relay | `ramboz/jig@4e0a89479b8d0241dada93196bdf4a62352611a8` | Neutral prior-state fixture, completed/pending checks, claim/path and runtime isolation |
| [H05: frame gate](R-001-v3-poc/input/H05-frame-gate.md) | Claude, Nov 20, 2026; initial coordinator kickoff; reserve case | `ramboz/jig@87610a934f8e5da0fcc1486cafebdae0bef33b89` | Disposable slice/verdict fixtures and independent transition checks |

H04 and H05 belong to the same `jig-frame-gate` family. Keep them in the same
development/held-out partition. H05 can replace H04 under an approved protocol;
it cannot become a fifth independent example.

H02 is the first development case because it crosses a real application
producer/consumer boundary. H01 is adjacent tooling; H03-H05 are self-hosted jig
tasks. This purposive sample is tooling-heavy and does not represent adopters.

**Candidate boundary:** export only the selected prompt, its prepared source
snapshot and approved factual fixtures/guidance. This research note, the full
packet, solution history and
[evaluator-only notes](R-001-v3-poc/hidden/evaluator-notes.md) stay outside
candidate authority. A directory named `hidden` is a label, not isolation.
OS/filesystem enforcement is part of the unbuilt first slice.

## Options / pros & cons

| Direction | Useful test | Main cost |
|---|---|---|
| Current jig | Establish a fresh baseline with the actual current checks and review policy. | More process/context may cost time and usage. |
| Thinner defaults, existing checks | Test whether a smaller interface can retain outcomes at lower operating effort. | Old instructions/hooks can contaminate the comparison; multiple modes can confuse users. |
| Broader subtraction or replacement | Investigate later if measured benefits justify it. | Untested removal can discard hard-won behavior. |

Only the first two are in this experiment. A language rewrite, pure-skills arm
and removal of concurrency/governance protections are outside scope.

## Open questions

Time, attention and spend appetite remain **TBD**. The proposed worker is Sol;
the proposed evaluator is Opus 5.5. Neither available IDs nor a rubric/reviewer
policy have been frozen or approved. Pinning an ID and CLI version does not
freeze server-side model behavior.

A directional pilot of 4 cases x 2 profiles x 3 repeats = 24 scored trials is a
proposal. H02 development results must be separated from held-out results.
Pilot size, practical decision tolerances, replacement/retry policy and human
observation plan require approval before launch. There is no measured result.

## Conclusion

Open. The next useful evidence is one isolated current-jig H02 replay with a
trusted score, complete state/usage and a truthful completion assessment.
Broader baselines and a prototype wait for that path to work.

Promoted to: no product or architecture decision. The bounded experiment has a
[draft JIG handoff](../specs/125-v3-poc/spec.md); this research question remains open.
