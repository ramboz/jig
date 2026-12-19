---
status: Accepted
dependencies: [ADR-0080]
last_verified: 2026-12-18
---

# ADR-0084: trailers are read on the branch before merge; landing is judged by content

## Status

Accepted (2026-12-18) by the owner: "Approve and build 150", in answer to "Approve spec 150
and ADR-0084 so I can build it?". The number is provisional: ADR-0082 and ADR-0083 are used on
another branch. Not frame-critiqued. The ADR-0080 amendment named under Consequences was
made on 2026-12-19 with the owner's approval ("Amend ADR-0080").

## Context

ramboz/jig squash-merges with the PR description as the commit message (`PR_BODY`). The
`Jig-*` trailers on a branch's commits are then lost: PR 302 merged as df7208a without them, as
did four of the six merges before it. Putting the trailers in every PR description was
considered and dropped. The owner's objection: "we also have to assume that not every
developer will remember to add the trails in the commits and PR descriptions. so not sure
basing all of our logic on there presence in the PR merge is the right call". A probe also
showed it fails on its own terms: when the branch's commits carry co-author trailers, GitHub
appends `---------` and `Co-authored-by:` after the description, and that line ends the
closing trailer block `jig check` reads.

Where jig v3 reads trailers today (v3-poc at df7208a):

- **The plugin** (`check`, the Stop hook, `status`) reads only `base..HEAD`: the branch's
  own commits, before anything merges. A missing trailer is refused there (`NO_SUBJECT`), by
  the hook and by the required `jig-check` CI job, so the gate does not rely on memory. It does
  not read the merged commit, and spec 144 already tells landed work apart by blob, not trailer.
- **`v3/tools/landed.py`** (spec 147-04, [ADR-0080](adr-0080-cross-repo-workspace-proof.md))
  is the one reader of merged history: a code repo counts as landed when its default branch
  has "a commit whose closing trailers name the slice in `Jig-Spec`". Under `PR_BODY` squash
  that commit does not exist, so the workspace flip would be refused for code that did merge.

## Options considered

### Option A: judge landing by content, reached through the PR's head ref (chosen)

The branch commits that carry `Jig-Spec` still exist after a squash: the host keeps the PR's
head (`refs/pull/<n>/head` on GitHub, `refs/merge-requests/<n>/head` on GitLab), also after
the branch is deleted. A code repo has landed a slice when a ref whose commits name the slice
has every file it changed present on the default branch, since the fork, in the version that ref
gives it, compared by blob id: spec 144's rule, applied across repos. It works for any merge
method and any squash message, and needs nobody to copy anything. The caller fetches those refs;
the tool still never fetches.

### Option B: the workspace flip names each code repo's merged commit

`Jig-Landed: acme/app@<sha>` on the flip; the tool checks that the commit is on the default
branch. Simple, and refused when missing, so not a matter of memory. Rejected as the main rule:
any merged commit satisfies it, so it binds nothing to the slice's reviewed work. It can be
added later as a hint that narrows the search.

### Option C: ask the host's API which PRs merged

Ties the tool to one host and puts a token and network calls inside it. Rejected; the example CI
job already holds the token and does the fetching.

### Option D: require trailers in the merged commit

Either the `COMMIT_MESSAGES` squash setting or trailers in every PR description. Rejected: a
setting each adopter must keep, or a step each developer must remember, and the description
route breaks on GitHub's co-author block.

## Decision

1. jig reads `Jig-*` trailers only from a branch's own commits, checked before merge (the Stop
   hook and `jig check --pr`). Nothing in jig depends on trailers surviving a merge.
2. Whatever jig judges after a merge, it judges by content, never by the merged commit's
   message. For `landed.py` this is option A.
3. Any squash message setting works with jig. Keeping commit messages in the squash still helps
   people reading history; it is advice, not a requirement.

## Consequences

- Refines ADR-0080's "a commit naming the slice": landed now means the slice's work is on the
  default branch, by content. On acceptance, ADR-0080 gets a one-line amendment pointing here
  (the owner approves amendments to accepted records).
- The example workspace job fetches the code repos' PR head refs (blobless), which is more data
  than the default branch alone.
- A PR whose head was force-pushed after merge, or a host that does not keep PR heads, cannot
  be judged by option A; the tool then reports the repo as not landed, never as landed.
- `v3/ci/README.md` item 4 stops being a requirement for `jig check`.

## Assumptions

- The host keeps each PR's head ref after merge and after the branch is deleted (GitHub and
  GitLab do). Not probed for other hosts.
- The code repo's own `jig-check` job proved the PR head before merge, so "the head's content
  is on the default branch" carries that proof over.

## Amendments

- 2026-12-19, approved by the owner ("Fix the two follow-ups in spec 150 and ADR-0084"): the
  second assumption holds only for a PR head whose `jig-check` run passed before it merged.
  Option A reads every PR head and remote branch in the clone, including PRs from forks and PRs closed without
  merging, which no check proved and whose authors may not be able to merge. Such a ref lands a
  slice when every file it changed already has its version on the default branch, for example
  a PR that copies main's latest version of one file and names the slice while the slice's real
  PR is still open. `landed.py` checks the order code and flip merge in, not who wrote a ref;
  the workspace flip PR is still reviewed. Telling merged PRs apart needs the host's API
  (option C, rejected). Recorded in spec 150's deviation log.
- 2026-12-19, approved by the owner ("delete the three merged branches, and fix the numbers"): the number is final. `v3-poc` has no
  ADR-0082 or ADR-0083 (they are on the `main`-based branch `ccr-8cc8a4fd-rgnriz`), and no other
  branch uses ADR-0084.
