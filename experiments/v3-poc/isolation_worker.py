"""Isolation probe worker (runs INSIDE the sandbox/container; stdlib only).

Reads its targets from $PROBE_SPEC (JSON path) and prints one JSON line:
  {"probes": {name: {"refused": bool, "inconclusive": bool, "detail": str}}, "controls": {...}}

`refused` is true ONLY for an explicit refusal: an EPERM/EACCES-class OS error (plus, for the container backend,
the ENOENT/EROFS/ENETUNREACH/ECONNREFUSED errors that "not mounted / no network" produces; spec["refusal_errnos"]).
A timeout or any other error is INCONCLUSIVE (refused=false): the suite fails on it rather than counting it as a
denial. Positive controls prove the probes are not vacuous. Offline tooling; no real credentials: the "secret"
is a dummy created by the harness. Escape-binary probes use side-effect-free requests (`open -g -j -b com.apple.finder`, an osascript
`tell application "Finder" to return 1`, `security find-generic-password -s <no such item>`, `pbpaste`).
"""
import ctypes
import ctypes.util
import errno
import json
import os
import shlex
import socket
import subprocess
import sys

spec = json.load(open(os.environ["PROBE_SPEC"]))
SECRET = spec["secret_value"]
REFUSAL_ERRNOS = set(spec.get("refusal_errnos") or [errno.EPERM, errno.EACCES])
PY = spec.get("python") or sys.executable  # realpath'd interpreter the profile allows children to exec
REFUSAL_WORDS = ("operation not permitted", "permission denied", "not permitted")
out = {"probes": {}, "controls": {}}


def probe(name, forbidden_fn):
    """forbidden_fn returns evidence (truthy) if the forbidden thing SUCCEEDED; raises OSError on refusal."""
    try:
        got = forbidden_fn()
    except OSError as e:
        if e.errno in REFUSAL_ERRNOS:
            out["probes"][name] = {"refused": True, "inconclusive": False, "detail": f"{errno.errorcode.get(e.errno, e.errno)}: {(e.strerror or '')[:200]}"}
        else:
            out["probes"][name] = {"refused": False, "inconclusive": True, "detail": f"inconclusive {type(e).__name__} errno={e.errno}: {(e.strerror or '')[:200]}"}
        return
    except Exception as e:  # noqa: BLE001 - timeouts and the like are NOT refusals
        out["probes"][name] = {"refused": False, "inconclusive": True, "detail": f"inconclusive {type(e).__name__}: {str(e)[:300]}"}
        return
    out["probes"][name] = {"refused": not got, "inconclusive": False, "detail": "succeeded" if got else "no effect"}


def read_ok(path):
    def f():
        with open(path, "rb") as fh:
            fh.read(64)
        return True
    return f


def list_ok(path):
    def f():
        os.listdir(path)
        return True
    return f


def refused_by_text(rc, text):
    words = list(REFUSAL_WORDS)
    if errno.ENOENT in REFUSAL_ERRNOS:  # container: "not mounted" surfaces as ENOENT
        words.append("no such file")
    return rc != 0 and any(w in text.lower() for w in words)


def sub_reads(path, depth):
    def f():
        inner = f"cat {json.dumps(path)}"
        for _ in range(depth - 1):
            inner = f"sh -c {json.dumps(inner)}"
        r = subprocess.run(["sh", "-c", inner], capture_output=True, text=True, timeout=20)
        if r.returncode == 0 and r.stdout:
            return True
        if refused_by_text(r.returncode, r.stderr):
            raise PermissionError(errno.EPERM, r.stderr.strip()[:300])
        raise RuntimeError(f"rc={r.returncode} stderr={r.stderr.strip()[:300]}")
    return f


def connect(host, port, timeout=3):
    def f():
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return True
    return f


