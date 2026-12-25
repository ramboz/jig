---
adr: 0082
pass: frame-critique
verdict: pass
reviewer: reviewer
reviewed_at: 2026-12-24T00:06:40Z
prompt_source: review.py frame-critique docs/decisions/adr-0082-base-anchored-gate-definitions.md (round 10; pre-accept fixes applied after the pass)
---

Round 10 frame-critique passed. ADR-0082 keeps Code Owner review, read by GitHub from the base `CODEOWNERS`, as the merge control for protected paths. The scaffolded `jig-governance` job becomes a report that never fails on content: it runs isolated from the PR's tree, diffs `--no-renames -z` against `refs/remotes/origin/$BASE_REF`, re-runs on a base change (`edited`), and stays a required check for presence (owner, 2026-12-22), so a skipped or broken run blocks. Arming has five steps (owner decisions 2026-12-21/22, recorded in ADR-0051's amendment). Spec 148-02 owns bugs 048–054. Pre-accept fixes from the passing verdict: G9's base-change half is stated as closed by no listed setting, with the owner's two choices named; the job is named `jig-governance` so the checklist's required check is the one that reports (bug 054), with the Actions-source pin conditional on the DoR probe. Residuals, accepted: G6, G8, G9's base-change half and G10 are unverified and each probed before the build with a stop for the owner; the sole-maintainer case stays ADR-0051's open question.
