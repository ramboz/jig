---
status: Accepted
dependencies: [ADR-0075, ADR-0076, ADR-0079]
last_verified: 2026-12-18
---

# ADR-0085: jig asks about missing proof when a user is present, and enforces it when none is

## Status

Accepted (2026-12-18) by the owner: "Accept ADR-0085".

A fresh reviewer critiqued the framing of an earlier draft, which made the PR check a hard gate and tied
reviews to a diff id: "sound with changes". This version drops the diff id, corrects the evidence, and
follows the owner's steer: "Ultimately jig should nudge in the right direction to make sure reviews,
tests, etc. are in. it doesn't have to be a super strict enforcement", and, for jig/servo/hopper runs,
"enforcement becomes a stronger point that the LLM needs to be able to follow properly and
autonomously". The accepted version was not critiqued again.

It supersedes in part:

- [ADR-0076](adr-0076-v3-architecture.md) section 1, for the `Stop` hook. That section kept the block
  because it held a `/goal` run on track; this ADR reverses that call.
- Spec 145's rule that a review whose tree is not on the branch blocks.
- Spec 138-01 AC 3, which tells an unattended agent not to launch a review.
- [ADR-0079](adr-0079-trivial-changes-carry-a-label.md) (Proposed): the label becomes optional.

## Context

v3 refuses any code change that lacks proof, in the Stop hook and in CI. To do that at the end of a
turn, the hook must infer where the work started, whose it is, whether it is meant to be finished, and
whether a review still counts. Git does not record most of that. Wrong guesses became issues 275, 283,
285, 287, 288, 295 and 297, each with its own fix or open branch.

- **The fixes collide.** PR 284 let a clean merge of the base keep a review valid. The `build` skill now
  puts the `done` flip in its own commit, which brings the block back (reproduced at 19109d92).
- **The blocks are mostly about reviews.** The owner's local Claude Code logs for jig hold 73 Stop
  blocks on Dec 18-19 (UTC), 67 of them `REVIEW_MISSING` or `REVIEW_STALE`, and 24 distinct. Some were
  right: the work had no review. They ran beta.10, before PR 290 removed many repeats.
- **Strictness does not buy certainty.** CI re-runs the teeth test, so a false test claim is caught. But
  a self-written review line and real work labelled trivial both pass, while a clean rebase blocks.
- **The benefit is unproven.** [ADR-0075](adr-0075-v3-poc-go-no-go.md) row L found the hooks' value "not
  shown" in four pairs, which is not the same as worthless. Without the Stop and `PreToolUse` hooks,
  agents still ran `jig teeth` unprompted in 4 of 4 runs.

The same rules also serve two situations that need opposite things:

- **A user is present.** A missing review is often their choice: they want to try the work first, or the
  change is tiny. Only they can say which, so the useful move is to ask.
- **Nobody is present.** hopper claims a slice and launches the capped command servo prints, with
  `PEGBOARD_UNATTENDED=1`. There is no one to ask, so the rules must hold, and the agent must be able to
  meet them alone.

Today the second case is a dead end. On a committed slice with no review, the unattended Stop hook says
the work is not done, tells the agent not to launch a review, and lets the next stop through.
`jig check --pr` then refuses the branch (reproduced at deb4d4a2).

## Options considered

### Option A: ask when a user is present, enforce when none is (recommended)

One set of findings, two responses. With a user, a wrong guess costs one odd question. Without one, the
dispatcher supplies the facts jig would otherwise guess, so strict rules can be fair.

### Option B: keep the gate and finish the open fixes

Three unmerged branches cover issues 288 and 295 and the merge case, with about 1,900 added lines under
`v3/`, mostly tests. Rejected: each adds another inference or state, and such exceptions already collide.

### Option C: no block in the session, a hard gate at the PR

The earlier draft. CI knows the base, so it guesses less. Rejected as the default: it moves the same
argument about tiny changes to the PR. Teams can still choose it with `--strict`.

### Option D: a native permission prompt from a hook

The hook would ask when the agent opens the PR. Rejected for now: per the hosts' docs, Claude Code
supports it, Copilot denies the call in autopilot, and Codex does not support it. Revisit for Claude Code
if agents skip the question.

### Option E: ask or warn everywhere, with no strict mode by default

The previous version of this draft. Rejected: an unattended agent has no one to ask, and nobody reads a
warning before the next pass.

## Recommended decision

We will give every jig finding two responses: ask the user when one is present, and enforce it with a
next step the agent can carry out when none is.

| Finding | User present | Unattended: what clears it |
|---|---|---|
| Secret, destructive command, protected file | refuse | refuse; remove it, or hand off |
| A claim shown false: the named test passes without the fix or fails with it, or the review says `fail` | refuse | fix it, then prove or review again |
| No review, or it leaves out a slice or bug | ask | launch a fresh reviewer |
| Code changed since the review | ask | launch a fresh reviewer |
| No test proof | ask | run `jig teeth` |
| Proof that cannot run here | ask | hand off |
| Uncommitted code, malformed trailer, no bug or spec named | ask | commit, or fix the message |
| Unclear base | ask | cannot happen: the dispatcher sets it |

