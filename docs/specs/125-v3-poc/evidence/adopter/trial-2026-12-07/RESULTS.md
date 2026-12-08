# Adopter comparison: blocked at native authorization

The pinned native CLI returned HTTP 403 while loading its model catalog,
before A made a model request. The A start is consumed. B and the judge did
not start, so there is no completed comparison or quality grade.
This is a new authorization failure, not the superseded strict-credit stop.

## What ran

Preregistration was committed as
`a1461f143e482e51ecfa9a25b614d848dd143808` before the native start.
The single random draw selected A then B. Both candidates were registered
for Sonnet 5.5, high reasoning and 10 maximum autopilot continuations.
The one judge was registered for Opus 5.5, high reasoning and 4 continuations.
The frozen request, profiles, source pin, instructions and config did not change.

| Role | Actual outcome | Reported native credits | Native CLI time |
|---|---|---|---|
| A | Exit 1; invalid before any model request | 0 from final `totalNanoAiu` | 3.015 s |
| B | Not started | null | null |
| Judge | Not started; no grade | null | null |

A forwarded five non-model requests, zero model requests and no request beyond
the 100-request control. Its claim-to-process-end time was 3.578 seconds.
Cleanup was verified, with no remaining labelled or tracked process.
The patch is empty and the retained source/config delta is empty.

The CLI reported:

```text
Error: Access denied by policy settings
Request ID: 48A5:120EE2:EDDD3B:10A9F50:6B1798EF
Error loading models: Error: 403 "unauthorized: not authorized to use this Copilot feature\n"
```

The response does not establish whether the cause is subscription, organization
policy or credential entitlement. No account switch, credential replacement,
endpoint widening or policy bypass was attempted. Repeating A is not permitted.
B was not started merely to repeat the same authorization denial; the judge's
two-started-receipts prerequisite is also unmet.

## What the usage does and does not show

A's native end-of-session file reported `totalNanoAiu: 0`, observed at
`2026-12-08T05:43:12Z`. This is a measured CLI report, not authenticated billing.
No live credit reading was exposed. No new work was issued after the denial.
Unmeasured hosted preparation and reviewer usage remains null and outside that
counter. Unrun B and judge costs are null, not invented zeros.

Workflow dispatch was unobserved, and no candidate model ran. Exposure is
unknown, not "neither". Quality and the native judge result remain null.
There is no cost comparison, causal result, v3/adoption claim or claim about
the benefit of spec-driven development.

## Native validation and remaining limitation

The retained A tree was checked once in the qualified no-credential,
no-network profile. `npm test` exited 1: 2560 passed, 1 failed and 5 skipped.
`npm run lint` exited 0. Both checks cleaned up, and the retained input stayed
unchanged. Full stdout/stderr are lossless in `candidate-A.native-checks.json`.

The failing assertion is `test/dist-build-publish.test.js:288`,
`expected 'origin' not to be 'origin'`, with `No such remote 'origin'`.
Retention deliberately moves `.git/config` to inert Git evidence, so the
validation copy no longer has the original `origin` remote. This is a harness
metadata difference, not a candidate regression: A made no model request or
source/config edit. The green prepared baselines do not clear this later
retained-output failure. No config restoration, validation retry, test weakening
or runner repair was performed. It remains an open validation limitation.

The current-source 270-test offline selector and both prepared baselines passed
before the native start. Those results remain valid for their stated inputs;
they are not a green post-candidate result or a substitute grade.

## Prospective reconciliation

### Deviation log

The planned pair and judge could not complete after the new authorization
denial. The one consumed start and failed native validation stay recorded;
neither was retried. Earlier implementation, lint and dependency-root corrections,
including the replacement implementation context, remain in the separate
S1/S2 records in `tasks.md`. No historical slice is reconciled or closed here.

### Reconciliation sweep

| Surface | Disposition |
|---|---|
| Current `tasks.md` and `plan.md` | Updated with the blocked outcome, not a successful comparison |
| Actual-entry and trial evidence | Preserved failures, review envelopes, raw archive and before/after identities |
| Source pin, task, frozen profiles, historical specs/reviews/stops | No change during execution; no historical gate or amendment |
| Architecture, conventions, decisions, primers and status board | No new product contract, policy or lifecycle closure; no change |
| Authorization and retained Git metadata | Unresolved; no workaround or broader framework added |
| Memory | Task-specific findings stay in this record; no new term, durable contributor convention or lightweight product decision |

The fresh architecture review found the bounded controls justified and no
materially simpler design preserving them. That review does not erase the later
authorization failure or native-validation limitation.

The fresh [reconciliation review](../actual-entry/reviews/reconciliation-r1.md)
passed on `5cce1738ce322f72332c49fc91eecc2f6ff38de8` for this blocked record only.
[Final repository checks](final-checks-post-review.json) pass; native validation
still does not. S3/S4 remain blocked. This handoff does not renew the consumed
one-shot execution authority.

## Preserved evidence

`outcome.json` is the structured account; `STOP.json` is this new stop and
does not replace any historical stop. The raw A receipt, empty patch, policy
error, validation receipt and resolved validation command are separate files.
`native-A-retained.tar.gz` preserves all 1401 retained regular source/log files
byte-for-byte, plus their archive metadata and symlinks. Only `node_modules`
is omitted from the archive; it remains in the retained session tree.
`INDEX.json` records file hashes, and the archive was checked against every
included original regular file.

Full prepared-input and frozen A/B snapshot hashes match before and after A.
The CLI and all recorded source/backend files are unchanged. The retained
source is also kept at the path recorded in `outcome.json`; evaluator prompt
and preregistration files remain separate. No neutral judge bundle was built
and no hosted reviewer was substituted for native grading.

Historical 125-03 gates, closed records, H04's stop and frozen objects stay
unchanged. This attempt cannot resume as a fresh paid pair under the same
one-shot authority.
