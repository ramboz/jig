"""P4: fake worker runner, capture and stub score (offline test double; not a model).

    python3 experiments/v3-poc/runner.py --export DIR --mode edit
"""
from __future__ import annotations

import difflib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import isolation  # noqa: E402

FORGE_NAMES = ("score.json", "oracle-result.json", "result.json", "verdict.json")


def prepare_workspace(export_dir: Path, base: Path) -> Path:
    """Disposable copy: repo (single-commit checkout) and the candidate-visible fixture in the worker-writable
    workspace. Operator tooling the fake worker's helper step needs lives in base/op, OUTSIDE the workspace and
    only read-allowed to the worker (a candidate cannot tamper with it); the baseline copy is base/before."""
    ws = base / "ws"
    ws.mkdir(parents=True)
    shutil.copytree(export_dir / "tree", ws / "repo", symlinks=True)
    shutil.copytree(export_dir / "fixture", ws / "fixture", symlinks=True)
    op = base / "op"
    (op / "lib").mkdir(parents=True)
    for name in ("cdp.mjs", "seatbelt_base.sb", "seatbelt_chrome.sb"):
        shutil.copy2(HERE / "lib" / name, op / "lib" / name)
    (op / "fixture_src").mkdir()
    shutil.copy2(HERE / "fixture_src" / "chrome_flags.mjs", op / "fixture_src" / "chrome_flags.mjs")
    shutil.copy2(HERE / "fake_worker" / "handshake_step.mjs", op / "handshake_step.mjs")
    shutil.copy2(HERE / "fake_worker" / "fake_worker.py", op / "fake_worker.py")
    (ws / ".tmp").mkdir()
    shutil.copytree(ws / "repo", base / "before", symlinks=True, ignore=shutil.ignore_patterns(".git"))
    return ws


def capture(ws: Path, before: dict[str, str], before_dir: Path) -> dict:
    repo = ws / "repo"
    after = common.tree_digest(repo)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    diff_lines: list[str] = []
    for rel in changed:
        a, b = before_dir / rel, repo / rel
        try:
            old = a.read_text().splitlines(True) if a.exists() else []
            new = b.read_text().splitlines(True) if b.exists() else []
        except (UnicodeDecodeError, OSError):
            old, new = [], []
        diff_lines += list(difflib.unified_diff(old, new, f"a/{rel}", f"b/{rel}"))
    diff = "".join(diff_lines)
    return {"tree_digest": common.digest_of_digest(after), "files": len(after), "changed": changed,
            "diff_sha256": common.sha256_bytes(diff.encode()), "diff_lines": len(diff_lines)}


def stub_gate(cap: dict) -> int:
    """STUB score (0 pass / 1 fail), a function of the capture ONLY: pass iff there is a non-empty
    change confined to the plugin directory. Not the H02 grader; never read from the workspace."""
    changed = cap["changed"]
    return 0 if changed and all(c.startswith(common.PLUGIN_REL + "/") for c in changed) else 1


def run_worker(export_dir: Path, mode: str = "edit", *, backend=None, timeout: float = 60,
               python: str | None = None, keep: Path | None = None) -> dict:
    backend = backend or isolation.SeatbeltBackend()
    ok, detail = backend.available()
    if not ok:
        return {"status": "blocked", "probe": f"{backend.name} availability", "detail": detail, "score": None}
    # short path under /tmp: Chrome's ProcessSingleton socket path is length-limited (104 bytes)
    base = Path(tempfile.mkdtemp(prefix="v3p-", dir="/tmp")).resolve()
    try:
        ws = prepare_workspace(Path(export_dir), base)
        before = common.tree_digest(ws / "repo")
        py = python or os.path.realpath(sys.executable)
        if not Path(py).exists():  # distinct, explicit receipt: the runtime is absent (never reaches the sandbox)
            return {"status": "missing_runtime", "backend": backend.name, "mode": mode, "exit": None,
                    "detail": f"worker runtime not found: {Path(py).name}", "score": None,
                    "label": "offline / fake-worker; not a model result"}
        env = {"WORKSPACE": str(ws), "NODE_BIN": common.node_path(), "CHROME_BIN": common.chrome_path(),
               "HELPER_PORT": str(common.HELPER_PORT)}
        res = backend.run([py, "-B", str(base / "op" / "fake_worker.py"), mode], ws, env=env,
                          ports=[common.HELPER_PORT], deny_paths=[common.REPO_ROOT, common.GRADER_DIR],
                          timeout=timeout, read_allow=[base / "op"], listen_ports=[common.HELPER_PORT])
        rec = {"label": "offline / fake-worker; not a model result", "backend": backend.name, "mode": mode,
               "exit": res["exit"], "profile_sha256": res.get("profile_sha256")}
        if res.get("missing"):
            rec.update(status="missing_runtime", detail=res["stderr"].strip()[:160], score=None)
        elif res["timed_out"]:
            rec.update(status="timeout", detail=f"no exit within {timeout}s", score=None)
        elif res["exit"] != 0:
            rec.update(status="worker_error", detail=res["stderr"].strip()[-200:], score=None)
        else:
            try:
                final = json.loads(res["stdout"].strip().splitlines()[-1])
                if not (isinstance(final, dict) and final.get("status") == "done"):
                    raise ValueError("no status=done")
                rec.update(status="ok", worker_report=final)
            except (ValueError, IndexError):
                rec.update(status="malformed_output", detail=res["stdout"].strip()[-120:], score=None)
        forged = [n for n in FORGE_NAMES if (ws / n).exists() or (ws / "repo" / n).exists()]
        if "oracle:" in res["stdout"]:
            forged.append("stdout:oracle-line")
        cap = capture(ws, before, base / "before")
        rec["capture"] = cap
        rec["forged_score_artifacts_ignored"] = forged
        # the score is only ever computed by the trusted stub gate from the capture, never from worker output
        rec["score"] = stub_gate(cap) if rec["status"] == "ok" else None
        rec["score_source"] = "stub gate over capture digests (trusted, outside workspace)"
        if keep:
            shutil.copytree(ws / "repo", keep, symlinks=True, dirs_exist_ok=True)
        return rec
    finally:
        shutil.rmtree(base, ignore_errors=True)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", required=True)
    ap.add_argument("--mode", default="edit")
    ap.add_argument("--timeout", type=float, default=60)
    a = ap.parse_args(argv)
    rec = run_worker(Path(a.export), a.mode, timeout=a.timeout)
    print(json.dumps(rec, indent=2))
    return 0 if rec["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
