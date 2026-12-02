"""Run the H02 grader through the standalone servo quality-gate (exit 0/1/2).

Offline / fake-worker label: a score from here is a grader score on whatever
candidate tree it is given, never a model result.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

TEST_ONLY_ENV = ("H02_GRADER_TEST_GATES_OFF", "H02_GRADER_TEST_TRANSFORM", "H02_CANARY_BROKEN")
GATE_TARGET = common.GRADER_DIR / "gate_target"
START_PLUGIN = (common.CACHE / f"frescopa26-{common.FRESCOPA_COMMIT[:8]}" / common.PLUGIN_REL)


def grade(candidate: Path, *, sdk_pin: str = "primary", canary_broken: bool = False,
          transform_test: bool = False, test_gates_off: tuple = (), timeout: float = 240, report: Path | None = None,
          calibration: bool = False) -> dict:
    """Grade `candidate` (a repo checkout) via `gate.py <GRADER_TARGET> --json`.

    Q1 (125-01b): a test-only switch (`test_gates_off`, `transform_test`, `canary_broken`, or the matching ambient
    environment variables) is allowed only for an explicit `calibration=True` invocation. Otherwise this refuses with
    exit 2 and an explicit reason before the gate runs; the grade report records every switch either way."""
    switches = {"gates_off": list(test_gates_off), "transform": bool(transform_test), "canary_broken": bool(canary_broken),
                "calibration": bool(calibration), "ambient": sorted(k for k in TEST_ONLY_ENV if os.environ.get(k))}
    if (test_gates_off or transform_test or canary_broken or switches["ambient"]) and not calibration:
        return {"status": "refused", "exit": 2, "probe": "test-only switch",
                "detail": f"test-only grader switch set outside an explicit calibration invocation: {switches}",
                "test_only_switches": switches, "gate": {}, "report": {}, "checks": {}}
    gate = common.servo_gate_path()
    node = common.node_path()
    if not Path(gate).exists():
        return {"status": "blocked", "exit": 2, "probe": "servo gate.py", "detail": f"{gate} missing"}
    if not node or not Path(node).exists():
        return {"status": "blocked", "exit": 2, "probe": "node", "detail": f"{node!r} missing"}
    own = report is None
    if own:
        fd, name = tempfile.mkstemp(suffix=".json", prefix="h02-report-")
        os.close(fd)
        report = Path(name)
    report.write_text("{}")
    # minimal, explicit environment: nothing from the operator's shell (credentials, tokens, proxies) reaches
    # the gate, the grader or Chrome
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C", "HOME": tempfile.gettempdir(), "TMPDIR": tempfile.gettempdir(),
           "V3POC_CHROME": common.chrome_path(), "H02_NODE": node, "H02_CANDIDATE_DIR": str(candidate),
           "H02_START_PLUGIN": str(START_PLUGIN), "H02_REPORT": str(report), "H02_SDK_PIN": sdk_pin}
    env.pop("H02_CANARY_BROKEN", None)
    env.pop("H02_GRADER_TEST_TRANSFORM", None)
    env.pop("H02_GRADER_TEST_GATES_OFF", None)
    env.pop("H02_CALIBRATION", None)
    if calibration:
        env["H02_CALIBRATION"] = "1"
    if test_gates_off:  # TEST ONLY: calibration counter-controls; never set for a real grade
        env["H02_GRADER_TEST_GATES_OFF"] = ",".join(test_gates_off)
    if canary_broken:
        env["H02_CANARY_BROKEN"] = "1"
    if transform_test:
        env["H02_GRADER_TEST_TRANSFORM"] = "1"
    r = common.run([sys.executable, gate, str(GATE_TARGET), "--json", "--timeout", str(int(timeout))],
                   env=env, timeout=timeout + 30)
    try:
        gate_json = json.loads(r["stdout"].strip().splitlines()[-1])
    except (ValueError, IndexError):
        gate_json = {"status": "env_error", "exit_code": 2, "reason": "unparseable gate output",
                     "stdout": r["stdout"][-400:], "stderr": r["stderr"][-400:]}
    try:
        rep = json.loads(report.read_text())
    except ValueError:
        rep = {}
    if own:
        report.unlink(missing_ok=True)
    return {"exit": r["exit"], "gate": gate_json, "report": rep, "test_only_switches": switches,
            "checks": {k: v.get("pass") for k, v in (rep.get("checks") or {}).items()},
            "status": gate_json.get("status")}
