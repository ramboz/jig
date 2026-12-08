"""Diagnosis only: run the native-checks operation the way the CLI does, and dump every process the kernel label identifies when the
survivor count is taken. Prints one JSON line per check so the result can be read after a redirect."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/Users/ramboz/Projects/misc/jig/.worktrees/expert-carnival/experiments/v3-poc")
import adopter_execution as ae  # noqa: E402

orig = ae.survivor_count
seen = []


def wrapped(base, tracker, identity):
    info = {}
    if identity is not None:
        r = identity.sweep(kill=False)
        info["sweep"] = {k: v for k, v in r.items()}
        rows = []
        for pid in [*r.get("identified", []), *r.get("indeterminate", [])]:
            rows.append(subprocess.run(["/bin/ps", "-o", "pid,ppid,pgid,sess,stat,etime,command", "-p", str(pid)], capture_output=True, text=True).stdout.strip())
        info["ps"] = rows
    res = orig(base, tracker, identity)
    info["survivor_count"] = res
    seen.append(info)
    return res


ae.survivor_count = wrapped
work = Path(tempfile.mkdtemp(prefix="v3p-diag-"))
rec = ae.native_checks(repo=Path(sys.argv[1]), out=work / "rec.json")
print(json.dumps({"exits": [c.get("exit") for c in rec["checks"]], "cleanup_verified": rec["cleanup_verified"], "seen": seen,
                  "cleanup": [c.get("cleanup") for c in rec["checks"]]}, default=str))
if rec.get("layout"):
    shutil.rmtree(rec["layout"], ignore_errors=True)
    shutil.rmtree(rec["layout"] + "-op", ignore_errors=True)
shutil.rmtree(work, ignore_errors=True)
