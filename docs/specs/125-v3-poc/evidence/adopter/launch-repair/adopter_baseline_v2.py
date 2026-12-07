"""R2 native baseline for the adopter pin under the repaired launch sandbox. No model call, no credential, no outbound network in the run.

Usage (v2, git metadata + git/mkfifo): python3 -B adopter_baseline_v2.py <armA|armB> <snapshot> <export> <out.json>
Trusted setup (`npm ci`, public registry, no credentials) runs outside the sandbox in the run copy. `npm test` and `npm run lint` then run
inside the deny-default sandbox with the launch overlay applied and no outbound port.
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

V3 = Path(__file__).resolve().parents[6] / "experiments" / "v3-poc"
sys.path.insert(0, str(V3))
import adopter_launch as al, common, isolation  # noqa: E402,E401

ARM, SNAP, EXPORT, OUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
NODE_BIN = Path.home() / ".nvm/versions/node/v22.23.5/bin"
NPM_CLI = os.path.realpath(NODE_BIN / "npm")
base = Path(tempfile.mkdtemp(prefix=f"v3p-base-{ARM}-", dir="/tmp")).resolve()
for n in ("home", "copilot-home", "tmp"):
    (base / n).mkdir()
repo, chome = base / "repo", base / "copilot-home"
shutil.copytree(EXPORT, repo, symlinks=True)


def clean(s):
    return s.replace(str(base), "<run>").replace(str(SNAP), "<snapshot>").replace(str(Path.home()), "~")


def gtree(p):
    return common.digest_of_digest(common.tree_digest(p, skip_dirs=()))


def tree(p):
    return common.digest_of_digest(common.tree_digest(p, skip_dirs=("node_modules", "skills", ".git")))


rec = {"label": "adopter R2 native baseline (Node 22, npm ci in trusted setup, sandboxed no-network npm test and npm run lint)", "arm": ARM,
       "export_digest": tree(EXPORT), "source_before_setup": tree(repo),
       "git_metadata_digest_before": gtree(repo / ".git")}
setup_env = {"PATH": f"{NODE_BIN}:/usr/bin:/bin", "HOME": str(base / "home"), "TMPDIR": str(base / "tmp"), "npm_config_cache": str(base / "npm-cache")}
ver = lambda c: subprocess.run(c, env=setup_env, capture_output=True, text=True).stdout.strip()  # noqa: E731
rec["versions"] = {"node": ver([str(NODE_BIN / "node"), "--version"]), "npm": ver([str(NODE_BIN / "npm"), "--version"])}
s = subprocess.run([str(NODE_BIN / "npm"), "ci"], env=setup_env, cwd=str(repo), capture_output=True, text=True, timeout=900)
rec["setup_npm_ci"] = {"argv": ["npm", "ci"], "env_keys": sorted(setup_env), "network": "allowed (public registry, trusted setup)",
                       "exit": s.returncode, "stdout_tail": clean(s.stdout[-600:]), "stderr_tail": clean(s.stderr[-600:])}
rec["source_after_setup_excluding_node_modules"] = tree(repo)
if s.returncode == 0:
    plan = al.plan_overlay(copilot_home=chome, repo=repo, snapshot=SNAP)
    al.apply_overlay(plan)
    prof = base / "deny.sb"
    prof.write_text(isolation.worker_profile(
        workspace=base, ports=[], read_only=[SNAP], read_allow=[*isolation.node_read_allow(), *al.python_read_allow(), NODE_BIN.parent, *al.native_tool_read_allow()],
        exec_allow=[*isolation.SHELL_EXEC, str(al.selected_python()), str(NODE_BIN / "node"), "/usr/bin/env", str(al.selected_git()), *al.NATIVE_TOOL_EXEC],
        extra_rules=[f'(allow process-exec* (subpath {json.dumps(os.path.realpath(repo / "node_modules"))}))',  # shebang scripts in .bin
                     *al.overlay_rules(plan, repo=repo, copilot_home=chome)]))
    env = {**al.native_tool_env(), "PATH": f"{NODE_BIN}:{al.native_tool_path()}:{al.python_bin_dir()}:/usr/bin:/bin", "LANG": "C", "HOME": str(base / "home"), "COPILOT_HOME": str(chome),
           "TMPDIR": str(base / "tmp"), "npm_config_cache": str(base / "npm-cache"), "npm_config_offline": "true", "CI": "1"}
    rec["run_env_keys"] = sorted(env)
    rec["runs"] = {}
    for name, cmd in (("npm_test", ["npm", "test"]), ("npm_run_lint", ["npm", "run", "lint"])):
        for i in (1, 2):
            r = subprocess.run(["/usr/bin/sandbox-exec", "-f", str(prof), str(NODE_BIN / "node"), NPM_CLI, *cmd[1:]], env=env, cwd=str(repo),
                               capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
            OUT.with_name(f"{OUT.stem}-{name}_{i}.log").write_text(clean(r.stdout) + "\n--- stderr ---\n" + clean(r.stderr))
            rec["runs"][f"{name}_{i}"] = {"argv": ["sandbox-exec", "-f", "<deny.sb>", *cmd], "exit": r.returncode,
                                          "stdout_tail": clean(r.stdout[-1500:]), "stderr_tail": clean(r.stderr[-800:])}
    os.unlink(repo / "skills")  # trusted post-run: remove the launch-owned overlay link so the digest compares target bytes only
    rec["source_after_runs_excluding_node_modules"] = tree(repo)
    rec["git_head_after"] = subprocess.run([str(al.selected_git()), "rev-parse", "HEAD"], cwd=str(repo), env=al.native_tool_env(), capture_output=True, text=True).stdout.strip()
    rec["git_tracked_diff_after"] = subprocess.run([str(al.selected_git()), "diff", "--name-status", "HEAD"], cwd=str(repo), env=al.native_tool_env(), capture_output=True, text=True).stdout.strip()
    rec["pinned_source_unchanged"] = rec["source_before_setup"] == rec["source_after_runs_excluding_node_modules"]
    rec["baseline_green"] = all(v["exit"] == 0 for v in rec["runs"].values())
OUT.write_text(json.dumps(rec, indent=1) + "\n")
shutil.rmtree(base, ignore_errors=True)
print(json.dumps({"arm": ARM, "setup_exit": s.returncode, "green": rec.get("baseline_green"), "unchanged": rec.get("pinned_source_unchanged")}))
