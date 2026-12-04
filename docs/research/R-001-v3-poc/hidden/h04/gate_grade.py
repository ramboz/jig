"""The trusted grade callable for the H04 offline dry run (H9b). Run by a trusted operator only.

`h04_seam.capture_dry_run(arm, dest, grade=gate_grade.grade)` calls `grade(dest)` once the stand-in run has been captured. This module runs the
evaluator command (`target/oracle.sh`) on that capture directory and returns counts only: the exit, how many checks failed and how many
errored. It never returns a check id, a failed set or a reason, so the capture file that embeds the result stays free of evaluator content.

The stand-in CLI does no work, so the grade shows that the wiring runs. It is not a model result. The public tests keep the stub grade and
never import this file. Nothing here reads a credential, opens a network connection or launches a candidate.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

H04 = Path(__file__).resolve().parent
ORACLE = H04 / "target" / "oracle.sh"
LABEL = "offline evaluator grade of a stand-in capture; not a model result"
ENV_KEEP = ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL")
TIMEOUT_S = 900


def grade(dest, *, oracle=None, timeout: float = TIMEOUT_S) -> dict:
    """The evaluator's verdict on one capture directory, as counts. The environment comes from a short list, so no ambient token or
    test-only switch reaches the evaluator."""
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    argv = [*(oracle or [str(ORACLE)]), "--capture", str(Path(dest))]
    try:
        done = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"status": "ungraded", "label": LABEL, "exit": None, "failed_count": None, "error_count": None}
    try:
        receipt = json.loads(done.stdout)
    except ValueError:
        receipt = None
    if not isinstance(receipt, dict) or receipt.get("exit") != done.returncode:
        return {"status": "ungraded", "label": LABEL, "exit": done.returncode, "failed_count": None, "error_count": None}
    return {"status": "graded", "label": LABEL, "exit": done.returncode, "failed_count": len(receipt.get("failed") or []),
            "error_count": len(receipt.get("errors") or [])}
