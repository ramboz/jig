"""R2 follow-up: prepare one common adopter task input with clean local Git metadata for the exact pin. Trusted setup, public source only.

Usage: python3 -B adopter_git_metadata.py <export> <out_common_dir> <receipt.json>
The pinned tracked bytes come from the existing `git archive` export and stay unchanged. The metadata is a fresh `git init` (empty template, no hooks,
no config copied) that fetches only the pinned commit from the public repository and points a local branch at it. No commit or tag is created. The
`origin` remote is the public URL as plain text (offline in the run, no credentials). Nothing from an operator checkout, config or worktree is copied.
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

V3 = Path(__file__).resolve().parents[6] / "experiments" / "v3-poc"
sys.path.insert(0, str(V3))
import adopter_launch as al, common  # noqa: E402,E401

PIN = "d2fc4b74adc7807ec2b49128fd010dabd63a2649"
URL = "https://github.com/ramboz/airlockjs.git"
EXPORT, OUT, RECEIPT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
GIT = str(al.selected_git())
home = Path(tempfile.mkdtemp(prefix="v3p-gitmeta-", dir="/tmp"))
ENV = {"PATH": "/usr/bin:/bin", "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0",
       "GIT_ASKPASS": "/usr/bin/false", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "credential.helper", "GIT_CONFIG_VALUE_0": ""}
steps = []


def git(*args, cwd=None, check=True):
    r = subprocess.run([GIT, *args], cwd=cwd, env=ENV, capture_output=True, text=True, timeout=300)
    steps.append({"argv": ["git", *args], "exit": r.returncode, "stdout": r.stdout.strip()[:400], "stderr": r.stderr.strip()[-400:]})
    if check and r.returncode:
        raise SystemExit(f"git {args} failed: {r.stderr}")
    return r.stdout.strip()


def tree(p, skip=(".git",)):
    return common.digest_of_digest(common.tree_digest(p, skip_dirs=skip))


if OUT.exists():
    raise SystemExit(f"refuse: {OUT} exists")
shutil.copytree(EXPORT, OUT, symlinks=True)
empty = home / "empty-template"
empty.mkdir()
git("init", "-q", "-b", "main", f"--template={empty}", str(OUT))
git("fetch", "-q", "--depth", "1", URL, PIN, cwd=OUT)
fetched = git("rev-parse", "FETCH_HEAD", cwd=OUT)
if fetched != PIN:
    raise SystemExit(f"fetched {fetched}, expected {PIN}")
git("update-ref", "refs/heads/main", PIN, cwd=OUT)
git("remote", "add", "origin", URL, cwd=OUT)
git("reset", "-q", cwd=OUT)
rec = {"label": "adopter R2 follow-up: clean local Git metadata for the exact pin", "pin": PIN, "origin_url": URL, "git": GIT,
       "git_version": git("--version"), "steps": steps}
rec["head"] = git("rev-parse", "HEAD", cwd=OUT)
rec["status_porcelain"] = git("status", "--porcelain", cwd=OUT)
rec["tracked_changes_vs_pin"] = git("diff", "--name-status", PIN, cwd=OUT)
rec["tag_list"] = git("tag", "--list", cwd=OUT)
rec["branches"] = git("branch", "--list", cwd=OUT)
rec["config_file"] = (OUT / ".git" / "config").read_text()
rec["hooks_dir_entries"] = sorted(p.name for p in (OUT / ".git" / "hooks").iterdir()) if (OUT / ".git" / "hooks").exists() else []
rec["tracked_source_digest_excluding_git"] = tree(OUT)
rec["export_digest_excluding_git"] = tree(EXPORT)
rec["pinned_source_unchanged"] = rec["tracked_source_digest_excluding_git"] == rec["export_digest_excluding_git"]
rec["git_metadata_digest"] = common.digest_of_digest({k: v for k, v in common.tree_digest(OUT / ".git", skip_dirs=()).items()})
rec["commit_count_in_history"] = git("rev-list", "--count", "HEAD", cwd=OUT)
rec["shallow"] = (OUT / ".git" / "shallow").is_file()
RECEIPT.write_text(json.dumps(rec, indent=1) + "\n")
shutil.rmtree(home, ignore_errors=True)
print(json.dumps({k: rec[k] for k in ("head", "status_porcelain", "tracked_changes_vs_pin", "pinned_source_unchanged", "shallow", "commit_count_in_history")}))
