"""Diagnosis only (retained so the batch is reproducible): run `diag_native_cli.py` on a passing fixture repeatedly, first with the host
idle and then with CPU burners running, and print each run's raw JSON line with its index. The burners are plain `while True: pass` loops
started and stopped here by pid. Usage: python3 -B diag_native_cli_batch.py <fixture repo> <idle runs> <loaded runs> <burners>."""
import json
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
repo, idle, loaded, burners = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])


def batch(label: str, n: int) -> tuple[int, int]:
    clean = bad = 0
    for i in range(1, n + 1):
        t0 = time.time()
        r = subprocess.run([sys.executable, "-B", str(HERE / "diag_native_cli.py"), repo], capture_output=True, text=True, timeout=300)
        line = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        try:
            data = json.loads(line)
            ok = data["cleanup_verified"] is True and data["exits"] == [0, 0]
        except (ValueError, KeyError):
            ok = False
        clean += ok
        bad += not ok
        print(f"[{label} {i}/{n}] rc={r.returncode} elapsed={time.time() - t0:.1f}s clean={ok}")
        print(line if line else "NO-JSON stderr=" + r.stderr[-400:])
    return clean, bad


print("host idle")
c1, b1 = batch("idle", idle)
procs = [subprocess.Popen([sys.executable, "-B", "-c", "while True: pass"]) for _ in range(burners)]
try:
    print(f"{burners} cpu burners running")
    c2, b2 = batch("loaded", loaded)
finally:
    for p in procs:
        p.send_signal(signal.SIGKILL)
    for p in procs:
        p.wait()
print(f"SUMMARY idle clean={c1} not-clean={b1}; loaded clean={c2} not-clean={b2}")
