---
status: DRAFT
kind: feature
dependencies: [133-08]
last_verified:
claimed_by:
---

## Slice 133-09 — `decide` skill

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §8 adr-workflow, memory-sync, reframe rows; §6 ADR-0020 row.

**Goal:** One skill records decisions as plain files: a full ADR for a hard-to-reverse choice, a one-line entry for a light one, and supersede for a change of mind.

**Acceptance Criteria:**

1. `v3/plugin/skills/decide/SKILL.md` exists, ≤ 150 lines, with a trigger description.
2. It writes ADRs to `docs/decisions/adr-NNNN-<slug>.md` with Status, Context, Options considered (at least two, each with why rejected or chosen), Decision, Consequences and Assumptions.
3. It includes the frame-critique step as prose: before accepting, a fresh reviewer checks the problem framing; no gate.
4. It covers light decisions (one dated line in one file) and supersede (new ADR links the old one; the old one's status changes).
5. It does not generate an index; `jig lint` (slice 08) catches duplicate numbers.
6. `index.md` lists the skill in one line.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Skill file plus its index line; the lint rule it relies on lands in slice 08.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
