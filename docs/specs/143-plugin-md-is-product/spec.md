---
status: DONE
release: jig-v3
---

# Spec 143: a plugin's skill and agent files are product, not docs

> **Approved by the owner on 2026-12-18** ("Approve 143 (Recommended)", relayed by the factory
> coordination session), with option B and the docs exceptions tightened to exact names, as the
> 142-01 review suggested. The owner asked for the spec on 2026-12-17 ("Draft a spec"). The
> line cap moves to 2,200 for it ([ADR-0078](../../decisions/adr-0078-raise-v3-plugin-line-cap-2200.md)).
> Status stays `DRAFT` until done, as for specs 137-144. The number is provisional and local.

## Why

`jig check` decides what needs a `Jig-Spec` or `Jig-Bug` trailer with `is_code`
(`v3/plugin/jig/gitx.py`): a path is code unless it ends in `.md`, is under `docs/`, or is
`.jig/secret-allow`. For a skills plugin, the `.md` files are the product: a `SKILL.md`, an
agent definition (`agents/*.md`), a command (`commands/*.md`), the session context jig injects
(`index.md`). Today a PR that rewrites a skill's instructions passes with no trailer and no
review, and the Stop hook lets it stop. jig v3 is itself such a plugin (`v3/plugin/`), as are
servo v1 and hopper.

Hook configs (`hooks/*.json`) and manifests are already code: only `.md` is affected.

## Options: how jig tells a plugin's `.md` from ordinary docs

- **Option A: fixed path patterns.** `**/skills/*/SKILL.md`, `**/agents/*.md`,
  `**/commands/*.md` are product wherever they are. Simple and stateless. Rejected as the
  default: it misses files a plugin keeps elsewhere (jig's own `index.md`), and it catches a
  `skills/` folder of ordinary notes in a repo that is no plugin.
- **Option B: plugin roots from their manifests (recommended).** A folder that holds
  `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` or `.plugin/plugin.json` at the
  base is a plugin root. Every `.md` under a plugin root is product, except `README.md`,
  `CHANGELOG.md`, `LICENSE.md` and the `.md` files under the root's own `docs/`. Other files
  keep today's rule. It follows what the host
  itself loads, needs no setting, and covers files outside the usual folders.
- **Option C: a repo setting.** A list of product globs (`git config jig.productPath`, or a
  file read at the base like `.jig/secret-allow`). Flexible, but off by default, so the repos
  that need it most (new plugins) are the ones that forget it. Kept as a possible addition if
  B misses a real case.

Decision: B (owner, 2026-12-18). Roots are read at the base, not at HEAD, so a PR cannot remove a manifest
to turn its own skill edits into docs; a root the PR adds is read at HEAD too (union), so a new
plugin's first skills need a trailer.

## Consequences to accept

- A repo that is itself a plugin at its root (jig v2 on `main`, servo, hopper) gets every
  root-level `.md` outside `docs/` as product, including `CLAUDE.md` and `AGENTS.md`. That is
  arguably right (they steer agents), but it means more trailers. The exceptions list above can
  grow if the owner wants those out.
- `is_code` also feeds review staleness (`check.py`): a skill edit after a review would make the
  review stale, as a code edit does today.
- Spec 142's rule is unchanged: a version bump in the manifest stays routine.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | `.md` under a plugin root is product | `v3/plugin/jig/gitx.py`, `check.py` |

## Not in scope

- Options A and C.
- Agent instruction files outside a plugin root (a repo-root `CLAUDE.md` in a repo that is no
  plugin): an open question for the owner.

## Deviation log

- The exact-name exceptions are `.md` only, and the plugin rule touches only `.md` files. A
  first build exempted bare names, which let a `CHANGELOG` submodule or symlink count as docs (a
  hole spec 142 had closed; its tests caught it); a second exempted `.txt`/`.rst` names and any
  file under a nested root's `docs/`, which the review of 143-01 found made some non-`.md` files
  newly docs. Both narrowed, with tests.
- Not fixed here, older than spec 143: `is_code` decides from the path alone, so a submodule or
  symlink named like a `.md` document counts as docs, inside a plugin root or not.
- Roots are read at both the base and HEAD; both are tested through review staleness (a skill
  edited after a review, in a plugin the branch added, or after the manifest was removed).
- `landed()` in `spec.py` (spec 144) also takes the roots, so plugin `.md` counts there too.
- Review nits left open: a skill folder's `README.md` stays docs though a skill may tell agents
  to read it; a symlinked `.claude-plugin` folder hides its root; `plugin_roots` lists the whole
  tree twice per check (a cost in large monorepos).
- Branch review (2026-12-18) found the Stop hook's change fingerprint (`_work` in `hook.py`,
  from PR #290) still read plugin `.md` as docs, so an uncommitted skill edit never reached the
  check at stop time. Fixed (roots read at HEAD there) with a test. Option B covers only plugins
  with a manifest file; a plugin a marketplace lists without one (`strict: false`) keeps its
  skills as docs. A folder name that git quotes (non-ASCII) hides its root.
- Second branch review: `git ls-tree` lists files relative to the folder the check runs in, so
  from a subfolder (which PR #290 supports) a repo-root manifest was never seen and skills read
  as docs. Roots are now listed from the repo root (`--full-tree`), with tests from subfolders.
  The same one-word fix covers `jig check`'s own slice-file lookup, which made every `Jig-Spec`
  "name no slice file" from a subfolder (older than this branch). The Stop hook's fingerprint
  reads roots at HEAD only (the check reads base and HEAD): after a committed manifest deletion,
  a later uncommitted skill edit is caught by the next check, not the quiet-turn shortcut.
- Third branch review (pass) nits left open. `changed_files` lists untracked files from the
  session's folder (`ls-files -o`), so from inside a nested plugin root a new untracked skill
  reads as docs and `UNCOMMITTED` misses it (committing it moves HEAD and the next check blocks
  `NO_SUBJECT`); in a repo-root plugin, a new untracked `docs/x.md` seen from `docs/` is wrongly
  blocked as `UNCOMMITTED`. AC 3's "a script under a root's docs/ stays code" holds for nested
  roots; under a repo-root plugin, `docs/` is the repo's docs as today. Older subfolder issues,
  not changed here: `teeth.py` joins root-relative test paths onto the session folder
  (`TEETH_VACUOUS`, fail closed); the adoption exemption with `JIG_PLUGIN: .`; the pre-commit
  secret scan's untracked list; and a repo with `diff.relative=true`.
