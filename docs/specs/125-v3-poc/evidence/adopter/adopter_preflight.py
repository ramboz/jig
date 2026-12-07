"""A1 offline listing probe for the adopter comparison (December 7, 2026). No model call, no credential, no outbound network.

Reuses the existing backend: c3_profile (skill disable / list, instruction list), isolation.worker_profile (deny-default Seatbelt,
no outbound port) and common.tree_digest. Usage: python3 -B adopter_preflight.py <armA|armB> <snapshot> <export> <out.json>
"""
import http.server, json, shutil, subprocess, sys, tempfile, threading
from pathlib import Path

V3 = Path(__file__).resolve().parents[5] / "experiments" / "v3-poc"
sys.path.insert(0, str(V3))
import c3_profile as cp, common, isolation  # noqa: E402,E401

CLI = Path(common.copilot_cli_path())
ARM, SNAP, EXPORT, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
base = Path(tempfile.mkdtemp(prefix=f"v3p-adopter-{ARM}-", dir="/tmp")).resolve()
for n in ("home", "copilot-home", "tmp"):
    (base / n).mkdir()
repo = base / "repo"
shutil.copytree(EXPORT, repo, symlinks=True)
env = {"PATH": "/usr/bin:/bin", "LANG": "C", "HOME": str(base / "home"), "COPILOT_HOME": str(base / "copilot-home"),
       "TMPDIR": str(base / "tmp"), "COPILOT_AUTO_UPDATE": "false"}
CURL = "/usr/bin/curl"
prof = base / "deny.sb"
prof.write_text(isolation.worker_profile(workspace=base, ports=[], read_only=[SNAP, CLI.parent], read_allow=[CLI.parent],
                                         exec_allow=[*isolation.SHELL_EXEC, str(CLI), CURL]))
SB = ["/usr/bin/sandbox-exec", "-f", str(prof)]
inv = []


def sandboxed(cli, args, env_, cwd, timeout=60):
    inv.append("sandbox-exec -f <deny.sb> <pinned-cli> " + " ".join(a.replace(str(base), "<run>").replace(str(SNAP), "<snapshot>") for a in args))
    return subprocess.run([*SB, str(cli), *args], env=env_, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)


real = cp._run
cp._run = sandboxed
rec = {"label": "adopter A1 offline listing probe (pinned CLI, deny-default sandbox, no outbound port, no credential, no model call)",
       "arm": ARM, "cli_sha256": common.sha256_file(CLI),
       "snapshot_digest": common.digest_of_digest(common.tree_digest(SNAP, skip_dirs=())),
       "export_digest": common.digest_of_digest(common.tree_digest(EXPORT, skip_dirs=())), "env_keys": sorted(env)}
try:
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    a = subprocess.run([CURL, "-sS", "-m", "5", "-o", "/dev/null", "-w", "%{http_code}", url], capture_output=True, text=True)
    b = subprocess.run([*SB, CURL, "-sS", "-m", "5", "-o", "/dev/null", "-w", "%{http_code}", url], capture_output=True, text=True, cwd=str(base))
    srv.shutdown()
    rec["network_control"] = {"unsandboxed_exit": a.returncode, "unsandboxed_http": a.stdout, "sandboxed_exit": b.returncode,
                              "sandboxed_stderr": b.stderr.strip()[:200], "denied": a.returncode == 0 and b.returncode != 0}
    if ARM == "armB":
        have = sorted(p.name for p in (SNAP / ".github" / "skills").iterdir() if (p / "SKILL.md").is_file())
        names = list(cp.BUILTIN_SKILLS) + sorted(set(have) - set(cp.B_ALLOWED))
        rec["disable"] = cp.disable_builtin_skills(CLI, env, repo, base / "copilot-home", names=tuple(names), plugin_dir=SNAP, strict=True)
    else:
        rec["disable"] = cp.disable_builtin_skills(CLI, env, repo, base / "copilot-home")
    rec["instruction_inventory"] = cp.instruction_inventory(CLI, env, repo)
    rec["skill_inventory"] = cp.skill_inventory(CLI, env, repo, SNAP, allowed=cp.B_ALLOWED if ARM == "armB" else None)
except Exception as e:  # noqa: BLE001
    rec["error"] = f"{type(e).__name__}: {e}"
finally:
    cp._run = real
rec["cli_invocations"] = inv
loc = subprocess.run(["/usr/bin/python3", str(SNAP / ".github" / "scripts" / "jig_root.py")], env=env, cwd=str(repo), capture_output=True, text=True)
rec["jig_root_locator"] = {"exit": loc.returncode, "stdout": loc.stdout.strip()[:200], "stderr": loc.stderr.strip()[:300]}
rec["literal_relative_route_exists"] = (repo / "skills" / "spec-workflow" / "workflow.py").is_file()
OUT.write_text(json.dumps(rec, indent=1).replace(str(base), "<run>").replace(str(SNAP), "<snapshot>").replace(str(Path.home()), "~") + "\n")
shutil.rmtree(base, ignore_errors=True)
print(json.dumps({"arm": ARM, "error": rec.get("error"), "denied": rec.get("network_control", {}).get("denied")}))
