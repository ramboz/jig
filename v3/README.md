# jig v3 (beta)

> **Beta (`3.0.0-beta.16`).** Expect rough edges; report them.
>
> jig applies only in repos that adopted it: ones with `.github/workflows/jig-check.yml`, `git config
> jig.enforce true`, or work that already carries a `Jig-Bug`/`Jig-Spec` trailer. Elsewhere the agent is told to
> leave jig out of it unless you ask, and the hooks refuse only secrets, destructive commands and edits to
> `docs/conventions.md`. Where it applies, the Stop hook blocks only on a committed secret while you are present,
> and enforces the whole check in an unattended run. Trailers count only until that work lands, so add the
> workflow (or set `jig.enforce` in each clone) to make it last.

The v3 plugin lives in `v3/plugin/` on the `v3-poc` branch. It is named **`jig-v3`**, so it
installs next to the v2 plugin (`jig`) in the same profile. Skills are namespaced by plugin
(`jig-v3:fix` vs. v2's `jig:bug-fix`), and hooks are per plugin, so nothing collides.
Disable one of the two when comparing, or both sets of hooks will fire.

## Known Copilot CLI quirk

In non-interactive runs (`copilot -p ...`), calls to the plugin's `jig` CLI by its absolute
installed path (for example `jig teeth`) are denied by Copilot's permission layer unless you
allow the plugin directory: add `--add-dir <installed plugin dir>`. Interactive sessions just
ask for permission. (In the sandbox comparison S1 run, adding `--add-dir` removed the denials.)

## Trivial changes

A typo, copy, colour or spacing change needs no spec, bug record, teeth or review. End its commit
message with a label that says why:

```
style: show four peppers on library cards

Jig-Trivial: one display value, asked for by the owner
```

- Every commit of yours that changes code needs the label. A plugin's skills and other `.md`
  files count as code; docs, changelogs and commits that only bump a version do not. `jig check` prints the reasons and
  passes, in an unattended Stop hook and in CI. Commits already on the remote's default branch do not count
  as yours. After updating from another shared branch, run `jig base <that branch>`.
- A merge needs one only if you changed code in it: a conflict you resolved, or a side you dropped.
  Git before 2.35 cannot tell, and no git can for a merge of three or more branches: label those.
- The label does nothing beside your own `Jig-Bug` or `Jig-Spec` work that has not landed yet: that
  work is reviewed whole. Put the tweak on its own branch. With no remote, run `jig base HEAD` once
  the earlier work has passed.
- After a squash merge, start a fresh branch for the next tweak: the old branch's commits are not on
  the default branch, so they are still checked with it.
- A secret still blocks, and uncommitted code is still reported.
- CI uses the repo's own copy of the plugin, from the PR's base. Update that copy first.

## When a review goes stale

- After a review, any change this branch commits needs a new one, documents too (spec 154). Two things are free: a change to
  only the status word on a `status:` line or in the board's status cells, and a merge of the base branch that had no conflict and no
  edit but a status.
  So finish the documents before you ask for the review.
- If the board's status cells conflict in that merge (another branch marked the next row), abort it, undo your row in a commit,
  merge, and set the row again. The review stays valid; resolving the conflict makes it stale.
- The base branch is the PR's base in CI. In a session it is the default branch on `origin` (or the local `main` or
  `master` without a remote). If the work starts from another branch, run `jig base <ref>` again after merging it.
- A branch that has not landed counts as your own work when you merge it. Merges of three or more branches always count.
- A change you undo in a later commit counts too, unless the branch ends up exactly as reviewed with no merge in between.
- Git before 2.38 cannot redo a merge to compare it, so there every merge after the review needs a new one.
- Keep the reviewed commit on the branch: CI compares against its tree to see that only a status
  changed. Flip the status in a new commit. When an amend, rebase or squash dropped the reviewed
  commit, `jig check` says so in the author's clone too, before the push (spec 145).

## When you are asked, and when the Stop hook blocks

With you present, in a repo that adopted jig (ADR-0085):

