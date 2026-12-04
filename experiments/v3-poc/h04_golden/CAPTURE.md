# H04 golden captures (H2a)

These files hold the launch of the unmodified H02 driver for each arm: the argv, the environment and the worker sandbox profile text.
They are offline captures. They are not model results.

## Files

| File | Content |
| --- | --- |
| `a.json`, `b.json` | The arm, a label, the classes applied, the argv, the environment, the skill-disable list, the profile file name and its sha256. |
| `a.sb`, `b.sb` | The sandbox profile text, one file per arm, so a reviewer can read it and a whitespace check sees real lines. |
| `f1_baseline.json` | The recomputed H02 grader freeze taken at the same point. |

## How they were captured

- Date: December 3, 2026.
- Code: commit `0b7ba82a` holds the capture code (`h04_launch.py` and `h04_norm.py`). The files in this directory were written by that code before it was committed, and it has not changed since.
- Driver: no driver file had changed from the base `49b0ce6f`, before the first H5 change. `git diff --stat 49b0ce6f -- experiments/v3-poc ':(exclude)experiments/v3-poc/*h04*'` printed nothing.
- Method: one call to `h04_launch.write_golden(GOLDEN_DIR)` from a Python session. It calls the driver's own `build_launch` and `worker_profile_for` with the approved values and the frozen H02 request. It starts no CLI, no worker and no proxy, and it reads no credential.
- Each arm uses its own retained snapshot. A is `jig-plugin-d80803ea045b`. B is `jig-plugin-d0a21391e934`.

## What was normalized

Classes G1 to G5 only (the closed list in the tasks.md Normalization contract):

| Class | Replaced by |
| --- | --- |
| G1 the run base directory | `<RUN_BASE>` |
| G2 the checkout-root prefix of the snapshot path | `<CHECKOUT>` |
| G3 the CLI, node and Chrome install paths, and the Chrome profile fragment | `<CLI>`, `<NODE_BIN>`, `<NODE_BIN_DIR>`, `<NODE_PREFIX>`, `<CHROME_BIN>`, `<CHROME_APP>`, `<USER_TMP>` and their forms |
| G4 the proxy port | `<PROXY_PORT>` |
| G5 the dummy token | `<DUMMY_TOKEN>` |

The ancestor directories of the G2 and G3 roots are machine-specific. A run of them collapses to one `<ANC>` literal, so the depth of the chain is not recorded.

Status of these additions (December 4, 2026). The closed contract in tasks.md names G1 to G5 and says it is widened only by a reviewed edit. The `<ANC>` collapse, `<USER_TMP>` and `<USER_TMP_ALIAS>` go beyond the plain wording of G2 and G3. They are a proposal that waits for that reviewed edit (see the Normalization contract in tasks.md), not an approved widening. `test_h04_norm.py` pins them, and its four mutation witnesses show where a looser normalizer would hide a change. No golden byte changed.

G6 (the request) and G7 (the model, the effort value, the credit limit and the continues) are not applied here. The stored argv keeps H02's own request and values. The H04 comparison applies G6 and G7 to the golden and to the H04 launch in the same way.

The skill-disable list is stored as it is. It lives in the run home, outside the argv, the environment and the profile.

## What a stored capture holds

- No home directory, no personal path, no temp path and no run directory name. `h04_norm.scan` checks this, and the tests assert it.
- The A and B argv have the same length. The two environments are equal. The only arm-specific text is the snapshot name.

## Rules

- A golden is never regenerated from changed code. `write_golden` refuses to overwrite a file that exists.
- The goldens are bound to the capture machine's layout (macOS, one node install prefix, a Chrome bundle). On a machine with a different layout the preservation check reports a mismatch. It does not pass.
- A change to one byte of a golden needs a reviewed edit to the contract.
