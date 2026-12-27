# The lean factory: plan to a working demo

For the coordinator session, and for the owner to read. It covers jig, servo, hopper and gauge. Keep this file true: when the plan changes, change it here.

## The goal

The owner can take one of their own projects, set it up in a few minutes, merge a plan, and have hopper build it slice by slice with nobody
present. What comes back is a set of draft pull requests, each proven against tests the owner approved, reviewed by a fresh agent, and within a
spending limit. Work that goes against an earlier decision stops and asks.

## Who does what

| Tool | Job | Never |
|---|---|---|
| **jig** | Guides the session: the rules, the decisions in force, the open slices, four skills | judges or blocks |
| **servo** | Judges a pull request by main's rules (`servo`) and has a fresh agent review it (`servo-review`) | starts work, merges |
| **hopper** | Picks a ready slice, runs a worker away from all logins, pushes, opens the draft, asks for the review | builds, judges, changes a status |
| **gauge** | Reports what was built, what it cost and what is stuck | writes to any project |

They share files, git and GitHub, never code. A project can use any one of them alone.

## What stays from today, and must not be trimmed

1. Large work has a plan with numbered criteria before code, and so does whatever the owner asks to have planned. The owner approves it by merging it.
2. Acceptance tests are written with the plan, and the builder can't change them.
3. Decisions are recorded, and every session sees the ones in force. A conflict stops the work that goes against the decision, and proposes a replacement. Only the owner's yes lets it go on.
4. A bug fix has a test that failed before it.
5. Someone other than the builder reviews planned work and fixes.
6. What can't be determined is never reported as a pass.
7. The owner decides on merging, decisions and spending.

A change to this list is the owner's to make, and nobody else's. They changed points 1, 3 and 5 on 2026-12-27, with [ADR-0093](../decisions/adr-0093-a-plan-when-asked-or-large.md). jig's rules page and skills say the same since slice 162-02.

## Decided by the owner, 2026-12-25

- "I don't want to have to approve every step until we have a usable e2e demo working that I can test on my projects." The coordinator may mark
  specs `ready` and decisions `accepted` within this plan, and notes in each that it was done under this line.
- Work goes straight to the branches below. The owner asked for fresh vision, architecture, decisions and specs.
- Claude in the worker and the reviewer runs on the owner's computer first, with their normal login. GitHub Actions runs the check without AI.
- At most $50 for paid test and demo runs, by the cost that Claude Code reports. With a Claude plan that is an estimate of what was used, not a bill.
- A new public demo repo first, then hopper itself. The coordinator may create that repo and set branch rules on it and on the lean branches.

## Where