- Before it calls work done or opens a PR, the agent runs `jig check --turn` and asks you one question about
  what is missing, such as a review. Your answer settles it. If you go ahead, it lists the gaps in the PR.
  Nothing forces it to ask: that is an instruction, not a gate.
- The Stop hook blocks only on a committed secret, and does so every time. Its silence is not proof.
- In CI, `jig check --pr` fails on a committed secret, on a test or review claim shown to be false, and when it
  finds no base to compare with. Any other gap is a warning in the job summary. To refuse gaps too, use
  `jig check --pr --strict`. A run with `PEGBOARD_UNATTENDED=1` is always strict, but a CI job does not inherit
  that from the agent: a repo whose PRs come from unattended agents needs `--strict` in the workflow.
- With no remote, a new session on the default branch starts its base at the current commit, so it does not see
  a secret committed before it. A `git clone --single-branch` has the same limit, and can read as not adopted.

In an unattended run the Stop hook blocks on every finding:

- Only when the work changed since the turn before: a commit, an edit to code, or a new `jig base`. A
  turn that changed nothing ends in silence. The first stop of a session is always checked, so it also
  answers for unproven work an earlier session left on the branch.
- It blocks again in the same turn only when the agent changes the work and it fails for another reason,
  at most three times.
- Sessions in one checkout share this memory: a change reported to one is not reported to the other.

Commit what the `adopt` skill installs with `Jig-Trivial: sets jig up, asked for by the owner`. CI
still fails on that PR when the checker comes from the PR's base, so it needs the owner's override.

## Existing tests that lost lines

`jig check` prints a note that names each test file of the base that the work deleted, took a line from, or moved to a path
that is no test file (spec 156). It is there for the reviewer and for whoever merges: did the behaviour change, or was the test
weakened? The note never changes the result, also with `--strict`, and work labelled trivial gets it too. In CI the job summary
gives the number and the job log the names. It covers fixtures in a test folder, and names harmless edits, such as a reworded
line. Whether a file moved is git's guess, so a moved one shows both paths. What a merge of the base
branch brought in is left out; in a session that is the default branch, so after merging another one run `jig base <ref>` again.
For the same reason, work committed on the default branch itself is no longer named once it is pushed there.
**It misses a test weakened only by added lines**, such as a skip marker or an early return.

## What the test printed

When `jig teeth` or `jig check` reports that the test is not green on HEAD, hit an import error, matched no tests or could not
run, stderr shows the last 20 lines it printed there on stdout, then the last 20 on stderr (spec 156). `jig teeth` also shows them for the base when the proof
holds: compare that failure with the bug report before you use the trailer.

## Machine-readable output

For a dispatcher or a dashboard (spec 139). Text output is unchanged without `--json`.

`jig status --json` prints one object. It lists every spec and slice under `docs/specs/`, or of the listed projects in view
(see "Projects in subfolders"), done ones included, in number order (`--all` changes nothing):

```json
{"version": 1, "specs": [
  {"project": null, "id": "139-factory-readouts", "path": "docs/specs/139-factory-readouts/spec.md",
   "status": "ready", "release": "jig-v3", "slices": [
     {"id": "139-01", "path": "docs/specs/139-factory-readouts/slice-01-status-json.md",
      "status": "ready", "repos": null, "spec_trailer": false, "review": null}]}]}
```

- `version`: `1`. It changes only when a field is removed or changes meaning; new fields
  may appear without a change, so ignore keys you do not know.
- `specs`: `[]` when there are none. Each has `project` (its name in `.jig/projects`, `null` with no list), `id` (the folder
  name, as `<project>/<folder name>` when several projects are listed), `path`
  (repo-relative), `status`, `release` (the frontmatter `release:` slug, or `null`) and
  `slices`.
- `slices`: each has `id` (`NNN-MM`, or `<project>/NNN-MM`; `NNN-MMa` for a file named `slice-MMa-...`; `null` for another file whose name
  starts with the word `slice`, or whose folder is not `NNN-...`), `path`, `status`, `repos`, `spec_trailer` and `review`.
