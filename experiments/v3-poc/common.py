"""Shared paths and helpers for the v3-poc offline H02 harness (spec 125-01a).

Stdlib only. Everything here is offline / fake-worker tooling; nothing calls a
model or a real DA service.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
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
        # os.walk lists symlinks-to-directories under dirnames (and does not follow them): record them too
        for d in dirnames:
            if (Path(dirpath) / d).is_symlink():
                out[(Path(dirpath) / d).relative_to(root).as_posix()] = "symlink:" + os.readlink(Path(dirpath) / d)
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs and not (Path(dirpath) / d).is_symlink())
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


def _killpg(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)  # the child leads its own session/group (start_new_session)
    except (ProcessLookupError, PermissionError):
        pass


def run(cmd: list[str], *, timeout: float = 60, env: dict | None = None, cwd: str | None = None,
        input_: str | None = None) -> dict:
    """Run a command, never raising; returns exit/stdout/stderr/timed_out.

    The child runs in its own session; on timeout the whole process group is killed, so grandchildren
    (a fixture server, a grader's Chrome) cannot outlive the call and squat a fixed port."""
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if input_ is not None else subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=cwd,
                                start_new_session=True)
    except (FileNotFoundError, OSError) as e:
        return {"exit": None, "stdout": "", "stderr": str(e), "timed_out": False, "missing": True}
    try:
        out, err = proc.communicate(input=input_, timeout=timeout)
        _killpg(proc)  # reap any grandchild the command left behind
        return {"exit": proc.returncode, "stdout": out, "stderr": err, "timed_out": False}
    except subprocess.TimeoutExpired:
        _killpg(proc)
        try:
            out, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            out, err = "", ""
        return {"exit": None, "stdout": out or "", "stderr": err or "", "timed_out": True}


_TMP_RX = re.compile(r"(?:/private)?/var/folders/[^/\s\"']+/[^/\s\"']+/[A-Za-z]/")


_TMP_BARE_RX = re.compile(r"(?:/private)?/var/folders/[^/\s\"']+/[^/\s\"']+/[A-Za-z](?![\w/])")


_TMP_PARENT_RX = re.compile(r"(?:/private)?/var/folders/[^/\s\"']+(?:/[^/\s\"']+)?(?![\w/])")


def sanitize_text(text: str) -> str:
    """Remove operator-specific absolute paths from receipt text (home, per-user temp dirs). Apply to the FULL
    string before any truncation, so a truncated receipt can never keep a path prefix."""
    home = str(Path.home())
    for a, b in ((str(Path(home).resolve()), "~"), (home, "~")):
        text = text.replace(a, b)
    text = _TMP_RX.sub("<tmp>/", text)
    text = _TMP_BARE_RX.sub("<tmp>", text)  # the per-user temp dir itself (no trailing slash)
    text = _TMP_PARENT_RX.sub("<tmp-parent>", text)  # its machine-specific ancestors (/var/folders/xx[/yyyy])
    text = text.replace("/private/tmp/", "/tmp/")
    for t in {os.path.realpath(tempfile.gettempdir()) + "/", tempfile.gettempdir() + "/"}:
        text = text.replace(t, "<tmp>/")
    return text


def sanitize(text: str, limit: int | None = None) -> str:
    text = sanitize_text(text)
    return text[:limit] if limit else text


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