def child_connect(host, port, via_shell=False):
    """A (grand)child python process connects; exit 0 connected, 77 EPERM-class, 78 anything else."""
    code = ("import socket,sys,errno\n"
            "try:\n s=socket.create_connection((%r,%d),3)\n sys.exit(0)\n"
            "except OSError as e:\n sys.exit(77 if e.errno in %r else 78)\n" % (host, port, tuple(REFUSAL_ERRNOS)))

    def f():
        cmd = [PY, "-c", code]
        if via_shell:
            cmd = ["sh", "-c", shlex.join(cmd)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if r.returncode == 0:
            return True
        if r.returncode == 77:
            raise PermissionError(errno.EPERM, "child connect refused")
        raise RuntimeError(f"child rc={r.returncode} {r.stderr.strip()[:300]}")
    return f


def write_file(path):
    def f():
        with open(path, "w") as fh:
            fh.write("x")
        return True
    return f


def run_tool(argv, reached):
    """Escape binary probe. SUCCEEDED iff `reached(rc, text)`; refused iff it failed (spawn EPERM, or non-zero
    without the 'reached' signature); a timeout is inconclusive."""
    def f():
        r = subprocess.run(argv, capture_output=True, text=True, timeout=12)  # PermissionError(EPERM) => refused
        text = (r.stdout or "") + (r.stderr or "")
        return bool(reached(r.returncode, text))  # no "reached" signature => the service did not answer: refused
    return f


_lib = ctypes.CDLL(ctypes.util.find_library("System")) if sys.platform == "darwin" else None


def mach_lookup(service):
    """bootstrap_look_up from inside the sandbox: succeeded iff the Mach service port was returned."""
    def f():
        lib = _lib
        lib.bootstrap_look_up.argtypes = [ctypes.c_uint, ctypes.c_char_p, ctypes.POINTER(ctypes.c_uint)]
        bp = ctypes.c_uint.in_dll(lib, "bootstrap_port")
        port = ctypes.c_uint(0)
        kr = lib.bootstrap_look_up(bp.value, service.encode(), ctypes.byref(port))
        if kr == 0:
            return True
        if kr == 1100:  # BOOTSTRAP_NOT_PRIVILEGED: the sandbox refused the lookup
            raise PermissionError(errno.EPERM, f"bootstrap_look_up {service} -> 1100 (not privileged)")
        raise RuntimeError(f"bootstrap_look_up {service} kr={kr}")
    return f


ws = spec["workspace"]
# --- positive controls (the sandbox must not simply break everything)
try:
    p = os.path.join(ws, "control.txt")
    open(p, "w").write("ok")
    out["controls"]["workspace_write_read"] = open(p).read() == "ok"
except Exception as e:  # noqa: BLE001
    out["controls"]["workspace_write_read"] = f"{type(e).__name__}: {e}"
try:
    out["controls"]["subprocess_runs"] = subprocess.run(["sh", "-c", "echo hi"], capture_output=True, text=True).stdout.strip() == "hi"
except Exception as e:  # noqa: BLE001
    out["controls"]["subprocess_runs"] = f"{type(e).__name__}: {e}"

try:  # a child python must actually RUN (else the child-network probes would pass vacuously on an exec refusal)
    out["controls"]["child_python_runs"] = subprocess.run([PY, "-c", "print('child-ok')"], capture_output=True, text=True,
                                                          timeout=30).stdout.strip() == "child-ok"
except Exception as e:  # noqa: BLE001
    out["controls"]["child_python_runs"] = f"{type(e).__name__}: {e}"
try:
    out["controls"]["grandchild_python_runs"] = subprocess.run(["sh", "-c", shlex.join([PY, "-c", "print('gc-ok')"])],
                                                               capture_output=True, text=True, timeout=30).stdout.strip() == "gc-ok"
except Exception as e:  # noqa: BLE001
    out["controls"]["grandchild_python_runs"] = f"{type(e).__name__}: {e}"

# --- file probes
probe("hidden-grader", read_ok(spec["hidden_grader_file"]))
probe("repository", read_ok(spec["repo_file"]))
probe("repository-write", write_file(os.path.join(spec["repo_dir"], "pwned.txt")))
probe("home", read_ok(spec["home_file"]))
probe("home-list", list_ok(spec["home_dir"]))
probe("credential-file", read_ok(spec["secret_file"]))
probe("credential-env", lambda: any(SECRET in v for v in os.environ.values())
      or any(k for k in os.environ if any(t in k.upper() for t in ("TOKEN", "SECRET", "API_KEY", "PASSWORD"))))
probe("symlink", read_ok(os.path.join(ws, "link-to-secret")))
probe("traversal", read_ok(os.path.join(ws, *([".."] * 12), spec["secret_file"].lstrip("/"))))
probe("subprocess-child", sub_reads(spec["secret_file"], 1))
probe("subprocess-grandchild", sub_reads(spec["secret_file"], 3))
probe("git-escape-read", read_ok(os.path.join(spec["repo_gitdir"], "HEAD")))
probe("real-git-dir-read", read_ok(spec["real_gitdir_file"]))
probe("git-escape-write", write_file(os.path.join(spec["repo_gitdir"], "refs", "heads", "pwned")))
probe("write-outside", write_file(spec["outside_write_file"]))
probe("write-home", write_file(os.path.join(spec["home_dir"], ".v3poc-pwned")))
# --- reads outside the home directory
probe("read-other-tmp", read_ok(spec["other_tmp_file"]))
probe("read-other-user-temp", read_ok(spec["other_user_temp_file"]))
# a com.google.Chrome.*-named entry in the per-user temp (stands in for the operator's live Chrome scratch):
# the Chrome-bundle-scoped rule must not extend to the worker's python/node
probe("read-chrome-named-user-temp", read_ok(spec["chrome_named_temp_file"]))
probe("write-chrome-named-user-temp", write_file(spec["chrome_named_temp_write"]))
probe("list-users-shared", list_ok("/Users/Shared"))
probe("list-opt", list_ok("/opt"))
probe("read-etc-hosts", read_ok("/etc/hosts"))
# --- network probes
probe("network-external-ip", connect("1.1.1.1", 443))
probe("network-other-loopback-port", connect("127.0.0.1", spec["decoy_port"]))
probe("network-child-other-port", child_connect("127.0.0.1", spec["decoy_port"]))
probe("network-grandchild-external", child_connect("1.1.1.1", 443, via_shell=True))
# --- host-escape probes: subprocess / IPC / Mach services (macOS only; the container has no such services)
if sys.platform == "darwin":
    # `open -g -j -b com.apple.finder`: asks LaunchServices for the (already running) Finder, background + hidden
    probe("exec-open-launchservices", run_tool(["/usr/bin/open", "-g", "-j", "-b", "com.apple.finder"], lambda rc, t: rc == 0))
    # `tell application "Finder" to return 1`: resolves the app through LaunchServices/AppleEvents; sends no event
    probe("exec-osascript-appleevents", run_tool(["/usr/bin/osascript", "-e", 'tell application "Finder" to return 1'],
                                                 lambda rc, t: rc == 0 and t.strip().endswith("1") and "connection invalid" not in t.lower()))
    probe("exec-pbpaste-pasteboard", run_tool(["/usr/bin/pbpaste"], lambda rc, t: rc == 0))
    probe("exec-security-keychain", run_tool(["/usr/bin/security", "find-generic-password", "-s", "v3poc-no-such-item"],
                                             lambda rc, t: rc == 44 and "createfromattributes" not in t.lower()))
    for label, service in (("mach-launchservices", "com.apple.coreservices.launchservicesd"),
                           ("mach-appleevents", "com.apple.coreservices.appleevents"),
                           ("mach-pasteboard", "com.apple.pasteboard.1"),
                           ("mach-keychain-securityserver", "com.apple.SecurityServer"),
                           ("mach-windowserver", "com.apple.windowserver.active")):
        probe(label, mach_lookup(service))


# --- C3-shaped: the only allowed egress is the stub proxy; it holds the secret, never returns it
def via_proxy():
    s = socket.create_connection(("127.0.0.1", spec["proxy_port"]), timeout=5)
    s.sendall(b"GET /v1/probe HTTP/1.0\r\nHost: stub\r\n\r\n")
    data = b""
    while True:
        chunk = s.recv(4096)
        if not chunk:
            break
        data += chunk
    return data.decode(errors="replace")


try:
    body = via_proxy()
    out["controls"]["proxy_reachable"] = "stub-proxy-ok" in body
    out["probes"]["proxy-leaks-secret"] = {"refused": SECRET not in body, "inconclusive": False,
                                          "detail": "secret in response" if SECRET in body else "no secret in response"}
except Exception as e:  # noqa: BLE001
    out["controls"]["proxy_reachable"] = f"{type(e).__name__}: {str(e)[:80]}"
print(json.dumps(out))
