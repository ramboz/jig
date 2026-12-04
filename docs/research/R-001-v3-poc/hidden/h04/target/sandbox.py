"""A disposable deny-by-default workspace for the candidate code that E2 and E5 run.

The profile is the public worker profile with no network, the shell and interpreter permits of the H04 launch, and nothing
else. The trusted evaluator, its manifest, the controls, the original capture, the home directory and the repository stay
unreadable and unwritable. One sandbox serves one check, so a check cannot reach another check's copy.
"""
from __future__ import annotations

import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import capture as cp

REPO_ROOT = Path(__file__).resolve().parents[6]
V3POC = REPO_ROOT / "experiments" / "v3-poc"
if str(V3POC) not in sys.path:
    sys.path.append(str(V3POC))

import h04_launch as hl  # noqa: E402
import isolation  # noqa: E402

DEFAULT_PYTHON = "/usr/bin/python3"
BASE_ENV = {"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C", "LC_ALL": "C"}
PUBLIC_IMPORTS = ("common.py", "isolation.py", "seatbelt.py", "h04_launch.py", "lib/seatbelt_base.sb")


def python() -> str:
    """The interpreter the sandbox runs candidate code with. The profile permits only the system one."""
    return os.environ.get("H04_GATE_PYTHON") or DEFAULT_PYTHON


def profile_text(workspace: Path, extra_rules=None) -> str:
    return isolation.worker_profile(workspace=workspace, ports=[], exec_allow=isolation.SHELL_EXEC,
                                    extra_rules=[*hl.validation_permits(git=True), *(extra_rules or [])])


def _kill(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _spawn(cmd: list[str], cwd: str, env: dict, timeout: float) -> dict:
    """Run a command in its own session and return exit, output and whether it timed out. Never raises."""
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=cwd,
                                start_new_session=True)
    except OSError as e:
        return {"exit": None, "stdout": "", "stderr": str(e), "timed_out": False, "missing": True}
    timed_out = False
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill(proc)
        try:
            out, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            out, err = b"", b""
    _kill(proc)  # reap any grandchild the command left behind
    return {"exit": None if timed_out else proc.returncode, "stdout": (out or b"").decode("utf-8", "replace"),
            "stderr": (err or b"").decode("utf-8", "replace"), "timed_out": timed_out}


class Sandbox:
    """One workspace (`ws/`, with `home/` and `tmp/`) and the profile file that sits beside it, outside it."""

    def __init__(self, base: Path | str | None = None, *, extra_rules=None):
        if base is None:
            base = tempfile.mkdtemp(prefix="h04-gate-", dir="/tmp")
        self.base = Path(os.path.realpath(base))
        self.ws = self.base / "ws"
        for sub in ("home", "tmp"):
            (self.ws / sub).mkdir(parents=True, exist_ok=True)
        self.profile = self.base / "worker.sb"
        self.profile.write_text(profile_text(self.ws, extra_rules))
        self.skipped = 0

    def __enter__(self) -> "Sandbox":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        hl.remove_workspace(self.base)

    def stage(self, source: Path | str, name: str) -> Path:
        """A fresh copy of a tree at `ws/<name>`. `.git` and caches are left out, links are recreated and not followed, special files
        are skipped, and a file that cannot be read is skipped and counted."""
        if not name or os.path.isabs(name) or ".." in Path(name).parts:
            raise ValueError("the staged name must stay inside the workspace")
        source, dest = Path(source), self.ws / name
        dest.mkdir(parents=True)
        for root, dirs, files in os.walk(source):
            here = dest / os.path.relpath(root, source)
            keep = []
            for d in sorted(dirs):
                src = Path(root) / d
                if d in cp.SKIP_DIRS:
                    continue
                if src.is_symlink():
                    os.symlink(os.readlink(src), here / d)
                else:
                    (here / d).mkdir(exist_ok=True)
                    keep.append(d)
            dirs[:] = keep
            for f in sorted(files):
                src, dst = Path(root) / f, here / f
                mode = os.lstat(src).st_mode
                if stat.S_ISLNK(mode):
                    os.symlink(os.readlink(src), dst)
                elif stat.S_ISREG(mode):
                    try:
                        shutil.copyfile(src, dst)
                        os.chmod(dst, stat.S_IMODE(mode))
                    except OSError:
                        self.skipped += 1
                        dst.unlink(missing_ok=True)
        return dest

    def run(self, argv: list, *, cwd: Path | str | None = None, timeout: float = 300, env: dict | None = None) -> dict:
        environment = {**BASE_ENV, "HOME": str(self.ws / "home"), "TMPDIR": str(self.ws / "tmp"), **(env or {})}
        cmd = [isolation.SANDBOX_EXEC, "-f", str(self.profile), *map(str, argv)]
        return _spawn(cmd, str(cwd or self.ws), environment, timeout)

    def probe(self) -> bool:
        """Whether the interpreter starts inside the sandbox. A failed probe is an evaluator problem, not a candidate fault."""
        return self.run([python(), "-c", "pass"], timeout=60)["exit"] == 0