- `status`: the frontmatter value, lowercased (`draft`, `ready`, `done`, or whatever the
  file says); `"?"` when the file has no `status:` line, `""` when the line is empty.
- `release`: frontmatter values are read lowercased, so `release: Jig-V3` reads `jig-v3`.
- `repos`: the slice's `repos:` entries in file order (see "Cross-repo work"), or `null` when
  the slice has no `repos:` line, which means the repo that holds the slice.
- `spec_trailer`: `true` when a commit since the base names the slice in `Jig-Spec`.
- `review`: `"pass"` or `"fail"` when the newest `Jig-Review` since the base covers the
  slice, else `null`. Any verdict other than `pass` reads `"fail"`, as `jig check` treats it. Both evidence fields read the same base as `jig check`.

`jig check --turn --json` and `jig check --pr --json` print one object on stdout and keep
their exit codes (0 ok, 1 blocked) and stderr lines: `{"version": 1, "ok": true, "gaps": []}` or
`{"version": 1, "ok": false, "code": "NO_SUBJECT", "kind": "overhead", "detail": "...", "gaps": [...]}`.
`code` is a stable reason code and `kind` is `substantive` or `overhead` (`jig/reasons.py`). `gaps` lists what a
user may accept, each with `code`, `kind` and `detail`. **`ok` mirrors the exit code, so `--pr` without `--strict`
says `ok` with gaps in the list:** a dispatcher that needs proven work passes `--strict`, which stops at the first gap.

## Projects in subfolders

For a repo whose specs are not in the root's `docs/specs/`, or that holds several isolated sets of them (spec 157, ADR-0088).
Commit `.jig/projects`, one project per line: a name and the folder that holds its `specs/` and `decisions/`.

```
# name   folder
cwv      docs/opportunities/cwv
```

- **Names** are lowercase letters, digits and single `-`. Folders are named from the repo's top, with no spaces and no `..`; `.` is
  the top itself. Lines that start with `#` are skipped. `jig lint` reports `LINT_PROJECTS` for a bad line or a folder that is not there.
- **Only the listed projects count.** To keep using the root's `docs/specs/` too, list it: `main docs`. With no file, it is the one project.
- **Ids.** With one project they stay `007-02`. With more, they are `<name>/007-02` in `Jig-Spec`, in `covers:` and in `jig status`.
  So listing a second project changes the first one's ids: reword the commits of branches still open.
