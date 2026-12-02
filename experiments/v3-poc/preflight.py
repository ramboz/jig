"""P1: preflight receipt. Probe-only: OS, Seatbelt, Docker + local image digest, node/python/Chrome,
Copilot CLI (version under the candidate-style profile) and the no-credential proxy probe, servo/jig builds.
No model call is ever made. A missing executable/backend yields `blocked` naming the failing probe.

    python3 experiments/v3-poc/preflight.py [--json OUT]
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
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


# Deny-default CLI probe profile (Q3). Built from the shared fragments (seatbelt_base.sb + ancestor
# metadata) plus ONLY the permits below; each was proven needed by drop-one (test_q3_cli_profile.py):
# removing it makes at least one probe fail. Deliberately absent (refused, recorded in the receipt):
# com.apple.SecurityServer / trustd mach lookups, keychain + preferences reads, the operator home, git exec.
# Consequence (finding): inside this profile the CLI cannot complete a TLS handshake (no native trust
# store); see docs/specs/125-v3-poc/evidence/c3/transport-finding.md.
CLI_PERMITS = ("exec-cli", "rw-temp", "proxy-port")


def cli_profile(cli_real: Path, work: Path, port: int, drop: str | None = None) -> str:
    import seatbelt
    q = seatbelt.q
    rules = {
        "exec-cli": f"(allow file-read* process-exec* (literal {q(cli_real)}))",
        "rw-temp": f"(allow file-read* file-write* (subpath {q(work)}))",
        "proxy-port": f'(allow network-outbound (remote ip "localhost:{port}"))',
    }
    parts = [seatbelt.base_fragment(), seatbelt.ancestor_metadata([cli_real, work])]
    parts += [r for k, r in rules.items() if k != drop]
    return "\n".join(parts) + "\n"


def cli_env(work: Path, port: int) -> dict:
    return {"PATH": "/usr/bin:/bin", "HOME": str(work / "home"), "COPILOT_HOME": str(work / "copilot-home"),
            "TMPDIR": str(work) + "/", "COPILOT_AUTO_UPDATE": "false", "COPILOT_PLUGIN_DIR_ONLY": "true",
            "COPILOT_SYSTEM_PROXY": "false",
            "HTTPS_PROXY": f"http://127.0.0.1:{port}", "HTTP_PROXY": f"http://127.0.0.1:{port}", "NO_PROXY": ""}


def _refused(since_s: int) -> list[str]:
    """Best-effort: operations the CLI attempted that the profile refused (unified log), summarised."""
    r = common.run(["/usr/bin/log", "show", "--last", f"{max(since_s, 5)}s", "--style", "compact", "--predicate",
                    'sender == "Sandbox" AND eventMessage CONTAINS "deny" AND eventMessage CONTAINS "copilot("'], timeout=60)
    out = set()
    for line in (r["stdout"] or "").splitlines():
        m = re.search(r"deny\(\d+\) (\S+) (.*)$", line)
        if m:
            out.add(_san(f"{m.group(1)} {m.group(2)}"))
    return sorted(out)[:40]


def _stub_proxy(port: int, seen: list):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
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
    return stop, t, srv


def run_cli_probes(cli_real: Path, work: Path, port: int, drop: str | None = None, skip_network: bool = False) -> dict:
    """Run --version, --help and (unless skipped) the no-credential start under the deny-default profile.
    Returns {probes:{name:{exit,...}}, failed:<first failing probe name or None>, connect_targets, ...}."""
    (work / "home" / ".config").mkdir(parents=True, exist_ok=True)
    (work / "copilot-home").mkdir(exist_ok=True)
    prof = work / "cli.sb"
    prof.write_text(cli_profile(cli_real, work, port, drop))
    env = cli_env(work, port)
    base = [isolation.SANDBOX_EXEC, "-f", str(prof), str(cli_real)]
    res: dict = {"probes": {}, "failed": None, "connect_targets": [], "request_lines": 0}
    t0 = time.time()
    v = common.run([*base, "--version"], timeout=60, env=env, cwd=str(work / "home"))
    ok = v["exit"] == 0 and bool(v["stdout"].strip())
    res["probes"]["--version"] = {"exit": v["exit"], "ok": ok, "stdout_head": v["stdout"].strip().splitlines()[0] if ok else None,
                                  "stderr_head": _san(v["stderr"])[:120]}
    if not ok:
        res["failed"] = "--version"
    h = common.run([*base, "--help"], timeout=60, env=env, cwd=str(work / "home"))
    ok = h["exit"] == 0 and "Usage" in (h["stdout"] or "")
    res["probes"]["--help"] = {"exit": h["exit"], "ok": ok, "stderr_head": _san(h["stderr"])[:120]}
    if not ok and not res["failed"]:
        res["failed"] = "--help"
    if skip_network:
        res["refused"] = []
        return res
    seen: list[str] = []
    try:
        stop, th, srv = _stub_proxy(port, seen)
    except OSError as e:
        res["probes"]["no-credential-start"] = {"exit": None, "ok": False, "stderr_head": f"proxy port {port} unavailable: {e}"}
        res["failed"] = res["failed"] or "no-credential-start"
        return res
    try:
        r = common.run([*base, "-p", "offline preflight connectivity probe", "--no-auto-update", "--no-ask-user",
                        "--disable-builtin-mcps", "--output-format", "json", "--log-dir", str(work / "logs")],
                       timeout=45, env=env, cwd=str(work / "home"))
    finally:
        stop.set()
        th.join(2)
        srv.close()
    res["connect_targets"] = sorted({s.split(" ")[1] for s in seen if s.startswith("CONNECT ")})
    res["request_lines"] = len(seen)
    # ok = fails closed on authentication AND its egress attempt reached the stub proxy (proves the proxy-port permit)
    start_ok = (not r["timed_out"] and r["exit"] not in (None, 0) and bool(res["connect_targets"])
                and "uthentication" in ((r["stdout"] or "") + (r["stderr"] or "")))
    res["probes"]["no-credential-start"] = {
        "exit": r["exit"], "timed_out": r["timed_out"], "ok": start_ok,
        "output_head": _san(((r["stdout"] or "") + (r["stderr"] or ""))[:160]).replace("\n", " ")}
    if not start_ok and not res["failed"]:
        res["failed"] = "no-credential-start"
    res["refused"] = _refused(int(time.time() - t0) + 5)
    return res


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
        res = run_cli_probes(cli_real, work, port, skip_network=skip_network)
        vp = res["probes"]["--version"]
        ver.update(version=vp["stdout_head"], exit=vp["exit"], help_exit=res["probes"]["--help"]["exit"],
                   under_profile="seatbelt deny-default (CLI exec + temp dir rw + localhost proxy port only; "
                                 "no keychain/trust-store/operator-home access)")
        if res["failed"] in ("--version", "--help"):
            ver.update(status="blocked", detail=f"probe {res['failed']} failed under the deny-default profile (missing permit?): "
                                                f"{res['probes'][res['failed']]['stderr_head']}")
        if skip_network:
            return ver, {"status": "ok", "skipped": True, "detail": "network probe skipped by caller",
                         "model_call_made": False, "version": ver.get("version"), "exit": None, "connect_targets": []}
        sp = res["probes"]["no-credential-start"]
        probe = {"status": "ok", "version": ver.get("version"), "exit": sp["exit"], "timed_out": sp.get("timed_out"),
                 "connect_targets": res["connect_targets"], "request_lines": res["request_lines"], "model_call_made": False,
                 "egress": "stub 403 proxy was the only allowed egress; empty credentials",
                 "profile": "deny-default", "refused_attempts": res.get("refused", []),
                 "output_head": sp.get("output_head", sp.get("stderr_head", ""))}
        probe["egress_forwarded_requests"] = 0  # the stub proxy answers 403 to everything and forwards nothing
        if sp.get("timed_out") or sp["exit"] is None:
            probe.update(status="blocked", detail="CLI probe timed out / did not exit: inconclusive, not a pass")
        elif sp["exit"] == 0:
            probe.update(status="blocked", detail="CLI did not fail closed without credentials (unexpected)")
        elif not sp["ok"]:
            probe.update(status="blocked", detail="probe no-credential-start did not reach the authentication failure "
                                                  "under the deny-default profile (missing permit?)")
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
