---
status: ready
release: jig-v3
---

# Spec 137: jig on v3, v2 removed, 3.0 released

> Scope 5 of the [jig-v3 release plan](../../releases/jig-v3.md). Drafted on a branch off
> `v3-poc` (98e48259). Approved by the owner on 2026-12-14 (see Decisions).
>
> Status was `DRAFT` until slice 02. While v2's board ran, its rollup rewrote a spec
> with `ready` slices as `IN_PROGRESS`, which v3's lint rejects, so `draft` and `done` were
> the only statuses both accepted. Slice 02 froze that board and set this spec and its
> unbuilt slices to `ready`.
>
> **Re-planned on 2026-12-20 ([ADR-0086](../../decisions/adr-0086-v3-replaces-v2-on-main-at-3-0.md), Proposed).**
> v3 no longer lands on `main` beside v2. The rest of 3.0 is built on `v3-poc`, the
> protected integration branch: the cycle runs there, a `jig upgrade` command (slice 08)
> moves v2 projects to v3, v2 is removed there, and the branch replaces v2 on `main` as 3.0.

## Why

[ADR-0075](../../decisions/adr-0075-v3-poc-go-no-go.md) accepted v3's direction,
[ADR-0076](../../decisions/adr-0076-v3-architecture.md) decided its architecture, and
specs 133 to 136 built it out on the `v3-poc` branch. What is left of the release is for
v3 to replace v2 on `main` and ship as 3.0. The release plan fixes one constraint: v2
stays usable on `main` until 3.0.

Three things gate v2's removal:

- **ADR-0075's removal gates:** the A-4 squash-merge trailer probe and one live CI run
  with `jig-check` required and CODEOWNERS on. Slice 132-07 ran both; both passed.
- **The release check's dogfood rule:** jig's own work runs on v3 for at least one
  release cycle before v2's machinery is deleted.
- **The release check's comparison rule:** the v2-removal comparison scores test breadth
  (ADR-0076 §5).

The first is met. This spec does the rest in order, on `v3-poc` (ADR-0086): make it the
protected integration branch, move jig's own work to v3 there, give v2 projects an upgrade
path, review the cycle, remove v2, and land the v3-only tree on `main` as 3.0.

`main` is still v2 2.18.1 (6ec0d264). When this was written, `v3-poc` was 113 commits ahead
and `main` had none of its own, and these stood between them:

- On `v3-poc`, commit ca3feeab switched all three root marketplaces (Claude Code, Codex,
  Copilot) to serve the `jig-v3` beta, and v2's install tests were changed to expect it.
- release-please would release v3's commits as v2 2.19.0.
- CI did not run v3's tests when this was written. It does since spec 153.
- This repo's own `.claude/` config runs 19 hook commands from 16 v2 hook scripts and
  exposes all 20 v2 skills in every session, whichever plugin is installed.

## Scope

| # | Slice | Depends on |
|---|---|---|
| 01 | [`v3-poc` is the integration branch](slice-01-v3-on-main.md) | — |
| 02 | [jig's corpus and CI on v3](slice-02-corpus-and-ci.md) | — |
| 03 | [jig's sessions on v3; the cycle starts](slice-03-sessions-and-cycle.md) | 01, 02 |
| 08 | [`jig upgrade`: a v2 project moves to v3](slice-08-upgrade.md) | 03 (built during the cycle) |
| 04 | [Cycle review and the removal decision](slice-04-cycle-review.md) | 03, 08, then one release cycle |
| 05 | [v2 removed on `v3-poc`](slice-05-v2-removed.md) | 04 (the owner's "remove") |
| 06 | [Docs describe v3](slice-06-docs.md) | 05 |
| 07 | [v3 replaces v2 on `main`; 3.0 released](slice-07-release.md) | 06 |

Each slice that changes code ends with `python3 -m unittest discover -s v3/tests -q`
green, the size guard (133-01) included. Until slice 05, v2's product checks (its skill,
hook and script tests, skill routing, manifests, host packages, ruff) stay green too.

Slices 05 and 06 are reviewed separately but land on `v3-poc` in one PR, tagged as a 3.0
pre-release (slice 05 AC 4). Slice 07 then moves that tree onto `main` and releases it as
3.0, so `main` goes from v2 to v3 in one step and never holds both.

Owner and live checks: slice 01 AC 2, slice 02 ACs 4 and 5, slice 03 AC 4,
slice 04 AC 6, slice 05 ACs 1, 3 and 5, slice 08 AC 5, and all of slice 07. Slices 01,
03, 04, 07 and 08 stay `ready` until the owner has done them.

## Not in scope

- New v3 features, except decision 8's exemption in the CI template and slice 08's
  `jig upgrade`. A gap the cycle
  finds becomes its own spec or GitHub issue; slice 04 lists them.
- Closing Codex's named parity gaps (slice 132-05). The release plan keeps Codex parity
  variable.
- Rewriting v2-era records (old specs, ADRs, bug records, learnings). They stay as
  history and change only as far as `adopt`'s mapping needs (status lines, frontmatter,
  added slice files and placeholder ACs); their indexes freeze.
- Changing the ai-pegboard hub catalog, which points at v2's host paths. That change is
  made in its own repo; slice 05 only requires it before those paths go.
- Adopting v3 in other repos. Each owner runs `jig upgrade` (slice 08) or `adopt` (slice 133-10).

## Assumptions

- `main` gets no new v2 work during this spec except v2 bug fixes, which still release as
  2.18.x.
- The owner's user-level plugin setup (v2's `jig` off, `jig-v3` on) is outside the repo;
  slice 03 covers the repo's own config.
