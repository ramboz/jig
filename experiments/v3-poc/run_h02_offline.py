"""P7: one durable command for the whole offline H02 path (125-01a). Offline / fake-worker; not a model result.

    python3 experiments/v3-poc/run_h02_offline.py [--evidence DIR] [--skip-calibration] [--skip-container]

Steps: preflight -> H02 export + leak check -> isolation probe suites (+Chrome probe) -> sandboxed fake worker
-> capture -> real H02 grade through the standalone servo quality-gate (gate.py <target> --json)
-> calibration controls (P6). Receipts are written (sanitised) under the evidence directory.
Exit 0 = the pipeline ran and every receipt exists/passed its own check; the H02 score is in grade.json.
Exit 2 = a step was blocked or failed (environment/pipeline problem).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calibrate  # noqa: E402
import common  # noqa: E402
import export_h02  # noqa: E402
import grading  # noqa: E402
import isolation  # noqa: E402
import preflight  # noqa: E402
import runner  # noqa: E402

LABEL = "offline / fake-worker; not a model result"


def sanitize(obj):
    return common.sanitize_text(json.dumps(obj, indent=2, sort_keys=True)) + "\n"


def write(evidence: Path, name: str, obj) -> None:
    (evidence / name).write_text(sanitize(obj))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evidence", default=str(common.EVIDENCE))
    ap.add_argument("--skip-calibration", action="store_true")
    ap.add_argument("--skip-minimality", action="store_true", help="skip the Chrome profile drop-one proof (~1 min)")
    ap.add_argument("--skip-container", action="store_true", help="skip the Docker suite (still receipts it as skipped)")
    a = ap.parse_args(argv)
    evidence = Path(a.evidence)
    evidence.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    work = Path(tempfile.mkdtemp(prefix="v3p-e2e-", dir="/tmp")).resolve()
    try:
        # 1. preflight (P1)
        pre = preflight.run_preflight()
        write(evidence, "preflight.json", pre)
        if pre["status"] != "ready":
            problems.append(f"preflight blocked: {pre['blocked_probes']}")

        # 2. export + leak check (P2)
        exp = export_h02.export(work / "export")
        leaks = export_h02.leak_check(work / "export")
        write(evidence, "export.json", {"label": LABEL, "head": exp["head"], "metadata": exp["metadata"],
                                        "leaks": leaks, "leak_check": "fixture+tree scanned; tree byte-identical to pinned archive"})
        if leaks:
            problems.append(f"leak check: {leaks[:3]}")

        # 3. isolation suites (P3)
        suites = [isolation.run_suite(isolation.SeatbeltBackend()), isolation.run_suite(isolation.ExecPermittedBackend())]
        permissive = isolation.permissive_control()
        suites.append({"backend": "container", "status": "skipped", "detail": "--skip-container"} if a.skip_container
                      else isolation.run_suite(isolation.ContainerBackend()))
        chrome = isolation.chrome_probe()
        write(evidence, "isolation.json", {"label": LABEL, "profiles": "deny-default (owner decision A)", "suites": suites,
                                           "permissive_control": permissive, "chrome": chrome})
        if permissive.get("status") not in ("pass", "blocked"):
            problems.append(f"permissive control did not show the probes ALLOWED: {permissive.get('not_allowed')}")
        if not a.skip_minimality:
            import isolation_minimality
            mini = isolation_minimality.run()
            write(evidence, "isolation-minimality.json", mini)
            if mini.get("status") != "pass":
                problems.append("chrome profile minimality proof failed")
        for s in suites:
            if s["status"] not in ("pass", "skipped"):
                problems.append(f"isolation {s['backend']}: {s['status']} {s.get('failures') or s.get('detail', '')}")
        if chrome.get("status") != "pass":
            problems.append(f"chrome probe: {chrome}")

        # 4. fake worker in the candidate profile (P4)
        out_repo = work / "candidate-out"
        w = runner.run_worker(work / "export", "edit", keep=out_repo)
        w["score_stub_gate"] = w.pop("score", None)
        write(evidence, "worker.json", w)
        if w["status"] != "ok":
            problems.append(f"fake worker: {w['status']} {w.get('detail', '')}")

        # 4b. every other P4 mode, durable receipts (helper handshake under the deny-default worker profile,
        # malformed output, timeout, missing runtime, forged score artifacts). No score comes from the worker.
        modes = {}
        for name, kw in (("helper-handshake", {"mode": "helper", "timeout": 120}),
                         ("malformed", {"mode": "malformed"}), ("timeout", {"mode": "hang", "timeout": 4}),
                         ("missing-runtime", {"mode": "edit", "python": "/nonexistent/python3"}),
                         ("forged-score", {"mode": "forge"})):
            r = runner.run_worker(work / "export", **kw)
            r["score_stub_gate"] = r.pop("score", None)
            modes[name] = r
        write(evidence, "worker-modes.json", {"label": LABEL, "modes": modes})
        want = {"helper-handshake": "ok", "malformed": "malformed_output", "timeout": "timeout",
                "missing-runtime": "missing_runtime", "forged-score": "ok"}
        for name, st in want.items():
            if modes[name]["status"] != st:
                problems.append(f"worker mode {name}: status {modes[name]['status']} != {st}")
        if not (modes["helper-handshake"].get("worker_report") or {}).get("step", {}).get("handshake"):
            problems.append("helper-handshake mode: no host handshake under the worker profile")

        # 5. real H02 grade through servo gate (P5)
        grade = {"label": LABEL}
        if w["status"] == "ok":
            g = grading.grade(out_repo)
            after = common.digest_of_digest(common.tree_digest(out_repo))
            rep = g["report"]
            grade.update({
                "gate_command": ["python3", "<servo>/quality-gate/gate.py", "grader/gate_target", "--json"],
                "gate": g["gate"], "gate_exit": g["exit"], "checks": g["checks"],
                "failing_checks": sorted(k for k, v in g["checks"].items() if not v),
                "graded_tree_digest": after,
                "candidate_unchanged_by_grader": (rep.get("integrity") or {}).get("candidate_unchanged") is True,
                "sdk": rep.get("sdk"), "canary_handshake": (rep.get("canary") or {}).get("handshake"),
                "check_detail": {k: v.get("what") for k, v in (rep.get("checks") or {}).items()},
                "note": "gate exit 0 pass / 1 below threshold / 2 environment error; this is a grader score on fake-worker output",
            })
            if g["exit"] not in (0, 1):  # 2 = environment error; None = gate timeout/crash; anything else is unknown
                problems.append(f"grader exit {g['exit']} is not a score (0/1): {g['gate'].get('status')} {g['gate'].get('reason', '')}")
        write(evidence, "grade.json", grade)

        # 6. calibration controls (P6)
        calib = None
        if not a.skip_calibration:
            res = calibrate.run_all(work / "calibration")
            calib = {"label": LABEL, "controls": calibrate.summarize(res),
                     "payload_equality": [{**r, "equal": r["host_double"] == r["producer_derived"]}
                                          for r in calibrate.payload_equality(res)]}
            write(evidence, "calibration.json", calib)
            bad = [c for c in calib["controls"] if c["expected_exit"] != c["observed_exit"]]
            if len(calib["controls"]) != len(calibrate.EXPECTED):
                problems.append("calibration did not run every control")
            if bad or not all(p["equal"] for p in calib["payload_equality"]):
                problems.append(f"calibration mismatch: {[c['control'] for c in bad]}")
        summary = {"label": LABEL, "model_call_made": False, "problems": problems,
                   "h02_grade_of_fake_worker": {"gate_exit": grade.get("gate_exit"), "composite": (grade.get("gate") or {}).get("composite"),
                                                "failing_checks": grade.get("failing_checks")},
                   "stub_gate_score": w["score_stub_gate"], "calibration_run": calib is not None, "profiles": "deny-default (worker + Chrome)",
                   "receipts": sorted(p.name for p in evidence.glob("*.json"))}
        write(evidence, "summary.json", summary)
        print(json.dumps(summary, indent=2))
        return 2 if problems else 0  # nonzero on ANY problem (blocked step, unexpected exit, mismatch)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
