"""Shared paths and helpers for the v3-poc offline H02 harness (spec 125-01a).

Stdlib only. Everything here is offline / fake-worker tooling; nothing calls a
model or a real DA service.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
CACHE = HERE / ".cache"
FIXTURE_SRC = HERE / "fixture_src"
GRADER_DIR = HERE / "grader"
EVIDENCE = REPO_ROOT / "docs" / "specs" / "125-v3-poc" / "evidence"

FRESCOPA_COMMIT = "d87cb280d0653966d699a8ce5dcda38966daac7c"
DANX_PIN = "ed472aa00a9c957271db120cb7b156f07120901c"
DANX_SENSITIVITY_PIN = "1e8216e5d4915064dbe22c1201bb666d1886a298"
DALIVE_PIN = "117dd433b7d066a558a30e6d802a58f107773358"
HISTORICAL_FIX = "78add1fe5b0ad2af9d15809ff7009fd719be1946"

PLUGIN_REL = "tools/plugins/experimentation"
PLUGIN_FILES = ("index.html", "index.js", "da-adapter.js")

# The Seatbelt grader/worker port (fixed; Seatbelt filters only by localhost:<port>).
GRADER_PORT = 18810
HELPER_PORT = 18811  # the candidate-visible fixture helper's disclosed default
PROXY_PORT = 18812   # stub credential-injecting proxy (P3 C3-shaped probe)
CLI_PROXY_PORT = 18899

COAUTHOR = "Co-authored-by: Copilot App <223556219+Copilot@users.noreply.github.com>"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_digest(root: Path, skip_dirs: tuple[str, ...] = (".git",)) -> dict[str, str]:
    """Map relative posix path -> sha256 for every regular file (symlinks recorded by target)."""
    out: dict[str, str] = {}
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                out[rel] = "symlink:" + os.readlink(p)
            else:
                out[rel] = sha256_file(p)
    return out


def digest_of_digest(d: dict[str, str]) -> str:
    return sha256_bytes(json.dumps(d, sort_keys=True).encode())


def node_path() -> str:
    """The selected node runtime (pinned by env override, else the nvm v22 install, else PATH)."""
    env = os.environ.get("V3POC_NODE")
    if env:
        return env
    nvm = Path.home() / ".nvm" / "versions" / "node" / "v22.23.5" / "bin" / "node"
    if nvm.exists():
        return str(nvm)
    found = shutil.which("node")
    return found or ""


def chrome_path() -> str:
    env = os.environ.get("V3POC_CHROME")
    if env:
        return env
    return "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def copilot_cli_path() -> str:
    env = os.environ.get("V3POC_COPILOT_CLI")
    if env:
        return env
    return str(Path.home() / "Library/Caches/copilot-sdk/cli/1.0.115-7/copilot")


def servo_gate_path() -> str:
    env = os.environ.get("V3POC_SERVO_GATE")
    if env:
        return env
    return str(
        Path.home()
        / ".copilot/installed-plugins/servo/servo/.github/skills/quality-gate/gate.py"
    )


def run(cmd: list[str], *, timeout: float = 60, env: dict | None = None, cwd: str | None = None,
        input_: str | None = None) -> dict:
    """Run a command, never raising; returns exit/stdout/stderr/timed_out."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env,
                           cwd=cwd, input=input_)
        return {"exit": p.returncode, "stdout": p.stdout, "stderr": p.stderr, "timed_out": False}
    except subprocess.TimeoutExpired as e:
        return {"exit": None, "stdout": (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""),
                "stderr": "", "timed_out": True}
    except FileNotFoundError as e:
        return {"exit": None, "stdout": "", "stderr": str(e), "timed_out": False, "missing": True}
    except OSError as e:
        return {"exit": None, "stdout": "", "stderr": str(e), "timed_out": False, "missing": True}


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
