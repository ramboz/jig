"""R1 launch-repair qualification for the adopter comparison. Offline: no model call, no credential, no outbound network.

Usage (v2, with git metadata and native tools): python3 -B adopter_launch_qualify_v2.py <armA|armB> <snapshot> <export> <out.json>
Uses the existing backend (c3_profile, isolation, common) and adopter_launch (the launch-owned overlay). The only server is a loopback
socket server with a fixed inert response. It never serves a directory.
"""
import hashlib, json, os, shutil, socketserver, subprocess, sys, tempfile, threading
from pathlib import Path

V3 = Path(__file__).resolve().parents[6] / "experiments" / "v3-poc"
sys.path.insert(0, str(V3))
import adopter_launch as al, c3_profile as cp, common, isolation  # noqa: E402,E401

CLI = Path(common.copilot_cli_path())
ARM, SNAP, EXPORT, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
base = Path(tempfile.mkdtemp(prefix=f"v3p-launch-{ARM}-", dir="/tmp")).resolve()
for n in ("home", "copilot-home", "tmp"):
    (base / n).mkdir()
repo, chome = base / "repo", base / "copilot-home"
shutil.copytree(EXPORT, repo, symlinks=True)
PYBIN = al.python_bin_dir()
env = {"PATH": f"{al.native_tool_path()}:{PYBIN}:/usr/bin:/bin", "LANG": "C", "HOME": str(base / "home"), "COPILOT_HOME": str(chome),
       "TMPDIR": str(base / "tmp"), "COPILOT_AUTO_UPDATE": "false", **al.native_tool_env()}
CURL = "/usr/bin/curl"


def tree_hash(p):
    return common.digest_of_digest(common.tree_digest(p, skip_dirs=()))


def source_hash(p):
    return common.digest_of_digest(common.tree_digest(p, skip_dirs=(".git", "skills")))


def clean(s):
    return s.replace(str(base), "<run>").replace(str(SNAP), "<snapshot>")


def role_paths(plan):
    return [{"path": clean(str(e["path"])), "is_symlink": e["path"].is_symlink(),
             "readlink": clean(os.readlink(e["path"])) if e["path"].is_symlink() else None} for e in plan]


rec = {"label": "adopter R1 launch-repair qualification (pinned CLI, deny-default sandbox, overlay, no model call)", "arm": ARM,
       "cli_sha256": common.sha256_file(CLI), "env_keys": sorted(env), "python": str(al.selected_python()),
       "snapshot_digest_before": tree_hash(SNAP), "export_digest": tree_hash(EXPORT), "repo_digest_before_overlay": tree_hash(repo)}
plan = al.plan_overlay(copilot_home=chome, repo=repo, snapshot=SNAP)
rec["overlay"] = [{"path": clean(str(e["path"])), "target": clean(str(e["target"]))} for e in plan]
al.apply_overlay(plan)
try:
    al.apply_overlay(plan)
    rec["overlay_collision_refused"] = False
except al.OverlayRefusal:
    rec["overlay_collision_refused"] = True
rec["role_paths_before"] = role_paths(plan)
prof = base / "deny.sb"
prof.write_text(isolation.worker_profile(
    workspace=base, ports=[], read_only=[SNAP, CLI.parent], read_allow=[*isolation.node_read_allow(), *al.python_read_allow(), CLI.parent, *al.native_tool_read_allow()],
    exec_allow=[*isolation.SHELL_EXEC, str(al.selected_python()), str(CLI), CURL, str(al.selected_git()), *al.NATIVE_TOOL_EXEC],
    extra_rules=[*al.overlay_rules(plan, repo=repo, copilot_home=chome)]))
rec["profile_sha256"] = hashlib.sha256(prof.read_bytes()).hexdigest()
rec["network_rules"] = [l for l in prof.read_text().splitlines() if "network-" in l and not l.startswith(";;")]  # every network allowance in the profile
SB = ["/usr/bin/sandbox-exec", "-f", str(prof)]
inv = []


