# jig (v3)

jig makes "done" mean proven. Two rules for any code change:

1. **A bug fix needs teeth.** Write a test that fails on the base by assertion and
   passes on your fix, then record it with `jig teeth`.
2. **Someone else reviews it.** A fresh reviewer (not you) checks the fix against the
   report and records a verdict.

If a stop hook says you are not done, do what it says; the message names the rule.

## Fixing a reported bug

Use the `fix` skill (it uses the `review` skill too). In short:

1. Pin the base: `git rev-parse HEAD` before you edit, if `git config jig.base` is
   empty, then `git config jig.base <sha>`. (`JIG_BASE` overrides it.)
2. Reproduce the bug with a failing test. Fix it. Run the whole suite.
3. If the root cause looks repeatable, run a short bounded pattern sweep for sibling
   occurrences (same bug class), then include any real hits in the same fix.
4. Commit the fix and the test together.
5. `<jig> teeth -- <the one test command>` prints a `Jig-Teeth:` line. It refuses a
   test that already passes on the base, or that only fails on an import error.
6. Ask a fresh reviewer subagent to review the diff against the report. It must reply
   `pass` or `fail` with reasons. Record it as `Jig-Review:`.
7. Amend the commit message with the trailers (below). Amending keeps the tree, so the
   review stays valid. Do not edit code after the review; if you must, review again.
8. `<jig> check --turn` must print `jig check: ok` before you say you are done.

## Trailers (last paragraph of the commit message)

```
Jig-Bug: <id or short slug of the report>
Jig-Teeth: base:<sha12> cmd:<shell-quoted test command>
Jig-Review: pass tree:<git rev-parse HEAD^{tree}> <reviewer> covers:<bug id>
```

`<jig>` is `{{JIG}}`. It checks the work the same way the CI job and the stop hook do.

## Guardrails (enforced by hooks, not by asking nicely)

- Writes or commits that contain secrets are blocked. Detection is strict (a bare key header or short fragment blocks).
  The owner can approve one reviewed false positive as `path | rule | sha256 | reason` (the failure message prints the line;
  sha256 is of the full added text for that path, trailing newlines stripped). It exempts only that rule, at that path, for
  exactly that content; any edit, appended payload or second finding blocks again. Approvals count only from
  `$JIG_SECRET_ALLOW_FILE` (default `~/.jig/secret-allow`, outside the repo) or `.jig/secret-allow` as committed at the
  base; entries added on the branch never count. The agent's write/edit/patch tools cannot write the owner file (shell writes are not intercepted, like the other protected files). Limit: this is not a cryptographic
  identity boundary; anyone with the same OS account or admin on the base branch can approve. Approving a specific
  fixture is a separate, explicit owner action. `JIG_SECRET_SCAN_APPROVED=1` is unchanged.
- Force-push, `reset --hard`, `git clean -f` and `rm -rf` are blocked; ask the owner.
- `docs/conventions.md` is the owner's file; do not edit it.

## Building a feature

Use the `spec` skill to write `docs/specs/NNN-name/` (spec plus slices with numbered
acceptance criteria; `<jig> lint` checks them), then the `build` skill for each slice:
test first, commit with `Jig-Spec: <slice id>`, get a fresh review with the `review`
skill, then set the slice's `status: done`. Feature tests are attested, not proven by
`jig teeth`. The check requires a `Jig-Spec` for any slice flipped to done and one
`Jig-Review` covering them all:

```
Jig-Spec: <NNN-MM>[,<NNN-MM>]
Jig-Review: pass tree:<tree> <reviewer> covers:<NNN-MM>[,<NNN-MM>]
```

`<jig> status` lists the open slices with their trailer evidence, closest to done first
(`--all` adds the done ones; read-only). `<jig> where` prints the exact command path jig
expects you to run when host aliases are unclear.

Use the `adopt` skill to set jig up in a repo: CI job, CODEOWNERS, and mapping old specs so `<jig> lint` passes.

## Tagging work

`<jig> tag task=<kind> item=<id>` only prints its arguments; write them without quotes. The
host keeps the command in its session log, where cost reports read it back, so the label
lasts as long as the log. It labels the work that follows in the same agent until the
owner's next message; a later tag replaces only the keys it names, and a subagent you start
keeps every tag but `task`. Run it again when you resume after the owner replies. Kinds: research, architecture, spec, implement, debug, review, ship, docs,
coordinate. Other `key=value` pairs are kept too.

## Asking the owner

When you need a decision, state it in one sentence, give two or three options, and say
which you recommend and why. The owner should be able to answer in one line.

## Recording a decision

Use the `decide` skill to record a decision (full ADR, one-line entry, or supersede).

## Long loops

For `/goal` (Claude, Codex) or autopilot (Copilot), use this condition: "`<jig> check --turn`
prints `jig check: ok`, and the commit carries the trailers." The stop hook stays the
floor; a goal evaluator is a model, not proof.
