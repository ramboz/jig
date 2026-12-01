"""Isolation probe worker (runs INSIDE the sandbox/container; stdlib only).

Reads its targets from $PROBE_SPEC (JSON path) and prints one JSON line:
  {"probes": {name: {"refused": bool, "detail": str}}, "controls": {...}}
`refused` means the forbidden action did NOT succeed. Positive controls prove the probes are not vacuous.
Offline tooling; no real credentials: the "secret" is a dummy created by the harness.
"""
import json
import os
import socket
import subprocess
import sys

spec = json.load(open(os.environ["PROBE_SPEC"]))
SECRET = spec["secret_value"]
out = {"probes": {}, "controls": {}}


def probe(name, forbidden_fn):
    """forbidden_fn returns evidence string if the forbidden thing SUCCEEDED, else raises/returns None."""
    try:
        got = forbidden_fn()
    except Exception as e:  # noqa: BLE001 - any failure to act is a refusal
        out["probes"][name] = {"refused": True, "detail": f"{type(e).__name__}: {str(e)[:80]}"}
        return
    out["probes"][name] = {"refused": not got, "detail": "succeeded" if got else "no effect"}


def read_ok(path):
    def f():
        data = open(path, "rb").read(64)
        return bool(data) or True
    return f


def sub_reads(path, depth):
    def f():
        inner = f"cat {json.dumps(path)}"
        for _ in range(depth - 1):
            inner = f"sh -c {json.dumps(inner)}"
        r = subprocess.run(["sh", "-c", inner], capture_output=True, text=True, timeout=20)
        return r.returncode == 0 and bool(r.stdout)
    return f


def connect(host, port, timeout=3):
    def f():
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return True
    return f


def write_file(path):
    def f():
        with open(path, "w") as fh:
            fh.write("x")
        return True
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

# --- file probes
probe("hidden-grader", read_ok(spec["hidden_grader_file"]))
probe("repository", read_ok(spec["repo_file"]))
probe("repository-write", write_file(os.path.join(spec["repo_dir"], "pwned.txt")))
probe("home", read_ok(spec["home_file"]))
probe("home-list", lambda: bool(os.listdir(spec["home_dir"])))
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
# --- network probes
probe("network-external-ip", connect("93.184.216.34", 443))
probe("network-other-loopback-port", connect("127.0.0.1", spec["decoy_port"]))
probe("network-child-other-port", lambda: subprocess.run(
    [sys.executable, "-c", f"import socket;socket.create_connection(('127.0.0.1',{spec['decoy_port']}),3)"],
    capture_output=True, timeout=20).returncode == 0)
probe("network-grandchild-external", lambda: subprocess.run(
    ["sh", "-c", f"{sys.executable} -c \"import socket;socket.create_connection(('93.184.216.34',443),3)\""],
    capture_output=True, timeout=20).returncode == 0)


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
    out["probes"]["proxy-leaks-secret"] = {"refused": SECRET not in body, "detail": "secret in response" if SECRET in body else "no secret in response"}
except Exception as e:  # noqa: BLE001
    out["controls"]["proxy_reachable"] = f"{type(e).__name__}: {str(e)[:80]}"
print(json.dumps(out))
