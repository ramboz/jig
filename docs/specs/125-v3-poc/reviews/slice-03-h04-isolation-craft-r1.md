---
slice: 125-03 -- case-family-expansion
pass: craft
scope: H04-ISOLATION-STOP-RECORD-ONLY
verdict: pass
reviewer: fresh scoped craft reviewer, relayed by the coordinator; requested model Sol per its envelope; source-only; served identity, usage and cost unknown (null); UNINDEXED (no Scout)
reviewed_at: 2026-12-05T03:09:57Z
prompt_source: coordinator-built native review.py craft prompt for the H04 launch-isolation stop records; a parent-session artifact that is not committed and that the custody task hashed and did not read
---

**H04 launch-isolation attempt, craft pass, first record (December 4, 2026).** Scope: `H04-ISOLATION-STOP-RECORD-ONLY`, the records that close the one bounded offline attempt at launch contract `h04-launch/2` (work item H13 in tasks.md) as a stop. The attempt ran on branch `h04-launch-isolation` from base `586e0584ce1ecd49bcceaf64b256ef2f16966b3b`. Its six code files are archived as a gzip-compressed diff in [`evidence/h04/isolation-v2/attempted-launch.patch.gz`](../evidence/h04/isolation-v2/attempted-launch.patch.gz), and the live files are back at their `586e0584` bytes. This verdict covers the stop records only. It does not review the attempt as a repair, and it leaves the arch verdict in [`slice-03-h04-isolation-arch-r1.md`](slice-03-h04-isolation-arch-r1.md) as it is: `fail`, with disposition `WITHDRAW`. The craft pass in [`slice-03-craft.md`](slice-03-craft.md) is a different record and it stays as it was.

Name and round: the envelope has no `round:` line. The file has its own name so that the canonical craft pass stays intact. The review-evidence gate reads only the canonical `slice-NN-<pass>.md` names, so this file clears no gate. The board's selection audit reads a `substrate:` field. This record has none, because the custody task does not know which richer-skill candidate, if any, the reviewer applied.

Result: `pass`, for the stop records only. The envelope calls the final delta a record of the stop and of inert archival custody, and no active isolation repair. It says that failures, skips, reported launches and the restored-source probe stay distinct, and that no blocker remains within this bounded checkpoint. It also says the pass clears neither isolation, H8, future owner gates nor whole 125-03. The pass changes no lifecycle state and clears no gate. Whole 125-03 stays IN_PROGRESS with no box ticked. H8 and live readiness stay BLOCKED, the freeze and execution criteria stay open, and `H04_APPROVAL_REF` stays `None`.

The nit and its disposition: the envelope has one nit, on `MANIFEST.md:214`. It asks to scope "only exit code in any log" to the twelve attempt logs, because the restored-probe log records `command_exit=2`. That is corrected. Line 214 now covers the twelve attempt logs only and names the restored-probe log as a separate file that records `command_exit=2`. While scoping the row, the custody task found two failure messages in those twelve logs that print `exit 2` (an in-process return inside a test), so the row names them too. That clause goes beyond the nit. A paragraph after the claims table and a sentence in the H13 Status paragraph of tasks.md record the correction. The envelope's two strengths (tasks.md line 686 and line 33 of the arch record) need no change.

Reviewer: a fresh scoped craft reviewer. Its envelope names Sol as the requested model and says that served identity, usage and cost are unknown. It says its findings are UNINDEXED because Scout was unavailable, and that it performed no execution and no hash recomputation, so archive integrity stays documentary. The coordinator described the run as source-only. The custody task did not read the reviewer's prompt, so this record says nothing about the reviewer's tools or reading order beyond that. When it wrote this record, the custody task ran `gzip -t` on the archive and compared the decompressed bytes with the raw patch, and both agree. That is an archive custody check. It is no runtime, host, profile, cache or pinned-CLI proof. Usage: `null`. The `reviewed_at` field holds the UTC time at which the custody task began writing this record. The review ran earlier, and the envelope carries no timestamp. The custody task first saved the envelope text to a session file at 02:54Z on December 5 (18:54 local on December 4), so the review ended before then.

