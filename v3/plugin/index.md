# jig (v3)

jig asks for proof before work is called done. Two rules for any code change that is not trivial:

1. **A bug fix needs teeth.** Write a test that fails on base and passes on your fix, then record it with `jig teeth`.
2. **Someone else reviews it.** A fresh reviewer (not you) checks the fix against the report and records a verdict.

## Before you call work done, or open a PR

Run `<jig> check --turn`. If it is not ok, ask the user one question that covers every gap, in plain words: no reason codes or trailer names.
It names every gap it finds, one `BLOCK` line each, but with several bugs it runs only the latest one's test; CI runs them all. For example:
"Tests pass. Nobody has reviewed this yet. Do you want a review now, or to try it first?"

- If the turn ends on another question or a choice for the user, ask only that. Hold missing tests and reviews back until that work is otherwise finished.
- Do not ask what the user has already told you. Do as they answer, and ask again only if the gaps change.
- If they go ahead with gaps, list those in the PR description. CI shows them as a warning, or fails if the repo uses `--strict`.
- Fix these, do not ask: a committed secret, a test that does not prove the fix, a failed review, a mistake in a trailer.

## Trivial changes skip both rules

For a typo, copy, colour, spacing or another small, obvious edit, and for anything the owner calls trivial:
make the edit, run the tests, and commit with `Jig-Trivial: <why>` as the last paragraph. No spec, bug record, teeth or review.
New behaviour, or a bug whose cause you had to look for, is not trivial. If unsure, ask the owner; with no owner present, it is not trivial. Every commit of yours that changes code needs the label.
Until spec or bug work lands on the default branch, it is reviewed whole, with any tweak on the same branch. To keep a tweak apart, or after a squash merge, use another branch.

## Fixing a reported bug

Use the `fix` skill (with the `review` skill):

1. Pin the base before you edit: if `<jig> base` shows `none`, run `<jig> base HEAD`. (`JIG_BASE` overrides it.)
2. Reproduce the bug with a failing test. Fix it. Run the whole suite.
3. If the root cause looks repeatable, run a short bounded sibling sweep and include real hits.
4. Commit fix and test together.
5. Run `<jig> teeth -- <the one test command>` to print `Jig-Teeth:`.
6. If the user wants a review, ask a fresh reviewer subagent to review against the report. It must reply
   `pass` or `fail` with reasons. Record it as `Jig-Review:`.
7. Amend the commit message with the trailers (below). Edit nothing after the review but a spec's status.
8. `<jig> check --turn` must print `jig check: ok` before you say it is proven.

## Trailers (last paragraph of the commit message)

```
Jig-Bug: <id or short slug of the report>
Jig-Teeth: base:<sha12> cmd:<shell-quoted test command>
Jig-Review: pass tree:<git rev-parse HEAD^{tree}> <reviewer> covers:<bug id>
```

`<jig>` is `{{JIG}}`. It checks the work the way the CI job does. The stop hook is silent after a turn that changed nothing, and with a user present it blocks only on a committed secret: its silence is not proof.
## Guardrails (enforced by hooks, not by asking nicely)

- Writes or commits containing secrets are blocked.
- Owner-approved false positives use `path | rule | sha256 | reason` (sha256 of the flagged snippet the block prints, so it holds across branches and bases while other secrets still block), and count only from `$JIG_SECRET_ALLOW_FILE` (default `~/.jig/secret-allow`) or `.jig/secret-allow` at the base.
- Branch-added allow entries never count. `JIG_SECRET_SCAN_APPROVED=1` remains an explicit bypass.
- Force-push, `reset --hard`, `git clean -f` and `rm -rf` are blocked; ask the owner.
- `docs/conventions.md` is the owner's file; do not edit it.
## Building a feature

Use the `spec` skill to write `docs/specs/NNN-name/` (`<jig> lint` checks numbered ACs),
then the `build` skill per slice: test first, commit with `Jig-Spec: <slice id>`, get a
fresh `review` skill pass, then set `status: done` in a new commit. The check requires one `Jig-Spec`
for each done flip and one `Jig-Review` that covers them:

```
Jig-Spec: <NNN-MM>[,<NNN-MM>]
Jig-Review: pass tree:<tree> <reviewer> covers:<NNN-MM>[,<NNN-MM>]
```

`<jig> status` lists open slices with trailer evidence (`--all` includes done).
`<jig> where` prints the exact command path when host aliases are unclear.

Use the `adopt` skill to set up CI, CODEOWNERS, and old-spec mapping so `<jig> lint` passes.
Use the `decide` skill to record decisions (full ADR, one-line entry, or supersede).
`<jig> tag task=<kind> item=<id>` logs task labels in-session (research, architecture, spec, implement, debug, review, ship, docs, coordinate).
