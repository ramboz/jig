---
status: READY_FOR_IMPLEMENTATION
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by:
---

## Slice 133-01 — Size guard

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) § Consequences (appetite).

**Goal:** The test suite fails if v3 grows past the release plan's appetite, so later slices cannot drift into v2-sized overhead.

**Acceptance Criteria:**

1. A new test counts lines of every regular non-test file under `v3/plugin` (hidden folders such as `.claude-plugin/` included, `__pycache__` excluded) and fails above 2,000. 2,000 is ADR-0076's all-files measure of the release plan's ~2K appetite, stricter than its 3K hard stop on purpose; raising it needs an ADR-0076 amendment.
2. The same test fails when any `v3/plugin/skills/*/SKILL.md` is longer than 150 lines.
3. The failure message names the file or total and the limit.
4. The test reads sizes only; it does not pin any SKILL.md text (release plan no-go).

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** One test file; the guard is usable by every later slice as soon as it lands.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
