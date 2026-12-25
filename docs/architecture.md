# Architecture: jig

jig is one of four small tools. Each can be used alone. They share files, git and GitHub, and never import each other's code.

| Tool | Job | Never |
|---|---|---|
| **jig** (this repo) | Guides the session: the rules, the decisions in force, the open slices, four skills | judges or blocks |
| [**servo**](https://github.com/ramboz/servo/tree/v1-lean) | Judges a pull request by main's rules (`servo`) and has a fresh agent review it (`servo-review`) | starts work, merges |
| [**hopper**](https://github.com/ramboz/hopper/tree/v0-lean) | Picks a ready slice, runs a worker away from all logins, pushes, opens the draft, asks for the review | builds, judges, changes a status |
| [**gauge**](https://github.com/ramboz/gauge/tree/v1-lean) | Reports what was built, what it cost and what is stuck | writes to any project |

This page describes the design. What is built so far is in [status.md](lean/status.md).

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
        review["servo review<br/>a fresh agent, at most twice"]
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

After a second failure the pull request is labelled `stuck`, and hopper goes on with work that doesn't depend on it. The owner merges, unless
the project's `hopper.json` on main says `"merge": "auto"`.

jig appears twice: when the owner plans in an ordinary session, and inside the worker. It is the same plugin with the same text both times.

## The files the tools share

| File | Written by | Read by |
|---|---|---|
| `docs/specs/NNN-name/spec.md` and `slice-MM-name.md` | the `spec` skill; `build` sets `done` | all four |
| `docs/decisions/adr-NNNN-name.md` | the `decide` skill, or a worker that had to stop | jig, servo |
| `acceptance/` | the `spec` skill, approved by the owner's merge | servo; the builder only runs them |
| `.jig/projects`, only when a repo holds more than one project | the owner | jig |
| `servo.json`, `hopper.json` | the owner | servo, hopper; jig's `build` and `fix` skills look at `servo.json` |

A slice starts like this, and its body has numbered acceptance criteria:

```
---
status: ready
tests: acceptance/test_004_02.py
needs: 004-01
---
```

- **`tests:`** names its acceptance tests, and **`needs:`**, if there, the slices that have to be `done` first. Each takes one name or a list, `[a, b]`.
- **A title that starts with "Fix"** makes the slice a bug fix. servo then wants to see a test that fails on the old code.
- **Slice status:** `draft` (being written), `ready` (approved, can be built), `done` (built). A plan sets `ready` and the build sets `done`, each in
  its own pull request, and each counts once the owner has merged it.
- **Decision status:** `proposed`, `accepted` or `superseded`. Only `accepted` ones are in force.
- **Ids:** slice 02 of spec 007 is `007-02`. A part of a split slice gets a letter, `007-02a`. In a repo with several projects the
  project's name comes first, `shop/007-02`.

`jig status --json` gives other tools the same facts in a form with a version number.

## Inside jig

The lean plugin is called `jig-lean` and lives in `v3/lean/`. It has three parts:

1. **One hook, at the start of a session.** It prints the working rules, one line per decision in force, and the ready slices, with the slice of the
   current branch first. It prints the same after `resume`, `clear` and `compact`, so a long session doesn't lose it. The text is at most
   9,000 characters, because Claude Code cuts what is longer than 10,000. In a project with neither specs nor decisions it prints nothing.
2. **Four skills:** `spec` writes a plan with its tests, `build` builds one slice, `fix` repairs a bug, `decide` records a decision.
3. **One command, `jig`:** `jig status` lists the slices, and `jig lint` finds mistakes in the files, such as a missing test file or a number used twice.

It is Python 3.9 or later with only the standard library, for Claude Code, Codex and Copilot CLI. It keeps no state, uses no network and changes no
file by itself. If its hook fails, the session goes on and says that the decisions could not be loaded.

## What protects what

jig stops nothing. Without servo a project has guidance and no gate.

| Risk | What handles it |
|---|---|
| Wrong or unproven work | servo's check and review |
| A builder that loosens its own tests | servo reads tests and settings from main, never from the pull request |
| A secret in a commit | servo's scan, which hopper runs before it pushes and GitHub runs on the pull request; GitHub's push protection |
| A destructive command, or a login within reach | the host's permissions in your session; the walls around hopper's worker |
| A merge past a failed check | GitHub's branch rules |

## Older code in this repo

`v3/plugin/` is jig v3 (beta), with its checker, hooks and commit trailers. The folders `skills/`, `hooks/`, `agents/`, `templates/`, `scripts/`, `hosts/`
and `evals/` are jig 2. Neither is part of the design above. They stay as they are until the owner has tried the lean version.
Which earlier decisions still hold is in [decisions.md](lean/decisions.md).
