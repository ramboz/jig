---
status: draft
---

# Spec 140: projects follow a jig release channel

> Reworked on 2026-12-22 for [ADR-0087](../../decisions/adr-0087-projects-follow-a-release-channel.md).
> It was "a CI option that fetches the checker at a pinned commit", proposed on 2026-12-17 and never
> built. A pin stays possible, as the exception. The folder keeps its old name so links hold.

## Why

A project that uses jig as an installed plugin edits several version pins for each jig
release, and one that lags keeps the holes the release closed. The owner wants projects to
use the current jig, and to fail only where jig is needed and missing.

`adopt` cannot set such a project up today either: its only CI job runs a copy of the plugin
committed in the repo. ramboz/hopper wrote its own job instead.

## Scope

| # | Slice | Needs |
|---|---|---|
| 01 | [A shared CI action, and `adopt` offering it](slice-01-action.md) | — |
| 02 | [The `v3-beta` channel, how a release moves it, and what a tool that calls jig may rely on](slice-02-channel.md) | 01, released in a beta |
| 03 | [Live check: one project follows the channel across a release](slice-03-live-check.md) | 02 |

## Not in scope

- Removing `v3/ci/jig-check.yml` or `adopt`'s committed-plugin path.
- Moving the owner's projects to the channel, and replacing the version checks in tools that call
  jig. Those are changes in their own repos, after slice 02.
- Moving the channel from a workflow. The betas are tagged by hand, and so is this.
- The channel after 3.0 (open question 1).

## Integrity argument (to be checked by review)

- **The checker never comes from the PR.** GitHub fetches the action from ramboz/jig, outside the
  workspace, so no step runs jig from the PR's files.
- **With the channel, trust moves to whoever can push to `v3-beta`,** so slice 02 requires the
  branch to be protected. A project whose owner does not control ramboz/jig uses a commit sha.
- **A PR can edit the workflow YAML,** so it can edit the ref. CODEOWNERS on
  `.github/workflows/` and the required `jig-check` status check close that, as they do today.
- **`jig lint` runs before `jig check --pr`,** because `check` runs the PR's `Jig-Teeth`
  command, which could rewrite the action's files. Nothing of jig runs after it.
- **No `pull_request_target`,** for the reason `jig-check.yml` gives.
- The first adoption PR no longer fails for want of a base copy, so it needs no owner override for
  that reason.

## Open questions for the owner

1. **3.0.** `v3-beta` ends before slice 137-05 renames the plugin. Proposed: a `v3` branch starts with
   3.0.0, made in slice 137-07, which then needs one more criterion. That slice is
   `ready`, so the change to it is the owner's call. After 3.0, release-please cuts the tags;
   who moves `v3` then is decided there too.
2. **The trial project.** Which project's CI tries a new tag before the channel moves? Proposed: hopper.
