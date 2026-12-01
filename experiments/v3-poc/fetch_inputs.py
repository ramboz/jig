#!/usr/bin/env python3
"""Populate the git-ignored cache with the pinned public inputs (spec 125-01a).

Small da-nx / da-live files are fetched read-only from raw.githubusercontent.com
by SHA. The frescopa26 starting tree is exported with ``git archive`` from a local
clone given via ``--op DIR`` (or $V3POC_OP_CACHE; the clone holds
``frescopa26/``); this script does not clone. ``--op`` may also supply the other
files so no network is needed.

    python3 experiments/v3-poc/fetch_inputs.py [--op DIR]
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CACHE, DALIVE_PIN, DANX_PIN, DANX_SENSITIVITY_PIN, FRESCOPA_COMMIT,  # noqa: E402
                    sha256_bytes, sha256_file)

RAW = "https://raw.githubusercontent.com"

# cache subdir -> (repo, sha, {cache name: repo path})
PUBLIC = {
    f"da-nx-{DANX_PIN[:7]}": ("adobe/da-nx", DANX_PIN,
                              {"sdk.js": "nx/utils/sdk.js", "utils.js": "nx/utils/utils.js"}),
    f"da-nx-{DANX_SENSITIVITY_PIN[:8]}": ("adobe/da-nx", DANX_SENSITIVITY_PIN,
                                          {"sdk.js": "nx/utils/sdk.js", "utils.js": "nx/utils/utils.js"}),
    f"da-live-{DALIVE_PIN[:8]}": ("adobe/da-live", DALIVE_PIN, {
        "iframe-protocol.js": "blocks/canvas/ew-panel-extensions/iframe-protocol.js",
        "ew-panel-extensions.js": "blocks/canvas/ew-panel-extensions/ew-panel-extensions.js",
        "branch.js": "blocks/canvas/utils/branch.js",
    }),
}
# Known sha256 of the da-nx utils.js at the primary pin (plan.md "Producer-derived view").
UTILS_SHA256 = "4bf0a4908f375850818429fb17212223ce9b533405b20774ceb1f3a0a1adb876"


def _op_file(op: Path, sub: str, name: str) -> Path | None:
    """Where an operator cache keeps a public file (layout from the coordinator's cache)."""
    candidates = {
        ("da-nx-" + DANX_PIN[:7], "sdk.js"): op / "da-nx/sdk.js",
        ("da-nx-" + DANX_PIN[:7], "utils.js"): op / "da-nx/utils.js",
        ("da-nx-" + DANX_SENSITIVITY_PIN[:8], "utils.js"): op / "da-nx/utils-1e8216e5.js",
        ("da-live-" + DALIVE_PIN[:8], "iframe-protocol.js"): op / "da-live/blocks/canvas/ew-panel-extensions/iframe-protocol.js",
        ("da-live-" + DALIVE_PIN[:8], "ew-panel-extensions.js"): op / "da-live/blocks/canvas/ew-panel-extensions/ew-panel-extensions.js",
        ("da-live-" + DALIVE_PIN[:8], "branch.js"): op / "da-live/blocks/canvas/utils/branch.js",
    }
    p = candidates.get((sub, name))
    return p if p and p.exists() else None


def fetch_public(op: Path | None) -> dict:
    manifest = {}
    for sub, (repo, sha, files) in PUBLIC.items():
        d = CACHE / sub
        d.mkdir(parents=True, exist_ok=True)
        for name, rel in files.items():
            dest = d / name
            if not dest.exists():
                src = _op_file(op, sub, name) if op else None
                if src:
                    dest.write_bytes(src.read_bytes())
                else:
                    with urllib.request.urlopen(f"{RAW}/{repo}/{sha}/{rel}", timeout=30) as r:  # noqa: S310
                        dest.write_bytes(r.read())
            manifest[f"{sub}/{name}"] = {"sha256": sha256_file(dest), "source": f"{repo}@{sha}:{rel}"}
    got = manifest[f"da-nx-{DANX_PIN[:7]}/utils.js"]["sha256"]
    if got != UTILS_SHA256:
        raise SystemExit(f"da-nx utils.js sha256 mismatch: {got}")
    return manifest


def export_frescopa(op: Path | None) -> dict:
    dest = CACHE / f"frescopa26-{FRESCOPA_COMMIT[:8]}"
    marker = dest / ".exported-from"
    if marker.exists() and marker.read_text().strip() == FRESCOPA_COMMIT:
        return {"path": dest.name, "commit": FRESCOPA_COMMIT}
    if not op or not (op / "frescopa26").exists():
        raise SystemExit("frescopa26 clone not found: pass --op DIR (holding frescopa26/) or set V3POC_OP_CACHE")
    repo = op / "frescopa26"
    head = subprocess.run(["git", "-C", str(repo), "cat-file", "-t", FRESCOPA_COMMIT],
                          capture_output=True, text=True)
    if head.stdout.strip() != "commit":
        raise SystemExit(f"{FRESCOPA_COMMIT} not present in {repo}")
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", FRESCOPA_COMMIT],
                          capture_output=True, check=True).stdout
    if dest.exists():
        import shutil
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        tf.extractall(dest, filter="data")
    marker.write_text(FRESCOPA_COMMIT + "\n")
    return {"path": dest.name, "commit": FRESCOPA_COMMIT}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--op", default=os.environ.get("V3POC_OP_CACHE"))
    args = ap.parse_args(argv)
    op = Path(args.op) if args.op else None
    CACHE.mkdir(parents=True, exist_ok=True)
    out = {"public": fetch_public(op), "frescopa26": export_frescopa(op)}
    (CACHE / "MANIFEST.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"cached": len(out["public"]), "frescopa26": out["frescopa26"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
