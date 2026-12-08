---
pass: craft
verdict: needs-changes
reviewer: general-purpose / gpt-6.1-sol / default / read-only
reviewed_at: 2026-12-08T04:28:44Z
reviewed_revision: 910fbe7451b67ac2e496cc92598085db8829caa1
prompt_source: review.py pr-review pattern, scout-pr-review, prospective S0-S5 adaptation
scope: adopter actual-entry increment only; no historical 125-03 gate
---

VERDICT: needs-changes

REASONING: One candidate-controlled path can widen the native-validation runtime permissions. The lifecycle controls otherwise have meaningful regression coverage, and their complexity is largely justified by the required boundaries. Provider independence is not confirmed: reviewer and parent are OpenAI; independence here is by fresh context.

SPECIFIC ISSUES:
- [blocker][impl] `experiments/v3-poc/adopter_execution.py:508` — **High confidence:** `native_checks` preserves candidate-created symlinks when copying the retained tree (3228), then builds this profile (3256). A retained `node_modules -> /` therefore generates `(allow process-exec* (subpath "/"))`, replacing the intended dependency-directory execution grant with a global one. Retention also preserves this link (`experiments/v3-poc/c3_driver.py:491`). Network and file restrictions remain, but the named-runtime execution boundary no longer holds. Refuse dependency roots resolving outside the trusted scratch tree and add a retained-tree regression.
- [strength][impl] `experiments/v3-poc/test_adopter_execution_runs.py:1402` — **High confidence:** disabling the stop gate demonstrably forwards the same post-SIGTERM requests. This control establishes that the passing case is not merely observing an already-dead process.

RECONCILIATION NOTES:
- Reviewed the prospective `fb7421d5..910fbe74` increment, not whole-slice completion. Scout verified current tracked source; derived impact/dead-code evidence remains bounded and partly ambiguous.
- Current source matches reviewed Git blobs and corrections-r2 hashes. Both evidence indexes verified: 53 r1 and 37 r2 files. Retained validation shows **262 tests passing, no skips**, clean configured Ruff including CI pin **0.15.16**, and clean formatting. These results were verified, not rerun.
- Earlier interrupt-survivor and unverified native-check-survivor attempts remain unexplained; successful reruns do not erase them. Legacy196's 36 missing-cache errors and archived diagnostic lint failures remain separate—not repository-wide green claims.
- Live CLI credit exposure, dispatch, and native soft-flag enforcement remain unknown until the first authorized task. Accepted 150/20/320 credit targets remain soft; request/time limits remain hard.
- The permission correction should be local; no additional framework is warranted. No files were written or historical gates cleared.