- **What `jig check` reads.** The list at HEAD, and the projects that only the base (or, with `--pr` and a base ref, that branch's tip)
  lists, so dropping one hides nothing in its folder. Those keep their name as a prefix: `cwv/007-02`. A branch that replaces the root's
  `docs/` finds that one under `docs/`. If a name is taken by another folder it gets `-old`.
- A project's `specs/` and `decisions/` are documents once the base lists it, as `docs/` is. The rest of its folder is code by the usual rule.
- The proof is per branch, not per project: a branch that touches two projects proves both.
- **`jig status` and a bare `jig lint`** read the project whose folder you are in, the deepest one if they nest. From the repo's
  top, or outside every project, they read all of them. A number may repeat between projects, not within one.
- The write hook protects each project's `conventions.md` too, and the session-start text names the projects. A spec's `release:`
  names a plan in its project's own `releases/` when that folder exists, else in `docs/releases/`.
- A list that is empty or has a bad line blocks `PROJECTS_INVALID` (overhead), also without `--strict`, and `jig status` stops on it.
- jig does not notice a project nobody listed. Moving a project's folder without listing the new one takes it out of jig's sight:
  `jig check` only notes that nothing is left in the old folder. Protect the list with CODEOWNERS (`v3/ci/CODEOWNERS.example`).

## Cross-repo work

For a **workspace** repo that holds the specs, ADRs and bugs, with the code in other repos
(spec 147, ADR-0080).

- **A slice names its repos:** `repos: [acme/app, gitlab.example.com/acme/lib]`, one
  frontmatter line, brackets optional, comma-separated. An entry is the remote path:
  `owner/name` on github.com, `host/owner/name` elsewhere; lowercase letters, digits, `.`, `_`
  and `-` (frontmatter is read lowercased). `jig lint` reports `LINT_REPOS` for another shape,
  an empty list or a duplicate. No `repos:` line means the repo that holds the slice.
- **A code repo reads its workspace.** Set `JIG_WORKSPACE`, or `git config jig.workspace`, to
  a local checkout of the workspace (a relative path is from the repo's top). `jig check`
  looks a `Jig-Spec` id up there only when no slice file at HEAD has it. It reads the
  workspace at `origin/HEAD` if that ref exists, else at `HEAD`, as git data only: it never
  fetches it and runs nothing from it, so a slice that is new on the workspace needs a fetch
  there first. The workspace slice's `repos:` must name this repo, or `NO_SUBJECT` says which
  repos it names. This repo is `GITHUB_REPOSITORY` on the `GITHUB_SERVER_URL` host (github.com
  when unset), else the `origin` URL, as lowercased `host/owner/name`; an entry names it when
  that ends with `/<entry>`. With no workspace set, nothing changes.
- **A workspace that is set but is not a git checkout** blocks `WORKSPACE_MISSING` (overhead)
  in `jig check --pr --strict` and is a warning without `--strict`. `jig check --turn` notes it and accepts the ids
  unchecked. `v3/ci/jig-check.yml` has the commented checkout step, with a read-only token.
- **A workspace may list projects** (spec 157): the ids are then the ones its list at that ref gives, `one/007-02` when it has
  several, and the ids `landed.py` looks for are the ones from `--base`'s list, which the code repos were checked against.
- **Code first, flip last.** The code repos merge first; the workspace PR that flips the slice
  to `done` merges last. `python3 v3/tools/landed.py --base origin/main --clones <dir>`, run in
  the workspace (a tool, not part of the plugin), exits 1 unless each repo a flipped slice
  names, cloned at `<dir>/<owner>/<name>`, has landed it (spec 150, ADR-0084): its default
  branch has a commit whose closing `Jig-Spec` trailer names the slice (a merge, a rebase or a
  squash that kept the messages), or another ref in the clone (a PR head such as
  `refs/pull/<n>/head`, or a remote branch) names it on its first-parent commits since its
  fork from the default branch, and every file that ref
  added or changed is on the default branch since its fork with the same blob id, and every
  file it deleted is gone at the tip. A later change to such a file does not undo it. So any
  squash message works: `jig check` reads trailers from a branch's commits before it merges,
  and nothing depends on them surviving the merge (the default-branch check above uses them
  only when they are there). It reads local clones only and never fetches; fetch the PR
  heads first.
  `v3/ci/jig-landed.yml` is an example workspace job that does.

## Unattended runs

When a dispatcher launches a session with no one watching (servo's `ready launch` sets
`PEGBOARD_UNATTENDED=1`; the name is a proposal and lives in one constant in `jig/hook.py`),
no Stop or pre-tool-use hook message tells the agent to ask the user, and the session-start context
gains a short section that says no user is present. A Stop block, `jig check` and `jig teeth` name the
next step for their reason (ADR-0085): for a missing or stale review, to launch a fresh reviewer, at
most two reviews for the work. jig states that limit but does not count reviews. If the step does not
work, the agent hands off: it commits what it has, leaves it on the branch, says what is missing,
leaves no slice marked done, and stops. The pre-tool-use deny for a destructive command or a protected
file says to leave it for the owner. Only the value `1` turns this on. The hook stays fail-open, and the
required CI job is still the gate: run it as `jig check --pr --strict`, or unreviewed work only gets a warning.

## Beside servo v1's Stop hook

Both plugins register a Stop hook, and both fire on the same stop (spec 138-02).

| | jig | servo v1 (`templates/stop-hook.sh`) |
|---|---|---|
| Blocks when | on a committed secret; in an unattended run in an adopted repo, also when `jig check --turn` fails | the gate's composite is below threshold |
| Counts | consecutive failing stops in one stop loop that changed the work, blocked or quiet; ignored on a new turn (`stop_hook_active` false), cleared when a stop passes or on a release | turns in the session's `.servo/runs/<session>.jsonl` |
| Lets go | after one block per unchanged reason (a later stop that changed nothing is silent and not counted; one that changed the work gets a `systemMessage` and counts); on a changed reason once 3 or more failing stops are counted, which can come after fewer than 3 blocks; never for `SECRET_COMMITTED` | at plateau (3 flat composites) or turn 20 |
| On its own error | lets the agent stop | lets the agent stop (its template treats gate exit 2 as an environment error) |

- **Order and reason.** Claude Code runs matching hooks in parallel, in no documented order
  ([hooks reference](https://code.claude.com/docs/en/hooks.md)). A `block` keeps the agent going and an
  omitted decision allows the stop (its Stop decision table); no mixed-result rule is stated. How the host combines two blocking reasons is not documented and was not probed
  here; expect the agent to see servo's, jig's, or both. Each reason stands alone, so either
  is enough to act on. jig's `systemMessage` is shown to the user, not documented as reaching
  the agent. How Copilot and Codex combine two blocking hooks was not probed.
- **The caps** (unattended; with a user present jig blocks only on a secret). While servo blocks, every stop jig sees has `stop_hook_active` true, so jig
  treats a long servo loop as one stop loop: it blocks once for a reason that does not change
  and then stays quiet, and it never blocks more than 3 stops in a row. Once servo lets go,
  jig adds at most 3 more blocks. The two caps do not reset each other.
- **The host's cap.** Claude Code's hooks reference: after stop hooks have continued the turn
  8 times in a row, it ends the turn; the count resets when the agent calls a tool, and
  `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` raises it (whether it counts across hooks is not stated).
  Copilot ends the turn after 8 consecutive blocks (the release plan's Risks, from spec
  132's probes). An agent that acts on a block calls tools, which resets the host's count, so in
  practice servo's 20 (counted per session, across turns) is the longer bound. Not probed.
- **A committed secret** is never released by jig, so it outlasts servo's cap; only the host's
  cap ends that loop.
- **servo's `NO_SUBJECT` finding** (servo `docs/research/servo-v1-poc-plan.md`, 2026-12-10).
  jig 3.0.0-beta.1 blocked a servo coordinator session because the base was
  merge-base(`origin/main`, HEAD) and its 61 commits had no `Jig-` trailer. It was fixed in
  beta.2 by 46613d7: the Stop hook enforces only in repos that adopted jig, and since spec 151 only unattended. The per-worktree
  pin (c7125d5, 7ff7313) did not change this; the pin still spans the 61 commits. If servo
  adopts jig, the block comes back by design and offers `jig base <ref>` to leave the earlier
  commits out (`v3/tests/test_stop_composition.py`).

## Install from a GitHub tag (all hosts)

Each host has a v3 marketplace pointer at the repo root, so a pinned tag install works
without cloning. Example tag: `v3.0.0-beta.16`.

### Copilot CLI

```sh
copilot plugin marketplace add ramboz/jig#v3.0.0-beta.16
copilot plugin install jig-v3@jig-v3
```

### Claude Code

```text
/plugin marketplace add ramboz/jig#v3.0.0-beta.16
/plugin install jig-v3@jig-v3
```

Claude Code fetches the plugin at the tag its marketplace entry names. Only `v3.0.0-beta.9`
and later name one: earlier tags fail with "Subdirectory 'v3/plugin' not found" (issue 274).

To move an existing install to another tag, remove the marketplace, add it at that tag, install
the plugin again, and restart Claude Code:

```sh
claude plugin marketplace remove jig-v3
claude plugin marketplace add "ramboz/jig#<tag>"
claude plugin install jig-v3@jig-v3
```

Removing the marketplace also uninstalls `jig-v3@jig-v3` and clears its saved options and data.
Adding the marketplace again without removing it first fails ("its source doesn't match its
extraKnownMarketplaces entry"), and `/plugin update` then stays on the old tag.
`claude plugin marketplace list --json` shows the tag in use as `ref`.

### Codex

```sh
codex plugin marketplace add ramboz/jig#v3.0.0-beta.16
codex plugin add jig-v3@jig-v3
```

After install, run `jig where` once to print the exact command path jig expects.

## Toggle v2 and v3

```sh
copilot plugin disable <v2 jig name> && copilot plugin enable jig-v3@jig-v3   # use v3
copilot plugin disable jig-v3@jig-v3 && copilot plugin enable <v2 jig name>   # back to v2
copilot plugin list
```

(`<v2 jig name>` is the `jig@...` entry that `copilot plugin list` shows, e.g. `jig@ai-pegboard`.)

## Two profiles, same task in parallel

`COPILOT_HOME` isolates plugins and settings per profile. Seed each from your config so login carries over:

```sh
mkdir -p ~/.copilot-v3 && cp ~/.copilot/config.json ~/.copilot-v3/
COPILOT_HOME=~/.copilot-v3 copilot plugin marketplace add ramboz/jig#v3.0.0-beta.16
COPILOT_HOME=~/.copilot-v3 copilot plugin install jig-v3@jig-v3
COPILOT_HOME=~/.copilot-v3 copilot plugin disable <v2 jig name>   # the copied config lists v2 as installed
COPILOT_HOME=~/.copilot-v3 copilot        # v3 run; plain `copilot` stays on v2
```

## Develop

```sh
copilot --plugin-dir v3/plugin      # loads without installing
python3 -m unittest discover -s v3/tests -q
```

A version bump changes the three `v3/plugin/*/plugin.json` files and the `ref` of the Claude
Code entry in the root `.claude-plugin/marketplace.json` together, to the tag about to be cut.
`v3/tests/test_release.py` fails if they disagree. CI runs the v3 tests on every PR (`.github/workflows/v3-tests.yml`).

## What the work costs

```sh
python3 v3/tools/cost.py                            # per host: project, task, ticket, agent
python3 v3/tools/cost.py --by project,task          # nested
python3 v3/tools/cost.py --host claude --by spec,agent --project jig --since 2026-12-01
python3 v3/tools/cost.py --by tag.phase             # any key passed to `jig tag`
```

A tool in this repo, not part of the plugin. It reads each host's own session logs, with or
without jig, and reports each host apart in the unit that host records:

| Host | Unit | What the host records |
|---|---|---|
| Copilot CLI | credits | a price on every model call |
| Claude Code | dollars | a running total per model; the report splits it over that model's calls by their tokens, at per-token prices fitted to those totals |
| Codex | tokens | token counts only, no price |

Task and ticket come from the strongest source at hand, and each table says how much spend
rests on each source:

1. **Tag.** `jig tag task=review item=SITES-1234` (the `spec`, `build`, `fix`, `review` and
   `decide` skills run it). It only prints its arguments: the host keeps the command in the
   session log, so the label lasts as long as the log. It covers the same agent's work
   until the owner's next message; a subagent keeps every tag but `task`. Any agent can run it,
   jig or not, and `: jig tag …` works without jig installed.
2. **What the host recorded.** The subagent's type (`jig:reviewer` is review, `Explore` is
   research, `Plan` is architecture) or the skill loaded in the same request. A name with
   no kind in it (`general-purpose`) falls through.
3. **A guess** from the tools used, the request's wording and subagent descriptions.

Kinds: research, architecture, spec, implement, debug, review, ship, docs, coordinate, plus
`compaction` where the host prices it apart. Measured on one owner's logs, September to
December 2026:

| | Copilot CLI | Claude Code | Codex |
|---|---|---|---|
| Total | 1,153,357 credits, 1,030 sessions | $3,217.79, 426 sessions | 1.6M tokens, 15 sessions |
| Against the host's own totals | about 0.6% above (compactions it leaves out) | within $0.01 | — |
| Task from a subagent's type or a skill | 20% | 19% | 0% |
| Task guessed | 73% | 76% | 100% |
| Not itemised | 4% (older versions) | 5% (the host's own side calls, and calls in sessions forked within one process) | — |

Codex over all its history (March to December 2026): 8.4 billion tokens in 1,698 sessions,
22% of them with a task from the subagent's role. Older Codex versions open a forked thread
with a copy of its parent's history; the copy is not counted again. No tags existed yet in those logs, so the
tag share starts at zero.

Claude Code's prices are fitted per model from its own cost records, so no price table needs
upkeep. They reproduce its recorded totals within 5% for 99.7% of the dollars. Calls are
split by input, output, cache reads, cache writes and web searches; cache writes are charged
at each session's own average, because the transcript and the totals split them by lifetime
differently. A model seen in few sessions fits less well (Fable 5.1, 8 sessions), and one
seen too rarely to fit is split by fixed ratios between token kinds ($0.04 here). The guess is rough:
right on 34 of the 65 Copilot calls on which two blind raters agreed, its shares within 14
points of either rater. Use it for shares of a large total, never for one ticket. Ticket,
against commits that name one item: the spec or bug file in hand is right 90% of the time
(574 of 637), the ids in the request 70% (156 of 222).

Project is the repository the host recorded (Copilot, Codex), else `owner/name` from the
git config of the repository a worktree was made from, which outlives the worktree. Labels
never live in a worktree, a branch or a jig file: a deleted worktree loses nothing.

Limits. A Claude Code session has a dollar total only once Claude Code writes one (it does
so periodically); a running session or one from an older version is left out, and the
report says how many. One Claude Code process keeps one running total across the sessions
it runs in turn (`/clear`), so each session is charged what it added; runs that only share
a start time (several `claude -p` at once) are told apart because each one's recorded output
is all in its own transcript. A commit is credited
with all the work since the previous one, however long that was. A session with no recorded
repository whose folder is gone shows under the folder's name (1.9% of Codex tokens). Codex
threads it starts on its own (`guardian`, which checks commands) count as review. Commands
a Codex script builds at run time are not read (about 1% of its scripts).

### Per-record JSON

`python3 v3/tools/cost.py --records` prints JSON Lines, one object per priced unit (spec 141):
a model call where the host itemises it, else a session remainder the host counted but did
not itemise. `--host`, `--project`, `--ticket` and `--since` select as they do for the report;
an empty selection prints nothing and exits 0. Records sum per host to the report's totals.
A session with no recorded cost (a running Claude Code session) yields no record.

The shape is gauge's spend-record v1 (`schemas/spend-record-v1.schema.json`, ramboz/gauge
`v1-poc` f775858); `v3/tests/test_cost_records.py` validates every record against it.

| Field | Value |
|---|---|
| `v` | `1` |
| `host` | `claude`, `copilot`, `codex` |
| `session` | the host's full session or thread id |
| `at` | when the host logged the call (its own timestamp) |
| `amount`, `unit` | in the host's unit: `usd` (Claude Code), `credits` (Copilot), `tokens` (Codex) |
| `model`, `agent`, `skill` | as the host recorded them; `agent` is `null` for the main agent |
| `project` | `owner/name`, or `null` when the host gave only a folder (join on `cwd`) |
| `activity`, `activity_source` | cost.py's task, mapped to the schema's words; source `tag`, `subagent`, `skill`, `guess` or `none` |
| `spec`, `slice`, `item_source` | from the ticket when it is a slice (`NNN-MM`; without the letter of `NNN-MMa`, which `ticket` keeps) or spec (`NNN`); source `tag`, `trailer`, `file`, `request` or `none` |
| `jig_project` | the ticket's project when the repo lists several in `.jig/projects` (`one` for `one/001-01`), else `null`; not in the schema, allowed as an extra field |
| `release`, `run_id` | always `null` from cost.py (`run_id` reads a `jig tag run=` if one was given) |
| `tags` | the `jig tag` pairs in force for the call |
| `task` | cost.py's own task word (`build`, `debug`, `ship`, `docs`, ...) before mapping |
| `ticket`, `ticket_source` | the raw ticket (a bug id or `SITES-1234` too) and cost.py's evidence for it |
| `cwd`, `branch` | where the host's log has them, else `null` |
| `priced` | `call` or `remainder` |

Every spend record has `"kind": "spend"`. A session with model calls but no cost the host
recorded yet (a running Claude Code session) gets one line instead, with no amount or unit so
it cannot be summed (spec 141-02); `at` is its last logged call, and `--ticket` leaves these
lines out:

```json
{"v": 1, "kind": "unpriced", "host": "claude", "session": "<id>", "at": "<last call>", "cwd": "/w/shop", "branch": "main", "project": null}
```

Differences from spend-record v1, for gauge to join or map:

- `release` and `run_id` are `null`: the spec's `release:` frontmatter, servo's ledger and
  hopper's passes are gauge's joins. `item_source` never says `run` or `branch` for the same
  reason (`branch` is in the record).
- `project` is `null` where the host recorded only a folder that is not a git checkout any
  more; gauge's registry maps `cwd` to a project.
- Activity mapping: `debug` and `fix` are `fix`; `coordinate` is `dispatch`; `build` is
  `implement`; `decide` is `architecture`; `ship`, `docs`, `compaction` and any other tag
  word are `other`. A compaction's source is `none` (the host priced it apart).
- Item evidence: a `commit` (a ticket in a `git commit` command) is `trailer`; a spec or bug
  file touched is `file`; a pull request or a subagent's description is `request`.
- `kind` is not in the schema (allowed as an extra field); an `unpriced` line is not a spend
  record and does not validate as one.
- Extra fields (`task`, `ticket`, `ticket_source`, `cwd`, `branch`, `priced`) are allowed by
  the schema (`additionalProperties`).

### A cache between runs

`--cache DIR` keeps each log's parsed result in DIR, one file per log, so that a later run reads only
the logs that changed. The output is the same, byte for byte, as without it, in every mode and with
every selection; over one machine's logs, a run over logs that did not change took about a tenth of
the time. Without the
option `cost.py` writes nothing; with it, it writes only inside DIR, which it creates when missing.

Only the reading of each log is kept. What spans sessions is worked out again on every run:
Claude Code's fitted prices and running totals, Codex's threads, and the copies counted once. A log
is read again when anything its result depended on has changed:

- `cost.py` itself, or the Python version or text encoding it runs with;
- the size or modification time of the log, of a Claude Code subagent file or its `.meta.json`, or
  of Copilot's `workspace.yaml`, or one of them appearing or going (taken before the read, so a log
  that grows meanwhile is read again next time);
- a call it skipped as copied from another log is no longer in that log, or a call it counted now
  appears in an older one;
- for a Codex fork, its parent's history; for a Codex thread, a new fork that skips its history;
- the project name of a folder it looked up, for example when a git remote changed.

A missing, corrupt or truncated entry is read again as if there were none, and a folder that cannot
be written gives one line on standard error and the same output. Each entry is replaced in one step,
so two runs at once are safe. A run deletes the entries of logs that are gone, and the temporary
files a killed run left, after a day; it deletes no other file. A run with `--host` or `--since`
keeps the others' entries.

Entries are JSON with a checksum, and readable by you only (mode 600; DIR is created 700). They hold
no request text, no command and no subagent description, but they do hold what the report needs:
session ids, folders, branches, project and model names, tags, tickets and amounts. Keep DIR as
private as the logs. The first run after `cost.py` changes reads every log again.

## Claude Code

`claude --plugin-dir v3/plugin` loads it (the manifest `v3/plugin/.claude-plugin/plugin.json` is named
`jig-v3` too). This local path mode remains useful for rapid edits; marketplace installs work
too (see "Install from a GitHub tag").
