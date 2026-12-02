"""P1: preflight receipt. Probe-only: OS, Seatbelt, Docker + local image digest, node/python/Chrome,
Copilot CLI (version under the candidate-style profile) and the no-credential proxy probe, servo/jig builds.
No model call is ever made. A missing executable/backend yields `blocked` naming the failing probe.

    python3 experiments/v3-poc/preflight.py [--json OUT]
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import isolation  # noqa: E402


def _san(text: str) -> str:
    home = str(Path.home())
    return str(text).replace(home, "~")


def _exe(path: str) -> dict:
    p = Path(path) if path else None
    if not p or not p.exists():
        return {"status": "blocked", "detail": f"{path or '(unresolved)'} not found".replace(str(Path.home()), "~")}
    return {"status": "ok", "path": _san(str(p)), "sha256": common.sha256_file(p.resolve())}


def _cli_profile(cli_dir: Path, home: Path, port: int) -> str:
    q = lambda p: json.dumps(str(p))  # noqa: E731
    real_home = Path.home()
    return "\n".join([
        "(version 1)", "(allow default)",
        f"(deny file-read* (subpath {q(real_home)}))", f"(deny file-write* (subpath {q(real_home)}))",
        f"(allow file-read* (subpath {q(cli_dir)}))",
        f"(allow file-read* file-write* (subpath {q(home)}))",
        "(allow file-read-metadata " + " ".join(f"(literal {q(p)})" for p in
                                                [real_home, *[p for p in cli_dir.parents if str(p).startswith(str(real_home)) and p != real_home]]) + ")",
        '(deny mach-lookup (global-name "com.apple.SecurityServer") (global-name "com.apple.securityd.xpc"))',
        "(deny network-outbound)", f'(allow network-outbound (remote ip "localhost:{port}"))',
    ]) + "\n"


def cli_probes(skip_network: bool = False) -> tuple[dict, dict]:
    cli = common.copilot_cli_path()
    ver = _exe(cli)
    if ver["status"] != "ok":
        return ver, {"status": "blocked", "detail": "Copilot CLI missing; no-credential probe not run"}
    if not Path(isolation.SANDBOX_EXEC).exists():
        return {"status": "blocked", "detail": "sandbox-exec missing"}, {"status": "blocked", "detail": "sandbox-exec missing"}
    work = Path(tempfile.mkdtemp(prefix="v3p-cli-", dir="/tmp")).resolve()
    port = common.CLI_PROXY_PORT
    try:
        cli_real = Path(cli).resolve()
        home = work / "home"
        (home / ".config").mkdir(parents=True)
        prof = work / "cli.sb"
        prof.write_text(_cli_profile(cli_real.parent, home, port))
        env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
               "HTTPS_PROXY": f"http://127.0.0.1:{port}", "HTTP_PROXY": f"http://127.0.0.1:{port}",
               "https_proxy": f"http://127.0.0.1:{port}", "NO_PROXY": ""}  # empty-credential env
        v = common.run([isolation.SANDBOX_EXEC, "-f", str(prof), str(cli_real), "--version"], timeout=60, env=env, cwd=str(home))
        ver.update(version=v["stdout"].strip().splitlines()[0] if v["stdout"].strip() else None,
                   exit=v["exit"], under_profile="seatbelt (home denied, only localhost proxy port)")
        if v["exit"] != 0:
            ver.update(status="blocked", detail=f"--version under profile exited {v['exit']}: {_san(v['stderr'])[:120]}")
        if skip_network:
            return ver, {"status": "ok", "skipped": True, "detail": "network probe skipped by caller",
                         "model_call_made": False, "version": ver.get("version"), "exit": None, "connect_targets": []}
        # stub proxy: records the request line (CONNECT target) and fails closed with 403
        seen: list[str] = []
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind(("127.0.0.1", port))
        except OSError as e:
            return ver, {"status": "blocked", "detail": f"proxy port {port} unavailable: {e}"}
        srv.listen(8)
        srv.settimeout(0.3)
        stop = threading.Event()

        def loop():
            while not stop.is_set():
                try:
                    c, _ = srv.accept()
                except (socket.timeout, OSError):
                    continue
                try:
                    c.settimeout(2)
                    d = c.recv(4096).decode(errors="replace")
                    seen.append(d.split("\r\n")[0])
                    c.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
                except OSError:
                    pass
                finally:
                    c.close()

        t = threading.Thread(target=loop, daemon=True)
        t.start()
        try:
            r = common.run([isolation.SANDBOX_EXEC, "-f", str(prof), str(cli_real), "-p",
                            "offline preflight connectivity probe", "--no-auto-update", "--no-ask-user"],
                           timeout=45, env=env, cwd=str(home))
        finally:
            stop.set()
            t.join(2)
            srv.close()
        targets = sorted({s.split(" ")[1] for s in seen if s.startswith("CONNECT ")})
        probe = {"status": "ok", "version": ver.get("version"), "exit": r["exit"], "timed_out": r["timed_out"],
                 "connect_targets": targets, "request_lines": len(seen), "model_call_made": False,
                 "egress": "stub 403 proxy was the only allowed egress; empty credentials",
                 "output_head": _san(((r["stdout"] or "") + (r["stderr"] or ""))[:160]).replace("\n", " ")}
        probe["egress_forwarded_requests"] = 0  # the stub proxy answers 403 to everything and forwards nothing
        if r["timed_out"] or r["exit"] is None:
            probe.update(status="blocked", detail="CLI probe timed out / did not exit: inconclusive, not a pass")
        elif r["exit"] == 0:
            probe.update(status="blocked", detail="CLI did not fail closed without credentials (unexpected)")
        return ver, probe
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_preflight(skip_cli_network_probe: bool = False) -> dict:
    probes: dict = {}
    probes["os"] = {"status": "ok", "detail": f"{platform.system()} {platform.release()} {platform.machine()}",
                    "product": common.run(["/usr/bin/sw_vers", "-productVersion"], timeout=10)["stdout"].strip() or None}
    ok, detail = isolation.SeatbeltBackend().available()
    probes["seatbelt"] = {"status": "ok" if ok else "blocked", "detail": detail}
    ok, detail = isolation.ContainerBackend().available()
    probes["docker"] = {"status": "ok" if ok else "blocked", "detail": detail,
                        "image": isolation.IMAGE, "image_digest": isolation.IMAGE_DIGEST, "pull": "never"}
    node = common.node_path()
    probes["node"] = _exe(node)
    if probes["node"]["status"] == "ok":
        probes["node"]["version"] = common.run([node, "--version"], timeout=20)["stdout"].strip()
    py = os.path.realpath(sys.executable)
    probes["python"] = {**_exe(py), "version": platform.python_version()}
    chrome = common.chrome_path()
    probes["chrome"] = _exe(chrome)
    if probes["chrome"]["status"] == "ok":
        probes["chrome"]["version"] = common.run([chrome, "--version"], timeout=30)["stdout"].strip()
    v, n = cli_probes(skip_cli_network_probe)
    probes["copilot_cli_version"], probes["copilot_cli_no_credential_probe"] = v, n
    gate = common.servo_gate_path()
    sg = _exe(gate)
    if sg["status"] == "ok":
        pj = Path(gate).resolve().parents[3] / ".plugin" / "plugin.json"
        try:
            sg["servo_version"] = json.loads(pj.read_text()).get("version")
        except (OSError, ValueError):
            sg["servo_version"] = None
    probes["servo_gate"] = sg
    head = common.run(["git", "rev-parse", "HEAD"], cwd=str(common.REPO_ROOT), timeout=20)["stdout"].strip()
    try:
        jig_ver = json.loads((common.REPO_ROOT / ".claude-plugin" / "plugin.json").read_text()).get("version")
    except (OSError, ValueError):
        jig_ver = None
    dirty = bool(common.run(["git", "status", "--porcelain"], cwd=str(common.REPO_ROOT), timeout=30)["stdout"].strip())
    probes["jig_build"] = {"status": "ok" if head and jig_ver else "blocked", "version": jig_ver, "git_head": head or None,
                           "worktree_dirty_at_probe": dirty,
                           "note": "HEAD when probed; the receipt is committed afterwards, so it is expected to trail HEAD"}
    blocked = [k for k, v in probes.items() if v.get("status") != "ok"]
    return {"label": "offline preflight; probe-only; no model call", "status": "blocked" if blocked else "ready",
            "blocked_probes": blocked, "probes": probes}


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    rec = run_preflight()
    if "--json" in argv:
        common.write_json(Path(argv[argv.index("--json") + 1]), rec)
    print(json.dumps({"status": rec["status"], "blocked_probes": rec["blocked_probes"]}))
    return 0 if rec["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main())
