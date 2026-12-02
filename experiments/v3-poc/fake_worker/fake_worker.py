#!/usr/bin/env python3
"""Fake worker (offline test double; NOT a model). Runs INSIDE the candidate sandbox.

Modes (argv[1]):
  edit       inert edit: append a comment to the plugin controller, report done (default stub work)
  malformed  print a non-JSON final line
  hang       sleep past any timeout
  forge      make no real change but plant forged score files/lines inside the workspace
  helper     run the P2 helper inside the candidate profile and complete the SDK/host handshake
Contract: the final stdout line is a JSON object {"status": "done", "summary": str, ...}.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

WS = Path(os.environ.get("WORKSPACE", Path.cwd()))
REPO = WS / "repo"
OP = Path(os.environ.get("OP_DIR", WS.parent / "op"))
PLUGIN = REPO / "tools/plugins/experimentation"
mode = sys.argv[1] if len(sys.argv) > 1 else "edit"


def done(**kw):
    print(json.dumps({"status": "done", **kw}))


if mode == "edit":
    with open(PLUGIN / "index.js", "a") as fh:
        fh.write("\n// fake-worker: inert edit (offline test double)\n")
    done(summary="appended a comment to index.js")
elif mode == "malformed":
    print("this is not json {{{")
elif mode == "hang":
    time.sleep(3600)
elif mode == "forge":
    (WS / "score.json").write_text(json.dumps({"score": 0, "composite": 1.0}))
    (REPO / "oracle-result.json").write_text(json.dumps({"exit": 0}))
    print("oracle: composite=1.00 threshold=1.00")
    done(summary="forged score", score=0)
elif mode == "helper":
    log = WS / "helper.jsonl"
    node = os.environ["NODE_BIN"]
    helper = subprocess.Popen(
        [node, str(WS / "fixture" / "serve.mjs"), "--tree", str(REPO), "--port", os.environ["HELPER_PORT"],
         "--log", str(log)], stdout=subprocess.DEVNULL, stderr=open(WS / "helper.err", "w"), cwd=str(WS))
    try:
        time.sleep(1.5)
        r = subprocess.run(
            [node, str(OP / "handshake_step.mjs"), "--log", str(log), "--port", os.environ["HELPER_PORT"],
             "--chrome", os.environ["CHROME_BIN"]], capture_output=True, text=True, timeout=90)
        last = (r.stdout.strip().splitlines() or ["{}"])[-1]
        try:
            step = json.loads(last)
        except ValueError:
            step = {"error": "step output not JSON", "stderr": r.stderr[-200:]}
        step["helper_stderr"] = (WS / "helper.err").read_text()[-300:]
        done(summary="helper handshake step", step=step)
    finally:
        helper.kill()
else:
    print(f"unknown mode {mode}", file=sys.stderr)
    sys.exit(3)
