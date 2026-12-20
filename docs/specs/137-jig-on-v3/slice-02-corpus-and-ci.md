---
status: done
---

## Slice 137-02 — jig's corpus and CI on v3

**Goal:** jig adopts v3 with its own `adopt` skill: `jig-check` checks every PR to
`main`, and jig's specs and decisions follow v3's rules, while v2 the product still
ships from the same tree (spec decision 3).

Today v3's lint fails 39 times on jig's corpus: 18 specs with no slice file, 14 slices
and one `spec.md` with a v2-only status, 4 files with bad frontmatter and 2 slices with no
numbered ACs. v2's index checks (`scripts/test_board_integrity.py`) fail whenever a spec,
slice, bug or ADR changes without its v2 helper regenerating `docs/specs/README.md`,
`docs/bugs/README.md` or `docs/decisions/README.md`.

> **Part built early (2026-12-19, at the owner's request).** AC 1's `jig-check` job and CODEOWNERS are on
> `v3-poc`, so that new branches here count as having adopted jig (spec 151).
>
> **ACs 1 to 3 built (2026-12-20).** `jig lint` is clean and runs in `jig-check`; v2's docs checks are
> retired and the three indexes frozen. The PR lists what changed and what was retired. Two `adopt` steps
> that did not fit (multi-slice single-file specs; a done spike with no ACs) are issue #326. ACs 4 and 5 are
> live checks that need this slice on the base branch first, so it stays `ready` until they are shown.
>
> **`--strict` (2026-12-20, the owner's choice).** Without it, `jig-check` only warned on a missing
> trailer or review (spec 152), so AC 4's first two cases and AC 5's second could not fail. jig's own
> `jig-check.yml` now runs `jig check --pr --strict`; the `v3/ci/` template keeps warn-by-default.
>
> **ACs 4 and 5 shown (2026-12-20)**, each by a live PR closed unmerged with its result commented:
> AC 4: #331 (slice flipped to done with no trailers) and #332 (code with no trailer) fail with
> `NO_SUBJECT`; #328 (spec number 137 reused) fails at `jig lint` with `LINT_DUP_NUMBER`. AC 5: #329
> (versions, the manifest and `CHANGELOG.md` only) passes; #333 (the same plus a dropped hook
> registration) fails with `NO_SUBJECT`; #334 (docs only) passes. #329 and #333 stand in for a
> release-please PR, which runs only on pushes to `main`. Built in #327 and #330.

### Deviation log

- Specs 001-020 got a `slice-01-inline-slices.md` that indexes their inline slices instead of copying every
  inline AC; slice 112-04's DoD was numbered as its ACs (issue #326).
- jig's own `jig-check.yml` runs `--strict` and so differs from the `v3/ci/` template (owner, 2026-12-20).
  Every gap code is a refusal here, including `TEETH_ENV`, and the job installs no test dependencies.
- Retired with v2's docs checks: `docs/bugs/`'s duplicate-number check (v3 records bugs as trailers, not
  numbered files). Kept on purpose: `test_adr.py`'s real-ADR index fixture.
- AC 5's first clause is shown only by a stand-in (#329), opened by hand, which ran before `--strict` (it
  passes with `--strict` locally). A real release-please PR needs v3 on `main` (slice 01). release-please
  opens its PR with `GITHUB_TOKEN`, which starts no `pull_request` workflow: PR #262's CI ran only when the
  owner triggered it, so a real release PR needs that too, or a different token, before `jig-check` reports.
  The owner accepted the stand-in for AC 5 on 2026-12-20 and had the slice closed on it.
- Built and shown on `v3-poc` ahead of slice 01, so `main` has no `jig-check` yet.
- Left for slices 03 and 06: `CLAUDE.md` still calls the frozen spec board the live source, and v2's
  helpers and this repo's v2 hooks can still regenerate the frozen indexes.

**Acceptance Criteria:**

1. The repo has `.github/workflows/jig-check.yml` (from `v3/ci/`, with `JIG_PLUGIN` set
   to the v3 plugin's path) and `.github/CODEOWNERS` naming the owner, set up by
   following `adopt`. An `adopt` step that did not fit this repo is filed as a GitHub
   issue against `adopt`, not worked around silently.
2. `jig lint` with no arguments reports nothing. v2 statuses are mapped with `adopt`'s
   table, and each v2 `DEFERRED` slice keeps its resolution trigger in its body, so the
   deferral is not lost when its status becomes `draft`. This spec's own unbuilt slices
   become `ready` (they stay `DRAFT` until then; see the spec's header).
3. CI no longer runs v2's checks on jig's own docs. A v2 test that reads this repo's
   docs rather than v2's product is a docs check: `scripts/spec_lint.py`,
   `scripts/test_board_integrity.py` and `scripts/test_lean_primer.py` (which pins
   `CLAUDE.md`) among them, and the PR lists every one it retires. The three generated
   indexes are frozen: they stay as files, are no longer generated or checked, and each
   starts with a line saying so and where to look now (`jig status` for specs). Their
   Notes stay as history. v2's product checks still pass.
4. `jig-check` fails, each shown by one live PR closed unmerged, on: a slice flipped to
   done without `Jig-Spec` and `Jig-Review` trailers; a code change with no `Jig-Spec` or
   `Jig-Bug` subject; a new spec that reuses a spec number.
5. A release-please release PR passes `jig-check` by spec decision 8's exemption, and a
   PR whose diff changes anything beyond what it exempts gets none, shown by a live PR.
   A docs-only PR passes `jig-check`.

**Check:** `python3 -m unittest discover -s v3/tests -q`, `jig lint`, and v2's product
checks (`scripts/run_tests.py`, `scripts/validate_manifests.py`,
`scripts/build_host_packages.py --check`, `uvx ruff check .`). ACs 4 and 5 are live
checks on GitHub.

## Amendments

- **2026-12-20 (owner-approved follow-up to #335).** The note above that the slice "stays `ready` until
  they are shown" is superseded: ACs 4 and 5 were shown and the slice closed `done` in #335. Two
  deviations the log left out: deferred inline slices of specs 001-020 are listed only in their
  `slice-01-inline-slices.md` index and `spec.md`, so `jig status` does not show them; and jig's
  `jig-check.yml` drops the `v3/ci/` template's first-adoption comment and its "owner override" hint.
- **2026-12-20 (owner-approved, after ADR-0086).** The deviation log's "needs v3 on `main` (slice 01)" and
  "ahead of slice 01, so `main` has no `jig-check` yet" date from the old plan. ADR-0086 re-planned spec
  137: v3 stays on `v3-poc`, the protected integration branch (new slice 01), until slice 07 lands it on
  `main` as 3.0. So a real release-please PR for v3 needs slice 07, and `main` gets `jig-check` only then.
