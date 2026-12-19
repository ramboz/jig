---
status: DONE
release: jig-v3
---

# Spec 147: work whose slice is in a workspace repo and whose code is in other repos

> **Approved to build by the owner (2026-12-18): "Raise the cap to 3K, then build spec 146 and
> 147 in parallel local sessions".** Built with the recommended options below; the owner accepted
> ADR-0080 on 2026-12-18 ("Accept ADR-0080"). The number is provisional and local, as for specs 137-146. Options, pros and cons, and line costs are in
> [R-003](../../research/R-003-cross-repo-proof.md); the hard-to-reverse part is
> [ADR-0080](../../decisions/adr-0080-cross-repo-workspace-proof.md) (Accepted). The slices below
> draft the recommended options; if the owner picks others, the slices change and keep their shape.

## Why

The owner's setup: one **workspace** repo holds the docs (specs, ADRs, bugs, release plans),
and each slice changes code in one or more separate **code repos**. hopper will dispatch such
slices as a fast follow after its v0. The owner has decided for hopper that the claim branch
lives in the workspace and that a slice names its target repos in its frontmatter.

jig v3 cannot prove that work today. In a code repo, `jig check` blocks `NO_SUBJECT`
("Jig-Spec names no slice file at HEAD"), because the slice is in another repo. Nothing names
which repos a slice changes, and nothing says in which order the code and the `done` flip land.

## Proposed rules

1. **A slice names its repos.** `repos: [owner/name, ...]` in the slice frontmatter (one line,
   values lowercased as all frontmatter is). A repo is its remote path: `owner/name` on
   github.com, `host/owner/name` elsewhere. No `repos:` line means the repo that holds the slice.
2. **A code repo resolves `Jig-Spec` through its workspace.** A code repo names a local
   checkout of its workspace (`JIG_WORKSPACE`, or `git config jig.workspace`). An id that is
   not a slice file at HEAD is looked up on the workspace's default branch, and that slice's
   `repos:` must name this repo. jig never fetches the workspace.
3. **Unreachable workspace.** `jig check --pr` fails closed (`WORKSPACE_MISSING`);
   `jig check --turn` notes it and accepts the id, since CI decides.
4. **One review, one trailer per repo.** A single fresh review sees every target repo's diff;
   its verdict is written into each repo as that repo's own `Jig-Review`, naming that repo's
   tree. Spec 145's rule holds in each repo unchanged.
5. **Code first, flip last.** Code repos merge first, in any order; the workspace PR that flips
   the slice to `done` merges last. A helper outside the plugin checks that every repo in
   `repos:` has a commit naming the slice on its default branch before the flip.
6. **Bugs.** The bug note lives in the workspace; `Jig-Bug`, `Jig-Teeth` and `Jig-Review` go on
   the fix commit in the code repo, and `teeth` runs there, unchanged.

Not proposed (see R-003): a repo registry, roles, a federated status view, a qualified
`Jig-Spec` form, cross-repo `SLICE_ALREADY_DONE` (parked), cross-repo teeth.

## Scope

| # | Slice | Where | Plugin lines |
|---|---|---|---|
| 01 | A slice's `repos:` field: lint and `jig status --json` | `v3/plugin/jig/spec.py`, `status.py`, `v3/README.md` | ~6 |
| 02 | A code repo resolves `Jig-Spec` through its workspace | `v3/plugin/jig/check.py`, `reasons.py`, `v3/ci/jig-check.yml`, `v3/README.md` | ~20 |
| 03 | Skills: one review across repos; bugs in the workspace, teeth in the code repo | `v3/plugin/skills/review/SKILL.md`, `build/SKILL.md`, `fix/SKILL.md` | ~9 |
| 04 | The workspace flip lands last: `v3/tools/landed.py` | `v3/tools/`, `v3/ci/` | 0 |

Total about 35 plugin lines, 2,135 -> about 2,170, under the 3,000 cap (ADR-0081, which the owner
raised so specs 146 and 147 can be built side by side).

## Order with spec 146

Spec 146 (draft, branch `claude/teeth-new-code-base`) changes the `Jig-Bug` block of
`check._check`, right after the `Jig-Spec` id check that slice 02 changes. The owner chose to build both in
parallel; neither depends on the other's behaviour, so whichever lands on `v3-poc` second
rebases and resolves the textual conflict in `check._check`.

## What it means for hopper

- Reads `repos` per slice from the workspace's `jig status --json` (`null`: the workspace only).
- Sets `JIG_WORKSPACE` in every code-repo worktree it creates; without it, every Stop hook
  there blocks `NO_SUBJECT`.
- Dispatches one review per slice across its repos and writes the trailer into each repo.
- Merges the code PRs first, then opens the workspace flip PR from the claim branch, after
  `v3/tools/landed.py` passes. One claim branch per slice (a reused workspace branch that keeps
  going after its squash-merged flip blocks `SLICE_ALREADY_DONE`; R-003 Q4).
- Code-repo CI needs a read token for a private workspace.

## Deviation log

- **Lines.** The plugin went from 2,135 to 2,210 lines, about 75 rather than the estimated 35:
  01 about 12 (the `repos()` parser and the lint rule), 02 about 38 (`check._this_repo` and
  `check._workspace_ids`, with their messages), 03 about 26 of skill prose. Under the 3,000 cap
  (ADR-0081); every skill stays under 150 lines.
- **01.** An entry segment must hold a character other than `.`, so `..` and `.` are refused
  (a `repos:` entry becomes a clone path in 147-04); `.github` is allowed. A trailing comma
  (`[a/b,]`) is an empty entry and lints `LINT_REPOS`.