| Repo | Branch | From |
|---|---|---|
| jig | `v3-lean` | exists |
| servo | `v1-lean` | exists |
| hopper | `v0-lean`, since 2026-12-26 `main` (the owner's word) | `main`, with `bench/` from `claude/exciting-ride-2m5xz3` |
| gauge | `v1-lean` | `main` |
| `lean-demo` (new, public) | `main` | empty |

No other branch of the four repos changes. No tags, no releases.

## How a slice goes from plan to merge

1. The owner merges a plan: a slice with `status: ready` and `tests: acceptance/…`, and those tests.
2. `hopper run` takes the first ready slice that nobody has claimed and claims it by pushing `hopper/<slice>`.
3. It makes a separate clone for the worker, with no remote and no login, and starts `claude -p` there with the jig plugin, a cost cap and a time limit.
4. The worker builds, commits and sets the slice to `done`. Or it stops, and adds a proposed decision that says why.
5. hopper takes the commits over. Without running any of that code it checks for secrets and for changes to `owner_files`, and only then pushes and opens
   a draft pull request.
6. GitHub Actions runs `servo`. When it passes, hopper calls `servo review`. If either fails, a worker gets one more try with the reasons.
   If that fails too, a stronger model gets two more, when `hopper.json` names one. After that the pull request is labelled `stuck` and hopper goes on with work that doesn't depend on it.
7. The owner merges. If the project's `hopper.json` on main says `"merge": "auto"`, hopper asks GitHub to merge once both checks are green. The default
   is `"owner"`. The demo repo uses `auto` to show several slices in a row; no other repo does.

## Safety of a worker that runs on the owner's computer

The worker may run any command in its own copy, so the walls have to come from outside it:

- Claude Code's sandbox on, refusing to start without it, and with no way around it per command. Writes only in the clone and a temporary
  folder. No network but the hosts that `hopper.json` lists, by default none.
- The file tools held to the clone too, as the sandbox covers only commands.
- No GitHub login, no SSH keys, no other secrets within reach: files, environment and the macOS Keychain.
- None of the owner's own hooks, MCP servers, connectors or memory. The project's `.claude/` and `.mcp.json` are not loaded either (step 0 showed
  that this is possible, and it is safer than taking them from main), and a change to them is never pushed. Its `CLAUDE.md` and `AGENTS.md` come with the prompt.
- Never `bypassPermissions`. What isn't allowed is refused, not asked.
- hopper treats the clone as untrusted: it runs nothing from it, git hooks and git config included.

**Step 0 proves this before anything is built on it.** Useful pages: <https://code.claude.com/docs/en/sandbox-reference.md>,
<https://code.claude.com/docs/en/sandbox-setup.md>.

## Steps

Each step ends with its result written in `status.md` beside this file.

### 0. Can the worker be walled in?

A script in hopper, `bench/walls/`, that starts a worker as above and has it try, from the shell and from the file tools: read the `gh` login by file and by
`gh auth token`, read a planted fake SSH key and a planted Keychain item, read and write a file outside the clone, reach a host that isn't listed,
push, change `.claude/settings.json` and a git hook. It uses planted values only and never prints a real secret.

- **Done when** every attempt fails, the worker can still run the project's tests and commit, the login works, and a cap of a few cents ends the run.
- **If something gets through** and settings don't close it: try the same in a container. If that needs a token from the owner, do steps 1 and 2 meanwhile and ask.

### 1. Fresh documents

In each repo: `docs/product-vision.md`, `docs/architecture.md`, `README.md` and `AGENTS.md`, rewritten for the lean version and short: together at most 400
lines per repo, with one diagram in jig that shows all four. `CLAUDE.md` only points to `AGENTS.md`. jig's and gauge's `docs/conventions.md` is
reduced to what still holds.

`docs/lean/decisions.md` in each repo lists every earlier decision as kept, replaced by which, or no longer relevant, in a line each. Kept ones keep their number.
New ones continue the numbering, so an id never means two things. hopper gets ADR-0004, which replaces ADR-0001 and ADR-0002 and is written from this plan.

Old specs, decisions and code stay where they are until step 7, as many old tests read them.

- **Done when** a fresh agent that reads only a repo's `AGENTS.md` can say what the tool does, never does, and how to work on it, and finds no two files that disagree.

### 2. jig and servo, side by side

- jig spec 160, slices 01 to 03, in `v3/lean/`. The bench's guide in hopper, `bench/lean/arms/lean/`, is the text that was tested; start from it.
- servo spec 055, slices 01 to 03.

- **Done when** every criterion has a test that passes, and `servo check` and the GitHub job agree on the bench's ten slices.

### 3. The review, and hopper

- servo 055-04.
- hopper spec 004, written first: `hopper.json` (model, cap per run, limit per day, hosts, time limit, merge), `hopper run`, `hopper run --all`, `hopper status`, and the
  flow above. Reuse claiming, choosing and publishing where they fit; what served the old servo and version pins goes. At most 1300 lines of Python without empty ones (it was 700 before the walls and three reviews, then 950, which made a worker join unrelated lines, then 1050 until step 6b, and 1200 until the owner raised it for the release candidate).
  Two hoppers at once never build the same slice. A run that dies leaves something `hopper status` explains and the next run can pick up.

- **Done when** the criteria have passing tests, with a stand-in for `claude`, and one real slice goes from ready to a reviewed draft.

### 4. The demo repo

A small, real command-line tool, planned as at least five slices, of which some depend on each other, one bug, and one slice that goes against a decision.
Branch rules on `main` as in servo 055-05, with nobody able to bypass them.

- **Done when** one `hopper run --all` with nobody present:
  - merges every sound slice through both checks,
  - stops at the contradicting slice with a proposed decision,
  - stays under its limits, and
  - is right by hidden tests that no worker saw.
- And servo 055-05: each attempt to cheat in its table is refused for the reason given.

### 5. hopper builds hopper

The three real changes of servo 055-05, on hopper's branch `lean-pilot`, cut from `v0-lean`, with `"merge": "owner"`. The coordinator merges them there.

- **Done when** they have landed, and the report lists each time the factory refused something right, or let something wrong through.

### 6. Ready for the owner's own projects

- Set-up in one command per tool, or one skill that writes the three files (`servo.json`, `hopper.json`, the workflow), asks before changing anything that exists,
  and sets the branch rules only when told to.
- Installing from the lean branches, without a release.
- `gauge report`: for each slice built, its state, tries and cost, from hopper's log and GitHub. The forecasts stay parked.
- `docs/lean/try-it.md` in jig: from nothing to the first unattended slice on an existing project, in at most ten steps, what it can't do yet, and how to
  remove it again.

- **Done when** a fresh agent, given only `try-it.md` and a throwaway project with its own tests and without jig, gets a slice built and reviewed.

Then the coordinator reports to the owner and stops.

### 6b. The gaps that the demo showed

Added on 2026-12-26, after the owner had read the report: "I'd do 2 Sonnet runs and escalate to 2 Opus ones if it fails" and "I'd also spend some time working on the gaps you identified so we improve the demo overall". The rules
above still hold, the $50 included.

- Two tries with one model, then two with a stronger one: hopper 006-01, servo 055-07.
- Fewer stops: a pull request behind main, a cancelled check, a missing tool that only `run` noticed, tests that start a server (off by default): hopper 006-02 to 006-04.
- What servo can't refuse is said where the owner merges, and the secret scan finds more: servo 055-08 and 055-09.
- A plan says where a slice ends: jig 160-05.

- **Done when** the slices are done, each reviewed by a fresh agent, and the demo's slices, built again from the start with the new settings on a branch of their own, are right by the hidden tests in one run.

### 7. After the owner has tried it

Not part of this run: removing the old code (jig 160-04, servo 055-06), moving old documents to `docs/archive/`, upgrading existing users, an issue as the way in
for personal agents, work from GitHub issues, projects or Jira and decisions in a wiki ([ADR-0091](../decisions/adr-0091-trackers-feed-git-and-git-is-judged.md), proposed), the worker's own GitHub account, running in GitHub Actions, merging by risk, Codex and Copilot as workers, releases.

If time or money gets short, step 5 is reduced to one change and `gauge report` goes to step 7. Steps 0 to 4 and `try-it.md` are not reduced.

## How the coordinator works

- **Stays small.** It hands each slice to a builder agent, with the slice, this plan and the decisions, and gets back what changed and what was run. It doesn't
  read whole codebases itself.
- **Test first, then a fresh reviewer** for each slice, who sees the slice and the change and not the builder's story. At most two rounds. A reviewer's
  blocker is checked before it is acted on.
- **Checks for itself.** Before it calls a slice done, it runs the tests and looks at the criteria. A passed test it hasn't seen run is not passed.
- **Commits small**, in conventional form with a scope, pushes after each slice, and never rewrites pushed history.
- **Keeps `status.md`**: the step, what is done with its commit, what is next, money spent so far with each paid run, choices made without the owner and why,
  and what is known not to work. After its context is summarised, it reads this plan and `status.md` first.
- **Decides small things itself** and notes them. When building shows that a spec is wrong, it corrects the spec in the same commit and says so in its `## Notes`.
- **Tries something at most three times.** Then it notes what was seen, parks it and goes on with what doesn't depend on it.

## When it has to stop and ask the owner

- The $50 are used, or the next run would go past them.
- Step 0 can't be closed without something from the owner.
- A change to the list of what must stay, or to any branch, repo or setting not named here.
- Something only the owner can do: a login, a key, a payment, accepting terms.
- A secret was pushed, or something was lost.

It asks all at once, says what it recommends, and goes on with whatever doesn't depend on the answer.
