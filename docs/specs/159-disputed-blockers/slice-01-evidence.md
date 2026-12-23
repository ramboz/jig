---
status: draft
---

## Slice 159-01 — A blocker comes with evidence

**Goal:** a builder can tell what is wrong, and check it, from the finding alone.

**Acceptance Criteria:**

1. The reviewer prompt in `review` asks for evidence with every blocker, as one of: a command and its failing output; an input
   with the wrong result and the right one; or the text of the criterion or rule that the change breaks, with the file and
   line that breaks it. For a missing test, naming the criterion and saying that no test covers it is enough.
2. The prompt gives one example of each kind of answer: "`paginate(limit=0)` returns 20 rows, AC 1 says none" is a blocker;
   "this might not scale" is not.
3. A serious concern that the reviewer cannot show, such as a possible race or security hole, is still reported. It is tagged
   `unproven`, not blocker and not nit.
4. The builder looks into each `unproven` finding and writes in the commit message what it found. If it turns out to be
   real, it is fixed and the work is reviewed again, like a blocker.
5. The first line of the reply stays `pass` or `fail`, and `pass` still means no blockers.
6. The reviewer questions in `fix` step 5 ask for the same evidence for a `fail`.
7. The seven checks in the reviewer prompt stay, and the plugin stays within 3,000 lines and 150 for each skill.

**Check:** the reviewer reads ACs 1 to 6 in the files; no test pins the wording. `v3/tests/test_size.py` covers the limits in AC 7.
