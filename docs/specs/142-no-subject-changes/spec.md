---
status: DONE
release: jig-v3
---

# Spec 142: changes with no spec, slice or bug need no trailer

> **Slice 01 approved by the owner on 2026-12-17** ("Approve 142-01"); Option D and its slice
> dropped the same day ("Drop 142-02"), both relayed by the factory coordination session.
> Raised by the owner on 2026-12-17: "A PR that contains no spec, slice or bug likely should not need
> those trailers, right? so regular tests, chore and doc likely don't need those. Now sure how
> "adr" fall into this though". The number is provisional and local.

## Why

release-please opened ramboz/hopper PR #1 ("chore(main): release 0.1.0"). It changes only
version fields in `.claude-plugin/plugin.json` and `pyproject.toml`,
`.github/.release-please-manifest.json` and `CHANGELOG.md`. `jig check --pr` (beta.10) blocks
it with `NO_SUBJECT`: "work changed without a Jig-Bug or Jig-Spec trailer". Every repo on jig
v3 with release-please hits this on every release.

The cause is `is_code` (`v3/plugin/jig/gitx.py`): a path is code unless it ends in `.md`, is
under `docs/`, or is `.jig/secret-allow`. JSON and TOML version files are code, so a release
PR is code work with no subject.

## What counts as "no spec, slice or bug" work

The check has to decide this from the diff, not from what the agent says about it: an
unattended agent can label any commit `chore:`.

- **Option A: conventional-commit type alone** (`chore`, `docs`, `test`, `ci`, `build`).
  Rejected: the type is the agent's claim. `chore: tidy` over a product change would pass.
- **Option B: what the diff touches (recommended).** A change needs no trailer when every
  changed path is non-product by rule, and for some paths every changed line is too:
  1. Docs, as today: `*.md` and `docs/**`.
  2. A version bump: in a known version file (`package.json`, `.claude-plugin/plugin.json`,
     `.codex-plugin/plugin.json`, `.plugin/plugin.json`, `pyproject.toml`, `Cargo.toml`), only
     lines that set the top-level `version` change, to a version string.
  3. `.release-please-manifest.json`: only lines of the form `"<path>": "<version>"` change.
  4. Changelogs: a regular file named exactly `CHANGELOG`, `CHANGELOG.md`, `CHANGELOG.txt` or
     `CHANGELOG.rst`, at any depth. Not `CHANGELOG.py`, a `CHANGELOG.yml` workflow, or a
     submodule named `CHANGELOG`.
  Anything else, in the same PR, makes it code work as today.
- **Option C: B plus a repo-chosen list of exempt globs** (`git config jig.exemptPath`,
  read at the base like `.jig/secret-allow`). Not recommended now: an exemption list is a
  place to hide product code, and B covers the case that hurts. Revisit if a second real case
  appears.
- **Option D: B plus test-only changes.** The owner's words name tests. Not recommended as
  a default: tests are the proof. A test-only PR that deletes or weakens tests would then
  pass with no review, and `jig check` would no longer see the regression it guards against.
  **Dropped by the owner on 2026-12-17** ("Drop 142-02"): test changes keep needing a trailer.

Decision: B (slice 01).

Commit type is not read at all: it adds no safety on top of B, and gives the agent's label
weight it should not have.

## ADRs

An ADR under `docs/` is already not code, so an ADR-only change passes today (`decide` keeps
decisions ungated by design, ADR-0076). That stays right: an ADR changes no behaviour, CI
gates the code that later implements it, and CODEOWNERS on `docs/decisions/` is the owner's
control if they want one. Slice 01 pins it with a test so it does not change by accident.

Observation, not changed here: any `*.md` is non-code, including a plugin's `SKILL.md`, which
is product for a skills plugin. Flagged for the owner; a fix would be its own spec.

## What still needs a trailer

- Any changed path outside the rules above (product code, tests, CI workflows, lockfiles,
  dependency versions).
