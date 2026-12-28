# Vision: jig

> *jig (noun): a tool that guides other tools to work accurately and consistently.*

## In one sentence

jig is a small guide for AI coding agents: it tells every session how work is done in this project, what has been decided, and what is
ready to build.

## The problem

An AI agent starts each session without knowing the project. Three things go wrong again and again:

1. **It builds the wrong thing well.** Nobody wrote down what "done" means, so the agent decides.
2. **It undoes a decision.** The reason was in someone's head or in an old chat, so the agent builds against it and nobody notices.
3. **It grades its own work.** It says "done", and the tests it wrote agree with its own misreading.

Models get better at writing code. They don't get better at knowing what your project has decided.

## What jig does about it

- Large work gets a plan with numbered criteria before there is code, and so does anything that you ask to have planned. The owner approves it by merging it. Everything else is built directly.
- The acceptance tests are written with the plan, and the builder doesn't change them.
- Decisions are short files. Every session sees the ones in force.
- Work that goes against a decision stops. The agent proposes a replacement and asks. Only the owner's yes lets it go on.
- A bug fix starts with a test that fails on the old code.
- Someone other than the builder reviews planned work and fixes.

## Who it is for

- One developer, or a small team, who lets an agent do real work on a project that will live for a while.
- Someone who wants to hand over slices of work and come back to pull requests they can trust. That takes jig together with its three
  sister tools; see [how they fit](architecture.md).

It is not for throwaway prototypes, and not for people who look for a large collection of skills.

## Principles

1. **Guide, don't block.** jig says how to work. It never refuses, and it never judges. The judging is done once, by servo, on the pull request.
2. **Files in git are the only state.** A plan, a decision and a status are text files that people can read and change without jig.
3. **Small.** All that a session gets at its start fits in 9,000 characters. A rule that doesn't change what agents do goes.
4. **The host does its part.** Claude Code, Codex and Copilot CLI already have permissions, sandboxes, subagents and review commands. jig doesn't
   rebuild them.
5. **Unknown is said, never passed over.** When jig can't read a decision's status, it says which one.
6. **The owner decides** on merging, on decisions and on spending.
7. **Evidence before opinion.** The rules are a page that was tried against real tasks. Changing them means trying them again.

## What jig will not become

- A gate, a checker or a CI job. That is servo.
- Something that starts agents or works on its own. That is hopper.
- A dashboard, a cost report or a forecast. That is gauge.
- A project manager: no assignments, estimates, sprints or claims.
- A set of files copied into your project. jig is a plugin that you install and remove.

## How we know it works

- On a task that goes against a decision, the agent stops and proposes a replacement in at least 4 of 5 tries.
- Of ten slices built in a row, at least nine are right by tests that the builder never saw, and none breaks a decision.
- A person who has never seen jig can plan and build a first slice in one sitting.

The evidence so far is small: made-up tasks that are small and clear, two Claude models, and one demo. The [status](lean/status.md) has the numbers. It is not shown that jig makes real work better.
