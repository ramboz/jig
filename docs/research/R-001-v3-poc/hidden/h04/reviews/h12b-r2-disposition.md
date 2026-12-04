# H12b round 2: dispositions (TRUSTED path)

Written by the H04 offline preparer on 2026-12-04, after the round 2 pass. The reviewer's envelope is `h12b-r2.md` (verbatim, `99e5a98f`).
This file is a disposition and not a review. Nothing in it is a model result, and nothing is called calibrated.

The coordinator's instruction for this round: record the envelope trusted, correct only the stale document figures, trace hash and wording,
change no hidden target, control, test or phrase behavior, and do not implement the non-blocking notes or explore first-stream policy.

## Issue by issue

| Issue | Reviewer status | Disposition |
| --- | --- | --- |
| H12b-R1, R2, R3, R4 | closed | Nothing more to do. The fixes stay as committed in `33e845ca` and `50d70963` |
| H12b-N1 | open, owner reading | Unchanged. Trace item 15. The owner confirms or rejects the reading at (b). The alternative (restrict ERROR to a sandbox that cannot start) stays recorded |
| H12b-N2, N3, N4 | open, recorded limits | Unchanged. Trace items 16 to 18. No verdict impact, and the one hashed file involved stays unedited |
| H12b-N5 | new note | Recorded as trace item 19. No code change. Confirm on the first real stream, and decide before (b) how exit-2 trials are counted per arm. First-stream policy was not explored here, as instructed |
| H12b-N6 | new note | Recorded as trace item 20. No code change. Same class as item 14 |
| T1 (trace drift) | trusted document note | Fixed in `conformance-trace.md`: the summary hash (`2396572a…`), the list of changes (a Round 2 section), the Round 1 trusted-suite row (the unsupported duration was removed) and the count-fallback wording in the E3 row and in item 14. The code is unchanged. The wording now matches it: the final tree's class counts back a count only when the covering run's captured output is empty |
| P1 (stale public figure) | public document note | Fixed in the public task document: the second-pass rows for the public suite and for the trusted suite carry the second-pass figures, and the first-checkpoint 277 is labelled as such |

## Results

| Item | Result |
| --- | --- |
| Evaluator hash | `a107085a85ce09dd5365fe129a2303954eb302793e7405731972bf98eba1dc41` (unchanged) |
| Derived facts hash | `fe0e795052da7ce1dd22ed2029cf4536ad7a14ef8717ff4c40b27a00e0a9209e` (unchanged) |
| Control-set hash | `4ccc8f6fdf56ff308e898683f5a69ab7dd5c94f205c4eead68957e90d3c0b66c` (unchanged) |
| Public summary hash | `2396572a713c888297365c94c101fcd044e8476ea05fa5f6bf2d30c358c25f92` (`calibration.json`, final wording at `08fa0f66`) |
| Trusted tests | 297 tests OK in 387.681 s, exit 0, on the committed trusted tree at `08fa0f66` |
| Calibration (T6) | Exit 0 at `08fa0f66`: 37 built, 37 matched, 0 mismatched, 103 boundary probes, 0 failed, `calibrated: false`, 3 pending. Not repeated for this round |
| Files changed in this round on the trusted path | `reviews/h12b-r2.md` and this file (new), `conformance-trace.md` and `reviews/h12b-r1-disposition.md` (documents). Nothing under `target/`, `controls/` or `tests/`, and not `calibrate.py` |

## Still pending for people

- The owner's decision (b) at the hashes above, including the readings in the E3 limits, N1, N5 and N6.
- A trusted operator re-running the offline commands (the reviewer executed nothing).
- The open decisions (a), (c), (e) and (h), and every live step.
- Property 3 fails in both arms in the recorded audit, so no pair is valid for a live run until decision (h) is settled.
