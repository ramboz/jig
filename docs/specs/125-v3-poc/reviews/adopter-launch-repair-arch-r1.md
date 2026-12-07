---
pass: arch
verdict: pass
reviewer: fresh general-purpose agent, gpt-6.1-sol, default context
reviewed_at: 2026-12-07T17:48:11Z
reviewed_head: b4fff498d03e3702dd1965215507002ececca8f7
comparison_base: 1429a786b9e743d24ca52916f9033c05cf6bcf9c
prompt_source: review.py arch-review, richer-skill arch-review, prospective scope in tasks.md
scope: adopter offline launch repair and evidence only
hosted_usage: null
---

# Adopter launch-repair architecture, round 1

This is the fresh architecture pass for the prospective adopter increment,
not another historical H04 review round. It clears no whole-slice gate and
authorizes no spending. The reviewer returned this envelope verbatim.

VERDICT: pass

REASONING:
The prospective offline repair at `b4fff498` fits the approved continuation and reuses the existing isolation boundary without adding another experiment framework. The protected runtime links, optional driver extensions and retained both-arm evidence support this bounded increment; I found no must-fix architectural issue. This pass does not qualify paid execution or advance whole-slice or historical gates.
round: 1 · open: none · searched: docs/specs/125-v3-poc/tasks.md:17-135,186-221; docs/specs/125-v3-poc/plan.md:7-43; experiments/v3-poc/adopter_launch.py:23-131; experiments/v3-poc/c3_driver.py:228-272; docs/specs/125-v3-poc/evidence/adopter/launch-repair/MANIFEST.md:25-49

SPECIFIC ISSUES:
- [strength][impl] experiments/v3-poc/adopter_launch.py:81,105 — The two collision-refused links address distinct helper-resolution paths. Trailing deny rules protect the links and their containing runtime directory while leaving target edits possible. This is a proportionate, launch-only repair.
- [strength][impl] experiments/v3-poc/c3_driver.py:230,255,262,270 — Extensions are optional. `helper_port=False` removes both the advertised helper variable and its socket permissions; legacy callers retain their defaults.
- [strength][impl] docs/specs/125-v3-poc/evidence/adopter/launch-repair/qualify-v2-armA.json:303,322,617; docs/specs/125-v3-poc/evidence/adopter/launch-repair/qualify-v2-armB.json:416,435,730 — Both retained runs show real isolated helper/locator execution and unchanged runtime links. Registration, denial controls and full frozen profile digests are recorded separately from candidate workflow exposure.
- [strength][impl] docs/specs/125-v3-poc/evidence/adopter/launch-repair/adopter_git_metadata.py:39-64 — Empty-template initialization and a depth-one fetch preserve the exact pin without copying operator metadata. Both baseline receipts retain the pinned HEAD, unchanged source and green exits, with 2561 passed and 5 skipped tests per run.
- [strength][impl] docs/specs/125-v3-poc/evidence/adopter/launch-repair/continuation-preservation-check.json:4-31 — Hash verification independently confirmed all three archived raw logs against their original Git blobs and all 23 inherited JSON/script receipts unchanged.
- [strength][impl] docs/specs/125-v3-poc/evidence/adopter/launch-repair/r3-control-qualification.json:7-52 — The record correctly separates the exact 100/101 request-counter result from the unproved credit bound and unqualified paid bridge. No replacement billing mechanism or exception is invented.

RECONCILIATION NOTES:
- R3 remains BLOCKED: strict 150-credit enforcement including outstanding responses is unproved; the paid bridge and 1800-second stop are NOT RUN.
- Hook/agent dispatch, broader credential absence, candidate workflow exposure and hosted usage remain UNKNOWN/null. No workflow-result category follows.
- Scout verified tracked-source freshness at the reviewed head. Its derived views were not verified; `experiments/v3-poc/lib/seatbelt_base.sb` was excluded from indexing and was not read natively. Isolation conclusions remain limited to inspected composition and retained controls.
- No tests, candidates, graders or provider calls were run during this review.
