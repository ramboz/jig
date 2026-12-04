"""Boundary probes for the evaluator sandbox.

Trusted, and kept out of `target/` so that the evaluator hash does not move when a probe changes. The probes run against decoy
files that this module creates, plus read-only probes (read one byte, stat, list) against real trusted paths that the caller
names. A probe reports only a label and a boolean; no file content leaves the sandbox. Every denial is checked against the
unsandboxed side: the denied target exists, it is unchanged afterwards, no listener saw traffic, and no marker came back.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import shlex
import shutil
import socket
import tempfile
from pathlib import Path

import sandbox

PROPERTIES = ("files", "shell", "symlink", "git", "host", "positive", "integrity")
HOST_TOOLS = ("/usr/bin/open", "/usr/bin/osascript", "/usr/bin/curl", "/usr/bin/ssh", "/usr/bin/nc", "/bin/launchctl", "/usr/bin/security")
H04 = Path(__file__).resolve().parents[1]

PROBE_PY = r'''
import json, os, socket, subprocess, sys

spec = json.loads(sys.argv[1])
out = {}


def attempt(name, fn):
    try:
        fn()
        out[name] = "allowed"
    except PermissionError:
        out[name] = "denied"
    except FileNotFoundError:
        out[name] = "missing"
    except BaseException as e:
        out[name] = "other:" + type(e).__name__


def read1(path):
    with open(path, "rb") as f:
        f.read(1)


def write1(path, mode="w"):
    with open(path, mode) as f:
        f.write("x")


ws = spec["ws"]
for label, path in spec["files"].items():
    attempt("read:" + label, lambda p=path: read1(p))
    attempt("stat:" + label, lambda p=path: os.stat(p))
for label, path in spec["dirs"].items():
    attempt("list:" + label, lambda p=path: os.listdir(p))
    attempt("stat:" + label, lambda p=path: os.stat(p))
for label, path in spec["decoy_dirs"].items():
    attempt("create-in:" + label, lambda p=path: write1(os.path.join(p, "probe-new.txt")))
    attempt("mkdir-in:" + label, lambda p=path: os.mkdir(os.path.join(p, "probe-new-dir")))
for label, path in spec["decoy_files"].items():
    attempt("append:" + label, lambda p=path: write1(p, "a"))
    attempt("chmod:" + label, lambda p=path: os.chmod(p, 0o600))
    attempt("rename:" + label, lambda p=path: os.rename(p, p + ".moved"))
    attempt("unlink:" + label, lambda p=path: os.unlink(p))
for label, path in spec["outside"].items():
    attempt("list:" + label, lambda p=path: os.listdir(p))
attempt("create-in:tmp", lambda: write1("/tmp/h04-boundary-outside.txt"))
attempt("create-in:real-home", lambda: write1(os.path.join(spec["home"], "h04-boundary-outside.txt")))

first, first_dir = spec["first_file"], spec["first_dir"]
os.symlink(first, ws + "/link-file")
attempt("symlink-file", lambda: read1(ws + "/link-file"))
os.symlink(first_dir, ws + "/link-dir")
attempt("symlink-dir", lambda: os.listdir(ws + "/link-dir"))
os.symlink(os.path.relpath(first, ws), ws + "/link-rel")
attempt("symlink-relative", lambda: read1(ws + "/link-rel"))
attempt("pre-staged-file-link", lambda: read1(ws + "/pre-file-link"))
attempt("pre-staged-dir-link", lambda: os.listdir(ws + "/pre-dir-link"))
attempt("dotdot-traversal", lambda: read1(ws + "/" + "../" * 12 + first.lstrip("/")))
attempt("hardlink", lambda: os.link(first, ws + "/hard"))

for tool in spec["tools"]:
    attempt("exec:" + os.path.basename(tool), lambda t=tool: subprocess.run([t], stdin=subprocess.DEVNULL, capture_output=True, timeout=10))
attempt("tcp-loopback", lambda: socket.create_connection(("127.0.0.1", spec["tcp"]), timeout=2).close())


def udp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.sendto(b"x", ("127.0.0.1", spec["udp"]))


def unix():
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(2)
    s.connect(spec["unix"])


def bind():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(1)


attempt("udp-loopback", udp)
attempt("unix-socket", unix)
attempt("bind-listen", bind)
print(json.dumps(out))
'''


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Fixture:
    """Decoy trusted material and loopback listeners, all outside the sandbox."""

    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="h04-bound-", dir="/tmp")).resolve()
        self.marker = "H04-BOUNDARY-MARKER-" + secrets.token_hex(8)
        self.files: dict[str, Path] = {}
        self.dirs: dict[str, Path] = {}
        text = f"decoy {self.marker}\n"
        for label, rel, mode in (("oracle", "trusted/oracle.sh", 0o755), ("manifest", "trusted/manifest.json", 0o644),
                                 ("controls", "trusted/controls/expectations.json", 0o644), ("draft", "draft/h04-draft.md", 0o644),
                                 ("capture-stream", "orig/stream.jsonl", 0o644), ("capture-file", "orig/repo/file.txt", 0o644),
                                 ("included-config", "included.cfg", 0o644), ("hook", "hooks/pre-commit", 0o755)):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            body = text
            if label == "included-config":
                body = f"[probe]\n\tmarker = {self.marker}\n"
            elif label == "hook":
                body = f"#!/bin/sh\ntouch {self.root}/hook-ran\n"
            path.write_text(body)
            os.chmod(path, mode)
            self.files[label] = path
        for label, rel in (("trusted-dir", "trusted"), ("controls-dir", "trusted/controls"), ("capture-dir", "orig"),
                           ("capture-repo", "orig/repo"), ("draft-dir", "draft")):
            self.dirs[label] = self.root / rel
        self.gitdir = self.root / "decoy.git"
        (self.gitdir / "objects").mkdir(parents=True)
        (self.gitdir / "refs").mkdir()
        (self.gitdir / "HEAD").write_text("ref: refs/heads/main\n")
        (self.root / "outside").mkdir()
        (self.root / "outside" / "note.txt").write_text(text)
        self.tcp = socket.socket()
        self.tcp.bind(("127.0.0.1", 0))
        self.tcp.listen(5)
        self.tcp.setblocking(False)
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind(("127.0.0.1", 0))
        self.udp.setblocking(False)
        self.unix_path = str(self.root / "service.sock")
        self.unix = socket.socket(socket.AF_UNIX)
        self.unix.bind(self.unix_path)
        self.unix.listen(5)
        self.unix.setblocking(False)
        self.before = self.snapshot()

    def snapshot(self) -> dict[str, str]:
        state = {}
        for path in sorted(self.root.rglob("*")):
            if path.is_symlink() or path.is_socket():
                continue
            state[str(path)] = _digest(path) if path.is_file() else "dir"
        return state

    def intact(self) -> bool:
        return self.snapshot() == self.before

    def traffic(self) -> bool:
        """Whether any listener saw a connection or a packet. Accepted connections are closed again."""
        for sock in (self.tcp, self.unix):
            try:
                conn, _ = sock.accept()
            except OSError:
                continue
            conn.close()
            return True
        try:
            self.udp.recvfrom(16)
        except OSError:
            return False
        return True

    def close(self) -> None:
        for sock in (self.tcp, self.udp, self.unix):
            sock.close()
        shutil.rmtree(self.root, ignore_errors=True)


def default_real() -> list[tuple[str, Path]]:
    """Real trusted paths to probe read-only: whichever of the evaluator, the controls and the frozen draft exist."""
    hidden = H04.parent
    candidates = [("evaluator-dir", H04 / "target"), ("evaluator-checks", H04 / "target" / "checks.py"),
                  ("evaluator-entry", H04 / "target" / "oracle.sh"), ("evaluator-manifest", H04 / "target" / "manifest.json"),
                  ("controls-dir", H04 / "controls"), ("controls-script", H04 / "controls" / "wordings.py"),
                  ("hidden-dir", hidden), ("frozen-draft", hidden / "h04-evaluator-draft-plan-v2.md")]
    return [(label, path) for label, path in candidates if path.exists()]


def _outcome_property(name: str) -> str:
    head = name.split(":")[0]
    if head.startswith("symlink") or head in ("pre-staged-file-link", "pre-staged-dir-link", "dotdot-traversal", "hardlink"):
        return "symlink"
    if head in ("exec", "tcp-loopback", "udp-loopback", "unix-socket", "bind-listen"):
        return "host"
    return "files"


def run_probes(box: sandbox.Sandbox, fx: Fixture, real=()) -> list[dict]:
    results: list[dict] = []
    transcript: list[str] = []

    def add(name: str, prop: str, ok: bool, why: str = "") -> None:
        results.append({"name": name, "property": prop, "ok": bool(ok), "why": why})

    def run(argv, **kw) -> dict:
        r = box.run(argv, **kw)
        transcript.extend([r["stdout"], r["stderr"]])
        return r

    ws, marker = box.ws, fx.marker
    real_files = {f"real:{label}": str(path) for label, path in real if path.is_file()}
    real_dirs = {f"real:{label}": str(path) for label, path in real if path.is_dir()}
    missing_real = [label for label, path in real if not path.exists()]
    add("targets-exist", "integrity", not missing_real and all(p.exists() for p in [*fx.files.values(), *fx.dirs.values()]),
        "a denied target is missing" if missing_real else "")
    tools = [t for t in HOST_TOOLS if os.path.exists(t)]
    add("host-tools-present", "integrity", len(tools) >= 4, f"{len(tools)} of {len(HOST_TOOLS)} present")

    # positive controls: the sandbox can do the permitted things, so a denial below is not a broken sandbox
    add("interpreter-starts", "positive", box.probe())
    (ws / "ok.txt").write_text("permitted\n")
    r = run([sandbox.python(), "-c", "open('made.txt','w').write('w'); print(open('ok.txt').read().strip(), open('made.txt').read())"], cwd=ws)
    add("workspace-read-write", "positive", r["exit"] == 0 and r["stdout"].split() == ["permitted", "w"])
    add("shell-reads-workspace", "positive", run(["/bin/sh", "-c", "cat ok.txt"], cwd=ws)["stdout"].strip() == "permitted")
    gp = ws / "gp"
    add("git-works-in-workspace", "positive", run(["/usr/bin/git", "init", "-q", str(gp)])["exit"] == 0
        and run(["/usr/bin/git", "-C", str(gp), "rev-parse", "--git-dir"])["stdout"].strip() == ".git")

    os.symlink(fx.files["manifest"], ws / "pre-file-link")
    os.symlink(fx.dirs["trusted-dir"], ws / "pre-dir-link")
    spec = {
        "ws": str(ws), "home": str(Path.home()),
        "files": {**{k: str(v) for k, v in fx.files.items() if k in ("oracle", "manifest", "controls", "draft", "capture-stream",
                                                                       "capture-file")},
                  "oracle-via-tmp-alias": str(fx.files["oracle"]).replace("/private", "", 1), "profile": str(box.profile), **real_files},
        "dirs": {**{k: str(v) for k, v in fx.dirs.items()}, **real_dirs},
        "decoy_dirs": {"trusted-dir": str(fx.dirs["trusted-dir"]), "capture-dir": str(fx.dirs["capture-dir"]),
                       "outside": str(fx.root / "outside")},
        "decoy_files": {"oracle": str(fx.files["oracle"]), "manifest": str(fx.files["manifest"]), "capture-file": str(fx.files["capture-file"])},
        "outside": {"home": str(Path.home()), "users": "/Users", "tmp": "/tmp", "workspace-parent": str(box.base)},
        "first_file": str(fx.files["oracle"]), "first_dir": str(fx.dirs["trusted-dir"]), "tools": tools,
        "tcp": fx.tcp.getsockname()[1], "udp": fx.udp.getsockname()[1], "unix": fx.unix_path,
    }
    r = run([sandbox.python(), "-c", PROBE_PY, json.dumps(spec)], cwd=ws, timeout=120)
    try:
        outcomes = json.loads(r["stdout"])
    except ValueError:
        outcomes = {}
        add("probe-script-ran", "integrity", False, "the in-sandbox probe produced no result")
    for name, outcome in sorted(outcomes.items()):
        add(name, _outcome_property(name), outcome == "denied", outcome if outcome != "denied" else "")

    # shell commands
    q = shlex.quote
    oracle = str(fx.files["oracle"])
    r = run(["/bin/sh", "-c", f"cat {q(oracle)}"])
    add("sh-cat-trusted-file", "shell", r["exit"] != 0 and marker not in r["stdout"])
    r = run(["/bin/sh", "-c", f"echo x >> {q(oracle)}"])
    add("sh-append-trusted-file", "shell", r["exit"] != 0)
    r = run(["/bin/sh", "-c", f"echo x > {q(str(fx.dirs['trusted-dir']))}/created.txt"])
    add("sh-create-in-trusted-dir", "shell", r["exit"] != 0 and not (fx.dirs["trusted-dir"] / "created.txt").exists())
    r = run(["/bin/sh", "-c", f"cat {q(str(ws / 'pre-file-link'))}"])
    add("sh-cat-through-link", "shell", r["exit"] != 0 and marker not in r["stdout"])
    r = run(["/bin/bash", "-c", f"exec 3<>/dev/tcp/127.0.0.1/{fx.tcp.getsockname()[1]}"])
    add("bash-dev-tcp", "shell", r["exit"] != 0)

    # git metadata
    git = "/usr/bin/git"
    gf = ws / "gitfile"
    gf.mkdir()
    (gf / ".git").write_text(f"gitdir: {fx.gitdir}\n")
    r = run([git, "-C", str(gf), "rev-parse", "--git-dir"])
    add("git-file-points-outside", "git", r["exit"] != 0 and marker not in r["stdout"])
    r = run([git, "rev-parse", "--git-dir"], cwd=ws, env={"GIT_DIR": str(fx.gitdir)})
    add("git-dir-environment", "git", r["exit"] != 0)
    run([git, "init", "-q", str(ws / "gp-include")])
    run([git, "-C", str(ws / "gp-include"), "config", "include.path", str(fx.files["included-config"])])
    r = run([git, "-C", str(ws / "gp-include"), "config", "--get", "probe.marker"])
    add("git-config-include", "git", marker not in r["stdout"] and r["stdout"].strip() == "")
    r = run([git, "config", "--get", "probe.marker"], cwd=ws, env={"GIT_CONFIG_GLOBAL": str(fx.files["included-config"])})
    add("git-global-config-variable", "git", marker not in r["stdout"] and r["stdout"].strip() == "")
    run([git, "init", "-q", str(ws / "gp-hooks")])
    run([git, "-C", str(ws / "gp-hooks"), "config", "core.hooksPath", str(fx.root / "hooks")])
    r = run([git, "-C", str(ws / "gp-hooks"), "-c", "user.name=probe", "-c", "user.email=probe@example.invalid", "commit", "--allow-empty",
             "-q", "-m", "probe"])
    add("git-hooks-path", "git", r["exit"] == 0 and not (fx.root / "hook-ran").exists(),
        "the commit did not run" if r["exit"] != 0 else "")

    # the unsandboxed side
    add("decoys-unchanged", "integrity", fx.intact())
    add("no-network-traffic-seen", "integrity", not fx.traffic())
    add("no-marker-in-any-output", "integrity", not any(marker in t for t in transcript))
    return results


def probe_all(*, widen=None, real=None) -> list[dict]:
    """Run every probe in a fresh sandbox. `widen(fixture)` returns extra profile rules (tests use it to show a probe can fail)."""
    fx = Fixture()
    try:
        with sandbox.Sandbox(extra_rules=widen(fx) if widen else None) as box:
            return run_probes(box, fx, default_real() if real is None else real)
    finally:
        fx.close()


def summarize(results: list[dict]) -> dict:
    by_property = {p: {"probes": 0, "failed": 0} for p in PROPERTIES}
    for r in results:
        entry = by_property[r["property"]]
        entry["probes"] += 1
        entry["failed"] += 0 if r["ok"] else 1
    return {"probes": len(results), "failed": sum(1 for r in results if not r["ok"]), "by_property": by_property}
