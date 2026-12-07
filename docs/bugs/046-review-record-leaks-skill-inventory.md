---
status: DONE
tier: standard
severity: medium
claimed_by: claude/craft-richer-skill-fixes
regression_test: skills/independent-review/test_review.py::Bug046ReviewRecordSkillInventoryTests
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

# Bug 046: review-record-leaks-skill-inventory

Reported: observed 2026-12-04 in a downstream project on jig 2.18.0. That
project's review records are committed and the repository is public.

## Symptom

After `review.py candidates`, `record-review` for a craft, arch or code-health
pass writes `shown_candidates: [name:tier, …]` into the committed verdict
record. The list holds **every** skill installed on the machine: user-scope
skills, every plugin's skills, and Codex `~/.agents` skills. In the field
case that was 126 names, including work-related personal and marketplace
skills unrelated to the project. Earlier committed records in the same
project held about 61 names each. The same list's other home, the
`.candidates/` sidecar, is git-ignored, both in jig's own `.gitignore` and in
the downstream project's. The review record is not.

## Repro

The hermetic script from bug 045 (fake `HOME`) installs one user-scope skill and
43 plugin skills, then runs:

```
review.py candidates pr_review <spec> 099-01 --pass craft
review.py pr-review --richer-skill pr-review <spec> 099-01 a.py
review.py record-review <spec> 099-01 --pass craft --verdict pass … --summary-file -
→ slice-01-craft.md: shown_candidates: [... 44 entries ...]
```

## Evidence

- `_substrate_lines` (`review.py` ~L871-877) builds `shown` from *all* sidecar
  candidates (`for c in cands if c.get("name")`) and writes them on one
  frontmatter line.
- The only reader of `shown_candidates` is `review_evidence.substrate_anomaly`.
  It keeps entries whose tier is `high-confidence` and drops the rest
  (`review_evidence.py` ~L383-392). Its consumers (the `check-reviews`
  advisory and the `workflow.py` status-board audit) see nothing else. Found
  with `grep -rn shown_candidates skills scripts`.
- jig's own `.gitignore` (L49-51) ignores `docs/specs/*/reviews/.candidates/`,
  saying a sidecar is "Never committed". Its stated reason is that the
  sidecar's machine-specific `applied_path` must stay out of portable
  evidence. The same rule keeps the raw shown set local. `scaffold-init` does not write that rule into a scaffolded
  project's `.gitignore` (`_GITIGNORE_RUNTIME_PATTERNS`, `scaffold.py`
  ~L3438). The field project had added it by hand. A sidecar is left behind,
  and so can be committed there, in three cases: `--non-interactive` at record
  time (bug 045), `candidates` run while config wins (the `config` branch of
  `_substrate_lines` never consumed it), and a cycle abandoned before
  `record-review`.

## Hypotheses

- [ ] H1: the full list is needed for auditability, so it is by design. Falsify by
  enumerating readers. `substrate_anomaly` is the only one, and it discards
  speculative entries. ADR-0040 D3 calibrates the anomaly to the
  high-confidence tier only. Falsified: no consumer needs the speculative names.
- [x] H2 (leading): `_substrate_lines` copies the whole sidecar shown set into
  the committed record when only the high-confidence tier carries meaning.
  Confirm with the repro: the record lists all 44 installed skills.

## Root cause

`_substrate_lines`' `shown` branch serializes every sidecar candidate into
`shown_candidates`. The full recall set is printed to the orchestrator by design
(ADR-0040 D3, "candidates prints the full recall set"). It was never meant to
be committed: its durable consumer needs only the high-confidence tier plus
`applied_skill`. The single writer is `_substrate_lines`:
`grep -rn "shown_candidates" skills scripts --include='*.py'` returns only it
and test fixtures.

## Repository closure inventory

**Equivalent / convergent logic searched:** `grep -rn "shown_candidates"` and
`grep -rn "candidates\"\]\|get(\"candidates\")"` over `skills/` and `scripts/`.
Writers: `_substrate_lines` only. Readers: `substrate_anomaly` (via
`check-reviews` `_emit_substrate_anomaly_warnings` and `workflow.py`
`_substrate_audit_section`). The sidecar module (`candidate_sidecar.py`) keeps
the full set in its file. That file is git-ignored in jig itself but not in a
scaffolded project, so it is private only while it is consumed or ignored.
Also searched: `grep -rn "reviews/.candidates" skills scripts .gitignore` for
the ignore rules, and `grep -n "consume(" skills/independent-review/review.py`
for the places a sidecar is consumed (only the `shown` branch).

