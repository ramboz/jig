# jig v3 (beta)

> **Beta (`3.0.0-beta.9`).** Expect rough edges; report them.
>
> The Stop hook enforces only in jig-adopted repos (`.github/workflows/jig-check.yml`, `git config jig.enforce true`, or work that already carries a `Jig-Bug`/`Jig-Spec` trailer). Elsewhere only a committed secret blocks.

The v3 plugin lives in `v3/plugin/` on `main`, beside v2, until 3.0 replaces v2. It is named
**`jig-v3`**, so it installs next to the v2 plugin (`jig`) in the same profile. Skills are namespaced by plugin
(`jig-v3:fix` vs. v2's `jig:bug-fix`), and hooks are per plugin, so nothing collides.
Disable one of the two when comparing, or both sets of hooks will fire.

## Known Copilot CLI quirk

In non-interactive runs (`copilot -p ...`), calls to the plugin's `jig` CLI by its absolute
installed path (for example `jig teeth`) are denied by Copilot's permission layer unless you
allow the plugin directory: add `--add-dir <installed plugin dir>`. Interactive sessions just
ask for permission. (In the sandbox comparison S1 run, adding `--add-dir` removed the denials.)

## Install

On every host the repo's marketplace is named `jig` and serves both plugins: `jig@jig` is v2,
`jig-v3@jig` is v3. If you already have v2 from it, update it instead of adding it
(`marketplace update jig`; on Codex, `marketplace upgrade jig`).

If you have a beta installed as `jig-v3@jig-v3`, remove it first: uninstall it and remove the
`jig-v3` marketplace it came from. Otherwise both copies' hooks run.

### Copilot CLI

```sh
copilot plugin marketplace add ramboz/jig
copilot plugin install jig-v3@jig
```

### Claude Code

```text
/plugin marketplace add ramboz/jig
/plugin install jig-v3@jig
```

### Codex

```sh
codex plugin marketplace add ramboz/jig
codex plugin add jig-v3@jig
```

### Which v3 you get

Claude Code installs the newest v3 tag, which the marketplace entry names. Codex and Copilot
install `main`'s `v3/plugin`, which can be ahead of that tag while showing its version.

### Update

```sh
copilot plugin marketplace update jig && copilot plugin update jig-v3@jig
claude plugin marketplace update jig && claude plugin update jig-v3@jig     # then restart
codex plugin marketplace upgrade jig && codex plugin add jig-v3@jig
```

### Install one tag

- **`v3.0.0-beta.9`** keeps its own marketplace, so it can sit beside v2's:
  `marketplace add ramboz/jig#v3.0.0-beta.9`, then install `jig-v3@jig-v3`.
- **Later tags** name their marketplace `jig`, and a host holds one marketplace per name. So
  remove it (`marketplace remove jig`; Copilot needs `--force`), add it again with `#<tag>`, and
  install `jig-v3@jig` and, if you use it, `jig@jig` again: removing it can uninstall both. On
  Codex and Copilot, v2 then comes from that tag too; on Claude Code it still comes from `main`.
  To follow `main` again, do the same without `#<tag>`.
- **Tags up to `v3.0.0-beta.8`** do not install their own files on Claude Code. Their entry
  names no tag, so Claude Code fetches from `main`: `beta.5` to `beta.8` install whatever
  `main`'s `v3/plugin` holds that day, and `beta.1` to `beta.4` offer only v2, on Codex too. Use
  `beta.9` or later.

After install, run `jig where` once to print the exact command path jig expects.

## Toggle v2 and v3

```sh
copilot plugin disable jig@jig; copilot plugin enable jig-v3@jig   # use v3
copilot plugin disable jig-v3@jig; copilot plugin enable jig@jig   # back to v2
copilot plugin list
```

Claude Code takes the same commands with `claude` in place of `copilot`, and reports an error
you can ignore for a plugin already in that state. Codex has no such command: set `enabled` under `[plugins."jig@jig"]` and `[plugins."jig-v3@jig"]` in
`~/.codex/config.toml`. If v2 came from another marketplace, use the name the list shows, such
as `jig@ai-pegboard`.

## Two profiles, same task in parallel

`COPILOT_HOME` isolates plugins and settings per profile. Seed each from your config so login carries over:

```sh
mkdir -p ~/.copilot-v3 && cp ~/.copilot/config.json ~/.copilot-v3/
COPILOT_HOME=~/.copilot-v3 copilot plugin marketplace add ramboz/jig
COPILOT_HOME=~/.copilot-v3 copilot plugin install jig-v3@jig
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
`v3/tests/test_release.py` fails if they disagree, and CI runs the v3 tests on every PR. Push the
tag as soon as the bump is on `main`: until then, Claude Code cannot install `jig-v3` from there.

v2 still releases from `main`. Its release notes skip a commit that touches only `v3/` and
`docs/`. For a v3 commit that touches anything else, such as the root marketplaces or CI, use
`chore`, `ci` or `test`: `feat`, `fix`, `perf` and `docs` would go out as a v2 change, and a `!`
or `BREAKING CHANGE` of any type would release v2 as 3.0.0. release-please reads the whole commit
message, so a line such as `feat(v3): ...` in a squashed PR's description counts too.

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
too (see "Install").
