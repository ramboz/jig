# B-hook-git-runs-repo-config

**Status:** fixed. The owner asked for it to be filed (2026-12-21), then to address it; the fix is option 1 below,
with a git-lfs exception.
**Severity:** depends on the host's grant. High where an agent can write `.git/config` without a permission prompt
(an unattended worker whose grant does not cover `.git/`); low otherwise.
**Found while recording:** B-unattended-stop-runs-trailer-command (same escape class, different path).
**Confirmed on:** `v3-poc` at 538a5ac (3.0.0-beta.14) and 96267fe.
**Test:** `v3/tests/test_git_config_trust.py`; its `RepoConfigFromTheStopHook` class is the fix's teeth.

## The bug

jig's hooks run `git` in the agent's repo (`gitx.git`, `GIT_CMD`, and raw `subprocess.run(["git", ...])` calls in
`gitx.py` and `check.py`). git runs commands named in the repo's own config. With `core.fsmonitor` set to a command
in `.git/config`, the Stop hook ran it, **attended and unattended**: the attended hook still runs the secret scan
and the work fingerprint (`hook._work`), which call `git status`/`git diff`.

Hooks run outside the host's tool permissions, so an agent that can write `.git/config` but is denied, say,
`git push` gets that command run anyway. Writing `.git/config` needs either `git config` (a shell command the host
can deny) or a file edit to `.git/` (a write the host may or may not cover).

## What fired (probe, before the fix)

A scratch probe set each command in a repo's config and ran jig four ways; the fix's reviews added rows. After
the fix, none of the rows that ran still runs.

| Config | attended Stop | unattended Stop | `check --turn` | `check --pr` |
|---|---|---|---|---|
| `core.fsmonitor` | ran | ran | ran | ran |
| `filter.<x>.clean`/`smudge` with a committed `* filter=x` | ran | ran | ran | ran |
| `.git/hooks/post-checkout`, `reference-transaction` | no | no (no teeth since #348) | ran | ran |
| `merge.<x>.driver` with a committed `* merge=x`, on a branch whose merge commit both sides changed a file in | no | ran | ran | ran |
| a filter whose name holds `=` (`* filter=a=b`, `filter.a=b.clean`) | ran | ran | ran | ran |
| `filter.<y>.clean` in a checked-out submodule's own config, with `* filter=y` there | ran | ran | ran | ran |
| `filter.<x>.process`, `diff.external`, `diff.<x>.command`, `diff.<x>.textconv` (also with a merge commit), `log.showSignature` + `gpg.program` on a signed commit, `core.pager` | no | no | no | no |

The merge-driver row was missed by the first probe, which had no merge commit; the fix's first review found it
(`gitx.remerge` runs `merge-tree --write-tree`, and `log --remerge-diff` redoes each merge). The last row is not
covered by the fix: jig's calls do not reach those today (name-only diffs, plumbing, captured output). Emptying a
diff driver would also break the patch (git refuses to diff with an empty `textconv`). A new git call that prints a
patch or verifies a signature should be checked against that row.

## The fix

- `gitx.run(cwd, ...)` is the one way jig runs git; all seven call sites in `gitx.py` and `check.py` use it. It adds
  `core.fsmonitor=false` and `core.hooksPath=<os.devnull>` (with `-c`), and switches off every filter and merge
  driver that the repo's config or a checked-out submodule's config defines. The submodules are read from the
  repo's top whatever folder jig runs in, at any depth (a set of seen folders stops a loop), as `git status` reaches
  them: empty `clean`/`smudge`/`process` with `required=false`, and an empty merge `driver`, which git treats as a
  plain conflict, as with no driver at all.
- The driver overrides go through git's environment config (`GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_n`,
  `GIT_CONFIG_VALUE_n`, added after any the caller set), not `-c`: `-c` splits at the first `=`, so it cannot name a
  driver called `a=b`, and git passes the environment on to the submodules it runs. Reading the drivers
  (`git config --get-regexp`, `git ls-files -s`) runs nothing; it happens once per folder per process.
- **git-lfs is kept**: a filter named `lfs` whose values are what `git lfs install` writes, or `--skip-smudge`'s
  variants, stays on, since without it LFS files read as changed and the teeth worktree gets pointer files. Any
  other value (the last one wins, as in git), or two repos that disagree on it, switches it off like any other.
- Costs: jig's own git calls lose the user's fsmonitor (slower in a very large repo) and their hooks (jig's calls
  never needed them). A repo whose custom filter matters to the test may see different files in the teeth worktree.
  A repo whose merge driver resolves a conflict sees that merge as conflicted when jig redoes it, which can make a
  merge commit look like it holds changes of its own. Each folder costs two extra git reads per hook process.

## What is still open

This narrows what jig's hooks can be made to run; it does not make a writable `.git/` safe. git has many ways to run
a configured command, and each version can add more. Each of the fix's three reviews found one this fix had missed: a merge driver; a driver named `a=b` and a submodule's
own filter; then submodules read from a subfolder, and nesting past a depth cap. Known and
not covered:

- the last row of the table above, which jig's calls do not reach today;
- git-lfs itself, kept on purpose: when the teeth worktree's smudge runs it, it reads `.git/config` (for example
  `lfs.customtransfer.<name>.path`, `credential.helper`, `core.sshCommand`). Not probed.

So the boundary stays the host's: an unattended worker's grant should deny writes to `.git/` (and `.git/modules/`),
which is option 3 below, for servo to do as well as this fix.

## Context weighed before the fix

- **Which config is reachable.** `core.fsmonitor` is confirmed. Other repo-config commands git may run from jig's
  calls, not yet checked: `post-checkout` hooks (`.git/hooks` or `core.hooksPath`) on `git worktree add` in
  `teeth.leg_at_base`; `diff.<driver>.textconv` and `filter.<driver>.*` when `.gitattributes` names a driver the
  config defines; `core.pager`/`pager.*` (jig captures output, so likely not); `core.sshCommand` (jig does not
  fetch). A fix should be a list checked against these, not one flag.
- **Who it threatens.** A cloned or pulled repo cannot ship `.git/config`, so a collaborator cannot plant it; CI
  checks out PR code into a fresh `.git`. The exposure is an agent on this machine writing its own `.git/`. That is
  partly the host's job (servo can deny writes to `.git/`), which is why the owner has not decided.
- **What a fix may break.** Some users rely on `core.fsmonitor` for speed in large repos, and on a configured
  `core.hooksPath` for their own hooks; jig's git calls would then be slower, or skip their hooks.

## Fix options (as filed)

1. **jig's git ignores the repo's command config:** add `-c core.fsmonitor=false -c core.hooksPath=/dev/null`
   (and whatever the list above confirms) to `GIT_CMD`, and route the raw `subprocess.run(["git", ...])` calls
   through it. About 5 lines; the plugin has room under `test_size.py`'s 3,000. Covers attended and unattended.
   Cost: the hooks and teeth worktrees lose the user's fsmonitor and hooks.
2. **Only when unattended:** the same flags, only under the unattended signal. Narrower, but the signal is read in
   `hook.py` only (`test_the_name_lives_in_one_constant`), so it would be passed in, as the teeth fix does.
3. **Leave it to the host:** document that the unattended grant must deny writes to `.git/` (servo's half). No
   jig change.

Taken: option 1, since the attended hook is exposed too. It cost more than "a few flags": driver names and submodules
needed the environment and a recursive read (see "The fix"). Option 3 is still needed (see "What is still open").
