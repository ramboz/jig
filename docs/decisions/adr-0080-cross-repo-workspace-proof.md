---
status: Accepted
dependencies: [ADR-0076, ADR-0078]
last_verified: 2026-12-18
---

# ADR-0080: cross-repo work: slices name their repos, code repos read the workspace, the flip lands last

## Status

Accepted (2026-12-18) by the owner: "Accept ADR-0080", after spec 147 was built and passed
review on `claude/v3-cross-repo`. The number is provisional: ADR-0079 is already used on
another branch. Not frame-critiqued.

## Context

The owner keeps specs, ADRs, bugs and release plans in one **workspace** repo, and each slice
changes code in one or more **code repos**. hopper will dispatch such slices; the owner has
decided that hopper's claim branch lives in the workspace and that a slice names its target
repos in its frontmatter. Every jig v3 check reads one repo's history, so a code repo today
blocks `NO_SUBJECT` on a `Jig-Spec` naming a workspace slice.

The options, their costs and what each means for hopper are in
[R-003](../research/R-003-cross-repo-proof.md); the work is spec 147 (draft). This ADR records
only the parts that are hard to reverse: field and trailer formats end up in files and in
commit history that cannot be rewritten, and the merge order is what hopper is built around.
The line cap (ADR-0078) is a constraint, not decided here.

## Options considered

### Option A: name repos on the slice; resolve through a local workspace checkout; code first, flip last (proposed)

- `repos: [owner/name, host/owner/name]` on the slice; a repo is its remote path. No registry.
- `Jig-Spec` trailers stay unqualified (`147-02`). A code repo names one workspace checkout;
  an id not found locally is read from the workspace's default branch and must list this repo
  in `repos:`. jig does not fetch. `--pr` fails closed when the workspace is missing, `--turn`
  fails open.
- One review across repos, recorded per repo on that repo's tree.
- Code repos merge first; the workspace `done` flip merges last, checked by a helper outside
  the plugin.

### Option B: a repo registry and qualified trailers (spec 034's shape)

`repos.yaml` maps short names to remotes; trailers read `Jig-Spec: <ws>#147-02`; the checker
fetches the workspace. Rejected: a second list to keep current, network and auth inside the
plugin, and about twice the lines. Spec 034 (v2, parked) is not revived.

### Option C: the code repo pins a workspace commit

A committed `.jig/workspace: owner/ws@<sha>` that the check reads. Rejected: every new slice
needs a pin bump in every code repo, and the author picks the pin, so it needs its own
ancestry check.

### Option D: one review in the workspace naming several trees

Rejected: code repos would merge code their own CI cannot see reviewed, and the workspace CI
would need every code repo checked out to verify anything.

## Decision

Option A.

## Consequences

- A code repo's check stays local: it reads its own history and a workspace checkout the
  caller provides. CI adds one checkout step and a read-only token for a private workspace.
- Unqualified `Jig-Spec` means one workspace per code repo. A qualified form can be added later
  without invalidating existing trailers.
- `repos:` entries are lowercased like all frontmatter; GitHub repo names are case-insensitive.
- Reviewed code can merge in a code repo under a slice already `done` in the workspace
  (attribution drift, not unproven code). A cross-repo `SLICE_ALREADY_DONE` is parked until a
  real re-do happens.
- The board says `done` only after every named repo has the code, when the helper check runs.
- A workspace branch that keeps going after its own squash-merged, code-free flip blocks
  `SLICE_ALREADY_DONE` (spec 144 needs a code file to tell own work apart). hopper uses one
  claim branch per slice.

## Assumptions

- The workspace's default branch has a slice before anyone builds it.
- The squash-merge message setting `jig-check.yml` already requires keeps trailers in the code
  repos (slice 132-07 probe), so the helper can find `Jig-Spec` there.
- A code repo serves one workspace.

## Amendments

- 2026-12-19, approved by the owner ("Amend ADR-0080"): "landed" is now judged by content, not
  by a merged commit's trailers, and the squash-message assumption above no longer holds; see
  [ADR-0084](adr-0084-landing-judged-by-content.md) (spec 150).
- 2026-12-19, approved by the owner ("delete the three merged branches, and fix the numbers"): the number is final. ADR-0079 is
  "trivial changes carry a label" on `v3-poc`, and no other branch uses ADR-0080.
