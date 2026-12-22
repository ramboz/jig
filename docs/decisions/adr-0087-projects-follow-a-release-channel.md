---
status: Proposed
---

# ADR-0087: projects follow a jig release channel; a version pin is the exception

## Status

Proposed (2026-12-22). The owner agreed to a `v3-beta` channel that day. Two details came with the drafting and
are theirs to confirm: the channel is a branch, and CI uses it through a shared action.

Frame critique by a fresh reviewer (2026-12-22): framing sound. Because of it, this ADR now names the
shared action, where the channel ends, and how it departs from ADR-0036.

## Context

A project that uses jig v3 as an installed plugin names a jig version in several places:
the marketplace `ref` for its agents, the commit its CI job fetches the checker from, and,
in tools that call jig, a check for the version they expect. Every beta means an edit in each
place in each project. On 2026-12-22, with beta.15 out and four projects to move, the owner
asked whether the pins are needed at all, calling them "prone to be a maintenance nightmare over
time", and proposed using whatever jig the tools expose, failing only where an operation needs
jig and cannot find it.

Two facts limit that:

- A CI runner starts with no plugins. The job has to fetch the checker from somewhere, so the
  choice there is a fixed commit or something that moves.
- The checker judges the PR, so it must not come from the PR.

Something fixed is still needed to say what a given run used. Since beta.9 each tag's Claude Code
marketplace entry names that same tag (spec 137 decision 6).

[ADR-0036](adr-0036-immutable-release-identity.md), written for v2 and never built, says stable installs
add the marketplace at a release tag, and rejects a moving input as the stable channel.

## Options considered

### Option A: a channel branch that moves with each release (chosen)

A branch, `v3-beta`, points at the latest v3 pre-release tag. Agents' marketplace `ref` names it, and so
does the CI job, through an action in jig's repo: `uses: ramboz/jig/v3/ci/check@v3-beta`. Each
release keeps its own tag; the channel only says which one is current. Projects get a release
without an edit, and because the steps live in the action, they get fixes to those too.

A branch, not a tag: git's own `fetch` refuses a tag that moved ("would clobber existing
tag"), and moving one needs a force-push. A branch only fast-forwards, and GitHub can
protect it. Probed on 2026-12-22 with Claude Code 2.1.356 and a throwaway marketplace:
`claude plugin marketplace update` then `claude plugin update` picked up a moved branch.
Codex and Copilot were not probed.

### Option B: pin a commit or tag in every project (today)

Nothing changes without a reviewed edit, and jig's repo cannot change a project's check.
Rejected as the default for the owner's projects: the edits grow with projects times
releases, and a project that lags keeps the holes a release closed. It stays the choice for
a project whose owner does not control jig's repo, and for holding back one release.

### Option C: pins that a bot updates

Dependabot or Renovate opens the PR for each release. Every change is reviewed and CI runs
on it before it lands. Rejected as the default: it still makes one PR per project per release,
and the marketplace `ref` and a tool's own version check would need custom rules. A
project that pins may well use it.

### Option D: follow `v3-poc` (`main` after 3.0)

No new branch. Rejected: CI would run unreleased commits, and between a version bump's merge
and its tag, the marketplace entry names a tag that does not exist, so a Claude Code install
fails.

### Option E: the channel, with the CI steps copied into each project

A template that checks out `ramboz/jig` at the channel. The checker stays current, but the steps
around it do not: a fix to them is again one edit per project. Rejected for the action.

### Option F: commit the plugin in each project

What `v3/ci/jig-check.yml` does today, with the checker taken from the PR base. Rejected as
the default: the owner wants jig installed as a plugin, not copied (spec 140). It stays
supported.

## Decision

We will publish a `v3-beta` branch that is fast-forwarded to each v3 pre-release tag, and have the
owner's projects follow it, for the agents' plugin and for the CI check, which becomes a
shared action in jig's repo. A pin stays a documented option (a tag for the plugin, a full commit
sha for CI): for a project whose owner does not control jig's repo, or to hold back a release.
A tool that calls jig uses the jig it finds: it checks the `version` of the JSON it reads, not
jig's release number, and stops with a clear error when the operation needs jig and jig is
missing or its format is unknown.

A channel never changes the plugin's name, the marketplace's name or the action's path. Slice 137-05
renames the plugin to `jig` and may move its folder, so `v3-beta` ends at the last tag before
that, and a new channel starts with the new name. Each project makes one edit then, which
the rename forces anyway.

For v3 this departs from ADR-0036 in one point: the marketplace catalog may come from a branch
that moves. What it protects still holds: the plugin entry inside names its release's own tag, and new
bytes always come with a new version. ADR-0036 keeps its status, as it governs v2.

## Consequences

- Easier: a release is one push to the channel, not an edit per project.
- A release can turn an open PR red with no change in that PR, when it makes `jig check`
  stricter. The release notes therefore say what may block now, and the channel moves only after
  a consumer project's CI ran on the new tag and was green, or red only for a rule the notes name.
- Whoever can push to `v3-beta` controls the check in every project that follows it, and
  that code runs in their CI. The branch has to be protected, and the CI job keeps a read-only
  token. An agent that holds the owner's credentials could still move it.
- A bad release reaches every follower at once. The channel does not go back: the way out is a new
  release, and a pin in the meantime. On Claude Code a pin means removing and re-adding the marketplace,
  which clears the plugin's saved options and data.
- The jig on a developer's machine can be older than CI's until the plugin is updated.
  CI's result counts.
- A re-run of an old CI job may use a newer checker. The job's log says which one it used.
- A tool that relied on an exact jig version loses that guard. The JSON `version` does not show a
  missing flag or a stricter rule: an unknown flag fails loudly, a stricter rule shows as a block.

## Assumptions

- The owner of the following projects also controls who can push to jig's repo.
- The JSON `version` changes when a field is removed or changes meaning (`v3/README.md`).
- Each v3 tag descends from the one before, so the channel can always fast-forward (true for
  beta.1 to beta.15).
- Tags are not moved. That is a habit, not a lock: nothing on GitHub enforces it today.
