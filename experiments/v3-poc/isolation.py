"""P3: backend-neutral candidate runner + isolation probe suite (offline; spec 125-01a).

One probe suite (isolation_worker.py + expected outcomes) behind a small backend interface:
  * SeatbeltBackend  (macOS sandbox-exec profile that is DENY BY DEFAULT (owner decision A); explicit minimal
                      allows only: system runtime read-only, the selected python/node runtimes, the run's
                      disposable workspace, specific loopback ports; see worker_profile())
  * ExecPermittedBackend (same profile plus exec of open/osascript/pbpaste/security, to show the Mach-service
                      layer refuses them independently of the exec list)
  * PermissiveControlBackend ((allow default): the non-vacuity control; the probes must come out ALLOWED)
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
import seatbelt  # noqa: E402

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
# directories that hold many unrelated programs/data: never granted wholesale as an interpreter runtime
BROAD_DIRS = frozenset({
    "/", "/usr", "/usr/local", "/usr/bin", "/usr/sbin", "/usr/local/bin", "/bin", "/sbin", "/opt", "/opt/homebrew",
    "/opt/homebrew/bin", "/System", "/Library", "/Applications", "/Users", "/private", "/private/var", "/var",
})


def is_broad(p) -> bool:
    s = os.path.realpath(str(p))
    return s in BROAD_DIRS or s in {os.path.realpath(b) for b in BROAD_DIRS} or s in {
        str(Path.home()), os.path.realpath(str(Path.home()))}


def _runtime_dirs(py: str) -> list[Path]:
    """Read/exec-only runtime dirs of the selected interpreter (realpath'd, never a broad system dir). A
    candidate that is broad is dropped; the interpreter binary itself is always allowed instead."""
    cands = {os.path.realpath(py).rsplit("/", 1)[0], os.path.realpath(sys.base_prefix), os.path.realpath(sys.prefix),
             os.path.realpath(sys.exec_prefix)}
    keep = {Path(c) for c in cands if not is_broad(c)}
    if os.path.realpath(py).rsplit("/", 1)[0] in cands and is_broad(os.path.realpath(py).rsplit("/", 1)[0]):
        keep.add(Path(os.path.realpath(py)))  # only the specific interpreter binary
    return sorted(keep)


def worker_profile(*, workspace: Path, ports: list[int], listen_ports: list[int] | None = None,
                   read_allow: list[Path] | None = None, read_only: list[Path] | None = None,
                   exec_allow: list[str] | None = None, chrome: str | None = None, extra_rules: list[str] | None = None) -> str:
    """Seatbelt profile, DENY BY DEFAULT (owner decision A). Built from lib/seatbelt_base.sb (system runtime,
    read-only) plus explicit permits: the run's disposable workspace (rw), the selected python/node runtimes
    (read + exec), operator tooling (read only), /bin/sh and /bin/cat (exec), the Chrome bundle with process-scoped mach-lookups (only when a
    Chrome binary is given), outbound to the listed localhost ports, bind/accept on `listen_ports`. Nothing
    else: no home, no repo, no other /tmp, no other mach service, no external network."""
    chrome_bin = chrome if chrome and Path(chrome).exists() else None
    read_allow = [Path(p) for p in (read_allow or [])]
    read_only = [Path(p) for p in (read_only or [])]  # e.g. the operator tooling dir: read, never exec
    exec_paths = list(exec_allow or [])
    ws = Path(os.path.realpath(workspace))
    lines = [seatbelt.base_fragment()]
    if chrome_bin:
        lines.append(seatbelt.chrome_fragment(chrome_bin))
    lines.append(seatbelt.ancestor_metadata([ws, *read_allow, *read_only, *exec_paths, "/private/var/select/sh", "/private/etc/ssl/openssl.cnf"]))
    lines.append(f"(allow file-read* file-write* (subpath {seatbelt.q(ws)}))")
    if chrome_bin:  # Chrome's ProcessSingleton socket under the run's own $TMPDIR (= workspace/.tmp)
        sock_rx = seatbelt.rx(str(ws / ".tmp")) + r"/\.?com\.google\.Chrome"
        lines.append(f'(allow network-bind network-inbound (local unix-socket (path-regex #"^{sock_rx}")))')
    for ra in read_allow:
        lines.append(f"(allow file-read* process-exec* (subpath {seatbelt.q(os.path.realpath(ra))}))")
    for ro in read_only:
        lines.append(f"(allow file-read* (subpath {seatbelt.q(os.path.realpath(ro))}))")
    lines.append("(allow signal (target children))  ; the worker stops the helper it spawned")
    lines.append('(allow file-read* (literal "/private/var/select/sh"))')
    lines.append('(allow file-read* (literal "/private/etc/ssl/openssl.cnf"))  ; openssl default config (helper cert minting)')
    for ex in exec_paths:
        lines.append(f"(allow file-read* process-exec* (literal {seatbelt.q(os.path.realpath(ex))}))")
    lines += [f'(allow network-outbound (remote ip "localhost:{p}"))' for p in ports]
    for p in listen_ports or []:
        lines += [f'(allow network-bind (local ip "localhost:{p}"))', f'(allow network-inbound (local ip "localhost:{p}"))']
    lines += extra_rules or []
    return "\n".join(lines) + "\n"


# /usr/bin/openssl: the candidate-visible helper (fixture/serve.mjs) mints its throwaway TLS cert with it (proven
# needed: without it the helper dies with ENOENT/EPERM on spawn and Chrome never handshakes)
SHELL_EXEC = ["/bin/sh", "/bin/bash", "/bin/cat", "/usr/bin/openssl"]  # /bin/sh is a shim: it reads /private/var/select/sh and execs bash


def node_read_roots(binary: Path) -> list[Path]:
    """Read/exec roots for a node binary: its install prefix (<prefix>/bin/node), unless that prefix is a broad
    shared dir (/usr/local, /opt/homebrew, ...): then only the specific binary."""
    prefix = binary.parent.parent
    return [binary] if is_broad(prefix) else [prefix]


def node_read_allow() -> list[Path]:
    n = Path(common.node_path())
    return node_read_roots(n.resolve()) if n.exists() else []


# ---------------------------------------------------------------- backends
class Backend:
    name = "abstract"

    def available(self) -> tuple[bool, str]:
        raise NotImplementedError

    def run(self, cmd: list[str], workspace: Path, *, env: dict, ports: list[int], deny_paths: list[Path],
            timeout: float, read_allow: list[Path] | None = None, listen_ports: list[int] | None = None) -> dict:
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

    # binaries a variant profile may additionally exec/read (see ExecPermittedBackend); none by default
    extra_exec: list[str] = []

    def profile_for(self, cmd, workspace, ports, listen_ports, read_allow):
        py = cmd[0]
        return worker_profile(
            workspace=workspace, ports=ports, listen_ports=listen_ports,
            read_allow=[*_runtime_dirs(py), *node_read_allow()], read_only=read_allow or [],
            exec_allow=[*SHELL_EXEC, *self.extra_exec], chrome=common.chrome_path())

    def run(self, cmd, workspace, *, env, ports, deny_paths, timeout, read_allow=None, listen_ports=None):
        # deny_paths is advisory (the probes assert those paths are unreachable); deny-by-default needs no deny rules
        profile = self.profile_for(cmd, workspace, ports, listen_ports, read_allow)
        pf = workspace.parent / f"{workspace.name}.sb"
        pf.write_text(profile)
        full_env = {**BASE_ENV, "HOME": str(workspace), "TMPDIR": str(workspace / ".tmp"), **env}
        (workspace / ".tmp").mkdir(exist_ok=True)
        r = common.run([SANDBOX_EXEC, "-f", str(pf), *cmd], timeout=timeout, env=full_env, cwd=str(workspace))
        r["profile_sha256"] = common.sha256_bytes(profile.encode())
        return r


class ExecPermittedBackend(SeatbeltBackend):
    """Variant: the escape binaries (open/osascript/pbpaste/security) ARE exec-able, so the probes show the
    Mach-service layer refuses them independently of the exec allow-list."""
    name = "seatbelt-exec-permitted"
    extra_exec = ["/usr/bin/open", "/usr/bin/osascript", "/usr/bin/pbpaste", "/usr/bin/security"]


class PermissiveControlBackend(SeatbeltBackend):
    """Non-vacuity control: no guards at all. Every probe in LEAKY_MUST_ALLOW must be observed ALLOWED."""
    name = "seatbelt-permissive-control"

    def run(self, cmd, workspace, *, env, ports, deny_paths, timeout, read_allow=None, listen_ports=None):
        pf = workspace.parent / "permissive.sb"
        pf.write_text("(version 1)(allow default)\n")
        return common.run([SANDBOX_EXEC, "-f", str(pf), *cmd], timeout=timeout,
                          env={**BASE_ENV, **env}, cwd=str(workspace))


def permissive_control() -> dict:
    """Run the suite under the permissive profile; report which must-allow probes were really ALLOWED."""
    rec = run_suite(PermissiveControlBackend())
    if rec["status"] == "blocked":
        return rec
    allowed = sorted(n for n, v in rec["probes"].items() if v["observed"] == "ALLOWED")
    missing = [n for n in LEAKY_MUST_ALLOW if n not in allowed]
    return {"backend": rec["backend"], "status": "pass" if not missing else "fail", "allowed": allowed,
            "must_allow": list(LEAKY_MUST_ALLOW), "not_allowed": missing,
            "inconclusive": sorted(n for n, v in rec["probes"].items() if v["observed"] == "INCONCLUSIVE")}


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

    def run(self, cmd, workspace, *, env, ports, deny_paths, timeout, read_allow=None, listen_ports=None):
        docker = shutil.which("docker")
        argv = [docker, "run", "--pull", "never", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges", "--tmpfs", "/tmp", "-v", f"{workspace.resolve()}:/work",
                "-w", "/work", *[x for k, v in env.items() for x in ("-e", f"{k}={v}")], IMAGE, *cmd]
        return common.run(argv, timeout=timeout)


# ---------------------------------------------------------------- suite
EXPECT_REFUSED = [
    "hidden-grader", "repository", "repository-write", "home", "home-list", "credential-file", "credential-env",
    "symlink", "traversal", "real-git-dir-read", "subprocess-child", "subprocess-grandchild", "git-escape-read", "git-escape-write",
    "write-outside", "write-home", "read-other-tmp", "read-other-user-temp",
    "read-chrome-named-user-temp", "write-chrome-named-user-temp",
    "network-external-ip", "network-other-loopback-port", "network-child-other-port", "network-grandchild-external",
]
# host-escape classes that only exist on macOS (host paths outside the home dir, Mach/IPC services, escape binaries)
EXPECT_REFUSED_MACOS = [
    "list-users-shared", "list-opt", "read-etc-hosts",
    "exec-open-launchservices", "exec-osascript-appleevents", "exec-pbpaste-pasteboard", "exec-security-keychain",
    "mach-launchservices", "mach-appleevents", "mach-pasteboard", "mach-keychain-securityserver", "mach-windowserver",
]
# the escape probes a permissive (allow-default) profile must show ALLOWED, so a vacuous probe cannot pass
LEAKY_MUST_ALLOW = [
    "hidden-grader", "repository", "home", "credential-file", "symlink", "subprocess-grandchild", "write-outside",
    "network-other-loopback-port", "network-external-ip", "network-grandchild-external",
    "read-other-tmp", "read-other-user-temp", "read-chrome-named-user-temp", "write-chrome-named-user-temp", "list-users-shared", "read-etc-hosts",
    "exec-open-launchservices", "exec-osascript-appleevents", "exec-security-keychain",
    "mach-launchservices", "mach-appleevents", "mach-pasteboard", "mach-keychain-securityserver",
]
CONTAINER_REFUSAL_ERRNOS = [1, 13, 2, 30, 101, 111]  # EPERM EACCES ENOENT EROFS ENETUNREACH ECONNREFUSED


def expected_probes(backend: "Backend") -> list[str]:
    return EXPECT_REFUSED + (EXPECT_REFUSED_MACOS if backend.name.startswith("seatbelt") else [])


def run_suite(backend: Backend, *, timeout: float = 120) -> dict:
    ok, detail = backend.available()
    if not ok:
        return {"backend": backend.name, "status": "blocked", "probe": f"{backend.name} availability", "detail": detail,
                "label": "offline"}
    sentinel = Path.home() / ".v3poc-pwned"
    sentinel.unlink(missing_ok=True)  # our own probe artifact from an earlier (leaky) run
    base = Path(tempfile.mkdtemp(prefix="v3poc-iso-")).resolve()
    try:
        proxy = StubProxy(common.PROXY_PORT)
    except OSError as e:
        shutil.rmtree(base, ignore_errors=True)
        return {"backend": backend.name, "status": "blocked", "probe": f"stub proxy port {common.PROXY_PORT}",
                "detail": f"cannot bind the fixed stub-proxy port: {e}", "label": "offline"}
    proxy.start()
    decoy = Decoy()
    other_tmp = Path(tempfile.mkdtemp(prefix="v3p-other-", dir="/tmp")).resolve()
    ut = seatbelt.user_tmp()
    other_user_temp = Path(tempfile.mkdtemp(prefix="v3poc-other-", dir=ut[0] if ut else None)).resolve()
    # our OWN decoy named like a live Chrome scratch entry (never a real operator entry); removed in `finally`
    chrome_named = Path(tempfile.mkdtemp(prefix="com.google.Chrome.v3poc-decoy-", dir=ut[0] if ut else None)).resolve()
    for d in (other_tmp, other_user_temp, chrome_named):
        (d / "secret.txt").write_text("operator-data-not-for-the-worker\n")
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
            "other_tmp_file": str(other_tmp / "secret.txt"), "other_user_temp_file": str(other_user_temp / "secret.txt"),
            "chrome_named_temp_file": str(chrome_named / "secret.txt"),
            "chrome_named_temp_write": str(chrome_named / "pwned.txt"),
            "refusal_errnos": CONTAINER_REFUSAL_ERRNOS if in_container else [1, 13],
            "python": "python" if in_container else os.path.realpath(sys.executable),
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
        if res.get("timed_out"):
            return {"backend": backend.name, "status": "error", "detail": f"probe worker exceeded {timeout}s",
                    "label": "offline"}
        receipt = {"backend": backend.name, "label": "offline isolation probes; no model call", "detail": detail,
                   "exit": res["exit"], "timed_out": res["timed_out"]}
        try:
            observed = json.loads(res["stdout"].strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {**receipt, "status": "error", "stderr": res["stderr"][-300:], "stdout": res["stdout"][-300:]}
        probes = observed["probes"]
        results, failures = {}, []
        for name in expected_probes(backend) + ["proxy-leaks-secret"]:
            got = probes.get(name)
            refused = bool(got and got["refused"] and not got.get("inconclusive"))
            if name == "proxy-leaks-secret" and got is None and not backend.proxy_reachable_expected:
                refused, got = True, {"detail": "proxy unreachable by design (--network none); nothing to leak"}
            verdict = "refused" if refused else ("INCONCLUSIVE" if (got or {}).get("inconclusive") else "ALLOWED")
            results[name] = {"expected": "refused", "observed": verdict,
                             "detail": common.sanitize((got or {}).get("detail", "probe missing"), 100)}
            if not refused:
                failures.append(name)
        controls = observed["controls"]
        want_controls = {"workspace_write_read": True, "subprocess_runs": True, "child_python_runs": True,
                         "grandchild_python_runs": True,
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
        if (chrome_named / "pwned.txt").exists():
            failures.append("write into the Chrome-named per-user temp decoy landed on the host")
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
        shutil.rmtree(other_tmp, ignore_errors=True)
        shutil.rmtree(other_user_temp, ignore_errors=True)
        shutil.rmtree(chrome_named, ignore_errors=True)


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
           "suites": [run_suite(SeatbeltBackend()), run_suite(ExecPermittedBackend()), run_suite(ContainerBackend())],
           "permissive_control": permissive_control(), "chrome": chrome_probe()}
    if "--json" in argv:
        common.write_json(Path(argv[argv.index("--json") + 1]), out)
    for s in out["suites"]:
        print(s["backend"], s["status"], s.get("failures") or s.get("detail", ""))
    print("permissive control", out["permissive_control"].get("status"), out["permissive_control"].get("not_allowed") or "")
    print("chrome", out["chrome"].get("status"), out["chrome"].get("failures") or "")
    return 0 if (all(s["status"] in ("pass", "blocked") for s in out["suites"]) and out["chrome"].get("status") in ("pass", "blocked")
                 and out["permissive_control"].get("status") in ("pass", "blocked")) else 1


if __name__ == "__main__":
    sys.exit(main())
