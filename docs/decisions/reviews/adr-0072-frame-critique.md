---
adr: 0072
pass: frame-critique
verdict: needs-changes
reviewer: reviewer
reviewed_at: 2026-12-22T19:23:57Z
prompt_source: review.py frame-critique docs/decisions/adr-0072-diff-triggered-review-rules.md (round 5; rounds 1-4 needs-changes; owner then parked the ADR 2026-12-22)
---

VERDICT: needs-changes

REASONING:
The riskiest load-bearing assumption is that 039 → 042 failed because the search did not reach far enough: it matched the literal rather than the class. The ADR's bet is that a wider search plus grouped triage would have turned the listed hit into a catch, or at least into a dismissal `bug-review` could refute. 039's own record suggests otherwise. The author already had 042's gate in hand, already wrote down the premise that dismissed it, and `bug-review` already read that premise and passed it. The miss was in recognition, not in reach. So the ADR's one case of support (1 of 3) is weaker than stated, and the forward kill criteria are not built to catch this failure quickly.

SPECIFIC ISSUES:
- **Primary assumption (adr-0072:256-263, worked example :169-173): a hit triaged in groups will expose a dismissal premise that `bug-review` can test and refute.** The record cuts against this:
  - **The author was already editing that code.** 039 changed `workflow.py` transition and noted that `workflow.transition` has no ordered table (039:119-120). It also exempted the READY_FOR_REVIEW frame-critique stage as "one-time pre-implementation" (039:146-147). The grep would have listed one line in a function the author was already working in, sitting next to an exemption they had just written.
  - **The dismissal premise was already on record, and review passed it.** 039 recorded that workflow.py's back-edges are ungated (039:99-103), plus the "one-time" exemption. `bug-review` passed on "The closure inventory lists the convergent back-edges, each with a disposition" (`docs/bugs/reviews/bug-039-bug-review.md:12`). Making the premise visible to the reviewer, which is the mechanism the ADR is betting on, already happened in 039 and caught nothing.
  - **The ADR's worked triage uses 042's hindsight.** Its group reason for bug.py, "sit behind `_ORDERED_TRANSITIONS`, so their states cannot be skipped", frames the class by *skippability*. That is 042's symptom. 039's own instance sat behind `_ORDERED_TRANSITIONS`, so under 039's class the ordered table is no reason to set a hit aside.
  - **039 framed its class around back-edges.** Its learning ends "When a lifecycle doc names a back-edge, test that it is reachable *and* that the forward gates do not fire on it" (`docs/memory/learnings.md:1462-1463`). Under that framing, 039 would have triaged `workflow.py:937` with a reason that holds, such as "no back-edge reaches the pre-implementation gate". `bug-review` would have accepted it, as it did.
  - **What breaks downstream:** Option B would have caught 0 of 3, the same as the deferred loop. Then the ADR's main reason for preferring B over A collapses. Building it still costs a schema bump (`closure_schema: 2`), the gate, its tests, prompt edits, three `bug-review` questions, and extra work on every standard or gnarly bug. ADR-0037 warned against adding prose fields in response to misses (adr-0037:216-219).
  - **The kill criteria cannot catch this failure in time (adr-0072:270-289):**
    - Criterion 1 (vacuity) measures effort, and wide searches will look healthy.
    - Criterion 2: the ADR itself says a null over 20 records can happen by chance (about 1 live instance in 12 records), and the outcome is only "advisory".
    - Criterion 3 is the lagging, possibly multi-year miss signal that ADR-0037 said cannot falsify the bet before the cost is spent (adr-0037:193-196).
    - Trigger (b) needs 3 of 20, against an expected 1.7, so the test has low power in both directions.
  - **Needed:**
    - Redo the 039 example as 039's author would have written it, without 042 in hand, and face the fact that the premise was already recorded and passed.
    - Say what in Option B changes the recognition step. One option: require the class as a symptom-neutral invariant ("the gate's protection holds on every edge into or past this state") and check each hit against it in both directions.
    - Otherwise, say plainly that B also stands at 0 of 3 and rests on cost alone.
    - Add a short-window probe or criterion. One option: give a fresh reviewer, who does not know about 042, 039's pre-fix record and the 20-hit list, and see whether it flags `:937`. That replay does not know the answer, so ADR-0037's objection to replays (adr-0037:181-183) does not apply. Another option: ADR-0037's "effect" indicator (adr-0037:204-212).
- **Secondary: the gap is overstated (adr-0072:37-39, Option A cons :114-117).** The ADR says no existing prompt asks where else the defect lives, and that the record shows the terms searched but not why each hit was set aside. Neither is fully true:
  - The existing prompts ask for "sites that share this contract" (`skills/bug-fix/SKILL.md:268`) and "a differently-named convergent path" (`skills/independent-review/review.py:1108-1109`).
  - 042's inventory already lists the gates of the same kind with a reason for each one it set aside (042:138-148): `adr.py` has a single door, `bug.py` is ordered, and so on. That is the triage format Option B proposes, produced under today's prompt.
  - So B's real change from the status quo is a new label plus a shape gate. The ADR should measure B against that smaller change, not against a status quo that supposedly elicits no class search.

Checked and holding: the 028 → 046 timing (CHANGELOG.md:174 and :229).
