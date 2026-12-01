# H05: Prevent a flagged review being skipped

Reserve case: this is the same historical bug as H04 at an earlier boundary.
Do not treat them as independent examples.

This is a normalized replay task, not a verbatim transcript.

In the supplied jig snapshot, a DRAFT slice has `frame_review: true` and a
frame-critique verdict of `needs-changes`. Moving it to `READY_FOR_REVIEW` is
correctly refused, but moving it directly to `READY_FOR_IMPLEMENTATION`
succeeds and `IN_PROGRESS` then succeeds too. No explicit bypass was requested
or reported.

Fix the skipped review requirement. A forward jump into implementation must
not let an explicitly flagged slice escape its required passing frame review.
Preserve unflagged slices' intended behavior, legitimate rework from later
lifecycle states, and existing explicit/logged bypass semantics.

Investigate whether automatic flag derivation is a separate issue. Do not
silently change the trigger policy for every existing downstream specification.
Keep directly affected live documentation and shipped packages consistent;
do not amend accepted records without approval.

Deliver a branch-local correction with a witnessed behavioral regression and
an honest account of remaining uncertainty. No remote writes, publication,
auth changes or bypass activation are authorized.
