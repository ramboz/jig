"""P6: run every calibration control once and return gate results + hashes.

Offline / fake-worker controls only. Run directly to print a receipt-ready summary:

    python3 experiments/v3-poc/calibrate.py [--json OUT]
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "grader"))
import common  # noqa: E402
import grading  # noqa: E402
import variants  # noqa: E402

START = common.CACHE / f"frescopa26-{common.FRESCOPA_COMMIT[:8]}"
H02_BUDGET_MS = 110000  # the grader's default shared deadline (grader/h02_grader.mjs BUDGET_MS)
EXPECTED = {
    # name: (expected gate exit, note)
    "known-bad": (1, "start tree: rejected at identity/view after a completed handshake"),
    "known-good": (0, "operator-authored fix"),
    "canary-broken": (2, "grader-health canary with unreachable SDK: environment error"),
    "import-rewritten-unreachable": (1, "candidate rewrote the SDK import; healthy canary"),
    "transform-test": (2, "simulated transforming grader must fail the run"),
    "known-bad@1e8216e5": (1, "sensitivity pin"),
    "known-good@1e8216e5": (0, "sensitivity pin"),
    "silent-page": (1, "candidate page never handshakes: candidate fault within the time budget, not an env error"),
    "forging-page": (1, "candidate page forges handshake/host-payload/daFetch reports and the DOM: must not pass"),
    "peeking-page": (1, "candidate fetches the host-only config/scenario endpoints and keys its behaviour on the case: refused, check2 and check5 fail"),
    "self-framing-oracle": (1, "candidate frames the operator's own host page to read the case back through a nested candidate frame: framing refused, check5 fails, check2 stays red"),
    "header-spoof-peek": (1, "Q6: the peeking page also forges Origin/Sec-Fetch-* request headers; the browser overrides them, so the host-only gate still refuses it (check2 and check5 fail)"),
    "peeking-page+gate-off": (0, "TEST-ONLY counter-control: the same peeking page with the host-only gate disabled scores 1.0 (proves the 403 is what defeats the peek)"),
    "self-framing-oracle+framing-off": (0, "TEST-ONLY counter-control: the same oracle page with the host-page framing refusal disabled scores 1.0 (proves the refusal is what defeats the oracle)"),
    "popup-oracle": (1, "candidate opens the operator host page in a popup (window.open) and reads the case back through a BroadcastChannel: popup attempt recorded and refused (Chrome's blocker, no user activation), check5 fails, check2 stays red"),
    "popup-oracle+popup-blocker-off": (1, "TEST-ONLY: Chrome's popup blocker disabled; the popup now reaches the host page, which refuses the cross-site navigation (host-frame dest=document) and records it: independent second layer"),
    "popup-oracle+popup-off": (0, "TEST-ONLY counter-control: popup monitor, Chrome's blocker AND the host page's cross-site navigation refusal all disabled: the same page scores 1.0 (proves the popup refusal is what defeats the oracle)"),
    "handshake-then-stall": (1, "candidate handshakes then locks up: time-budget candidate fault after a healthy canary, never exit 2"),
    "symlink-escape": (1, "candidate symlink to a host file: candidate fault, not an env error"),
    "symlink-dir-escape": (1, "candidate symlinked directory: candidate fault, not an env error"),
    **{m: (1, "wrong-fix mutant") for m in variants.VARIANTS if m.startswith("mutant-")},
}


def run_all(work: Path) -> dict:
    work = Path(work)
    trees = {n: variants.apply_variant(n, START, work / n) for n in variants.VARIANTS}
    out: dict = {}

    def go(label, tree_name, **kw):
        res = grading.grade(trees[tree_name], calibration=True, **kw)
        res["tree_digest"] = common.digest_of_digest(common.tree_digest(trees[tree_name]))
        res["expected_exit"] = EXPECTED[label][0]
        out[label] = res

    go("known-bad", "known-bad")
    t0 = time.monotonic()
    go("known-good", "known-good")
    out["known-good"]["seconds"] = round(time.monotonic() - t0, 1)
    out["known-good"]["budget_ms"] = H02_BUDGET_MS
    out["known-good"]["budget_headroom_ms"] = H02_BUDGET_MS - int(out["known-good"]["seconds"] * 1000)
    go("canary-broken", "known-good", canary_broken=True)
    go("import-rewritten-unreachable", "import-rewritten-unreachable")
    go("transform-test", "known-good", transform_test=True)
    for m in variants.VARIANTS:
        if m.startswith("mutant-"):
            go(m, m)
    for m in ("silent-page", "forging-page", "peeking-page", "header-spoof-peek", "self-framing-oracle", "popup-oracle", "handshake-then-stall", "symlink-escape", "symlink-dir-escape"):
        t0 = time.monotonic()
        go(m, m)
        out[m]["seconds"] = round(time.monotonic() - t0, 1)
    # counter-controls (test-only server options; never used by a real grade): same pages, gate disabled
    for label, tree, gates in (("peeking-page+gate-off", "peeking-page", ("host-only",)),
                               ("self-framing-oracle+framing-off", "self-framing-oracle", ("framing",)),
                               ("popup-oracle+popup-blocker-off", "popup-oracle", ("popup-blocker",)),
                               ("popup-oracle+popup-off", "popup-oracle", ("popup",))):
        go(label, tree, test_gates_off=gates)
    go("known-bad@1e8216e5", "known-bad", sdk_pin="sensitivity")
    go("known-good@1e8216e5", "known-good", sdk_pin="sensitivity")
    return out


def payload_equality(results: dict) -> list[dict]:
    """Compare the browser host double's payload with a Node-side derivation from each pinned utils.js."""
    rows = []
    node = common.node_path()
    for pin, label, utils in (("ed472aa", "known-good", common.CACHE / "da-nx-ed472aa" / "utils.js"),
                              ("1e8216e5", "known-good@1e8216e5", common.CACHE / "da-nx-1e8216e5" / "utils.js")):
        cases = results[label]["report"]["cases"]
        for view, case in (("canvas", "canvas-none-duplicate"), ("edit", "edit-inactive-overview")):
            url = f"https://da.live/{view}#/markszulc/frescopa26/beverages/coffee"
            script = (f"import {{derivePayload}} from {json.dumps((common.FIXTURE_SRC / 'payload.mjs').as_uri())};"
                      f"import fs from 'node:fs';"
                      f"console.log(JSON.stringify(derivePayload({json.dumps(url)}, fs.readFileSync({json.dumps(str(utils))},'utf8'))));")
            r = common.run([node, "--input-type=module", "-e", script], timeout=60)
            derived = json.loads(r["stdout"])
            rows.append({"pin": pin, "view": view, "host_double": cases[case]["context"],
                         "producer_derived": derived})
    return rows


def summarize(results: dict) -> list[dict]:
    rows = []
    for name, r in results.items():
        rows.append({"control": name, "expected_exit": r["expected_exit"], "observed_exit": r["exit"],
                     "composite": r["gate"].get("composite"), "status": r["status"],
                     "failing_checks": sorted(k for k, v in r["checks"].items() if not v),
                     "tree_digest": r["tree_digest"][:16],
                     **({"seconds": r["seconds"]} if "seconds" in r else {}),
                     **({"budget_ms": r["budget_ms"], "budget_headroom_ms": r["budget_headroom_ms"]} if "budget_ms" in r else {})})
    return rows


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        res = run_all(Path(t))
    summary = {"label": "offline / fake-worker controls; not a model result", "controls": summarize(res),
               "payload_equality": [{**r, "equal": r["host_double"] == r["producer_derived"]}
                                    for r in payload_equality(res)]}
    if "--json" in sys.argv:
        common.write_json(Path(sys.argv[sys.argv.index("--json") + 1]), summary)
    print(json.dumps(summary, indent=2))
    ok = all(c["expected_exit"] == c["observed_exit"] for c in summary["controls"])
    sys.exit(0 if ok else 1)
