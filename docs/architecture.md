# Architecture: jig

jig is one of four small tools. Each can be used alone. They share files, git and GitHub, and never import each other's code.

| Tool | Job | Never |
|---|---|---|
| **jig** (this repo) | Guides the session: the rules, the decisions in force, the open slices, four skills | judges, or blocks anything but a secret |
| [**servo**](https://github.com/ramboz/servo/tree/v1-lean) | Judges a pull request by main's rules (`servo`) and has a fresh agent review it (`servo-review`) | starts work, merges |
| [**hopper**](https://github.com/ramboz/hopper) | Picks a ready slice, runs a worker away from all logins, pushes, opens the draft, asks for the review | builds, judges, changes a status |
| [**gauge**](https://github.com/ramboz/gauge/tree/v1-lean) | Reports what was built, what it cost and what is stuck | writes to any project |

This page describes the design. What was shown to work, and what the tools can't do yet, is in the [status](lean/status.md).

## How a slice goes from plan to merge

```mermaid
flowchart TD
    owner([Owner])

    subgraph files["Files in the project, on main"]
        slices["docs/specs/<br/>slices, with a status"]
        tests["acceptance/<br/>the owner's tests"]
        decisions["docs/decisions/"]
        config["servo.json, hopper.json"]
    end

    subgraph computer["The owner's computer"]
        hopper["hopper run"]
        subgraph walls["A separate clone: no login, no remote"]
            worker["Worker: claude -p with jig<br/>builds, commits, sets the slice to done"]
        end
        review["servo review<br/>a fresh agent for each try"]
    end

    subgraph github["GitHub"]
        pr["Draft pull request<br/>branch hopper/SLICE"]
        check["servo check<br/>in GitHub Actions, no AI"]
    end

    gauge["gauge report"]

    owner -- "1 merges a plan" --> files
    slices -- "2 first ready slice" --> hopper
    hopper -- "3 starts, with a cost cap" --> worker
    decisions -- "shown by jig" --> worker
    worker -- "4 commits, or stops with a<br/>proposed decision" --> hopper
    hopper -- "5 has servo look for secrets and<br/>changed owner files, then pushes" --> pr
    pr -- "6 is judged" --> check
    tests -- "main's copy" --> check
    config -- "main's copy" --> check
    check -- "passed" --> review
    review -- "status servo-review" --> pr
    check -. "failed: one more try" .-> hopper
    review -. "failed: one more try" .-> hopper
    owner -- "7 merges" --> pr
    hopper -. "log" .-> gauge
    pr -. "state" .-> gauge
```

If the second try fails too, a stronger model gets two more, when `hopper.json` names one. After that the pull request is labelled `stuck`, and hopper goes on
with work that doesn't depend on it. The owner merges, unless the project's `hopper.json` on main says `"merge": "auto"`.

jig appears twice: when the owner plans in an ordinary session, and inside the worker. It is the same plugin with the same text both times.

## The files the tools share

| File | Written by | Read by |
|---|---|---|
| `docs/specs/NNN-name/spec.md` and `slice-MM-name.md` | the `spec` skill; `build` sets `done` | all four |
| `docs/decisions/adr-NNNN-name.md` | the `decide` skill, or a worker that had to stop | jig, servo |
| `acceptance/` | the `spec` skill, approved by the owner's merge | servo; the builder only runs them |
| `.jig/projects`, only when a repo holds more than one project | the owner | jig |
| `servo.json`, `hopper.json` | the owner | servo, hopper; jig's rules and skills look at `servo.json` |

A slice starts like this, and its body has numbered acceptance criteria:

```
---
status: ready
tests: acceptance/test_004_02.py
needs: 004-01
---
```

- **`tests:`** names its acceptance tests, from the top of the repo, and **`needs:`**, if there, the slices that have to be `done` first. Each takes one name or a list, `[a, b]`.
  A slice without tests has no `tests:` line. An empty one is a mistake.
- **A title that starts with "Fix"** makes the slice a bug fix. servo then wants to see a test that fails on the old code.
- **Slice status:** `draft` (being written), `ready` (approved, can be built), `done` (built). A plan sets `ready` and the build sets `done`, each in
  its own pull request, and each counts once the owner has merged it.
- **Any other word is named, not guessed.** For `raedy` or `IN_PROGRESS`, the start of a session, `jig status` and `jig lint` say that jig doesn't know it. Only the owner knows what was meant.
- **Decision status:** `proposed`, `accepted` or `superseded`. Only `accepted` ones are in force.
- **Ids:** slice 02 of spec 007 is `007-02`. A part of a split slice gets a letter, `007-02a`. In a repo with several projects the
  project's name comes first, `shop/007-02`.

`jig status --json` gives other tools the same facts in a form with a version number.

## Inside jig

The lean plugin is called `jig` and lives in `v3/lean/`. It has four parts:

1. **A hook at the start of a session.** It prints the working rules, one line per decision in force, and the ready slices, with the slice of the
   current branch first. On Claude Code it prints the same after `resume`, `clear` and `compact`, so a long session doesn't lose it. Copilot CLI doesn't run it after it has shortened a session. The text is at most
   9,000 characters, because Claude Code cuts what is longer than 10,000. In a project with neither specs nor decisions it prints nothing.
2. **A hook before each shell command.** If the command commits or pushes, it looks at what that would add, and refuses it if there is a secret. When it can't look, the command runs and the agent is told.
   What a secret is comes from servo, and both read the exceptions in `.jig/secret-allow`. It is silent otherwise.
3. **Four skills:** `spec` writes a plan with its tests, `build` builds one slice, `fix` repairs a bug, `decide` records a decision.
4. **One command, `jig`:** `jig status` lists the slices, and `jig lint` finds mistakes in the files, such as a missing test file or a number used twice.

It is Python 3.9 or later with only the standard library, for Claude Code, Codex and Copilot CLI. It keeps no state, uses no network and changes no
file by itself. If the first hook fails, the session goes on and says that the decisions could not be loaded.

**What jig leaves out of view:** the start of a session names a slice in a folder without a `spec.md`, but `jig status` doesn't list it. Slices that are only headings inside a `spec.md` aren't seen, though `jig lint` says that such a spec has
no slice files. In a session that starts outside a git repo, jig says nothing.

### What the three hosts need

| Host | What to know |
|---|---|
| Claude Code | It looks at the version in the manifest to see whether something is new, so each release has a new one. It refuses a second marketplace of the same name |
| Codex | It asks once whether the hooks may run. It refuses output with a key that it doesn't know, so they print each host's form and no more. Whether it runs the second one for its shell commands is not known |
| Copilot CLI | It has a hooks file of its own, which tells the hooks to print Copilot's form. The agent sees the note that nothing was scanned. Copilot asks the second hook before each tool, not only before shell commands, and a patch comes as plain text, not as JSON. It has no `--scope`: an installed plugin is on in all projects whose settings don't turn it off |

### The text is tested, not only the code

The rules page and the skills were tried with real sessions on made-up tasks: does the agent keep the decisions, plan large work, and build small work at once? The bars and results are in hopper, in
[`bench/evals/`](https://github.com/ramboz/hopper/tree/v0-lean/bench/evals). **A change to that text means trying it again,** as a sentence that looks harmless can change what agents do. No test in this repo checks what the text says.

## What protects what

jig stops only secrets. Without servo a project has guidance and no gate.

| Risk | What handles it |
|---|---|
| Wrong or unproven work | servo's check and review |
| A builder that loosens its own tests | servo reads tests and settings from main, never from the pull request |
| A secret in a commit | jig's hook, before the agent commits or pushes; servo's scan, which hopper runs before it pushes and GitHub runs on the pull request; GitHub's push protection |
| A destructive command, or a login within reach | the host's permissions in your session; the walls around hopper's worker |
| A merge past a failed check | GitHub's branch rules |
