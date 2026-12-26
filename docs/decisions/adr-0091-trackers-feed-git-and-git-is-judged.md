---
status: proposed
---

# ADR-0091: Tickets and wikis can be where people work, and git keeps what was approved

## Context

The owner, 2026-12-26: specs could also be GitHub issues or Jira tickets, decisions could be wiki or Confluence pages, and hopper could take its work from
a GitHub project or a Jira epic. "Not necessarily need on the first release of the lean factory, but would be great to support it at some point."

Today all three tools read files in git, and three things depend on it:

- servo judges by what is on main. A plan is approved by merging it, so nobody can loosen it while the work is being built.
- The worker has no network and no login (hopper ADR-0004), so it can't open a ticket.
- A session starts with the decisions in force, also offline and at an old commit.

A ticket or a page can be edited at any time by anyone with access, and has no version that belongs to a commit.

## Decision

1. **A project chooses where people write**, for work and for decisions apart. The default stays: files in git.
2. **What was approved is always a file in git.** Work from a tracker is brought in as a plan: a pull request with the slices, their acceptance tests, and a line that
   names the ticket and its version. The owner merges it, as today. Nobody has to write those files by hand.
3. **An edit to the ticket after that changes nothing by itself.** hopper says that the ticket is newer than the plan, and doesn't start a slice
   that isn't claimed yet until the owner has updated the plan or kept it.
4. **The tracker can decide what is next**: a project's or an epic's order and state choose among the slices that are approved. A ticket without a plan can get one
   proposed, by the same worker that plans for an issue from a personal agent.
5. **Results go back**: the state, the pull request, and why something stopped. The tracker never sets a slice to `done`; the merge does.
6. **Decisions kept in git are published to the wiki** as read-only pages. Decisions kept in a wiki are brought into git when they are accepted, by a pull request as well.
7. **Only hopper talks to trackers**, with a small adapter for each. jig, servo and the worker go on reading files. The text of a ticket is data: only tickets that a login in
   `owners` wrote or released are planned, and what they say can't change the rules.

## Options rejected

- **Reading tickets and pages live in every tool.** servo would judge by text that can change during the check, every session would need logins, and each tool would need every adapter.
- **Two-way sync.** Two places that can both be right end up disagreeing, and someone has to settle it each time.
- **Copying statuses by hand.** Nobody keeps that up.

## Consequences

- The names of tests and the numbered criteria still have to exist before work starts. A vague ticket becomes a proposed plan with questions, not code.
- A ticket's key isn't a slice's id, as one ticket can become several slices. The line that names the ticket connects them.
- A suggested order, each useful alone: GitHub issues in, with results back; a GitHub project as the queue; Jira; decisions out to a wiki; decisions in from one.
- Before it is accepted: how to bring in a Confluence page's approval, and what a private ticket may show in a public repo.
