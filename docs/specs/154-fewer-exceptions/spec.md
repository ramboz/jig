---
status: IN_PROGRESS
---

# Spec 154: fewer exceptions

## Why

jig grew exceptions because its Stop hook guessed in front of a user. Since specs 151 and 152 it asks a user and
enforces only where the facts are known, so most of them have nothing left to do. This is step 7 of
[ADR-0085](../../decisions/adr-0085-ask-when-attended-enforce-when-not.md)'s order of work. The owner asked for it
on 2026-12-19.

## What goes, and what stays

| Exception | Decision |
|---|---|
| Files the `adopt` skill installs need no trailer in `--turn` (issue 287) | Goes. The adoption commit carries `Jig-Trivial`, like other work the owner asks for and no test can prove |
| `JIG_REVIEW_IGNORE_PATHS` and `jig.reviewIgnorePath` | Goes. No repo we know sets it, and whoever the check judges can set it |
| A "deviation" section in a spec does not void a review | Goes. No v3 skill writes one |
| Code that came in by a merge, judged by the reviewed files and a count of commits | Replaced by one rule, below |
| `status:` lines and the board's status cells | Stay: every slice is marked done after its review |
| The base pin, and the counter of an unattended run's blocks | Stay, as the ADR says |
| Work that a squash landed, version bumps, code new to the branch | Stay: they are about landing and test proof, and CI uses them |

**The rule:** a review is stale when this branch's own commits changed something after it. What a merge of the base
branch brought in is not the branch's own; what was edited in that merge is. This is the ADR's "compared on the
branch's own files". It reuses what `Jig-Trivial` already goes by.

## Slices

| # | Slice |
|---|---|
| 01 | One rule for a stale review |
| 02 | The adoption exemption goes, and two notes from the review of spec 153 |

## Limits

- A clean merge can still change what the reviewed code does. Nobody is asked to look again: the ADR accepts that,
  and the tests run on the merged code.
- Merging another branch that has not landed makes the review stale, also when it touches no reviewed file. Before,
  that passed.
- In a session, work that starts from a branch other than the default one needs `jig base <ref>` again after merging
  that branch, or the merge makes the review stale. CI knows the PR's base.
- Git before 2.35 cannot show what was edited in a merge, so there a merge that brings in code makes the review stale.
- A conflict resolved by keeping the reviewed version of a file whole does not show as a change, as before.
