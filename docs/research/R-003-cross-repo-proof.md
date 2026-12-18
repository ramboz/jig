---
status: OPEN
topic: How jig v3 proves work whose slice lives in a workspace repo and whose code lands in other repos
created: 2026-12-18
related:
  - docs/specs/147-cross-repo-work/spec.md
  - docs/decisions/adr-0080-cross-repo-workspace-proof.md
  - docs/specs/146-teeth-new-code/spec.md (branch claude/teeth-new-code-base)
  - docs/specs/034-federation-tier/spec.md (main, parked)
---

# R-003: cross-repo proof in jig v3

> This is an **open investigation**, not a decision and not committed work. The proposed
> decision is ADR-0080 (Proposed) and the proposed work is spec 147 (draft). Both numbers are
> provisional: R-001, R-002 and ADR-0079 are already used on other branches.

## Question

One central **workspace** repo holds the docs (specs, ADRs, bugs, release plans). Each slice
changes code in one or more separate **code repos**. How does jig v3 prove that work, given
that every v3 check today reads one repo's history?

Already decided by the owner, for hopper (the loop orchestrator, fast follow after its v0):

1. the claim branch lives in the workspace repo;
2. a slice names its target repos in its frontmatter.

## Sources / findings

What v3 does today (on `v3-poc`, plugin at 2,135 of 2,200 lines, ADR-0078):

| Rule | Where | What it assumes |
|---|---|---|
| Every `Jig-Spec` id must be a slice file at HEAD, else `NO_SUBJECT` | `check.py` `_check`, `ids`/`unknown` | the slice is in the same repo as the code |
| A `done` flip needs `Jig-Spec` and a review that covers it | `check.py` `_check`, `local_flips` | the flip and the code are in one range |
| `SLICE_ALREADY_DONE` when the PR base tip has the slice `done`; own work a squash landed is exempt (spec 144) | `check.py` `_check`, `spec.landed` | the flip commit touched code files whose blobs can be found on the tip |
| `Jig-Review` binds to one tree that is HEAD's or a first-parent commit's in base..HEAD (spec 145) | `check.py` `_check_review` | one repo, one tree |
| `Jig-Teeth` re-runs the test against the PR base | `teeth.prove` | the test and the code are in one repo |
| `jig status --json` reads frontmatter and this repo's trailers | `status.py` | slice evidence is in the repo that holds the slice |
| Frontmatter is one `key: value` per line, values lowercased | `spec.frontmatter` | no multi-line YAML |
| jig never fetches; CI checks out what it needs | `v3/ci/jig-check.yml` | the checker reads local objects only |

What a single-repo `Jig-Spec` check actually proves: only that the id names a slice file
at HEAD, and the PR itself can add that file. It is a coherence check, not a trust boundary.
The trust comes from the review and from CI running the checker from the PR base. A
cross-repo design need not be stronger than that, but it should not be weaker.

Spec 146 (draft, branch `claude/teeth-new-code-base`) changes the `Jig-Bug`/`Jig-Teeth` part of
`_check` (fallback base for branch-new code; prove every `Jig-Bug`). It touches the lines
right after the `Jig-Spec` id check this note changes, so the two specs must be built one after
the other. Nothing in spec 146 depends on where the slice lives.

Spec 034 (v2, parked) solved a larger problem: roles (`standalone`/`central`/`member`), a
`repos.yaml` registry, six tier-2 skills, a federated status aggregator, context pulls,
touchsets and collision radar. Two of its lessons carry over; its machinery does not:

- Its first-supported topology, **hub-and-referenced** (one repo holds all jig state, the
  others carry none), is the owner's setup here. v3 can support it with no roles and no
  registry: the slice names its repos, and each repo's own remote says who it is.
- Its "existing multi-repo metadata is already authoritative" point argues against jig keeping
  its own repo registry. A slice field that names repos directly avoids a second list.

## Options / pros & cons

Line costs count `v3/plugin` only (the ADR-0078 measure). "Outside" means `v3/tools/` or
`v3/ci/`, which the cap does not count.

### Q1. The target-repos field

| | Option | Cost | Notes |
|---|---|---|---|
| **1A** | **`repos: [owner/name, owner/name]` on the slice; a repo is its remote path (`owner/name`, or `host/owner/name` off github.com); absent = the repo that holds the slice** | ~6 plugin lines (lint, status JSON, parser) | matches the flow-list style of existing frontmatter (`dependencies: [ADR-0077]`); fits the one-line parser |
| 1B | full clone URLs | ~6 | host-neutral but long; leaks host names into docs |
| 1C | short names resolved through a registry file | ~25 plus a file to keep current | spec 034's `repos.yaml`; a second list to drift |
| 1D | on `spec.md`, slices inherit | ~10 | slices in one spec often touch different repos; hopper dispatches slices |

Recommendation **1A**. `jig lint` already accepts unknown keys, so "accept" is free; the cost
is validating the shape (`LINT_REPOS`). `jig status --json` adds `"repos": [...]` per slice,
`null` when absent. That is a new field, so `version` stays `1` (README rule).

