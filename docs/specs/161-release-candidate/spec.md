---
status: ready
---

# Spec 161: The lean jig, ready for a release candidate

## Why

A release candidate is a version that a stranger can install, name, update and remove, and whose claims are true. jig-lean isn't there yet. A look at it on 2026-12-26 found:

- **On Codex, the start of a session gives the agent nothing.** Codex refuses what the hook prints, as it has a key that only Copilot CLI knows.
- **In a project of jig 2, approved work looks like no work.** Two slices at `READY_FOR_IMPLEMENTATION` and `IN_PROGRESS` give "Slices ready to build: None."
- **Nobody can say which jig runs.** `jig --version` is an error, and two of the three manifests have said `0.1.0` since the start.
- **The old code can't go.** The lean tests compare with the v3 beta, so they fail without it.

This is the first wave. The second has what needs the owner's word: the name of the release, the way over from jig 2 and the beta, taking the old code out ([160-04](../160-lean-guide/slice-04-remove-the-gate.md)), the
release itself, and the README for all three hosts.

## Slices

| # | Slice | Depends on |
|---|---|---|
| 01 | [Fix: on Codex the session starts with nothing](slice-01-codex.md) | — |
| 02 | [Slices with an unknown status are named](slice-02-unknown-status.md) | — |
| 03 | [jig says its version](slice-03-version.md) | — |
| 04 | [The lean tests stand without the beta](slice-04-tests-alone.md) | — |

They can be built in any order. 01, 02 and 03 each change another part of `v3/lean/hooks/session_start.py`.

## For whoever builds

- **Unit tests are `unittest` classes** in `v3/tests/test_lean_*.py`, as those that are there. One of the jobs on GitHub runs them without pytest, on Python 3.9 too.
- **New tests go in a new file** where the slice names one, and what reads the version goes in a new file `v3/lean/jig/version.py`. The slices then don't get in each other's way: 02 and 03 may be built side by side, and 03 leaves
  `v3/lean/jig/files.py` alone.
- **New unit tests read the text of the session start through `LeanRepo.text()`** in `v3/tests/test_lean_context.py`, not from the hook's output. Slice 01 changes the form of that output, and a test that reads it itself would break when 01 lands.
- `claude`, `codex` and `copilot` aren't needed. The tests run the command that stands in the hooks file and look at what it prints.
- What a slice doesn't name stays as it is: the rules page, the skills, the exit codes, `jig status --json`.
- The README and the pages in `docs/lean/` are not part of the slices. The coordinator changes them after the wave.

## Where it ends

| What | Example | What happens |
|---|---|---|
| Codex's question whether it may run the hook | A new install on Codex: the hook is `untrusted` until the person says yes | Nothing in jig can change that. The README will say it |
| Hosts other than Claude Code, Codex and Copilot CLI | Cursor | Not supported |
| The hook started by hand, not by the command in a hooks file | `python3 session_start.py` | Free: no promise about its form |
| What an unknown status means | `READY_FOR_IMPLEMENTATION`, a typo such as `raedy`, `ready # waits for 001-01`, `"ready"` in quotes | Named as unknown, as it stands in the file, in small letters. jig doesn't guess that `ready` was meant, and changes no file |
| A status that is only `?`, or the words `not readable` | `status: ?` | Free: it may show as `(none)` |
| The status of a `spec.md` | `status: IN_PROGRESS` there | Not counted and not named. `jig lint` finds it, as today |
| Slices that are only headings inside a `spec.md`, as in old projects of jig 2 | `## Slice 002-01 — Totals` | Not seen, as today. `jig lint` says that the spec has no slice files |
| A slice in a folder without a `spec.md` | `docs/specs/005-x/slice-01-x.md` alone | The session start names it, `jig status` doesn't: it lists only specs that have one, as today |
| Files that aren't named like a slice | `docs/specs/001-x/notes.md` | Not looked at, as today |
| A project with so many proposed decisions, or such long names, that nothing else fits | 1,600 proposed decisions | The end of the text is cut and says so, as today. The new line can be lost with it |
| Odd characters in a status | a tab, or an emoji | Printed as they are. 40 characters are counted as Python counts them |
| A version that is no version | `"version": "banana"` in a changed copy | Printed as it is. Only what is missing, empty, nothing but spaces, or no text can't be read |
| A manifest that isn't UTF-8 | | Free |
| Tests of the beta | `v3/tests/test_teeth.py` | They go together with the beta, in the second wave |

## The size of the plugin

[ADR-0092](../../decisions/adr-0092-size-of-the-lean-plugin.md) allows at most 850 lines in `v3/lean/`, with every line of every file counted. It has 751. Slices 01, 02 and 03 may add 30 each, which makes 841 at most, and 04 adds none. In a trial, the
three together added 38. No slice has a test for this: 160-04 brings one.

## The version until there is a release

The version is `3.0.0-dev`: later than each beta, earlier than `3.0.0-rc.1`, and plainly no release. The manifests for Codex and Copilot CLI say it.

**The one for Claude Code names none until the first tag.** Claude Code takes the version there as the sign that something is new. With `3.0.0-dev` in it, `claude plugin update` would say that all is up to date, whatever was
pushed. Without it, each commit counts as a new version, and `claude plugin list` shows the commit. Codex and Copilot CLI were tried: both fetch what is new although the version stays the same.

With the first tag, all three manifests name it. That is part of the release and not of this spec.

## Decisions it touches

- [ADR-0030](../../decisions/adr-0030-python-39-floor.md): Python 3.9 has to work.
- [ADR-0061](../../decisions/adr-0061-copilot-third-host.md): Copilot CLI is a third host, so slice 01 keeps its form.
- [ADR-0087](../../decisions/adr-0087-projects-follow-a-release-channel.md): the plugin follows a branch. So an update has to work without a new version.
- [ADR-0088](../../decisions/adr-0088-projects-list-and-prefixed-slice-ids.md): ids carry the project's name when there are several.
- [ADR-0090](../../decisions/adr-0090-jig-guides-servo-judges.md): jig guides and never blocks. So an unknown status is named, and nothing fails because of it.
- [ADR-0092](../../decisions/adr-0092-size-of-the-lean-plugin.md): at most 850 lines. It replaces the number 700 in ADR-0090.

[Slice 160-01](../160-lean-guide/slice-01-session-context.md) says that each host gets the text "in the form that jig v3 uses for them today". Slice 01 replaces that for Codex: the beta uses the same form, so it probably has the same fault.
It isn't changed.

## What the owner decides by merging

- **An unknown status is named, not translated.** Recommended: jig 2's `IN_PROGRESS` may be half built, and only the owner knows whether it is still wanted.
- **The version is `3.0.0-dev` until the first tag, and Claude Code's manifest names none.** Recommended, for the reason above.
- **The name stays `jig-lean` in this wave.** Which name the release gets is open.
- **160-04 is corrected and stays a draft.** Its notes say what changed.