- **02.** A relative `JIG_WORKSPACE` or `jig.workspace` is read from the code repo's top
  folder. "A git checkout" means the workspace path is its own top folder: a plain folder
  inside the code repo would otherwise resolve to the code repo itself. The workspace is read
  with `rev-parse`, `ls-tree` and `cat-file` only (no textconv, filters or hooks; a test
  sets `core.fsmonitor` there and checks it never runs). A workspace slice with no `repos:`
  line blocks `NO_SUBJECT` in a code repo ("for the workspace only"). The workspace is only
  consulted for ids with no slice file at HEAD, so a missing workspace never blocks a local id
  (AC 3). The scp form `git@host:owner/name`, `ssh://` ports and credentials in the URL are
  normalized away; a credential is never printed. `JIG_WORKSPACE`, `GITHUB_REPOSITORY` and
  `GITHUB_SERVER_URL` join the variables the test harness clears.
- **03.** The `fix` skill's two-repo bug: the consumer's fix commit moves the provider pin to
  the fixed provider, so `teeth` sees red on the base and green at HEAD; otherwise escalate.
- **04.** `landed.py` also exits 2 for a `repos:` entry that is not of the lint shape (never a
  path outside `--clones`) and for a base that does not resolve; with no flipped cross-repo
  slice it prints one line and exits 0. The workspace itself is known as in 02
  (`GITHUB_REPOSITORY`, else `origin`). The CI example (`v3/ci/jig-landed.yml`) checks out
  ramboz/jig at a pinned `JIG_REF` for `jig status --json` and the tool, sends the token only
  to github.com as a header (never stored in a clone's config), and makes blobless,
  no-checkout clones. `v3/README.md` and `v3/ci/README.md` point to both CI files.
- **Tests.** `test_readouts.StatusJson.test_fields_and_values` now expects `"repos": null`.
- **First review (pass, nits).** Fixed: a `repos:` entry must have the lint shape before it
  can match this repo (`[app]` no longer matches any `*/app`); a trailing `/` on
  `GITHUB_SERVER_URL` is dropped; an unbalanced `[acme/app` lints `LINT_REPOS`; `landed.py`
  caches each clone's ids and says when a flipped slice names only the workspace; the CI
  example masks the auth header, skips the workspace on any server host, and pins `JIG_REF`
  with a placeholder (no released tag has spec 147 yet); a test line that asserted nothing is
  gone. Left open: `landed.py` and the CI example key clones by `owner/name`, so two entries
  with the same owner and name on different hosts share one folder.
- **Second review (fail, one blocker).** The CI example ran `python3 -` from the PR checkout
  in the step that held the token, so a PR's `json.py` would have run beside it. Fixed: every
  `python3` in the example runs with `-I`; the step that reads the PR's files has no token and
  writes to `$RUNNER_TEMP`; the PR checkout has `persist-credentials: false`; the changed-file
  list diffs against the merge-base. A test pins `-I` and the step split. Nits fixed: an scp
  URL with an all-digit owner (`git@host:123/app`) is no longer read as a port (both copies);
  `landed.py` checks an entry's shape before it can count as the workspace; a test shows a
  `Jig-Teeth` command never runs when the workspace check blocks. Left as is: `landed.py`
  copies the plugin's small helpers (AC 5 asks it to share no code), so a fix to one needs
  the other.
- **Third review (pass, nits left open).** The CI example lists repos for slices changed since
  the merge-base while `landed.py` compares with the base tip, so a slice the base moved back
  from `done` after the branch point would show as a missing clone (exit 2); the CI example
  reads a bare `owner/name` as github.com while `jig check` matches it by suffix on any host;
  `repos: Acme/App` lints clean because frontmatter is lowercased first (documented); the CI
  example tests check strings, not its inline Python.
- **Merge with v3-poc (spec 146 landed first) and its review (pass, nits).** Both sides of
  `check.py` were kept; the workspace `ls-tree` reads through 146's `names()` (`-z`), now
  tested with a non-ASCII slice name. The review found `landed.py` missed a flipped slice
  with a non-ASCII file name (it read `ls-tree` without `-z`), which let it pass silently: fixed
  inline with `-z` (it imports nothing from the plugin) and tested. The two code comments
  that still said "ADR-0080, Proposed" now name it as accepted. Left open: a `repos:` entry is
  echoed into the block message as written (the lint shape allows no control characters).
- **Last review's `landed.py` nits (owner asked, 2026-12-18).** `landed.py` now checks that
  `HEAD` is a commit, as it checks `--base`, and exits 2 when the slice listing fails, rather
  than printing "no slice ... flipped" and exiting 0 (tested with an unborn branch; the
  listing-failure branch itself has no test, as `ls-tree` on a verified `HEAD` hardly fails). The
  listing runs through `git -C .` like the tool's other git calls. A test no longer runs the
  check twice. A second merge of `v3-poc` (`Jig-Trivial`, #292) kept `v3-poc`'s own ADR-0081:
  both branches had raised the cap to 3,000 under that number.

## Amendments

> Per [ADR-0010](../../decisions/adr-0010-amendment-scope-records-vs-live-prose.md): this spec
> is DONE, so later corrections are recorded here; the sections above are kept as built.

- 2026-12-19, approved by the owner ("delete the three merged branches, and fix the numbers"):
  the number is final. It is on `v3-poc`, and no other branch uses spec 147.