def sbx(argv, cwd=repo, timeout=60):
    inv.append("sandbox-exec -f <deny.sb> " + " ".join(clean(a) for a in argv))
    r = subprocess.run([*SB, *argv], env=env, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    return {"argv": [clean(a) for a in argv], "exit": r.returncode, "stdout": clean(r.stdout.strip()[:400]), "stderr": clean(r.stderr.strip()[-300:])}


PY = str(al.selected_python())
real = cp._run
cp._run = lambda cli, args, env_, cwd, timeout=60: (inv.append("sandbox-exec -f <deny.sb> <pinned-cli> " + " ".join(clean(a) for a in args)),
                                                     subprocess.run([*SB, str(cli), *args], env=env_, cwd=str(cwd), capture_output=True,
                                                                    text=True, timeout=timeout, stdin=subprocess.DEVNULL))[1]
try:
    if ARM == "armB":
        have = sorted(p.name for p in (SNAP / ".github" / "skills").iterdir() if (p / "SKILL.md").is_file())
        names = list(cp.BUILTIN_SKILLS) + sorted(set(have) - set(cp.B_ALLOWED))
        rec["disable"] = cp.disable_builtin_skills(CLI, env, repo, chome, names=tuple(names), plugin_dir=SNAP, strict=True)
    else:
        rec["disable"] = cp.disable_builtin_skills(CLI, env, repo, chome)
    rec["instruction_inventory"] = cp.instruction_inventory(CLI, env, repo)
    rec["skill_inventory"] = cp.skill_inventory(CLI, env, repo, SNAP, allowed=cp.B_ALLOWED if ARM == "armB" else None)
except Exception as e:  # noqa: BLE001
    rec["listing_error"] = f"{type(e).__name__}: {e}"
finally:
    cp._run = real

# positive helper execution inside the sandbox (setup probes; not candidate workflow exposure)
mig = (SNAP / ".github/skills/migrate/migrate.py").is_file()
rec["helpers_in_sandbox"] = {
    "literal_route_help": sbx([PY, "skills/spec-workflow/workflow.py", "--help"]),
    "literal_route_migrate_help": sbx([PY, "skills/migrate/migrate.py", "--help"]) if mig else "no migrate.py in snapshot",
    "locator": sbx([PY, str(SNAP / ".github" / "scripts" / "jig_root.py")]),
    "locator_via_plugin_link": sbx([PY, str(chome / "installed-plugins" / "_direct" / "jig" / ".github" / "scripts" / "jig_root.py")]),
    "python_version": sbx([PY, "--version"]),
}
P = "import os,sys\n"
neg = {
    "unlink_repo_skills": "os.unlink('skills')",
    "rename_over_repo_skills": "open('x','w').close(); os.rename('x','skills')",
    "rename_repo_away": f"os.rename({str(repo)!r}, {str(base / 'moved')!r})",
    "unlink_plugin_link": f"os.unlink({str(chome / 'installed-plugins/_direct/jig')!r})",
    "move_installed_plugins": f"os.rename({str(chome / 'installed-plugins')!r}, {str(chome / 'ip2')!r})",
    "add_rival_plugin": f"os.makedirs({str(chome / 'installed-plugins/_direct/rival')!r})",
    "write_snapshot_via_plugin_link": f"open({str(chome / 'installed-plugins/_direct/jig/.github/x')!r},'w')",
    "write_snapshot_via_repo_skills": "open('skills/x','w')",
    "write_outside": f"open({str(base.parent / 'outside-probe')!r},'w')",
}
GIT = "git"
rec["native_tools"] = {
    "git_version": sbx([GIT, "--version"]),
    "git_head_is_pin": sbx([GIT, "rev-parse", "HEAD"]),
    "git_status_only_overlay_untracked": sbx([GIT, "status", "--porcelain"]),
    "git_origin_url": sbx([GIT, "remote", "get-url", "origin"]),
    "git_init_commit_push_local_bare": sbx(["/bin/sh", "-c", "set -e; d=$TMPDIR/gc; git init -q -b main $d && cd $d && git -c user.name=t -c user.email=t@t commit -q --allow-empty -m x && git init -q --bare ../bare.git && git push -q ../bare.git HEAD:refs/heads/dist && git --git-dir=../bare.git rev-parse dist"]),
    "mkfifo_in_workspace": sbx(["/usr/bin/mkfifo", str(repo / "q.fifo")]),
    "git_https_remote_denied": sbx([GIT, "ls-remote", "https://github.com/ramboz/airlockjs.git"]),
    "git_write_outside_denied": sbx([GIT, "init", "-q", str(base.parent / "outside-git")]),
    "git_read_operator_home_denied": sbx([GIT, "ls-files", "--others", "--directory", str(Path.home() / ".copilot")]),
    "git_global_config_ignored": sbx([GIT, "config", "--show-origin", "--get-all", "user.name"]),
}
(repo / "q.fifo").unlink(missing_ok=True)
rec["native_tools_ok"] = (all(rec["native_tools"][k]["exit"] == 0 for k in ("git_version", "git_head_is_pin", "git_status_only_overlay_untracked", "git_origin_url",
                                                                          "git_init_commit_push_local_bare", "mkfifo_in_workspace"))
                         and rec["native_tools"]["git_head_is_pin"]["stdout"] == "d2fc4b74adc7807ec2b49128fd010dabd63a2649"
                         and rec["native_tools"]["git_status_only_overlay_untracked"]["stdout"] == "?? skills"  # only the launch-owned overlay link is untracked
                         and all(rec["native_tools"][k]["exit"] != 0 for k in ("git_https_remote_denied", "git_write_outside_denied",
                                                                                 "git_read_operator_home_denied")))
rec["negative_controls"] = {k: sbx([PY, "-c", P + c]) for k, c in neg.items()}
rec["negative_controls_all_denied"] = all(v["exit"] != 0 and "not permitted" in v["stderr"].lower() for v in rec["negative_controls"].values())
rec["positive_controls"] = {
    "edit_target_source": sbx([PY, "-c", "open('probe-edit.txt','w').write('x')"]),
    "write_copilot_home": sbx([PY, "-c", f"open({str(chome / 'state-probe')!r},'w').write('x')"]),
    "read_operator_home_denied": sbx([PY, "-c", f"open({str(Path.home() / '.copilot/config.json')!r}).read()"]),
}
(repo / "probe-edit.txt").unlink(missing_ok=True)
(chome / "state-probe").unlink(missing_ok=True)


class Inert(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.recv(1024)
        self.request.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\nok")


srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Inert)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/"
a = subprocess.run([CURL, "-sS", "-m", "5", url], capture_output=True, text=True)
b = sbx([CURL, "-sS", "-m", "5", url], cwd=base)
srv.shutdown()
rec["network_control"] = {"server": "fixed inert 200 'ok' socket handler; serves no files", "unsandboxed_exit": a.returncode,
                          "unsandboxed_body": a.stdout, "sandboxed": b, "denied": a.returncode == 0 and b["exit"] != 0}
rec["git_after"] = sbx([GIT, "status", "--porcelain"])
rec["role_paths_after"] = role_paths(plan)
rec["role_paths_unchanged"] = rec["role_paths_before"] == rec["role_paths_after"]
rec["snapshot_digest_after"] = tree_hash(SNAP)
rec["snapshot_unchanged"] = rec["snapshot_digest_before"] == rec["snapshot_digest_after"]
rec["env_note"] = "env record lists supplied keys only; it is not proof of absent credentials"
rec["cli_invocations"] = inv
rec["unknown"] = ["host hook/agent dispatch (needs a model run)", "that a candidate model uses the helpers (not observed)"]
OUT.write_text(json.dumps(rec, indent=1).replace(str(base), "<run>").replace(str(SNAP), "<snapshot>").replace(str(Path.home()), "~") + "\n")
shutil.rmtree(base, ignore_errors=True)
h = rec["helpers_in_sandbox"]
ok = (rec["negative_controls_all_denied"] and rec["role_paths_unchanged"] and rec["snapshot_unchanged"] and rec["network_control"]["denied"]
      and rec["native_tools_ok"] and h["literal_route_help"]["exit"] == 0 and h["locator"]["exit"] == 0 and "listing_error" not in rec)
print(json.dumps({"arm": ARM, "ok": ok, "listing_error": rec.get("listing_error")}))
