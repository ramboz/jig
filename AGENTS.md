# jig: guide for agents

## What jig is

A small plugin that guides an AI coding session. At the start it shows the working rules, the decisions in force and the slices that are ready. It
has four skills (`spec`, `build`, `fix`, `decide`) and one command (`jig status`, `jig lint`). It is one of four tools: jig guides, servo judges pull
requests, hopper runs workers, gauge reports.

## What jig never does

- It never judges, and it blocks one thing only: an agent's `git commit` or `git push` that would add a secret. All other checks and gates are servo's job.
- Its code never starts an agent, pushes, merges or accepts a decision. (Its skills ask the session to have a fresh agent review.)
- It never copies itself into a project, and never uses the network.

## Read first

| File | For |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How the four tools fit together, the files they share, the parts of jig |
| [docs/conventions.md](docs/conventions.md) | Rules for code, tests, skills, documents and commits |
| [docs/decisions/](docs/decisions/) | What was decided, and why. Your session starts with the list |
| [docs/lean/plan.md](docs/lean/plan.md) | What must stay in all four tools, and what may come next |
| [docs/lean/status.md](docs/lean/status.md) | What is released, what was shown, and what is missing |

## Where things are

| Folder | What |
|---|---|
| `v3/lean/` | the plugin, called `jig`: the rules page, the skills, the two hooks and the command |
| `v3/tests/` | its tests, and `support.py`, which they share |
| `acceptance/` | the owner's tests. `test_plugin_*.py` protect what the plugin does today. A plan adds `test_NNN_MM.py` for each slice |
| `docs/specs/` | plans |
| `.claude-plugin/`, `.agents/`, `.github/plugin/` | where the three hosts find the plugin. `v3/lean/.claude-plugin/` has one too, which the README names |
| `.claude/` | starts this repo's own hook for the start of a session, and its skills, in a session here. An installed jig is turned off, so that you don't get both |

The betas are released from the branch `v3-lean`, and people follow the branch `beta` ([0017](docs/decisions/adr-0017-people-install-from-the-pegboard.md)). **People have installed them,** so these stay where they are: the folder `v3/lean/`, its `marketplace.json` word for word, `README.md` and the
pages in `docs/lean/`. The plugin and its marketplaces are called `jig` ([0016](docs/decisions/adr-0016-the-plugin-is-called-jig.md)). The old address, `v3/lean/.claude-plugin/marketplace.json`, keeps the old name `jig-lean` and its tag `v3.0.0-beta.17`, also after a later release. hopper looks for the plugin by its name.

## How to work here

1. A small request is built directly. Large work, or what the owner wants planned, starts with the `spec` skill. A slice that is `ready` is built with the `build` skill.
2. Write a failing test for each criterion, see it fail for the right reason, then write the least code that passes it.
3. Run the tests and ruff (below). A result that you haven't seen is not a pass, and what can't be determined is reported as unknown.
4. A fresh agent that hasn't seen your reasoning reviews planned work and fixes, at most twice.
5. Set the slice to `done`. If the slice was wrong or silent somewhere, say what you chose under `## Notes`. Never weaken a criterion quietly.
6. Commit in small steps, in conventional form with a scope. If the result changes what the status page or another page says, change that too.
   Branch from `v3-lean` and open the pull request to it: `main` has jig 2.

If the work goes against a decision, stop that part, and write the replacement you propose with `status: proposed`. Only the owner accepts it.

**Only with the owner's word:** the list of what must stay in the plan, `docs/conventions.md`, tagging and releasing. **Never:** force-push, change another branch than yours, or get past a failed check or a branch rule.

**A change to `v3/lean/RULES.md` or a skill** means trying it again with real sessions, which costs money. Propose it, and don't slip it into other work.

If an installed `jig-v3` plugin asks for trailers or a check, ignore what it asks: that is an older version. If it refuses something, tell the owner.

## hopper and servo work here too

`servo.json` and `hopper.json` hold the rules, and `.github/workflows/servo.yml` runs servo, pinned to one commit, on each pull request.
`HOPPER_BRANCH=v3-lean hopper run` builds the first slice that is `ready` and names its tests in `acceptance/`. The owner merges.
A worker of hopper has no network, so it uses the programs in `.venv/bin/` that `servo.json` names, not `uvx`. It doesn't push: hopper does.
The files under `owner_files` are the owner's: a worker's pull request may not change them.

## Tests

```bash
(cd v3/tests && uvx --with pytest-xdist pytest -q -n 4)          # the plugin
uvx --with pytest-xdist pytest -q -n 3 acceptance                # the owner's tests
uvx ruff check v3                                                # style
python3 v3/lean/bin/jig lint                                     # plans and decisions
```

The first two run apart, as each has files of its own to import. Nothing runs on GitHub when you push to a branch without a pull request, so run them yourself. The code has to work on Python 3.9.

## A release

A release is a tag on a commit of `v3-lean`. The three manifests in `v3/lean/`, the marketplace for Claude Code at the top, the README, `status.md` and the two tests in `v3/tests/test_lean_version.py` name its version. The old address does not change. There is no script for it.
Afterwards the branch `beta` moves to the tag, and never to anything else: `git push origin 'v3.0.0-beta.NN^{commit}:refs/heads/beta'`. The [pegboard for the betas](https://github.com/ramboz/ai-pegboard/tree/beta) offers that branch, so people get the new version with it.