hopper: reads `repos` from the workspace's `jig status --json` to know which repos to branch,
and treats `null` as "the workspace itself".

### Q2. Cross-repo `Jig-Spec`

| | Option | Trust | Unreachable workspace | Cost |
|---|---|---|---|---|
| **2A** | **The code repo names its workspace checkout (`JIG_WORKSPACE=<path>` or `git config jig.workspace <path>`). An id unknown at HEAD is looked up on the workspace's default branch (`origin/HEAD`, else `HEAD`), and the slice's `repos:` must name this repo** | stronger than single-repo: the slice must already be on the workspace's default branch, and must target this repo | `--pr` fails closed (`WORKSPACE_MISSING`); `--turn` notes it and accepts the id (CI decides) | ~20 plugin lines + one CI checkout step (outside) |
| 2B | Qualified trailer `Jig-Spec: owner/ws#147-02`; the check fetches the workspace itself | same as 2A | plugin does network and auth | ~40; breaks "jig never fetches" |
| 2C | The code repo commits a pin (`.jig/workspace: owner/ws@<sha>`) and checks against that commit | replayable offline; the author picks the pin, so it needs an ancestry check | none | ~25, and a pin bump in every code repo for every new slice |
| 2D | The code repo accepts any well-formed id when a workspace is declared; only the workspace side checks | none in the code repo | n/a | ~3 |
| 2E | Like 2A, but a helper outside the plugin does the lookup and hands `jig check` a list of allowed ids | same as 2A in CI | same | ~4 plugin + ~40 outside; code repos must vendor `v3/tools` too |

Recommendation **2A**. jig still never fetches: the workspace is a local checkout the caller
provides (a developer's clone, hopper's clone, or a second `actions/checkout` in CI). The
workspace is read as git data only, never executed, and is read before any `Jig-Teeth` command
runs. Ids that are slice files in the code repo itself still work as today.

- **Pinned ref?** Not a pinned sha (2C): the workspace's default branch is the ref, because a
  slice is authored and made `ready` there before anyone builds it. A locally stale workspace
  clone gives `NO_SUBJECT` with "fetch the workspace"; jig does not fetch it.
- **Fail closed or open?** Closed in `--pr` (CI is the boundary, ADR-0076); open in `--turn`
  (the Stop hook is soft and fail-open by design, ADR-0076 section 2).
- **Who am I?** `GITHUB_REPOSITORY` (with `GITHUB_SERVER_URL`'s host) in CI, else
  `git remote get-url origin`, normalized to `host/owner/name` and lowercased, matched against
  `repos:` entries by suffix.
- **CI token.** A private workspace needs a read token in the code repo's `jig-check` job.
  Check it out with `persist-credentials: false` before any PR code runs, with a fine-grained
  token that can only read the workspace. The workflow YAML still comes from the PR head (the
  residual `jig-check.yml` already documents); CODEOWNERS or a required-workflows ruleset closes it.
- **One workspace per code repo.** A shared library that two workspaces target is not
  supported by 2A. A qualified form (`Jig-Spec: <ws>#147-02`) can be added later without
  breaking unqualified trailers, so this is not the hard-to-reverse part.

hopper: sets `JIG_WORKSPACE` (or `jig.workspace`) in every code-repo worktree it creates, or
every Stop hook there blocks `NO_SUBJECT`. Its code-repo CI needs the workspace checkout step.

### Q3. Review binding

| | Option | Cost |
|---|---|---|
| R1 | A separate review per repo, each on its own tree | 0 lines; N+1 reviews; nothing reviews the seams between repos |
| **R2** | **One review sees every target repo's diff (and the workspace's); the verdict is recorded as one `Jig-Review` per repo, each naming that repo's own tree, same reviewer, same `covers:`** | 0 check lines; ~7 skill lines |
| R3 | One `Jig-Review` in the workspace naming several trees (`tree:owner/a@<sha>,owner/b@<sha>`); code repos skip review for workspace slices | ~25 lines; code repos merge unreviewed-by-their-own-CI code; the workspace CI needs every code repo |
| R4 | The workspace flip needs no review when the slice has no workspace code; landed evidence (Q4) replaces it | ~4 lines; a special case in the review rule |

Recommendation **R2**. Each repo's check stays local, offline and unchanged, and spec 145
holds per repo: the tree named in each repo is HEAD's tree or a first-parent commit's. In the
workspace, the flip commit's trailer names the flip commit's own tree (make the flip commit,
take its tree, review, then amend only the message), so no extra commit is needed before it.

hopper: dispatches one review per slice across all its repos, then writes the trailer into
each repo's commit (message-only amend keeps the tree).

### Q4. The done flip, CI and merge order

Merge orders:

| | Order | Verdict |
|---|---|---|
| **O1** | **Code repos first, in any order among themselves; the workspace flip last** | the board says `done` only when the code is in |
| O2 | Flip first, code after | the board lies until the code lands; rejected |
| O3 | A merge train across repos | GitHub has no cross-repo atomic merge; rejected |

What each repo's `jig check --pr` does under O1:

