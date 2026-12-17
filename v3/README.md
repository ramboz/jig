# jig v3 (beta)

> **Beta (`3.0.0-beta.10`).** Expect rough edges; report them.
>
> The Stop hook enforces only in jig-adopted repos (`.github/workflows/jig-check.yml`, `git config jig.enforce true`, or work that already carries a `Jig-Bug`/`Jig-Spec` trailer). Elsewhere only a committed secret blocks.

The v3 plugin lives in `v3/plugin/` on the `v3-poc` branch. It is named **`jig-v3`**, so it
installs next to the v2 plugin (`jig`) in the same profile. Skills are namespaced by plugin
(`jig-v3:fix` vs. v2's `jig:bug-fix`), and hooks are per plugin, so nothing collides.
Disable one of the two when comparing, or both sets of hooks will fire.

## Known Copilot CLI quirk

In non-interactive runs (`copilot -p ...`), calls to the plugin's `jig` CLI by its absolute
installed path (for example `jig teeth`) are denied by Copilot's permission layer unless you
allow the plugin directory: add `--add-dir <installed plugin dir>`. Interactive sessions just
ask for permission. (In the sandbox comparison S1 run, adding `--add-dir` removed the denials.)

## Review-staleness tuning

- `jig check` now treats merge-only imports as non-stale when they don't touch the reviewed scope.
- For repos that vendor generated or mirrored code, set optional ignore globs for stale checks:
  - env: `JIG_REVIEW_IGNORE_PATHS='tools/jig-v3/**,vendor/**'`
  - git config (repeatable): `git config --add jig.reviewIgnorePath 'tools/jig-v3/**'`
- The Stop hook frames a block as a gate, not permission to spend a new review.

## When the Stop hook blocks

- Only when the work changed since the turn before: a commit, an edit to code, or a new `jig base`. A
  discussion ends in silence, also in a new session on unproven work. The hook cannot tell who made a
  change: an edit you make between two turns counts too.
- An agent that is waiting for you can stop again without repeating its question. It is blocked again in
  the same turn only when it changes the work and fails for another reason, at most three times.
- Sessions in one checkout share this memory: a change reported to one is not reported to the other.
- A committed secret blocks every time.
- Silence is not proof. `jig check --turn` gives the answer at any time, and CI refuses unproven work.
- On the branch that adopts jig, the files the `adopt` skill installs need no trailer. `jig check --pr`
  and CI still refuse that PR, so it needs the owner's override.

## Install from a GitHub tag (all hosts)

Each host has a v3 marketplace pointer at the repo root, so a pinned tag install works
without cloning. Example tag: `v3.0.0-beta.10`.

### Copilot CLI

```sh
copilot plugin marketplace add ramboz/jig#v3.0.0-beta.10
copilot plugin install jig-v3@jig-v3
```

### Claude Code

```text
/plugin marketplace add ramboz/jig#v3.0.0-beta.10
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
codex plugin marketplace add ramboz/jig#v3.0.0-beta.10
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
COPILOT_HOME=~/.copilot-v3 copilot plugin marketplace add ramboz/jig#v3.0.0-beta.10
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
`v3/tests/test_release.py` fails if they disagree. CI does not run the v3 tests yet.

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

## Claude Code

`claude --plugin-dir v3/plugin` loads it (the manifest `v3/plugin/.claude-plugin/plugin.json` is named
`jig-v3` too). This local path mode remains useful for rapid edits; marketplace installs work
too (see "Install from a GitHub tag").
