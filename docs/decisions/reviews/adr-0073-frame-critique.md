---
adr: 0073
pass: frame-critique
verdict: needs-changes
reviewer: reviewer
reviewed_at: 2026-12-24T00:42:09Z
prompt_source: review.py frame-critique docs/decisions/adr-0073-repo-verify-skill-contract.md (round 11; owner parked the ADR on this finding)
---

Round 11 frame-critique: needs-changes. The owner parked ADR-0073 on 2026-12-24 on this finding (left Proposed, unaccepted; spec 128 DEFERRED). Specific issue:
- **The assumption:** "The project's agents fill the stub in and keep it current like any other project file (128-03 AC2)" (/home/user/jig/docs/decisions/adr-0073-repo-verify-skill-contract.md:244-245). The Assumptions section (:326-351) does not list it.
  - **The probe skips it.** The 128-01 DoR probe plants an already "filled `verify` skill" (/home/user/jig/docs/specs/128-repo-verify-skill/slice-01-scaffold-writes-verify-stub.md:34-35). So it can score 5/5 while the thing that actually ships, an unfilled stub, does nothing.
  - **Everything the build adds sends an unfilled stub to `not-run`.** The stub's own rule (ADR :233-234; 128-01 AC2) and every pointer ("absent or unfilled skill means `not-run` and blocks nothing", ADR :172-174; AC8) do this. The only prompts to fill it are:
    - an adoption-readiness checklist line (128-01 AC7);
    - 128-03 AC2's sentence, which fires only when an author writes an optional verification scenario, and 128-03 waits on 149-03, which is DRAFT (/home/user/jig/docs/specs/README.md:384).
  - **jig's own history says that path is almost never taken.** The only DONE slice with a Verification scenario is 118-01, the pilot itself (README.md:352). Every other slice with one (125-02, 126-02, 148-02, 149-01, 128-01/02) is DRAFT (README.md:364, :367, :373-374, :380, :382).
  - **The same evidence weakens the problem statement.** The Context claims "each slice that needs runtime proof re-works out how to boot and drive the app" (ADR :38-40), but no slice since the pilot has done that even once. Spec 118's "later real-project review" of authoring/execution cost (/home/user/jig/docs/specs/118-behavioral-verification-pilot/spec.md:77-79), which was meant to come before any revisit, has not happened.
  - **If the assumption is wrong:**
    - Point 4 makes written stubs permanent and never updated.
    - Kill criterion 1 lags badly: it fires only after three adopters each reach five DONE slices.
    - Its remedy, "stop writing the stub", does nothing about stubs already written. Each one stays a speculative review candidate, gets loaded before app-affecting commits only to say `not-run`, and, if AC8's primer line survives, costs context every turn for a pointer that leads nowhere.
  - **Cheap fixes now:**
    - List the assumption with its real grounding status.
    - Either add a probe arm, before the build, that uses the unfilled stub on a task needing runtime evidence and checks the filesystem for whether Boot/Inspect gets filled; or change the stub's and the pointers' unfilled rule from "report `not-run`" to "fill Boot/Inspect from what you just ran, then report".
    - Say what kill criterion 1 does about stubs already written.
