![jig](./jig.jpg)

# jig

> *jig (noun): a tool that guides other tools to work accurately and consistently.*

jig is a small guide for AI coding agents. It is a plugin for Claude Code, Codex and Copilot CLI that tells each session three things:
how work is done in your project, what you have decided, and what is ready to build.

**This is a beta, `v3.0.0-beta.19`, from the branch `v3-lean`.** [status.md](docs/lean/status.md) says what works today. jig 2, on
[`main`](https://github.com/ramboz/jig/tree/main), and the betas up to `v3.0.0-beta.16`, a plugin named `jig-v3`, work differently.

## What you get

- **A reminder at the start of each session:** a short page of rules, one line for each decision in force, and the slices that are ready.
- **Four skills:**

  | Skill | Say something like | You get |
  |---|---|---|
  | `spec` | "plan a way to export expenses as CSV" | a plan with numbered criteria, cut into slices, with acceptance tests |
  | `build` | "build slice 001-01" | the code, tests first, and the slice set to `done` |
  | `fix` | "refunds with cents come out wrong, fix it" | a test that fails on the old code, and the fix |
  | `decide` | "we keep the log in UTC, write that down" | a short decision file |

- **A small command:** `jig status` lists the slices, `jig lint` finds mistakes in the files.

What it changes most: an agent that is asked for something against one of your decisions stops and proposes a new decision, where it
would otherwise build it.

## Who it is for

For developers who let agents do real work on a project that will live for a while. For a throwaway script it is too much.

jig works alone. With its sister tools it becomes a line that builds slices while you are away:
[servo](https://github.com/ramboz/servo/tree/v1-lean) checks each pull request, [hopper](https://github.com/ramboz/hopper) runs the agents, and
[gauge](https://github.com/ramboz/gauge/tree/v1-lean) reports what it cost. [How they fit together](docs/architecture.md).

## Install the beta

You need git, Python 3.9 or later and Claude Code. Install jig from the [pegboard for the betas](https://github.com/ramboz/ai-pegboard/tree/beta), which has its sister tools too:

```bash
cd your-project
claude plugin marketplace add ramboz/ai-pegboard#beta
claude plugin install jig@ai-pegboard-beta --scope local
```

`--scope local` installs it for you in this project only. `claude plugin uninstall jig@ai-pegboard-beta --scope local` removes it again. For a newer beta later:
`claude plugin marketplace update ai-pegboard-beta`, then `claude plugin update jig@ai-pegboard-beta --scope local`.

To try it for one session without installing anything, load it from a clone of the release. This one is in a hidden folder, but any place will do. To remove it, delete the clone:

```bash
git clone --branch v3.0.0-beta.19 https://github.com/ramboz/jig.git ~/.ai-pegboard/jig
claude --plugin-dir ~/.ai-pegboard/jig/v3/lean
```

**If you have `jig-lean`,** the name of the first lean beta, it gets nothing new. Install `jig` as above, then `claude plugin uninstall jig-lean@jig-lean`, with `--scope local` if you installed it with that. Do you use hopper too? Then get `v0.2.0-beta.3` or later first,
as an older one doesn't find `jig`.

Use one jig at a time: turn off jig 2 and the v3 beta (`jig-v3`) in projects where you try this, such as with `claude plugin disable jig@ai-pegboard --scope local`. `claude plugin list` shows their names.

## The first five minutes

Start in a git project, with a session opened as above.

1. **Write down a decision.** Say: "We keep all amounts in whole cents. Write that down." You get a file in `docs/decisions/`, on a branch of its
   own. Merge it.
2. **Plan something small.** Say: "Plan a way to export expenses as CSV." You get `docs/specs/001-…/` with a slice or two, and tests in
   `acceptance/` that fail for now, as nothing is built yet.
3. **Read the plan and approve it.** Look at the criteria and the tests, change what is wrong, and merge it to your main branch. The merge is your
   approval: from then on, slices with `status: ready` can be built.
4. **Build it.** Open a new session on your main branch. It starts with your decision and the ready slices. Say: "Build slice 001-01." You get a
   branch with the code and its tests.
5. **See where things are.** Ask Claude to run `jig status`.

To see what the decisions are for, ask for something that goes against one: "Store the amounts as decimals." The agent should stop, write
a proposed decision, and leave your code alone. Whether to accept it is up to you.

Everything jig writes is plain text in your repo. If you stop using jig, the files still make sense.

## Honest limits

- **jig stops one thing:** an agent's `git commit` or `git push` that would add a secret. All else is advice, and an agent can ignore it. For a gate, add servo and GitHub's branch rules.
- **It doesn't find every secret.** It knows the usual tokens, private keys, and names like `API_KEY=` with a random value. It doesn't see a push of your own, or one inside a script. If it is wrong, a line in
  `.jig/secret-allow` with your reason lets the text pass. servo reads the same file, but only from the main branch, so the line has to be merged first.
- **It looks before the command runs.** If the agent writes a file and commits it in one command, the file isn't there yet. The commit then goes through, and the agent is told that it wasn't scanned. The next `git push` in a command of its own
  is refused. One command that writes, commits and pushes gets past jig, so turn on GitHub's push protection too.
- **It doesn't protect you from destructive commands.** Your agent's own permissions have to do that.
- **The evidence is small:** [tests](https://github.com/ramboz/hopper/tree/v0-lean/bench) of this and earlier versions of its text, on two Claude models, with small and clear tasks in an invented
  project. With jig, the agent broke none of the recorded decisions in 24 runs on each model. With the same decisions in the repo and no jig, it broke 21 and 16. Nobody has shown that jig makes real work better.
- **The steps here are for Claude Code.** On GitHub Copilot CLI the hooks and the four skills worked in a small trial ([status](docs/lean/status.md)). There it is on in all your projects, and these two lines install it:
  `copilot plugin marketplace add ramboz/ai-pegboard#beta` and `copilot plugin install jig@ai-pegboard-beta`. The plugin also installs on Codex, but nobody has seen its hooks run there in a real session yet.
- **No way to upgrade** from jig 2 or the v3 beta yet.
- **Long lists are cut.** With very many decisions, the oldest drop out of the reminder, and a line says how many.

## Read more

| Page | What it answers |
|---|---|
| [Vision](docs/product-vision.md) | Why jig exists, and what it won't become |
| [Architecture](docs/architecture.md) | How the four tools fit together, and which files they share |
| [Status](docs/lean/status.md) | What was shown to work, and what is missing |
| [The plan](docs/lean/plan.md) | What must stay as the tools change, and what may come next |
| [Decisions](docs/decisions/) | What was decided, and why |
| [AGENTS.md](AGENTS.md) | How to work on jig itself |

License: [MIT](LICENSE).