- In a version file, any change besides the top-level version (a dependency, a script, a
  name), and a version file that is added or deleted.
- Any slice flipped to `done` (unchanged: `log_flips` is separate from the code test).
- A committed secret still blocks, trailer or not.

## The CI template and rollout

- Both CI templates (`v3/ci/jig-check.yml` and draft spec 140's pinned-fetch one) run the
  same `jig check --pr`, so a release PR passes once the checker they run includes this rule.
  With the committed-plugin template that is the PR base's copy; with the pinned one, the pin.
- The Stop hook and `jig check --turn` use the same rule, so an agent that only bumps a
  version is not blocked either.
- hopper and gauge pin the checker by commit. Once this lands on `v3-poc`, they bump the pin to
  that merge commit (or to a `v3.0.0-beta.11` tag cut from it), not to a branch commit, which
  can be rewritten.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | Release-only and docs-only changes need no trailer | `v3/plugin/jig/gitx.py`, `check.py` |

## Not in scope

- Reading the commit type or the PR title.
- A configurable exemption list (Option C).
- Changing what counts as docs (`*.md`, `docs/**`); the `SKILL.md` observation is draft
  [spec 143](../143-plugin-md-is-product/spec.md).
- Test-only changes (Option D, dropped).

## Deviation log

- Review of 142-01 (2026-12-17) found two holes in the first build, both fixed before the done
  flip: `routine()` read every changed file's content, so a binary file crashed `jig check`
  (and the Stop hook, which swallows errors, let the agent stop); and the `CHANGELOG*` prefix
  let `CHANGELOG.py` or a `.github/workflows/CHANGELOG.yml` through. Now only known version
  files are read, a path must be a regular file at HEAD, and changelogs are exact names. The
  rule's wording above was tightened to match (owner told, since review had started).
- A second review found two more, fixed: an undecodable or too-deep version file still crashed
  the check (now any error in the rule fails closed: the path needs a trailer), and the JSON
  comparison ignored key order (now ordered key/value pairs, so reordering a `package.json`
  `exports` map is not routine). Also fixed: a path must be a regular file at HEAD (mode
  `100644`/`100755`: no symlink, no submodule); `node_modules/` manifests never count; TOML
  lines split only on LF/CRLF.
- Renames are now listed as a deletion and an addition (`--no-renames`) for committed work, so
  moving product code to `CHANGELOG.md` (or any `.md`) no longer hides the deletion. The
  uncommitted check (`UNCOMMITTED`) still uses rename detection: an older gap, not changed here.
- Rollout limit: release-please PRs for Node or Rust also change `package-lock.json` or
  `Cargo.lock`, and some Python setups a version `.py` file; those still need a trailer by this
  rule. hopper's shape (plugin manifest, `pyproject.toml`, release-please manifest, changelog)
  passes.
- Review nits left open (theoretical, fail-closed, or needing a planted reviewed commit): a
  `[project]` line inside a multi-line TOML string on the base; a duplicate `version` line
  inserted in `[project]`; Python's `true == 1` in JSON comparison; `[ project ]`, quoted or
  dotted keys and PEP 440 pre-release forms are rejected (fail closed).
- Third review (pass) nits left open: an executable (`100755`) `CHANGELOG` is accepted, which
  matters only if something already runs it (a `run-parts` folder); the TOML section lookup
  assumes TOML 1.0 (a TOML 1.1 multi-line inline table already on the base could pass a nested
  `version` line); any `package.json` at any depth counts, so in an npm workspace with no
  lockfile a version bump can change resolution; a formatting-only or mode-only JSON change is
  routine (TOML needs a changed line); `ls-tree` runs before the cheap name filter (one git
  call per changed code file); quoted non-ASCII paths fail closed.
- AC 7's cap is ADR-0078's 2,200 since spec 143 (ADR-0077's 2,100 when 142-01 was built).
- From a subfolder, `routine()` failed closed (its path lookup was folder-relative); it now
  reads from the repo root, with a test.