- **Code repo:** code changed, so it needs a subject: `Jig-Spec: 147-02` resolves through the
  workspace (Q2) and must target this repo; the review covers it (Q3). No slice file is here,
  so no local flip and no `SLICE_ALREADY_DONE` from today's rule.
- **Workspace:** the flip is a local flip, so today's rules apply unchanged: `Jig-Spec`, a review
  that covers it, and `SLICE_ALREADY_DONE` if the PR base tip already has it `done`.

Two choices remain:

**(a) Should a code repo refuse work on a slice that is already `done` in the workspace?**

| | Option | Cost |
|---|---|---|
| **D1** | **No. The guard lives where the flip is (the workspace); hopper's claim branch prevents double dispatch** | 0 |
| D2 | Yes, `SLICE_ALREADY_DONE`, with spec 144's landed exception keyed on the commits that carry `Jig-Spec` for that slice | ~10 lines; without the 144 exception a branch that keeps going after a squash blocks again (the case spec 144 fixed) |

Recommendation **D1** for the beta, D2 parked (trigger: a real cross-repo re-do of a finished
slice). Cost of D1: reviewed code can merge in a code repo under a `done` slice id. It still
needs a fresh review, so it is attribution drift, not unproven code.

**(b) Does anything check that the code landed before the flip?**

| | Option | Cost |
|---|---|---|
| L1 | Nothing in code; the reviewer of the flip attests it | 0; the attestation is prose |
| **L2** | **A helper outside the plugin (`v3/tools/landed.py`): for each slice the PR flips to `done`, every repo in its `repos:` (other than the workspace) must have a commit on its default branch whose trailers name the slice in `Jig-Spec`. It reads local clones given to it; CI or hopper provides them** | 0 plugin lines; ~50 outside; a CI step that clones N repos |
| L3 | hopper checks it before opening the flip PR; jig has nothing | 0 in jig; the proof depends on hopper |

Recommendation **L2**. The proof stays git-checkable (a squash keeps the trailers when the
repo keeps the squash message setting `jig-check.yml` already requires, probed in slice 132-07), and hopper can call the same helper before it opens the flip PR (L3 for free).
Whether the workspace makes it a required check is the owner's call.

A gap that stays: spec 144's landed rule ignores a flip commit that changes no code file. A
workspace claim branch that keeps going after its own squash-merged flip therefore blocks
`SLICE_ALREADY_DONE` again. hopper uses one claim branch per slice, so this does not arise
there; a human who reuses a workspace branch gets 144's old advice (fresh branch or rebase).

### Q5. `Jig-Bug` and `Jig-Teeth`

Recommendation: the bug note lives in the workspace (`docs/bugs/`), next to the specs. The
`Jig-Bug`, `Jig-Teeth` and `Jig-Review` trailers go on the fix commit in the code repo, and
`teeth` runs there against that repo's PR base, unchanged (spec 146's fallback base and
every-bug rule apply per repo). `jig check` never resolves a bug id to a file, so this costs
nothing in code. A fix that spans two code repos carries one `Jig-Bug` with its own test in
each. A bug whose only honest test needs two repos at once cannot be proven by `teeth`; the
`fix` skill should say to prove it in the consumer repo with the provider pinned, and to
escalate to the owner if that is impossible. Cost: ~2 skill lines.

### Q6. Size

| Item | Plugin lines | Outside |
|---|---|---|
| Q1 `repos:` parse, lint, status JSON | ~6 | README fields |
| Q2 workspace lookup, self identity, `WORKSPACE_MISSING` | ~20 | CI example: workspace checkout step |
| Q3 review and build skill prose | ~7 | |
| Q4 D1 + L2 | 0 | `v3/tools/landed.py` ~50 + tests, CI example step |
| Q5 fix skill prose | ~2 | |
| **Total** | **~35** (2,135 -> ~2,170) | ~50 + tests |

It fits under 2,200, but takes over half of the 65 lines left, and spec 146 needs room too.
If both are approved, either one of them waits, or the owner decides a raise (a new ADR, as
ADR-0077/0078 did), or 2E moves the lookup outside (saves ~16 plugin lines, but code repos
would then need `v3/tools` as well as the plugin).

## Open questions

1. Is one workspace per code repo enough for now (no shared library targeted by two workspaces)?
2. Should `repos:` also be allowed on `spec.md` as a default for its slices (1D)?
3. Should the order of `repos:` mean merge order? Proposed: no; ordering between code repos is the
   slice author's to state in prose.
4. Is the workspace-side landed check (L2) a required check, or advisory?
5. ~~Spec 146 and spec 147 together likely need a cap raise. Which goes first?~~ Resolved
   2026-12-18: the owner raised the cap to 3,000 (ADR-0081) and has both built in parallel.
6. D1 versus D2: accept attribution drift in code repos for the beta?

## Conclusion

Open until the owner decides. Proposed: 1A, 2A, R2, O1 with D1 and L2, bugs in the workspace
with teeth in the code repo.

Promoted to: spec 147 (draft), ADR-0080 (Proposed)
