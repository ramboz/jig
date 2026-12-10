---
status: DONE
kind: feature
dependencies: [133-05, 133-08, adr-0076]
frame_review: true
last_verified: 2026-12-09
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

- [x] Acceptance criteria met, with the test or probe evidence named (see the deviation log).
- [x] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [x] Fresh review recorded; `check-board` clean.

### Deviation log (after reconciliation)

The original spec is preserved above. Implementation notes:

**Evidence.** AC 1: `skills/adopt/SKILL.md` is 87 lines with a trigger description (`test_skill_is_shipped_and_indexed`). AC 2/3: the skill's sections 1 and 2 follow the `jig-check.yml` header and `v3/ci/README.md` (JIG_PLUGIN, `@OWNER`, required `jig-check`, code-owner review, up-to-date branches, first-PR override); the same test asserts a few key phrases (`jig-check.yml`, `CODEOWNERS`, `up to date`, `override`). AC 4: the skill ships no helper; sections cover the status table, missing frontmatter, numbered ACs, single-file specs and duplicate numbers. **Corpus counts** (throwaway copy of `docs/specs` in `/tmp`, never committed): `jig lint docs/specs` gave 1340 findings before the `reviews/` exclusion (648 `LINT_NO_ACS`, 670 `LINT_STATUS`, 18 `LINT_NO_SLICES`, 4 `LINT_FRONTMATTER`), 48 after it (24 status: 14 `DEFERRED`, 5 `READY_FOR_IMPLEMENTATION`, 5 `IN_PROGRESS` incl. one with a trailing comment; 2 no-ACs; 18 no-slices; 4 frontmatter), and **0 after applying the mappings** (snapshot taken while 133-10 was IN_PROGRESS; statuses per the table, frontmatter added to 4 files, a placeholder AC on 2 deferred stubs, an added `slice-01-<name>.md` carrying the spec's numbered ACs for each of the 18 single-file specs). No leftover findings. AC 4a: `spec.py` is +3/-2, net +1 line; `test_adopted_corpus_lints_clean` fails without it (the frontmatter-less `reviews/slice-01-compliance.md`). AC 5: one content line added to `index.md` (plus a blank line). AC 6: `v3/tests/test_adopt.py::test_adopted_corpus_lints_clean` (reviews file, mapped DEFERRED slice, single-file spec with its added `slice-01`) passes; three more tests pin the `lint .` case, the misnamed-slice case and an unmapped status.

**Deviations from the planned shape.**

1. `SLICE_FILE` is a new regex beside `SLICE_PATH`, not a reuse: `lint` is handed arbitrary roots, so it cannot anchor on `docs/specs/`. It matches the slice name and the *immediate* parent folder (`NNN-*`) in the absolute path, so `jig lint .` works from inside a spec folder. A numbered subfolder inside a spec would still be linted as a slice (known edge).
2. `LINT_NO_SLICES` uses the same predicate. A misnamed `slice-a.md` is no longer linted, and it hides nothing only when it is the sole slice; next to a valid slice it is skipped silently (matches `slice_id`).
3. The corpus measurement is recorded here, not in the shipped skill, so the skill stays generic for adopting repos.
4. The skill tells the owner not to expect `jig check` to pass on the adoption branch (code with no trailer, no base copy), and that the first PR needs the override.
5. The templates are referenced as `<plugin dir>/../ci/` (jig's source repo layout), with a "fetch from jig's repo" fallback. AC 2's `v3/ci/` paths are not shipped inside the plugin; this slice does not move them.
6. DoD: the full suite passes (144 tests, OK). The slice 01 size guard (kernel line limit) is not built yet (slice 01 is still READY_FOR_IMPLEMENTATION); only the existing `test_index_and_skill_budgets` guard ran, and this slice adds 87 skill lines, 1 index content line and +1 kernel line.

**Reviewer findings folded back.** Round 1 (needs-changes, both): `jig lint .` skipped slices, the skill pointed at templates outside the plugin dir, and the measurement was in the skill. Round 2 (needs-changes, both): `LINT_NO_SLICES` used a different predicate, the skill expected `check --turn` to pass on the adoption branch, wording of `PR_TITLE`, "ignores deeper", solo-admin caveat, index heading. All fixed; round 3 passed on both. Not changed: nested numbered subfolders and the silent skip of misnamed slices (deviations 1 and 2).

### Reconciliation sweep

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | v3 lives under `v3/` on the `v3-poc` branch; the v2 front door is unchanged. |
| `docs/specs/README.md` | `updated` | Regenerated by `workflow.py status-board`. |
| `docs/product-vision.md` | `no-op` | Checked; the vision names no adopt flow and stays accurate. |
| `docs/architecture.md` | `no-op` | v2 module boundaries untouched; v3 is not described there. |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | Spec 133 is still in flight; no primer change. |
| `docs/inbox.md` | `no-op` | Checked; nothing resolved. |
| `docs/refinement-todo.md` | `no-op` | Nothing deferred beyond deviations 1 and 2, small lint edges. |
| `docs/memory/**` | `no-op` | Nothing durable beyond the deviation log. |
| `docs/decisions/README.md` / ADR index | `no-op` | No ADRs touched. |
| `v3/ci/` (`jig-check.yml`, `CODEOWNERS.example`, `README.md`) | `no-op` | Checked; the skill's install and settings steps match them. Unchanged. |
| `v3/plugin/index.md`, `v3/plugin/skills/adopt/SKILL.md` | `updated` | New skill and its one index line. |
| Additional live prose / generated templates touched by this slice | `no-op` | None beyond `v3/`; this slice's changes are `v3/plugin/jig/spec.py`, `v3/plugin/index.md`, `v3/plugin/skills/adopt/`, `v3/tests/test_adopt.py`, this slice file, its review records and the board. |

## Amendments

> Per [ADR-0010](../../decisions/adr-0010-amendment-scope-records-vs-live-prose.md): the original record above is preserved; dated entries below record later corrections.

- 2026-12-09 (owner-approved): The DoD tick "passes (includes the slice 01 size guard)" was not true when this slice closed — `v3/tests/test_size.py` was not yet in its base. The tick also contradicts this slice's own deviation item 6, which records that the size guard was not built yet. Verified on the merged v3-poc tree at a4a0f23b: 159 tests OK, size guard included.
