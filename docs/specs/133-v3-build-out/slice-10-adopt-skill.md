---
status: READY_FOR_IMPLEMENTATION
kind: feature
dependencies: [133-05, 133-08, adr-0076]
frame_review: true
last_verified:
claimed_by:
---

## Slice 133-10 — `adopt` skill

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §8 scaffold-init and migrate rows.

**Goal:** One skill sets v3 up in a repo: copy the CI job and CODEOWNERS, explain the required settings, and map an existing spec corpus by hand.

**Acceptance Criteria:**

1. `v3/plugin/skills/adopt/SKILL.md` exists, ≤ 150 lines, with a trigger description.
2. It copies `v3/ci/jig-check.yml` to `.github/workflows/` with `JIG_PLUGIN` set, and `CODEOWNERS.example` into `.github/CODEOWNERS` with the owner filled in.
3. It tells the owner the required repo settings: required `jig-check` status check, code-owner review, "require branches to be up to date before merging" (slice 08), and that the first adoption PR needs an owner override (`jig-check.yml` header).
4. For a repo with existing specs, it explains how to give slices a `status:` and numbered ACs so `jig lint` passes; it does not ship a migration helper. It covers what jig's own corpus needs: mapping `DEFERRED`/`IN_PROGRESS` to `draft`/`ready`/`done`, single-file specs (add a `slice-01-<name>.md` holding the spec's numbered ACs), and missing frontmatter. Record before and after `jig lint` counts by applying the mappings to a throwaway copy of `docs/specs`, never committed; expected after is 0 or each leftover finding is named.
4a. `jig lint` treats only top-level `docs/specs/NNN-*/slice-*.md` as slices (same rule as `SLICE_PATH`), ignoring `reviews/`; kernel growth ≤ 2 lines.
5. `index.md` lists the skill in one line.
6. A test in `v3/tests` runs `jig lint` on a small fixture laid out as the skill describes, including a `reviews/slice-01-compliance.md`, a mapped v2 `DEFERRED` slice and a single-file spec with its added `slice-01`, and expects it clean.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Skill, index line and one fixture test land together.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
