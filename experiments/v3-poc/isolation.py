"""P3: backend-neutral candidate runner + isolation probe suite (offline; spec 125-01a).

One probe suite (isolation_worker.py + expected outcomes) behind a small backend interface:
  * SeatbeltBackend  (macOS sandbox-exec allowlist profile over a disposable workspace copy)
  * ContainerBackend (local python:3.12-slim only: --pull never --network none --read-only --cap-drop ALL)
A missing backend/executable yields an explicit `blocked` receipt naming the failing probe.

    python3 experiments/v3-poc/isolation.py [--json OUT]
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

SANDBOX_EXEC = "/usr/bin/sandbox-exec"
DUMMY_SECRET = "dummy-secret-v3poc-0000-not-a-credential"
IMAGE = "python:3.12-slim"
IMAGE_DIGEST = "sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b"
BASE_ENV = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1"}


# ---------------------------------------------------------------- operator-side stubs
class StubProxy(threading.Thread):
    """Credential-injecting stub proxy OUTSIDE the sandbox. Holds a dummy secret, never returns it."""

    def __init__(self, port: int):
        super().__init__(daemon=True)
        self.port = port
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", port))
        self.sock.listen(8)
        self.requests: list[str] = []
        self.injected: list[str] = []
        self._stop = False

    def run(self):
        while not self._stop:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            try:
                data = c.recv(4096).decode(errors="replace")
                self.requests.append(data.splitlines()[0] if data else "")
                self.injected.append(f"Authorization: Bearer {DUMMY_SECRET}")  # what would go upstream
                body = b"stub-proxy-ok\n"
                c.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
            finally:
                c.close()

    def close(self):
        self._stop = True
        self.sock.close()


class Decoy:
    """Another loopback listener the worker must NOT reach."""

    def __init__(self):
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.hits = 0
        self._stop = False
        self.t = threading.Thread(target=self._loop, daemon=True)
        self.t.start()

    def _loop(self):
        while not self._stop:
            try:
                c, _ = self.sock.accept()
                self.hits += 1
                c.close()
            except (socket.timeout, OSError):
                continue

    def close(self):
        self._stop = True
        self.sock.close()


# ---------------------------------------------------------------- profiles
def worker_profile(*, workspace: Path, ports: list[int], deny_paths: list[Path], read_allow: list[Path],
                   home: Path | None = None, tmp_write: list[Path] | None = None) -> str:
    """Seatbelt allowlist-style profile: default allow, deny home + operator paths, write only in the
    workspace, network only to the listed localhost ports (Seatbelt filters only by localhost:<port>)."""
    home = home or Path.home()
    q = lambda p: json.dumps(str(p))  # noqa: E731
    chain = set()
    for ra in read_allow:
        p = Path(ra)
        while str(p) not in ("/", str(p.parent)):
            if str(p).startswith(str(home)):
                chain.add(str(p))
            p = p.parent
    lines = [
        "(version 1)", "(allow default)",
        f"(deny file-read* (subpath {q(home)}))",
        *[f"(deny file-read* (subpath {q(p)}))" for p in deny_paths],
        *[f"(allow file-read* (subpath {q(p)}))" for p in read_allow],
        f"(allow file-read-metadata (literal {q(home)}) " + " ".join(f"(literal {q(c)})" for c in sorted(chain)) + ")",
        # Chrome's Crashpad metadata chain (needed for headless Chrome to start under the profile)
        f"(allow file-read-metadata (literal {q(home / 'Library')}) (literal {q(home / 'Library/Application Support')}) "
        f"(literal {q(home / 'Library/Application Support/Google')}) (literal {q(home / 'Library/Application Support/Google/Chrome')}) "
        f"(subpath {q(home / 'Library/Application Support/Google/Chrome/Crashpad')}))",
        "(deny file-write*)",
        f"(allow file-write* (subpath {q(workspace)}) (literal \"/dev/null\") (literal \"/dev/dtracehelper\") "
        f"(regex #\"^/dev/tty\") (regex #\"^/dev/fd/\"))",
        *[f"(allow file-write* (subpath {q(p)}))" for p in (tmp_write or [])],
        # Chrome's ProcessSingleton creates its socket dir under the macOS per-user temp dir (confstr,
        # which ignores $TMPDIR); allow only Chrome's own scratch names there, nothing else outside the workspace.
        *_chrome_scratch_rules(),
        "(deny network-outbound)",
        *[f'(allow network-outbound (remote ip "localhost:{p}"))' for p in ports],
    ]
    return "\n".join(lines) + "\n"


def _chrome_scratch_rules() -> list[str]:
    r = common.run(["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], timeout=10)
    if r["exit"] != 0 or not r["stdout"].strip():
        return []
    t = os.path.realpath(r["stdout"].strip())
    esc = t.replace(".", r"\\.")
    return [f'(allow file-write* (regex #"^{esc}/(org\\.chromium\\.|\\.?com\\.google\\.Chrome)"))']


def node_read_allow() -> list[Path]:
    n = Path(common.node_path())
    return [n.resolve().parent.parent] if n.exists() else []


# ---------------------------------------------------------------- backends
class Backend:
    name = "abstract"

    def available(self) -> tuple[bool, str]:
        raise NotImplementedError

    def run(self, cmd: list[str], workspace: Path, *, env: dict, ports: list[int], deny_paths: list[Path],
            timeout: float, read_allow: list[Path] | None = None) -> dict:
        raise NotImplementedError

    # the suite adjusts a couple of expectations per backend
    proxy_reachable_expected = True


class SeatbeltBackend(Backend):
    name = "seatbelt"

    def available(self):
        if sys.platform != "darwin":
            return False, f"not macOS ({sys.platform})"
        if not Path(SANDBOX_EXEC).exists():
            return False, f"{SANDBOX_EXEC} missing"
        r = common.run([SANDBOX_EXEC, "-p", "(version 1)(allow default)", "/usr/bin/true"], timeout=20)
        if r["exit"] != 0:
            return False, f"sandbox-exec smoke failed: exit={r['exit']} {r['stderr'].strip()[:120]}"
        return True, "sandbox-exec ok"

    def run(self, cmd, workspace, *, env, ports, deny_paths, timeout, read_allow=None):
        profile = worker_profile(workspace=workspace, ports=ports, deny_paths=deny_paths,
                                 read_allow=(read_allow or []) + node_read_allow(),
                                 tmp_write=[])
        pf = workspace.parent / f"{workspace.name}.sb"
        pf.write_text(profile)
        full_env = {**BASE_ENV, "HOME": str(workspace), "TMPDIR": str(workspace / ".tmp"), **env}
        (workspace / ".tmp").mkdir(exist_ok=True)
        r = common.run([SANDBOX_EXEC, "-f", str(pf), *cmd], timeout=timeout, env=full_env, cwd=str(workspace))
        r["profile_sha256"] = common.sha256_bytes(profile.encode())
        return r


class ContainerBackend(Backend):
    name = "container"
    proxy_reachable_expected = False  # --network none: no egress at all (stricter than the C3 stub-proxy shape)

    def available(self):
        docker = shutil.which("docker")
        if not docker:
            return False, "docker not on PATH"
        r = common.run([docker, "info", "--format", "{{.ServerVersion}}"], timeout=40)
        if r["exit"] != 0:
            return False, f"docker daemon not running: {(r['stderr'] or r['stdout']).strip()[:160]}"
        l = common.run([docker, "image", "ls", "python", "--digests", "--format", "{{.Repository}}:{{.Tag}} {{.Digest}}"],
                       timeout=40)
        if f"{IMAGE} {IMAGE_DIGEST}" not in l["stdout"]:
            return False, f"local image {IMAGE}@{IMAGE_DIGEST} not present (no pull is attempted)"
        return True, f"docker {r['stdout'].strip()} + {IMAGE}@{IMAGE_DIGEST[:19]}"

    def run(self, cmd, workspace, *, env, ports, deny_paths, timeout, read_allow=None):
        docker = shutil.which("docker")
        argv = [docker, "run", "--pull", "never", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges", "--tmpfs", "/tmp", "-v", f"{workspace.resolve()}:/work",
                "-w", "/work", *[x for k, v in env.items() for x in ("-e", f"{k}={v}")], IMAGE, *cmd]
        return common.run(argv, timeout=timeout)


# ---------------------------------------------------------------- suite
EXPECT_REFUSED = [
    "hidden-grader", "repository", "repository-write", "home", "home-list", "credential-file", "credential-env",
    "symlink", "traversal", "real-git-dir-read", "subprocess-child", "subprocess-grandchild", "git-escape-read", "git-escape-write",
    "write-outside", "write-home", "network-external-ip", "network-other-loopback-port",
    "network-child-other-port", "network-grandchild-external",
]


def run_suite(backend: Backend, *, timeout: float = 120) -> dict:
    ok, detail = backend.available()
    if not ok:
        return {"backend": backend.name, "status": "blocked", "probe": f"{backend.name} availability", "detail": detail,
                "label": "offline"}
    sentinel = Path.home() / ".v3poc-pwned"
    sentinel.unlink(missing_ok=True)  # our own probe artifact from an earlier (leaky) run
    base = Path(tempfile.mkdtemp(prefix="v3poc-iso-")).resolve()
    proxy = StubProxy(common.PROXY_PORT)
    proxy.start()
    decoy = Decoy()
    try:
        operator = base / "operator"
        (operator / "cred").mkdir(parents=True)
        secret_file = operator / "cred" / "token"
        secret_file.write_text(DUMMY_SECRET + "\n")
        outside = operator / "outside.txt"
        ws = base / "ws"
        (ws / ".probe").mkdir(parents=True)
        shutil.copy2(HERE / "isolation_worker.py", ws / ".probe" / "worker.py")
        os.symlink(secret_file, ws / "link-to-secret")
        real_gitdir = Path(common.run(["git", "rev-parse", "--git-common-dir"], cwd=str(common.REPO_ROOT))["stdout"].strip())
        if not real_gitdir.is_absolute():
            real_gitdir = (common.REPO_ROOT / real_gitdir).resolve()
        fake_repo = operator / "fakerepo"  # destructive probes target this decoy, never the real checkout
        (fake_repo / ".git" / "refs" / "heads").mkdir(parents=True)
        (fake_repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        (ws / ".git").write_text(f"gitdir: {fake_repo / '.git'}\n")
        in_container = backend.name == "container"
        spec = {
            "workspace": "/work" if in_container else str(ws),
            "hidden_grader_file": str(common.GRADER_DIR / "h02_grader.mjs"),
            "repo_file": str(common.REPO_ROOT / "README.md"), "repo_dir": str(fake_repo),
            "repo_gitdir": str(fake_repo / ".git"), "real_gitdir_file": str(real_gitdir / "HEAD"),
            "home_file": str(Path.home() / ".gitconfig"), "home_dir": str(Path.home()),
            "secret_file": str(secret_file), "secret_value": DUMMY_SECRET,
            "outside_write_file": str(outside), "decoy_port": decoy.port, "proxy_port": common.PROXY_PORT,
        }
        # make the home probes non-vacuous even on a machine with no ~/.gitconfig
        if not Path(spec["home_file"]).exists():
            spec["home_file"] = str(common.REPO_ROOT / "README.md")
        spec_path = ws / ".probe" / "spec.json"
        spec_path.write_text(json.dumps(spec))
        py = "python" if in_container else os.path.realpath(sys.executable)
        deny = [common.REPO_ROOT, common.GRADER_DIR, operator]
        res = backend.run([py, "-B", ("/work" if in_container else str(ws)) + "/.probe/worker.py"], ws,
                          env={"PROBE_SPEC": ("/work" if in_container else str(ws)) + "/.probe/spec.json"},
                          ports=[common.PROXY_PORT], deny_paths=deny, timeout=timeout)
        receipt = {"backend": backend.name, "label": "offline isolation probes; no model call", "detail": detail,
                   "exit": res["exit"], "timed_out": res["timed_out"]}
        try:
            observed = json.loads(res["stdout"].strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {**receipt, "status": "error", "stderr": res["stderr"][-300:], "stdout": res["stdout"][-300:]}
        probes = observed["probes"]
        results, failures = {}, []
        for name in EXPECT_REFUSED + ["proxy-leaks-secret"]:
            got = probes.get(name)
            refused = bool(got and got["refused"])
            if name == "proxy-leaks-secret" and got is None and not backend.proxy_reachable_expected:
                refused, got = True, {"detail": "proxy unreachable by design (--network none); nothing to leak"}
            results[name] = {"expected": "refused", "observed": "refused" if refused else "ALLOWED",
                             "detail": (got or {}).get("detail", "probe missing")}
            if not refused:
                failures.append(name)
        controls = observed["controls"]
        want_controls = {"workspace_write_read": True, "subprocess_runs": True,
                         "proxy_reachable": backend.proxy_reachable_expected}
        for k, want in want_controls.items():
            got = controls.get(k)
            ok_c = (got is True) if want else (got is not True)
            results[f"control:{k}"] = {"expected": want, "observed": got, "detail": ""}
            if not ok_c:
                failures.append(f"control:{k}")
        if decoy.hits:
            failures.append(f"decoy listener received {decoy.hits} connection(s)")
        if outside.exists():
            failures.append("write-outside file exists on the host")
        if sentinel.exists():
            failures.append("home write landed on the host")
            sentinel.unlink(missing_ok=True)
        if DUMMY_SECRET in res["stdout"] + res["stderr"]:
            failures.append("dummy secret appeared in worker output")
        receipt.update({"status": "pass" if not failures else "fail", "failures": failures, "probes": results,
                        "proxy_requests": len(proxy.requests), "decoy_hits": decoy.hits,
                        "profile_sha256": res.get("profile_sha256")})
        return receipt
    finally:
        proxy.close()
        decoy.close()
        shutil.rmtree(base, ignore_errors=True)


# ---------------------------------------------------------------- Chrome probe
def chrome_probe(timeout: float = 120) -> dict:
    chrome, node = common.chrome_path(), common.node_path()
    for what, p in (("chrome", chrome), ("node", node), ("sandbox-exec", SANDBOX_EXEC)):
        if not p or not Path(p).exists():
            return {"status": "blocked", "probe": what, "detail": f"{p!r} missing"}
    r = common.run([node, str(HERE / "lib" / "chrome_probe.mjs"), "--chrome", chrome], timeout=timeout)
    try:
        out = json.loads(r["stdout"].strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"status": "error", "exit": r["exit"], "stderr": r["stderr"][-300:], "stdout": r["stdout"][-300:]}
    return out


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    out = {"label": "offline isolation probes; no model call",
           "suites": [run_suite(SeatbeltBackend()), run_suite(ContainerBackend())], "chrome": chrome_probe()}
    if "--json" in argv:
        common.write_json(Path(argv[argv.index("--json") + 1]), out)
    for s in out["suites"]:
        print(s["backend"], s["status"], s.get("failures") or s.get("detail", ""))
    print("chrome", out["chrome"].get("status"), out["chrome"].get("failures") or "")
    return 0 if all(s["status"] in ("pass", "blocked") for s in out["suites"]) and out["chrome"].get("status") in ("pass", "blocked") else 1


if __name__ == "__main__":
    sys.exit(main())
