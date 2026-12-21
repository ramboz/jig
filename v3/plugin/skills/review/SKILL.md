---
name: review
description: Get a fresh-context review of finished work against its spec or bug report and record the verdict. Use before marking a slice done or finishing a fix, or when the user says "review this", "check this against the spec". Produces the `Jig-Review:` trailer that `jig check` requires.
---

# Review the work

The reviewer must not be you. Prefer a native host review agent or an installed review
skill when one is present, run in a fresh context. Start a fresh reviewer: the host's `code-review` agent
(Copilot), `/code-review`, or a new subagent with no access to this conversation (Claude), or Codex `codex review --base <base>`. Give it only
the prompt below (a native reviewer may add its own format; you still record the verdict); the point is that it did not watch you build.
`<jig>` is the jig command from the session context.
First run `<jig> tag task=review item=<slice or bug id>` (see "Tagging work" in the context).

With a user present who has not asked for a review, ask first, as in "Before you call work done" in the context.

## 1. Commit first

Commit all code. The review binds to the commit's tree, so uncommitted work cannot be
covered. Finish the documents first, and edit nothing after the review.

## 2. Reviewer prompt

Fill in the angle brackets and send it as-is.

```
You are an independent reviewer. You did not write this change. Do not edit files.
Review the committed diff <base>..HEAD in this repository against:
  <paths of the slice files, or the bug report text>
Check, in order:
1. Each acceptance criterion (or the reported behaviour): is it met by the code, and
   is there a test that would fail if it were not? Cite file:line.
2. Behaviour the spec forbids or does not mention that the diff adds or changes.
3. Tests that pass without checking anything (no assertion, mock of the thing under
   test, always-true condition). Name them.
4. Existing behaviour broken. Run the test suite yourself.
5. For a fix: the test's failure on the base is the reported symptom, not an error in
   the test, and the edge cases the report names are covered.
6. Criteria that can be read two ways, where the code and its test chose one. Name both
   readings. A blocker, unless the spec or the report settles which is meant.
7. Each test that existed on the base and was changed, deleted or skipped: what did it
   check that nothing checks now? A loss the slice or the report does not call for is a
   blocker.
Reply with one line first: `pass` or `fail`. Then findings, each tagged blocker or nit
with file:line. `pass` means no blockers. Be specific; do not praise.
```

## 3. Act on the reply

- `fail`, or any blocker: fix, commit, run a new fresh review. Never argue a blocker
  away or re-ask until it says pass.
- Nits: fix the cheap ones; mention the rest in the commit message.

## 4. Record the verdict

Add one trailer to the last commit (same last paragraph as the other `Jig-` trailers):

```
Jig-Review: pass tree:<git rev-parse HEAD^{tree}> <reviewer-name> covers:<ids>
```

`<ids>` is a comma-separated list of every slice id (`007-01,007-02`) or the bug id the
review covered. For a feature, review the whole branch once at the end, so one review
covers all the slices. Amending only the message keeps the tree, so the review stays valid:

```
git -c trailer.ifexists=replace commit --amend --no-edit --trailer "Jig-Review: pass tree:<sha> <reviewer> covers:<ids>"
```

Then run `<jig> check --turn`. Flipping a slice's `status:` line in a new commit is allowed,
and so are status-cell changes in a generated `docs/specs/README.md` board; any other
change you commit, to code or a document, makes the review stale and you must review again. So does a
rebase or squash, which drops the reviewed commit. Merging the base branch does not, if
it has no conflict and you edit nothing in it but a status (and git is 2.38 or newer).

**A slice with `repos:`** (its code is in other repos, spec 147): one fresh reviewer gets the
diff of every target repo and of the workspace, with the slice. Record its verdict in each
repo as that repo's own `Jig-Review`, naming that repo's tree, with the same reviewer and
`covers:`. Run `<jig> check --turn` in each.

In the Copilot App, open the governing spec or ADR in the side panel while reviewing.
