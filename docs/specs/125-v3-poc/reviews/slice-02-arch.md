---
slice: 125-02 -- thin-h02-comparison
pass: arch
verdict: pass
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T04:28:20Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-02 <10 deliverables> --richer-skill none + offline-subset scope note (round 1 at 9e5a4ea5; run concurrently with craft, not after it)
substrate: non-interactive
---

VERDICT: pass

REASONING:
I reviewed only the offline subset. Profile B is built from the retained A cache: the A digest is checked before and after the build, the build happens in a scratch directory and is then moved into place, and an existing B directory whose digest doesn't match is refused rather than deleted. The six-skill allowed set is a single constant in `c3_profile` that both the pre-launch inventory and the stream `ProfileWatch` use, and B's `--smoke`/`--trial` refuse with exit 2 before any credential lookup. Profile A's code paths are still isolated behind explicit branches. The remaining issues are leanness and cohesion nits that don't block. `docs/architecture.md` doesn't mention `experiments/` or `v3-poc`, so no documented module boundary is affected. Live ACs 2 and 4, and the live parts of 3 and 5, were not run and are unverified, not passed. Scout was not used; all findings come from reading the source (UNINDEXED).
round: 1 · open: none · searched: c3_driver.py:116-215,310-343,536-560,612-635,811-820,888-900,961-1040,1043-1135; c3_profile.py (full); profile-inventory-b.json; profile-inventory.json:69; plan.md:542-629; docs/architecture.md (grep)

SPECIFIC ISSUES:
- [strength][impl] experiments/v3-poc/c3_driver.py:149-208 — `build_profile_b` puts every write in a scratch directory under the cache root, checks the A digest before and after the build, never removes an existing B directory (it refuses if the digest differs), and records the A digest, B digest, digest status, enabled set and disabled set. These are the right guards to keep A's evidence safe.
- [strength][impl] experiments/v3-poc/c3_profile.py:22,103-118,268-270 — `B_ALLOWED` is the one constant shared by `skill_inventory` and `ProfileWatch`. Name matching is normalised through `_bare`, so both checks apply the same rule and can't drift apart.
- [strength][impl] experiments/v3-poc/c3_driver.py:964-970 — The B live gate requires a pinned digest and a separate `B_APPROVAL_REF` (currently `None`), and it runs before the login, prompt or credential steps. A's approval reference can't unlock B.
- [nit][impl] experiments/v3-poc/c3_driver.py:211-214,551,820,896,1050 — `_snapshot` already chooses between the two profiles, but every caller still writes `_snapshot(...) if profile == "b" else snapshot_plugin(...)`. Profile arguments are also passed through as ad-hoc `**({"profile": "b", ...} if b else {})` dicts (lines 974, 1023, 1106, 1129). This is probably deliberate, to keep A's call path literal. A single profile value passed down would be simpler and spread less code across the file.
- [nit][impl] experiments/v3-poc/c3_driver.py:67-72 vs experiments/v3-poc/c3_profile.py:22 — Profile B's definition is split across two modules. The digest, version strings, start-skill path and approval reference are in the driver; the allowed set is in `c3_profile`. That's acceptable for a proof of concept, but a later B revision has to change both files in step.
- [nit][impl] experiments/v3-poc/c3_driver.py:1084-1085 — In profile A, `profile_inventory` still makes the whole cache root writable, and that root contains the A cache B is built from. B is protected because of the digest checks, but the A cache's read-only state only lasts until someone runs an A-mode inventory. This behaviour predates the change and is kept on purpose by the "A unchanged" rule.
- [nit][impl] docs/specs/125-v3-poc/evidence/c3/profile-inventory-b.json:174 — `plugin_snapshot_sha256` is null because `c3_driver.py:1062` reads the keys `sha256`/`digest`, which snapshot records don't have. A's receipt has the same problem at `profile-inventory.json:69`. B's identity is still recorded correctly under `profile.b_digest`.

RECONCILIATION NOTES:
- Not run or verified in this increment: paired-run ACs 2 and 4, and the live parts of AC 3 (isolation probes and live refusal controls on a real run) and AC 5 (freeze before held-out results). B live modes are blocked by design while `B_APPROVAL_REF` is `None`.
- Leanness: the redundant branch around `_snapshot` and the scattered profile arguments could be folded into one profile value passed down the calls. Not required by the ACs.
- Cohesion: profile B's constants are split between `c3_driver.py` (digest, version, start path, approval reference) and `c3_profile.py` (`B_ALLOWED`).
- Old issue carried forward: the `plugin_snapshot_sha256` key mismatch makes the field null in both A and B inventory receipts. Disclose it, or fix it in a later revision; fixing it now would change A's receipt shape.
- Old issue carried forward: an A-mode `profile_inventory` makes the cache root writable, including the retained A cache. The A digest check is what actually protects B.
