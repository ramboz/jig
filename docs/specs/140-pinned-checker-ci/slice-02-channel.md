---
status: draft
---

## Slice 140-02 — The `v3-beta` channel

**Goal:** one name always means the latest v3 pre-release, and a tool that calls jig knows
what it may rely on.

**Acceptance Criteria:**

1. **Owner check.** The branch `v3-beta` exists at a v3 tag that holds slice 01's action. Only the owner
   can push to it, and it cannot be force-pushed or deleted. The ruleset and a refused force-push
   are recorded here.
2. `v3/README.md`, "Develop", gives the release steps in order:
   1. Merge the version bump. Its notes have a section on what may block now that did not before.
   2. Tag the merge commit.
   3. Try the tag: in hopper, open a PR that sets the action's ref to the tag's commit
      sha. It passes when `jig-check` is green, or red only for a rule the notes name. Close it
      without merging.
   4. Fast-forward `v3-beta` to the tag, with the exact command. It is not a force-push.
3. The README says what to do when a release is bad: pin the affected projects, cut a new
   release, move the channel forward. It never moves back.
4. The README's install commands for Claude Code, Codex and Copilot name `v3-beta`, and one
   section says how to stay on a release by its tag. For each host it says how a new
   release is picked up, or that this was not tried. For Claude Code it says that changing
   the ref of an installed marketplace means removing it, which clears the plugin's saved options
   and data.
5. A test fails if the README names a `v3.0.0-…` tag in an install command outside that section.
6. The README has a section for tools that call jig:
   - use the installed jig, and check that the JSON's `version` is one you know (`1` today), not jig's
     release number;
   - when jig is missing or the format is unknown, stop with an error where the operation needs
     jig, such as starting an unattended run;
   - `version` does not show a missing flag or a stricter rule. An unknown flag exits 2, and
     a stricter rule shows as a block.
7. `v3/tests/test_release.py` still holds: each release's Claude Code marketplace entry names
   that release's own tag.
8. The README says where the channel ends: at the last tag before the plugin is renamed (ADR-0087).

**Check:** AC 1 needs the owner, so the slice stays `ready` until it is recorded.

> Parked on 2026-12-26, was `ready`: the [lean plan](../../lean/plan.md) comes first. Look at it again after step 7.