### With a user

1. **The agent asks once, when it is about to call the work done or open a PR.** The skills and the
   session index tell it to run `jig check`, then ask one question that covers every gap. For example:
   "Tests pass. Nobody has reviewed this yet. Do you want a review now, or to try it first?" No reason
   codes or trailer names reach the user.
2. **The answer settles it.** The agent asks again only if the gaps change. If the user goes ahead, it
   lists the open gaps in the PR description. No trailer or label records it.
3. **The Stop hook blocks only on a committed secret.** CI shows gaps as a warning in the job summary and
   fails only on the two "refuse" rows.

### Unattended

`PEGBOARD_UNATTENDED=1` turns this on. servo and hopper already use that name.

1. **Nothing is guessed.** hopper creates the run's worktree on the claim branch. Before the launch it
   runs `jig base <sha>` there, so servo's command stays as printed. It also knows the claimed slice.
2. **Every refusal names its next step,** as a command or a short instruction. A refusal the agent cannot
   act on is a bug in jig.
3. **The agent may launch reviews.** The limit is two per slice: one, and one more after fixes. servo's
   spend cap still bounds the run.
4. **The Stop hook enforces.** It blocks with the next step until the check passes or the agent hands off.
   After three blocks with no progress it lets the run end as a hand-off, never as done.
5. **A hand-off is a valid ending.** The agent leaves the work on its branch and says what is missing and
   why. The slice does not become `done`.
6. **The verdict comes from outside the session.** After the run, hopper runs `jig check --strict` with
   the base it set, and records done or handed off. The agent cannot move that base.
7. **`Jig-Trivial` does not count.** The run was launched for a slice, so its work must name that slice.

A team that wants the hard gate for everyone sets `--strict` in its own CI.

### In both

A review is compared on the branch's own files, so merging the base does not make it stale. If a rebase
or amend removed the reviewed tree, jig says the branch was rewritten and the content cannot be compared.

### Order of work

1. **Fix the dead end first:** let an unattended agent launch a review, and name the next step in every
   refusal. This stands alone and changes nothing for a user.
2. Add gaps and `--strict` to `jig check`, with gaps as their own `--json` field. hopper's CI runs
   `jig check --pr` at a pinned commit, so it adds `--strict` when it moves the pin.
3. Update the skills and the index. "jig makes 'done' mean proven" then holds only for strict checks.
4. Reduce the Stop hook to the secret check when a user is present.
5. Ask hopper to set the base and run the check after each pass. Until it does, jig falls back to the
   base pinned at session start.
6. Run the v3 tests and `jig check --pr` in this repo's CI. `jig lint` waits for slice 137-02, which
   records 39 failures. That slice's AC 4 expects missing trailers to fail, so it needs `--strict` or the
   owner's approval to change.
7. Delete what neither mode uses: the adoption exemption and most stale-review exceptions. The base pin
   and the unattended loop counter stay.

The branches for issues 288 and 295 and the merge case, and PR 282, stay on hold while this is built.

## Consequences

**Easier**

- Conversation, owner try-outs, a second session and small tweaks no longer block a user. Issues 288, 295
  and 297 need no new state or label.
- An unattended run can finish properly, and its result is either proven or an explicit hand-off.
- The hard rules run where the facts are known, so they need fewer exceptions.

**Harder, or given up**

- Two responses to test instead of one. The findings are shared, so only the response differs.
- With a user, v3 no longer guarantees that merged work was proven or reviewed. That relies on the agent
  asking, and on people reading the CI warning.
- Unattended runs cost more, because they now pay for reviews.
- A run started with no one watching but without the variable, such as a bare `claude -p`, gets the softer
  mode.
- hopper takes on a step after each run.
- **A review is still attested.** An unattended agent can write its own `pass`. Today the owner merges
  every PR, which limits the harm. Before any auto-merge, a run the dispatcher starts should do the
  review, not the worker.

## Assumptions

- With a user present, agents run the check and ask without being forced. The evidence is small: 4 runs,
  one model, bug fixes only, and about teeth rather than reviews.
- An unattended agent follows a refusal that names a next step. One `/goal` probe recovered this way; we
  have not measured it for reviews.
- hopper gives each run its own worktree on the claim branch. Its slice 001-03 specifies this; the code
  was not checked.
- Three blocks and two reviews are starting points, not measured values.
- The hosts' documented behaviour for Option D is as read on 2026-12-18. It was not probed.

## When to revisit

Look again after one release cycle, or after hopper's first ten unattended runs:

- If agents skip the question on more than one in five PRs with gaps, try Option D on Claude Code.
- If a defect ships that a skipped review or test would have caught, consider `--strict` for that repo.
- If more than a third of unattended runs end as hand-offs over proof or review, the next steps are not
  good enough.
- If users mostly answer "go ahead", the question is noise: ask about fewer gaps.