Prompt and snapshot: `prompt_source` names the parent-session file that holds the native `review.py` craft prompt. The custody task hashed it and did not read it (5,379 bytes, 105 lines, sha256 `d66a1e0d…8002`, file time 18:44:23 local on December 4). The coordinator named no snapshot for this review. The last snapshot the custody task built before it is the parent-session file `final-net-diff.patch` (103,141 bytes, 466 lines, sha256 `82882e03…5bed`). It holds the diff of the three modified documents against the base, plus the manifest, the arch record and the two restored-probe copies as new files, and it leaves out the 12 files under `logs/` and the gzip archive. Neither parent-session file is committed.

Paths and line numbers: the envelope's file paths and line numbers are historical identifiers of the stop records as that snapshot holds them. In it, the manifest has 239 lines. The envelope cites manifest line 214, tasks.md line 686 (Threshold outcome) and line 33 of the arch record (`VERDICT: fail`). The last two hold the same bytes today as in the snapshot. Manifest line 214 is the row the nit corrected, so it now reads differently. After the snapshot, the custody task edited other lines in place, and the reviewer did not see them: tasks.md lines 657, 690, 711, 716 and 717; plan.md line 758; lines 183 and 190 to 192 of the slice-03 file; and in the manifest, a new claims-table row at line 233 and two new notes at lines 235 to 238 (which shifts the later manifest lines by five). Along with the new review records, those edits record the compliance and craft passes, the corrected exit-code wording, the clarified authority wording and the coordinator's pin-ref metadata check. The reconciliation review covers them.

Review-selection sidecar: the coordinator's native `review.py candidates` run for this review probably rewrote the git-ignored file `reviews/.candidates/slice-03-craft.json`. It is still 102,967 bytes, but its sha256 is now `b6dd1de3…5b88`, where the manifest records `44c72005…783c` for the withdrawal. The file time (18:44:23 local) equals the craft prompt file's, so the rewrite is inferred. The custody task did not read the file and left it in place. The manifest's review-selection section holds the rest of the history.

Envelope: the text below is the envelope as the coordinator relayed it, from its `VERDICT:` line to its last line (1,536 bytes, sha256 `cb7e20fd…8095`). It holds three em dashes and one pair of curly quotes, and they are kept as relayed. The custody task reproduced it from the handoff message, so no earlier byte file exists. It is unfenced, as in `slice-03-arch.md`.

What follows: the reconciliation review follows, against the stop records as they stand after the edits above. No cache copy or rebuild, no freeze question and no live or budget request follows.

Verdict, verbatim:

VERDICT: pass

REASONING:
The final delta records STOP and inert archival custody, not an active isolation repair; prior code/tests and canonical review/receipt records remain outside the change. The exact FAIL/WITHDRAW envelope is retained, and failures, skips, reported launches and the restored-source probe remain distinct. No blocker remains within this bounded checkpoint; this pass clears neither isolation, H8, future owner gates nor whole 125-03.

SPECIFIC ISSUES:
- [nit][impl] docs/specs/125-v3-poc/evidence/h04/isolation-v2/MANIFEST.md:214 — Scope “only exit code in any log” to the twelve attempt logs: the restored-probe log explicitly records `command_exit=2`.
- [strength][impl] docs/specs/125-v3-poc/tasks.md:686 — Rejects narrowed retention explicitly: no subset of the five threshold items keeps attempted code.
- [strength][impl] docs/specs/125-v3-poc/reviews/slice-03-h04-isolation-arch-r1.md:33 — Preserves the native failed envelope, including its blockers and round, without overwriting the prior milestone record.

RECONCILIATION NOTES:
Historical arch findings: routing remains unresolved/STOP; retention is addressed by withdrawal; planned-digest wording is clarified; test strength remains historical. FAIL/WITHDRAW stands. Retain the documented run-home/golden mismatch.

UNINDEXED: Scout unavailable; indexed impact/review/affected-test analyses unknown. No execution or hash recomputation performed; archive integrity remains documentary. Requested Sol; served identity, usage and cost unknown.