- Repo settings (required check, code-owner review, up-to-date branches, the squash
  message) are owner-only and set by hand, as `adopt` says.
- `docs/conventions.md` changes, and the text of any amendment to a closed record, need
  the owner's explicit approval.

## Decisions

The owner accepted all eight recommendations on 2026-12-14. Each question is kept with
its answer and reasoning; the slices cite them as decision 1 to 8.

1. **What counts as one release cycle?** *Changed on 2026-12-20 by ADR-0086: the cycle
   runs on `v3-poc`, the protected integration branch, from its tip when the owner arms its
   protection (slice 01 AC 2) to the tag `v3.0.0-rc.1`, cut by hand from `v3-poc` once
   slice 08 has merged (betas cut in between do not end the cycle); the rest of this answer holds with `v3-poc` for `main`, except that v2 is then
   alongside only in the tree, not installed beside v3.* Originally
   decided: from slice 03's merge to the next
   v3 pre-release tag cut from `main` (for example `v3.0.0-rc.1`), with at least three
   spec slices or bug fixes merged in between whose `jig-check` run checked evidence
   (not "nothing to check"). Work on `v3-poc` since beta.1 would not count: it ran
   without the required check, CODEOWNERS or v2 alongside, which is what the cycle tests.
2. **What form does the v2-removal comparison take?** Decided: slice 04's review of
   the cycle's merged work against v2-era work on one rubric, plus a count of incidents
   where a protection v3 dropped would have mattered. The rubric and the baseline's
   selection rule are fixed before the cycle starts (slice 03). No fresh blinded run like
   slice 132-03 (876 credits).
3. **When does jig's own corpus move to v3?** Decided: at slice 02, when `jig-check`
   arrives. The CI template lints the whole tree and fails 39 times on the v2 corpus
   today, and v2's index checks fail whenever a v3 skill adds a spec, slice or ADR. Moving
   the corpus at the start keeps the template's lint step unchanged (its duplicate-number
   lint replaces number reservation, ADR-0076 §6) and makes the cycle a real dogfood.
   The cost: v2's three generated indexes freeze at slice 02 instead of slice 05. The
   rejected alternative, scoping the lint to new specs until slice 05, departs from the
   template and loses duplicate-number coverage for the old specs.
4. **Which directory holds the plugin after removal?** Decided: its own directory,
   never the repo root. ADR-0018 found that installing the root ships the whole
   repository, and the size guard counts every file under the plugin directory. Keeping
   `v3/plugin` works; moving `v3/` up (`plugin/`, `tests/`, `ci/`) reads better once v2
   is gone. Which of the two is slice 05's choice. A move lands in its own PR before
   slices 05 and 06, because `jig-check` runs the checker from the PR's base.
5. **What are the plugin and its marketplaces called at 3.0?** `jig` means existing v2
   installs update into a breaking release; `jig-v3` keeps 3.0 opt-in and leaves v2
   installs with nothing to update from. Decided: `jig`, with a last v2 release whose
   notes announce 3.0 and say how to stay on v2, published before slice 07 lands v3 on `main`. This
   also decides the skill names (`jig:fix` or `jig-v3:fix`).
6. **How are 3.x versions cut and shipped?** Decided: release-please, as v2's are,
   with 3.0.0 forced by a `Release-As` footer, and no per-host zips. A tag is an install
   unit only if each release pins the Claude Code marketplace entry's `ref` to its own
   tag: an entry with no `ref`, as up to `v3.0.0-beta.8`, fetches the plugin from the
   default branch (spec 090; ADR-0036 chose the same pin for v2). The pin has to be
   inside the tagged tree, so the release PR writes it. (ADR-0036 was accepted but never
   built: v2 has no `ref` at 2.18.1, see decision 7.) Amended on 2026-12-14 at the
   owner's request: this holds for every v3 tag, the betas and release candidates as
   well as 3.x, and a tag is cut only on the commit whose manifests name its version.
   Since `v3.0.0-beta.9` each hand-cut bump writes the `ref` (PR 277), and
   `v3/tests/test_release.py` fails when it is not `v` plus the plugin's version. On
   2026-12-14 beta.9 installed from its GitHub tag on Claude Code, Codex and Copilot in
   throwaway homes; Claude Code recorded the tag's commit (`gitCommitSha` in
   `plugins/installed_plugins.json`) and its files matched the tag's. The release-please
   route is still unproven: its `json` updater writes the bare version, while the tags
   start with `v`, and spec 090, the prior work, is parked. This shapes slice 05 ACs 4,
   5 and 7, and slice 07 AC 3 (it shaped the old slice 01's ACs 3 to 6, re-planned by
   ADR-0086).
7. **What happens to v2 after 3.0?** Decided: frozen at its last tag, with no
   maintenance branch. At 2.18.1 the Claude Code entry names `hosts/claude` with no
   `ref`, so it would follow `main` and break once `hosts/` is gone. The last v2 release
   (slice 05 AC 1) therefore pins its own tag.
8. **How does a release-please PR pass `jig-check`?** It changes version files, which
   `jig check` counts as code, and its commits carry no `Jig-Spec` or `Jig-Bug` trailer,
   so it blocks with `NO_SUBJECT`; trailers in its description do not count. Decided:
   a narrow exemption in the workflow, judged by content rather than by file: the PR's
   diff changes only version strings, the Claude Code marketplace entry's `ref`, and
   `CHANGELOG.md`. A manifest change that drops a hook or skill registration therefore
   gets no exemption. The same rule goes into `v3/ci/jig-check.yml` for adopters, the one
   new v3 feature this spec adds. The rejected alternative was an owner override on
   every release PR.