**Relevant history inspected:** `git log -S'shown_candidates' --oneline --
skills/independent-review/review.py skills/_common/review_evidence.py` shows a
single squash commit, `86632257` (spec 096, PR #194; slice 096-05 "Records
`applied_skill` + `shown_candidates` (name:tier)"). No later code change. The
repo-wide `-S` hits after it are review records that contain the field.

**Affected call sites:** `_substrate_lines` (writer; its `config` branch
also decides whether a sidecar outlives the cycle); `run_candidates` (writes
the sidecar, also when config wins); `substrate_anomaly` (reader); the
`check-reviews` advisory and status-board audit (indirect readers);
`scaffold.py` `_GITIGNORE_RUNTIME_PATTERNS` (what a scaffolded project
ignores). The `hosts/*` generated copies are regenerated by
`scripts/build_host_packages.py`.

**Reuse decision:** change the one writer in place. Record the
high-confidence entries (the anomaly's whole reference class), keep
`applied_skill`, and add a `shown_speculative_count` so the record still says
how big the shown set was without naming it. Reuse the existing
`candidate_sidecar.consume` in the `config` branch, and the existing
runtime-pattern list for the scaffolded ignore rule. The reader's contract is
unchanged.

## Fix class

structural_fix

## Fix

`_substrate_lines`' `shown` branch now writes:

```
substrate: shown
applied_skill: <pick | none | unknown>
rejected_pick: <name>            (only when a named pick did not apply; bug 045)
shown_candidates: [<high-confidence entries only, name:tier>]
shown_speculative_count: <N>
```

The speculative tier is counted, never named. A speculative pick still
appears once, as `applied_skill`. The full set stays where it already lived,
in the sidecar, which this same call consumes. The docstring records why.

Three changes keep a leftover sidecar out of a commit:

- the `config` branch of `_substrate_lines` now consumes the sidecar too;
- `scaffold-init` now writes `**/reviews/.candidates/` into a scaffolded
  project's `.gitignore` (`_GITIGNORE_RUNTIME_PATTERNS`);
- bug 045 makes the `shown` branch win over `--non-interactive`, so that path
  consumes it as well.

`review_evidence.substrate_anomaly` now splits an entry on its *last* colon
(`rpartition`). A candidate is named after its SKILL.md's frontmatter `name`,
and plugin skills often namespace it (servo's are named `servo:agent-loop`
and so on), so `servo:judge:high-confidence` was read as the name `servo`, and
the anomaly never matched it against `applied_skill`. With only high-confidence entries left in the
record, those are the entries that must parse.

**Residual exposure, stated plainly:** a committed record still names the
high-confidence candidates, and those can be personal skills (in the field
case, the user's own `pr-review` and `arch-review`). That is the anomaly's
reference class, so dropping it would blind the anomaly (ADR-0040 D3).
Typically there are one or two such names, against 61 to 126 before. The
regenerated status board's "Richer-skill selection audit" also commits the
declined high-confidence names and `applied_skill` (which can be a
speculative pick). Those are the same names, never the inventory.

Note for the owner: slice 096-05's text says the record "Records
`applied_skill` + `shown_candidates` (name:tier)". The field keeps its name and
its `name:tier` shape and now holds the high-confidence tier only. This record
does not amend the closed slice (that needs owner approval, spec 102).

## Call-site closure

**Disposition per affected site:**

- `_substrate_lines` (the only writer) — **changed**; covered by
  `Bug046ReviewRecordSkillInventoryTests`.
- `_substrate_lines` `config` branch — **changed** (consumes the sidecar);
  covered by `test_config_branch_consumes_the_sidecar`.
- `run_candidates` — **left alone**. It still writes the full set to the
  sidecar under config, which ADR-0040 D3 requires (the full recall set is
  printed and kept); the `config` branch now cleans it up.
- `review_evidence.substrate_anomaly` (the only reader) — **changed**
  (`rpartition` for `plugin:skill` names); covered by
  `test_namespaced_plugin_name_keeps_its_colon`. It already read only
  high-confidence entries, and
  `test_anomaly_still_sees_declined_high_confidence` proves it still sees a
  declined high-confidence candidate.
- `scaffold.py` `_GITIGNORE_RUNTIME_PATTERNS` — **changed** (adds
  `**/reviews/.candidates/`); covered by the existing runtime-state tests in
  `test_scaffold.py`, whose `RUNTIME_PATHS` gains the pattern. Projects
  already scaffolded get it the next time their managed `.gitignore` block is
  rewritten.
- `check-reviews` advisory and the `workflow.py` status-board audit —
  **left alone**. Both read through `substrate_anomaly`; the existing
  `SubstrateRecordAndConsumerTests` and `test_workflow.py` audit tests still pass.
- `hosts/*` copies — **regenerated**.
- Already-committed records — **left alone, flagged to the owner**. The fix
  stops new leaks; trimming old records is each project's call. That includes
  jig itself: 30 of jig's own review records (`grep -rl "^shown_candidates:"
  docs/specs/*/reviews/`) list up to 121 installed skills each, about 2,960
  speculative entries in all. Editing review evidence, and removing it from
  history, is the owner's decision.
- `docs/specs/README.md` "Richer-skill selection audit" — **regenerated**. With
  `rpartition`, jig's own records' `servo:*` high-confidence entries now parse,
  so they appear among the declined candidates. They were bug 045's false
  positives, recorded as high-confidence at the time; the audit now reports
  those records faithfully.

## Already tried

## Regression test

`skills/independent-review/test_review.py::Bug046ReviewRecordSkillInventoryTests`
(fake `HOME` with one reviewer and two unrelated skills, one of them named
like an employer-internal tool: the record names only the high-confidence
entry, counts the other two, and never contains their names; a speculative
pick appears exactly once; with no high-confidence entry the list is empty
and the count stays; the `config` branch consumes the sidecar). Companions:
`skills/_common/test_review_evidence.py::SubstrateAnomalyTest::test_namespaced_plugin_name_keeps_its_colon`
and the `RUNTIME_PATHS` tests in `skills/scaffold-init/test_scaffold.py`.

## Proof

Red was witnessed by `bug.py transition 046 FIXING` (2026-12-07). The repro
re-run after the fix: a shown record over 44 installed skills now carries
`shown_candidates: [pr-review:high-confidence]` (one entry) plus
`shown_speculative_count`.

## Learning

Recorded in `docs/memory/learnings.md` under "Bugs 045 and 046: a record that hides an observation becomes the template for the next mistake".

## Main recheck

- 2026-12-07 - `origin/main@128b5c7e` -> reproduces: hermetic repro (fake HOME): after candidates + pick, record-review writes shown_candidates with all 44 installed skills
