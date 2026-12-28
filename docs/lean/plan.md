# The plan

What the four tools are for together, what must stay as they change, and what may come next. It is for the owner and for the agents that work on jig, servo,
hopper and gauge. When the plan changes, change it here.

## The goal

The owner can take one of their own projects, set it up in a few minutes, merge a plan, and have hopper build it slice by slice with nobody
present. What comes back is a set of draft pull requests, each proven against tests the owner approved, reviewed by a fresh agent, and within a
spending limit. Work that goes against an earlier decision stops and asks.

This works on a demo and in the four repos themselves: see the [status](status.md). [Who does what](../architecture.md) is on the architecture page.

## What must stay, and must not be trimmed

1. Large work has a plan with numbered criteria before code, and so does whatever the owner asks to have planned. Where it makes sense, the plan is cut into slices with SPIDR: by path, interface, data or rules, and a
   spike only as the last resort. The owner approves it by merging it.
2. Acceptance tests are written with the plan, and the builder can't change them.
3. Decisions are recorded, and every session sees the ones in force. A conflict stops the work that goes against the decision, and proposes a replacement. Only the owner's yes lets it go on.
4. A bug fix has a test that failed before it.
5. Someone other than the builder reviews planned work and fixes.
6. What can't be determined is never reported as a pass.
7. The owner decides on merging, decisions and spending.

A change to this list is the owner's to make, and nobody else's.

## What may come next

None of this is planned yet. Each needs a plan, and the owner decides whether and when.

**For jig**

- **The way over from jig 2 and the v3 beta,** and the name of the release. In a trial, people with jig 2 got `Plugin "jig" not found` when the new one took its place under another name. With the plugin and the
  marketplace named `jig`, `claude plugin update` brought them over. hopper looks for `jig-lean`, so it has to know the new name first.
- **A session that starts in a folder above the repo gets nothing from jig,** as with several repos side by side. It should at least hear that a project below uses it ([issue 377](https://github.com/ramboz/jig/issues/377)).
- **A decision that is made in passing isn't written down** unless someone asks for it ([issue 108](https://github.com/ramboz/jig/issues/108)).
- **Work across several repos:** one repo holds the plans, and a slice names the repos that it changes. `jig lint` already checks such a `repos:` line, and nothing else uses it.
- **Real sessions on Codex and Copilot CLI,** and a real repo with several projects in `.jig/projects`.
- **Sessions with very many plugins:** the host may then show some skills without their description, so that they no longer load by themselves.

**For all four**

- [Tickets and wikis as the place where people work](../decisions/adr-0012-trackers-feed-git-and-git-is-judged.md), with git keeping what was approved. This is proposed, not decided.
- A fix that changes only tests, such as for a test that fails now and then: it can't show a test that fails on the old code ([issue 339](https://github.com/ramboz/jig/issues/339), from the v3 beta). How servo should judge it is open.
- A GitHub account of its own for the worker, running in GitHub Actions, merging by risk, Codex and Copilot as workers, and Linux.
