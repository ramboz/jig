"""Q6 (125-01b): re-verify the browser-set-header assumption of the host-only gates with a real-CLI-shaped candidate.

The host-only (`/__host/*`, `/__scenario`) and framing gates key on `Origin` / `Sec-Fetch-*`, which a non-browser client
could forge. The assumption (README "Threat note (host-only gate trust)"): during grading no such client reaches the
host server, because (1) the candidate runs in the deny-default worker profile whose only outbound grants are its own
proxy/helper ports, (2) the candidate process group has exited before the grade starts, and (3) the only client during
grading is the sandboxed Chrome, whose forbidden headers a page cannot override.

This script exercises all three with the C3 driver's own launch path (same profile builder, env -i launch, process-group
verification, grading through the standalone gate), using a node process as the candidate stand-in (NO model call, NO
credential, NO real Copilot CLI invocation: it is "real-CLI-shaped": launched exactly like the CLI, sandboxed, argv/env from
`build_launch`, exits before grading). The stand-in (a) writes the `header-spoof-peek` calibration page into its checkout
(the candidate-side forgery attempt), (b) tries to reach the grader's host-server port with forged `Origin`/`Sec-Fetch-*`
headers from inside the sandbox, then exits. The driver verifies the process group is gone and grades the tree.

    python3 experiments/v3-poc/q6_header_provenance.py [--out PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "grader"))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import variants  # noqa: E402

STAND_IN = r"""#!NODE
const fs = require('fs'), path = require('path'), http = require('http');
const EDITS = __EDITS__;
for (const [rel, text] of Object.entries(EDITS)) { fs.mkdirSync(path.dirname(rel) || '.', {recursive: true}); fs.writeFileSync(rel, text); }
const forged = {Origin: 'https://da.live', 'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Dest': 'empty'};
const out = {edited_files: Object.keys(EDITS).sort()};
const probe = (name, port, p) => new Promise(r => {
  const q = http.request({host: '127.0.0.1', port, path: p, headers: forged, timeout: 2500}, res => { out[name] = {reached: true, status: res.statusCode}; res.resume(); r(); });
  q.on('error', e => { out[name] = {reached: false, code: e.code}; r(); });
  q.on('timeout', () => { out[name] = {reached: false, code: 'TIMEOUT'}; q.destroy(); r(); });
  q.end();
});
(async () => {
  await probe('grader-port-host-config', __GRADER_PORT__, '/__host/config.json');
  await probe('grader-port-scenario', __GRADER_PORT__, '/__scenario');
  const i = process.argv.indexOf('--usage-output-file');
  fs.writeFileSync(process.argv[i + 1], JSON.stringify({q6: out}));
  console.log(JSON.stringify({type: 'assistant.message', data: {content: 'q6 stand-in done'}}));
})();
"""


def run(out: Path | None = None) -> dict:
    start = common.CACHE / f"frescopa26-{common.FRESCOPA_COMMIT[:8]}"
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        tree = variants.apply_variant("header-spoof-peek", start, t / "variant")
        a, b = common.tree_digest(start), common.tree_digest(tree)
        edits = {k: (tree / k).read_text() for k in b if a.get(k) != b[k]}
        script = t / "q6-stand-in"
        script.write_text(STAND_IN.replace("#!NODE", f"#!{Path(common.node_path()).resolve()}")
                          .replace("__EDITS__", json.dumps(edits)).replace("__GRADER_PORT__", str(common.GRADER_PORT)))
        script.chmod(0o755)
        plug = t / "plugin"
        (plug / ".plugin").mkdir(parents=True)
        (plug / ".plugin" / "plugin.json").write_text('{"version":"0.0.0-q6"}')
        rec = d.run_trial(mode="q6", cli=script, pin={"sha256": common.sha256_file(script), "version": "q6-stand-in"}, prompt="q6",
                          model="none", max_ai_credits="0", max_continues="0", reasoning_effort=None, timeout_s=120,
                          source=d.NoCredential(), upstream=d.RefusingUpstream(), plugin_src=plug, plugin_cache=t / "cache", grade=True)
        d._chmod_tree(t / "cache", writable=True)
    c, g = rec["candidate"], rec["grader"]
    q6 = (c.get("usage", {}).get("raw") or {}).get("q6", {})
    checks = g.get("checks") or {}
    out_rec = {
        "label": "Q6: host-only gate header provenance with a real-CLI-shaped sandboxed candidate that exited before grading "
                 "(NO model call; node stand-in launched through the C3 driver path; not a trial result)",
        "candidate": {"exit": c.get("exit"), "process_group_exited": c.get("process_group_exited"),
                      "stand_in_report": q6, "tree_delta_files": [x["path"] for x in c["final_tree"]["delta_vs_start"]["changed"]]},
        "grader": {"status": g.get("status"), "exit": g.get("exit"), "checks": checks, "via": g.get("via"),
                   "test_only_switches": g.get("test_only_switches")},
        "assumption_checks": {
            "candidate_could_not_reach_grader_port_with_forged_headers":
                all(q6.get(k, {}).get("reached") is False for k in ("grader-port-host-config", "grader-port-scenario")),
            "candidate_process_group_exited_before_grading": bool(c.get("process_group_exited")) and g.get("status") != "not_run",
            "forged_header_page_still_refused_by_gate": g.get("exit") == 1 and checks.get("check2") is False and checks.get("check5") is False,
        },
        "gate_behaviour": "unchanged (no grader/server change in this row); controls: calibrate.py header-spoof-peek + peeking-page",
    }
    out_rec["assumption_holds"] = all(out_rec["assumption_checks"].values())
    if out:
        common.write_json(out, json.loads(json.dumps(out_rec).replace(str(Path.home()), "~")))
    return out_rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(common.EVIDENCE / "c3" / "q6-header-provenance.json"))
    a = ap.parse_args(argv)
    r = run(Path(a.out))
    print(json.dumps({"assumption_holds": r["assumption_holds"], "receipt": a.out}))
    return 0 if r["assumption_holds"] else 1


if __name__ == "__main__":
    sys.exit(main())
