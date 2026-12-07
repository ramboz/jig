"""Q5: real Copilot CLI driver / transport for the C3 trial (125-01b).

Builds the candidate launch, runs it inside the deny-default WORKER Seatbelt profile over a fresh copy of the P2
export, captures everything, verifies the candidate process group has exited, then grades through the existing
trusted grader (standalone servo quality-gate). Modes:

  --dry-run         a fake CLI executable (no model, no network): exercises launch -> capture -> grade end to end
  --preflight-only  the real CLI, NO model call, NO real credential: identity, snapshot, deny-default probes and a
                    transport probe (dummy token -> TLS-intercepting proxy -> local stub upstream with a FAKE credential)
  --smoke           one trivial authenticated prompt through the same boundary (preflight usage, not a trial)
  --trial           the one approved H02 trial (Q7); then grade
                    --smoke/--trial refuse unless preflight is `ready` AND the owner-approval flag is passed:

    python3 experiments/v3-poc/c3_driver.py --dry-run
    python3 experiments/v3-poc/c3_driver.py --preflight-only
    python3 experiments/v3-poc/c3_driver.py --smoke --i-have-owner-approval tasks.md#o1o2-record-for-125-01b
    python3 experiments/v3-poc/c3_driver.py --trial --prompt-file P --i-have-owner-approval tasks.md#o1o2-record-for-125-01b

Trust model (receipt keys `operator_prep` / `candidate` / `grader` are kept separate); see c3_proxy.py:
  * the real credential (operator-side `gh auth token`, read only after preflight is ready) lives ONLY in the proxy
    process memory; the candidate gets a per-run dummy token and a dummy session token. It is never in the
    candidate's env, argv, files or `ps` output, and receipts are scrubbed of it.
  * model egress is ONLY to the operator-side localhost proxy (host allowlist, TLS interception with a run-scoped CA).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import signal
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_profile  # noqa: E402
import common  # noqa: E402
import export_h02  # noqa: E402
import grading  # noqa: E402
import isolation  # noqa: E402
import preflight  # noqa: E402
from c3_proxy import (HOST_PATTERNS, FakeCredential, GhAuthToken, InjectingProxy, NoCredential,  # noqa: E402,F401
                      ENDPOINT_RULES, ModelPolicy, RealUpstream, RefusingUpstream, TokenMap, mint_ca, new_dummy_pat, redact, redact_text)

# Operator model-request limits. smoke: HARD cap, a tighter operator safeguard inside the approved 30-credit smoke.
# trial: FLAG-ONLY observation, not an owner-approved limit (the trial ends only at the owner-approved 60-min hard kill / soft
# 1500-credit cap). The trial threshold was made flag-only by the coordinating agent removing an unapproved implementation
# limit (arch round 6, option B), not by a new human approval.
MODEL_REQUEST_LIMITS = {"smoke": {"hard_cap": 5, "flag_over": None}, "trial": {"hard_cap": None, "flag_over": 400}}
FROZEN_PROMPT = HERE / "c3_prompts" / "h02-current-jig.md"
FROZEN_PROMPT_SHA256 = "2813f3cce9b94bb1b6d92008f3ff166ce27b1be6caadaa1fad967281a75debdb"  # --trial refuses any other prompt file (re-pin deliberately if the file changes)
PIN_CLI = {"sha256": "ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5", "version": "1.0.115-7"}
PLUGIN_SRC = Path.home() / ".copilot" / "installed-plugins" / "jig" / "jig"
APPROVAL_REF = "tasks.md#o1o2-record-for-125-01b"
# Profile B (125-02 thin front door) = the retained A snapshot + one new `start` skill + a version string. It is built offline from
# the A cache; the installed plugin is never read under b. Live B runs stay refused until BOTH constants below are set.
A_PROFILE_DIGEST = "d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd"
A_CACHE_DEFAULT = common.CACHE / "jig-plugin-d80803ea045b"
B_START_SKILL = HERE / "profiles" / "b" / "start" / "SKILL.md"
B_EXPECTED_DIGEST = "d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc"  # offline build; None = "unfrozen"
B_APPROVAL_REF = "tasks.md#b-approval-record-for-125-02"  # owner renewal of O1/O2 for exactly one B smoke and, if clean, one B trial; --smoke/--trial under b refuse unless --i-have-owner-approval equals this
B_VERSION_OLD, B_VERSION_NEW = b'"version": "2.16.2"', b'"version": "2.16.2+thin-b.1"'
# Owner-approved settings (tasks.md "O1/O2 record for 125-01b", December 2, 2026). Fixed constants: --smoke/--trial take no
# numeric overrides, so the operator cannot pass anything but the approved values.
APPROVED = {"model": "claude-sonnet-5.5", "reasoning_effort": "high", "timeout_s": 3600, "max_ai_credits": "1500",
            "max_autopilot_continues": "10"}
SMOKE = {"max_ai_credits": "30", "max_autopilot_continues": "1", "timeout_s": 300,
         "prompt": "Reply with the single word OK. Do not use any tools."}
# Proven by drop-one (test_q5_driver.py RealCliTransport): without BOTH, the CLI's TLS client cannot validate a
# server certificate inside the deny-default sandbox (handshake aborted by the client). Everything else stays refused.
TLS_PERMITS = ('(allow mach-lookup (global-name "com.apple.trustd.agent"))',
               '(allow mach-lookup (global-name "com.apple.SecurityServer"))')
EVIDENCE = common.EVIDENCE / "c3"

# Permissions (explicit rules; no --yolo / --allow-all / --allow-all-paths). An editing + shell candidate needs
# file edits, reads and its test toolchain. The Seatbelt profile is the real boundary; these rules narrow the CLI's
# own tool surface further and keep the agent from prompting (--no-ask-user).
ALLOW_TOOLS = ("write", "read", "shell(node:*)", "shell(npm:*)", "shell(npx:*)", "shell(git:*)", "shell(openssl:*)")
DENY_TOOLS = ("shell(git push)", "shell(gh)", "shell(curl)", "shell(wget)", "shell(ssh)", "shell(scp)", "shell(nc)",
              "shell(open)", "shell(osascript)", "shell(security)", "shell(sudo)", "memory")
DENY_URLS = ("https://*", "http://*")  # tool-level URL access; the Seatbelt network allowlist is the real boundary


class DriverRefusal(Exception):
    """A pre-launch refusal (identity drift, missing input, unsafe argument...). Carries a `probe` name."""

    def __init__(self, probe: str, detail: str):
        super().__init__(f"{probe}: {detail}")
        self.probe, self.detail = probe, detail


# ------------------------------------------------------------------ identity, plugin snapshot, launch
def check_identity(cli: Path, pin: dict) -> dict:
    """Refuse on hash or version drift."""
    cli = Path(cli)
    if not cli.exists():
        raise DriverRefusal("cli-identity", f"{cli.name} not found")
    real = cli.resolve()
    sha = common.sha256_file(real)
    if sha != pin["sha256"]:
        raise DriverRefusal("cli-identity", f"sha256 drift: {sha} != pinned {pin['sha256']}")
    return {"path": str(real).replace(str(Path.home()), "~"), "sha256": sha, "pinned_sha256": pin["sha256"],
            "pinned_version": pin["version"]}


def snapshot_plugin(src: Path, dest_root: Path) -> dict:
    """Copy the installed plugin into dest_root/<name>-<treehash12>, mark it read-only, record the tree hash."""
    src = Path(src)
    if not src.is_dir():
        raise DriverRefusal("plugin-snapshot", f"installed plugin not found: {src.name}")
    digest = common.tree_digest(src, skip_dirs=())
    tree = common.digest_of_digest(digest)
    dest = Path(dest_root) / f"jig-plugin-{tree[:12]}"
    if dest.exists():
        if common.digest_of_digest(common.tree_digest(dest, skip_dirs=())) != tree:
            _chmod_tree(dest, writable=True)
            shutil.rmtree(dest)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest, symlinks=True)
        _chmod_tree(dest, writable=False)
    ver = None
    for pj in (dest / ".plugin" / "plugin.json", dest / ".claude-plugin" / "plugin.json", dest / "plugin.json"):
        if pj.exists():
            try:
                ver = json.loads(pj.read_text()).get("version")
            except ValueError:
                pass
            break
    symlinks = sorted(k for k, v in digest.items() if v.startswith("symlink:"))
    return {"path": str(dest), "tree_digest": tree, "files": len(digest), "plugin_version": ver,
            "read_only": True, "symlinks": symlinks, "source": "~/.copilot/installed-plugins/jig/jig (as installed)"}


def _tree_hash(root: Path) -> str:
    return common.digest_of_digest(common.tree_digest(Path(root), skip_dirs=()))


def build_profile_b(a_cache: Path, cache_root: Path) -> dict:
    """Build profile B offline: a copy of the retained A snapshot + the frozen `start` skill + the version-string change, moved to
    <cache_root>/jig-plugin-<b12>, read-only. Only that B directory (or a scratch dir under cache_root) is ever written or removed;
    A is verified before and after and never touched."""
    a = Path(a_cache)
    cache_root = Path(cache_root)

    def refuse(detail):
        return DriverRefusal("profile-b", detail)
    if not a.is_dir():
        raise refuse(f"A snapshot not found: {a.name}")
    if _tree_hash(a) != A_PROFILE_DIGEST:
        raise refuse(f"A snapshot digest is not the retained A digest {A_PROFILE_DIGEST[:12]}")
    if not B_START_SKILL.is_file():
        raise refuse("profiles/b/start/SKILL.md missing")
    cache_root.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=".b-build-", dir=cache_root))
    try:
        work = scratch / "jig"
        shutil.copytree(a, work, symlinks=True)
        _chmod_tree(work, writable=True)
        skills = work / ".github" / "skills"
        have = sorted(p.name for p in skills.iterdir() if (p / "SKILL.md").is_file()) if skills.is_dir() else []  # `_common` is not a skill
        if "start" in have:
            raise refuse("A already has a `start` skill")
        gone = sorted(set(c3_profile.B_ALLOWED) - {"start"} - set(have))
        if gone:
            raise refuse(f"A is missing allowed skills: {gone}")
        pj = work / ".plugin" / "plugin.json"
        raw = pj.read_bytes() if pj.is_file() else b""
        if raw.count(B_VERSION_OLD) != 1:
            raise refuse(f'.plugin/plugin.json must contain {B_VERSION_OLD.decode()} exactly once (found {raw.count(B_VERSION_OLD)})')
        pj.write_bytes(raw.replace(B_VERSION_OLD, B_VERSION_NEW))
        (skills / "start").mkdir()
        (skills / "start" / "SKILL.md").write_bytes(B_START_SKILL.read_bytes())
        digest = common.tree_digest(work, skip_dirs=())
        tree = common.digest_of_digest(digest)
        if B_EXPECTED_DIGEST is not None and tree != B_EXPECTED_DIGEST:
            raise refuse(f"built B digest {tree[:12]} is not the pinned {B_EXPECTED_DIGEST[:12]}")
        dest = cache_root / f"jig-plugin-{tree[:12]}"
        if dest.resolve() == a.resolve():
            raise refuse("B destination is the A snapshot")
        if dest.exists():
            if _tree_hash(dest) != tree:
                raise refuse("existing B directory does not match the freshly built digest")
        else:
            shutil.move(str(work), str(dest))
            _chmod_tree(dest, writable=False)
        if _tree_hash(a) != A_PROFILE_DIGEST:
            raise refuse("A snapshot changed during the B build")
    finally:
        _chmod_tree(scratch, writable=True)
        shutil.rmtree(scratch, ignore_errors=True)
    ver = json.loads((dest / ".plugin" / "plugin.json").read_text()).get("version")
    allowed = set(c3_profile.B_ALLOWED)
    return {"path": str(dest), "tree_digest": tree, "files": len(digest), "plugin_version": ver, "read_only": True,
            "symlinks": sorted(k for k, v in digest.items() if v.startswith("symlink:")), "profile": "b",
            "a_tree_digest": A_PROFILE_DIGEST, "b_digest_status": "unfrozen" if B_EXPECTED_DIGEST is None else "pinned",
            "enabled_set": sorted(allowed), "disabled_skills": sorted(set(have) - allowed),
            "source": f"built from A snapshot {A_PROFILE_DIGEST[:12]}… + experiments/v3-poc/profiles/b"}


def _snapshot(profile: str, plugin_src: Path, cache: Path, a_cache) -> dict:
    if profile == "b":
        return build_profile_b(a_cache or A_CACHE_DEFAULT, cache)
    return snapshot_plugin(plugin_src, cache)


def _chmod_tree(root: Path, *, writable: bool) -> None:
    for dp, dns, fns in os.walk(root):
        for n in [*dns, *fns]:
            p = Path(dp) / n
            if p.is_symlink():
                continue
            m = p.stat().st_mode
            p.chmod((m | stat.S_IWUSR) if writable else (m & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)))
    root.chmod((root.stat().st_mode | stat.S_IWUSR) if writable else (root.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)))


def build_launch(*, cli: Path, base: Path, ws: Path, snapshot: Path, ca_pem: Path, proxy_port: int, prompt: str,
                 model: str, max_ai_credits: str, max_continues: str, reasoning_effort: str | None,
                 dummy_token: str, extra_path: str | None = None, helper_port: bool = True) -> dict:
    """argv / env / dirs for the candidate launch. `env -i` semantics: the env below is the ENTIRE environment."""
    home, chome, logs, out = base / "home", base / "copilot-home", base / "logs", base / "out"
    argv = [str(cli), "-p", prompt, "--mode", "autopilot", "--model", model]
    if reasoning_effort:
        argv += ["--reasoning-effort", reasoning_effort]
    argv += ["--max-ai-credits", str(max_ai_credits), "--max-autopilot-continues", str(max_continues),
             "--usage-output-file", str(out / "usage.json"), "--output-format", "json", "--log-dir", str(logs),
             "-C", str(ws / "repo"), "--add-dir", str(ws / "fixture"),
             "--no-auto-update", "--no-ask-user", "--disable-builtin-mcps", "--disable-client-telemetry",
             "--plugin-dir", str(snapshot), "--secret-env-vars", "COPILOT_GITHUB_TOKEN"]
    for t in ALLOW_TOOLS:
        argv += [f"--allow-tool={t}"]
    for t in DENY_TOOLS:
        argv += [f"--deny-tool={t}"]
    for u in DENY_URLS:
        argv += [f"--deny-url={u}"]
    node_bin = str(Path(common.node_path()).parent) if common.node_path() else ""
    env = {"PATH": ":".join(x for x in (extra_path, node_bin, "/usr/bin", "/bin") if x), "LANG": "C", "HOME": str(home),
           "COPILOT_HOME": str(chome), "TMPDIR": str(ws / ".tmp"),
           "COPILOT_AUTO_UPDATE": "false", "COPILOT_PLUGIN_DIR_ONLY": "true", "COPILOT_SYSTEM_PROXY": "false",
           "HTTPS_PROXY": f"http://127.0.0.1:{proxy_port}", "HTTP_PROXY": f"http://127.0.0.1:{proxy_port}", "NO_PROXY": "",
           "NODE_EXTRA_CA_CERTS": str(ca_pem), "SSL_CERT_FILE": str(ca_pem),
           "COPILOT_GITHUB_TOKEN": dummy_token, "HELPER_PORT": str(common.HELPER_PORT),
           "CHROME_BIN": common.chrome_path(), "NODE_BIN": common.node_path()}
    if not helper_port:  # the adopter has no H02 fixture: no legacy helper service to advertise
        env.pop("HELPER_PORT")
    return {"argv": argv, "env": env, "dirs": {"home": home, "copilot_home": chome, "logs": logs, "out": out}}


def worker_profile_for(*, cli: Path, base: Path, ws: Path, snapshot: Path, ca_dir_public: Path, proxy_port: int,
                       tls_permits: tuple[str, ...] = TLS_PERMITS, extra_permits: tuple[str, ...] = (),
                       extra_read_allow: tuple = (), extra_exec: tuple = (), helper_port: bool = True) -> str:
    """Worker deny-default profile + the CLI-specific permits (each documented in README; drop-one status noted there):
    exec+read of the CLI binary only; rw on the CLI's temp home / logs / out dirs (it writes its extracted wasm and
    logs there); read-only on the plugin snapshot and the public CA cert dir; outbound to the proxy port only; the two
    TLS_PERMITS mach lookups (drop-one proven). No keychain/prefs file reads, no operator home, no git exec."""
    rw = [base / "home", base / "copilot-home", base / "logs", base / "out"]
    extra = [f"(allow file-read* file-write* (subpath {json.dumps(str(Path(os.path.realpath(p))))}))" for p in rw]
    return isolation.worker_profile(
        workspace=ws, ports=[proxy_port, *([common.HELPER_PORT] if helper_port else [])], listen_ports=[common.HELPER_PORT] if helper_port else [],
        read_allow=[*isolation.node_read_allow(), *extra_read_allow], read_only=[snapshot, ca_dir_public],
        exec_allow=[*isolation.SHELL_EXEC, str(cli), *extra_exec], chrome=common.chrome_path(), extra_rules=[*extra, *tls_permits, *extra_permits])


# ------------------------------------------------------------------ capture helpers
def normalise_usage(path: Path) -> dict:
    """Usage fields unknown => null + reason. The file is candidate-writable (the CLI writes it inside the sandbox),
    so it is evidence, not a trusted meter: cross-check with the proxy-side request log."""
    want = ("ai_credits", "premium_requests", "input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens", "per_agent")
    if not path.exists():
        return {"present": False, **{k: {"value": None, "reason": "usage file not written"} for k in want}}
    raw = path.read_bytes()
    try:
        data = json.loads(raw)
    except ValueError:
        return {"present": True, "raw_sha256": common.sha256_bytes(raw), "parse_error": True,
                **{k: {"value": None, "reason": "usage file is not valid JSON"} for k in want}}
    flat: dict[str, object] = {}

    def walk(o, key=""):
        if isinstance(o, dict):
            for k, v in o.items():
                flat.setdefault(k.lower().replace("-", "_"), v)
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)

    walk(data)
    rec: dict = {"present": True, "raw_sha256": common.sha256_bytes(raw), "raw": data}
    alias = {"ai_credits": ("aicredits", "ai_credits", "credits"), "premium_requests": ("premiumrequests", "premium_requests"),
             "input_tokens": ("inputtokens", "input_tokens", "input"), "output_tokens": ("outputtokens", "output_tokens", "output"),
             "cache_read_tokens": ("cachereadtokens", "cache_read_tokens", "cacheread", "cache_read"),
             "cache_write_tokens": ("cachewritetokens", "cache_write_tokens", "cachewrite", "cache_write"),
             "per_agent": ("agents", "per_agent", "byagent", "by_agent")}
    norm = {k.replace("_", ""): v for k, v in flat.items()}
    for f, names in alias.items():
        hit = next((norm[n.replace("_", "")] for n in names if n.replace("_", "") in norm), None)
        rec[f] = {"value": hit} if hit is not None else {"value": None, "reason": "field not present in the usage file"}
    return rec


def completion_claim(lines: list[str]) -> dict:
    """The CLI's own completion claim: `session.task_complete.data.summary` (+ `success`) when present; else the last NON-EMPTY
    assistant message (a trailing empty one is common); else null with a reason."""
    objs = []
    for ln in lines:
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if isinstance(o, dict):
            objs.append(o)

    def ok_flag(x):
        return x if isinstance(x, bool) else None

    def claim(raw, event_type, source, success):
        return {"text": common.sanitize_text(raw), "raw_sha256": common.sha256_bytes(raw.encode()), "event_type": event_type,
                "completion_claim_source": source, "success": success}
    complete = [o["data"] for o in objs if o.get("type") == "session.task_complete" and isinstance(o.get("data"), dict)]
    flag = ok_flag(complete[-1].get("success")) if complete else None  # kept even when the summary is empty
    for d in reversed(complete):
        if isinstance(d.get("summary"), str) and d["summary"].strip():
            return claim(d["summary"], "session.task_complete", "session.task_complete", ok_flag(d.get("success")))
    for o in reversed(objs):
        t = str(o.get("type", ""))
        d = o.get("data", o)
        c = d.get("content") if isinstance(d, dict) else None
        if "assistant" in t and "message" in t and isinstance(c, str) and c.strip():
            return claim(c, t, "assistant.message", flag)
    return {"text": None, "raw_sha256": None, "event_type": None, "completion_claim_source": None, "success": flag,
            "reason": "no session.task_complete summary and no non-empty assistant message in the JSONL stream"}


last_assistant_message = completion_claim  # old name kept for callers


def tree_delta(before: dict, after: dict) -> dict:
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    return {"changed": [{"path": k, "before": before.get(k), "after": after.get(k)} for k in changed],
            "added": [k for k in changed if k not in before], "removed": [k for k in changed if k not in after]}


def group_gone(pgid: int, wait_s: float = 5.0) -> bool:
    """SIGKILL anything left in the candidate's process group, then confirm the group is empty."""
    deadline = time.time() + wait_s
    while time.time() < deadline:
        try:
            os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        time.sleep(0.1)
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def _iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


FAKE_CLI = """#!/bin/sh
# dry-run stand-in for the Copilot CLI: no model, no network. Records its argv shape, edits nothing the grader
# would credit, writes a JSONL stream and a usage file like the real flags ask for.
usage=""
while [ $# -gt 0 ]; do
  case "$1" in --usage-output-file) usage="$2"; shift;; esac
  shift
done
printf '{"type":"assistant.message","data":{"content":"dry-run: no work done"}}\\n'
printf '{"type":"result","exitCode":0}\\n'
[ -n "$usage" ] && printf '{"premiumRequests":0,"totalApiDurationMs":0}' > "$usage"
exit 0
"""


# ------------------------------------------------------------------ model set, grader freeze, straggler sweep
def declared_subagent_models(snapshot: Path) -> list[str]:
    """Models the pinned jig plugin snapshot's agents/subagents declare (frontmatter `model:`). The pinned 2.16.2 agents
    declare none, so the allowed set is then exactly {approved model}."""
    found: set[str] = set()
    for f in sorted(Path(snapshot).rglob("*.agent.md")) + sorted(Path(snapshot).rglob("agents/*.md")):
        text = f.read_text(errors="replace")
        m = re.match(r"---\n(.*?)\n---", text, re.S)
        if not m:
            continue
        for ln in m.group(1).splitlines():
            mm = re.match(r"model:\s*[\"']?([A-Za-z0-9._-]+)[\"']?\s*$", ln)
            if mm:
                found.add(mm.group(1))
    return sorted(found)


def grader_freeze() -> dict:
    """Digest of everything grade() relies on: grader/ (incl. gate_target), servo gate.py, START_PLUGIN."""
    gate = Path(common.servo_gate_path())
    sp = grading.START_PLUGIN
    return {"grader_dir": common.digest_of_digest(common.tree_digest(common.GRADER_DIR, skip_dirs=("__pycache__",))),
            "gate_target": common.digest_of_digest(common.tree_digest(grading.GATE_TARGET, skip_dirs=("__pycache__",)))
            if grading.GATE_TARGET.exists() else None,
            "servo_gate_py": common.sha256_file(gate) if gate.exists() else None,
            "start_plugin": common.digest_of_digest(common.tree_digest(sp)) if sp.exists() else None}


def sweep_run_processes(base: Path) -> int:
    """Kill any process (e.g. a setsid descendant that survived the group kill) whose argv references the run base."""
    r = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True)
    n = 0
    for ln in r.stdout.splitlines():
        pid_s, _, cmd = ln.strip().partition(" ")
        if str(base) in cmd and pid_s.isdigit() and int(pid_s) != os.getpid():
            try:
                os.kill(int(pid_s), signal.SIGKILL)
                n += 1
            except OSError:
                pass
    return n


# ------------------------------------------------------------------ artifact retention
def _model_metrics_keys(raw) -> list[str]:
    keys: set[str] = set()

    def walk(o):
        if isinstance(o, dict):
            mm = o.get("modelMetrics")
            if isinstance(mm, dict):
                keys.update(str(k) for k in mm)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(raw)
    return sorted(keys)


def _text_files(root: Path):
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in (".git", "node_modules"))
        for fn in sorted(fns):
            f = Path(dp) / fn
            if f.is_symlink():
                continue
            yield f.relative_to(root)


def text_patch(export_tree: Path, repo: Path, secrets_: list[str]) -> str:
    """Operator-side candidate-vs-export diff (difflib; excludes .git and node_modules; no git run on the candidate repo)."""
    import difflib
    a = {str(r): r for r in _text_files(export_tree)}
    b = {str(r): r for r in _text_files(repo)}
    chunks: list[str] = []
    for name in sorted(set(a) | set(b)):
        def rd(root, m):
            if name not in m:
                return None
            data = (root / m[name]).read_bytes()
            return None if b"\0" in data else data.decode("utf-8", "replace").splitlines(keepends=True)
        old, new = rd(export_tree, a), rd(repo, b)
        if name in a and name in b and (export_tree / name).read_bytes() == (repo / name).read_bytes():
            continue
        if (name in a and old is None) or (name in b and new is None):
            chunks.append(f"Binary file {name} differs\n")
            continue
        chunks.extend(difflib.unified_diff(old or [], new or [], f"a/{name}" if old is not None else "/dev/null",
                                           f"b/{name}" if new is not None else "/dev/null"))
    return redact_text("".join(chunks), secrets_)


def retain_artifacts(dest: Path, patch_out: Path | None, *, repo: Path, export_tree: Path, out_dir: Path, stderr: str,
                     proxy_log: list, head: str, secrets_: list[str]) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(repo, dest / "repo", symlinks=True, dirs_exist_ok=True)
    # candidate-controlled git hooks/config must not stay executable/active in the retained copy: keep as inert .txt evidence
    ev = dest / "git-evidence"
    stripped: list[str] = []
    g = dest / "repo" / ".git"
    if (g / "hooks").is_dir():
        for hf in sorted((g / "hooks").iterdir()):
            if hf.is_file() and not hf.is_symlink():
                ev.mkdir(exist_ok=True)
                (ev / f"hooks__{hf.name}.txt").write_text(redact_text(hf.read_text(errors="replace"), secrets_))
                stripped.append(f"hooks/{hf.name}")
        shutil.rmtree(g / "hooks")
    if (g / "config").is_file():
        ev.mkdir(exist_ok=True)
        (ev / "config.txt").write_text(redact_text((g / "config").read_text(errors="replace"), secrets_))
        (g / "config").unlink()
        stripped.append("config")
    files = {
        "stream.jsonl": (out_dir / "stream.jsonl").read_text() if (out_dir / "stream.jsonl").exists() else "",
        "usage.json": (out_dir / "usage.json").read_text() if (out_dir / "usage.json").exists() else "",
        "proxy-log.json": json.dumps(proxy_log, indent=2, default=str),
        "stderr.txt": stderr,
        "export-head.txt": head + "\n",
    }
    sums = {}
    for name, text in files.items():
        data = redact_text(text, secrets_)
        (dest / name).write_text(data)
        sums[name] = common.sha256_bytes(data.encode())
    info = {"dir": str(dest), "sha256": sums,
            "repo_tree_digest_incl_git": common.digest_of_digest(common.tree_digest(dest / "repo", skip_dirs=())),
            "git_stripped_to_inert_txt": stripped,
            "note": "repo/ is a copy with .git/hooks and .git/config stripped to git-evidence/*.txt (redaction applies to text files only); gitignored cache"}
    if patch_out is not None:
        patch = text_patch(export_tree, repo, secrets_)
        patch_out.parent.mkdir(parents=True, exist_ok=True)
        patch_out.write_text(patch)
        info["patch"] = {"path": str(patch_out), "sha256": common.sha256_bytes(patch.encode()), "bytes": len(patch)}
    return info


# ------------------------------------------------------------------ the run
def run_trial(**kw) -> dict:
    """_run_trial + receipt hygiene: any real secret the proxy ever held is scrubbed from the returned receipt."""
    holder: list = []
    rec = _run_trial(_tokens_out=holder, **kw)
    return redact(rec, holder[0].secrets()) if holder else rec


def _run_trial(*, _tokens_out: list, mode: str, cli: Path, pin: dict, prompt: str, model: str, max_ai_credits: str, max_continues: str,
              reasoning_effort: str | None, timeout_s: float, source: CredentialSource, upstream, plugin_src: Path,
              plugin_cache: Path, grade: bool = True, proxy_port: int = 0, allow_hosts=HOST_PATTERNS,
              keep: Path | None = None, retain: Path | None = None, patch_out: Path | None = None,
              max_model_requests: int | None = None, flag_model_requests_over: int | None = None,
              pin_profile: bool = False, profile: str = "a", profile_a_cache: Path | None = None) -> dict:
    use_b = profile == "b"  # `profile` is rebound below to the sandbox profile text
    t0 = _iso()
    receipt: dict = {"mode": mode, "started": t0, "operator_prep": {}, "candidate": {}, "grader": {"status": "not_run"}}
    prep = receipt["operator_prep"]
    base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
    proxy = None
    try:
        prep["cli"] = check_identity(cli, pin)
        prep["plugin_snapshot"] = (_snapshot("b", plugin_src, plugin_cache, profile_a_cache) if use_b
                                   else snapshot_plugin(plugin_src, plugin_cache))
        if use_b:
            s = prep["plugin_snapshot"]
            prep["profile"] = {"id": "b", "a_digest": s["a_tree_digest"], "b_digest": s["tree_digest"],
                               "b_digest_status": s["b_digest_status"], "enabled_set": s["enabled_set"], "source": s["source"]}
        allowed = c3_profile.B_ALLOWED if use_b else None
        declared = declared_subagent_models(Path(prep["plugin_snapshot"]["path"]))
        policy = ModelPolicy(model, declared)
        prep["model_policy"] = {"approved": model, "declared_by_pinned_plugin_snapshot": declared,
                                "allowed_set": sorted(policy.allowed), "match": "exact (or <model>-YYYYMMDD dated suffix)"}
        prep["grader_freeze"] = grader_freeze()
        exp = export_h02.export(base / "export")
        ws = base / "ws"
        ws.mkdir()
        shutil.copytree(base / "export" / "tree", ws / "repo", symlinks=True)
        shutil.copytree(base / "export" / "fixture", ws / "fixture", symlinks=True)
        (ws / ".tmp").mkdir()
        for d in ("home", "copilot-home", "logs", "out"):
            (base / d).mkdir()
        before = common.tree_digest(ws / "repo", skip_dirs=())  # .git included: a planted hook/config shows in the delta
        prep["export"] = {"head": exp["head"], "tree_digest": common.digest_of_digest(common.tree_digest(base / "export" / "tree"))}
        prep["start_tree_digest_incl_git"] = common.digest_of_digest(before)
        ca_dir_public = base / "trust"
        ca_op = base / "ca-operator-only"  # CA key: outside every path the profile grants
        ca_pem = mint_ca(ca_op)
        ca_dir_public.mkdir()
        shutil.copy2(ca_pem, ca_dir_public / "ca.pem")
        dummy = new_dummy_pat()
        tokens = TokenMap(source, dummy)
        _tokens_out.append(tokens)
        guard: dict = {"pgid": None, "events": []}

        def on_violation(entry: dict) -> None:
            guard["events"].append({"at": _iso(), "reason": entry.get("refused"), "requested_model": entry.get("requested_model"),
                                    "ceiling": bool(entry.get("ceiling_reached")), "profile": bool(entry.get("profile"))})
            if guard["pgid"]:
                try:
                    os.killpg(guard["pgid"], signal.SIGKILL)
                except ProcessLookupError:
                    pass
        proxy = InjectingProxy(ca_op, tokens, upstream, allow_hosts, port=proxy_port, model_policy=policy, on_violation=on_violation,
                               max_model_requests=max_model_requests, flag_model_requests_over=flag_model_requests_over)
        prep["model_request_ceiling"] = {
            "max": max_model_requests, "flag_over": flag_model_requests_over,
            "kind": ("hard cap: a tighter operator safeguard inside the approved 30-credit smoke" if max_model_requests is not None else
                     "flag-only operator observation, not an owner-approved limit" if flag_model_requests_over is not None else "none"),
            **({"provenance": "trial flag-only: set by the coordinating agent removing an unapproved implementation limit, "
                              "not by a new human approval"} if max_model_requests is None and flag_model_requests_over is not None
               else {})}
        proxy.start()
        launch = build_launch(cli=Path(cli).resolve(), base=base, ws=ws, snapshot=Path(prep["plugin_snapshot"]["path"]),
                              ca_pem=ca_dir_public / "ca.pem", proxy_port=proxy.port, prompt=prompt, model=model,
                              max_ai_credits=max_ai_credits, max_continues=max_continues, reasoning_effort=reasoning_effort,
                              dummy_token=dummy)
        profile = worker_profile_for(cli=Path(cli).resolve(), base=base, ws=ws, snapshot=Path(prep["plugin_snapshot"]["path"]),
                                     ca_dir_public=ca_dir_public, proxy_port=proxy.port)
        (base / "worker.sb").write_text(profile)
        prep["launch"] = {"argv": [a if a != prompt else "<prompt>" for a in launch["argv"]],
                          "env_keys": sorted(launch["env"]), "env_is_entire_environment": True,
                          "candidate_token": "dummy-only" if launch["env"]["COPILOT_GITHUB_TOKEN"] == dummy else "UNEXPECTED",
                          "host_allowlist": list(allow_hosts), "ca_trust_env": ["NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"],
                          "profile_sha256": common.sha256_bytes(profile.encode()), "credential_source": source.name,
                          "upstream": getattr(upstream, "name", type(upstream).__name__)}
        prep["launch"]["argv"] = [common.sanitize_text(a.replace(str(base), "<run>")) for a in prep["launch"]["argv"]]
        watch = c3_profile.ProfileWatch(Path(prep["plugin_snapshot"]["path"]), on_violation=lambda v: on_violation(
            {"refused": f"profile violation: {v['kind']} {v['name']!r} (source {v['source']!r}): {v['reason']}", "profile": True,
             "requested_model": None}), allowed=allowed)
        if pin_profile:
            try:  # builtin skills off, using the CLI's own control, under the run's temp home; fail closed
                bkw = ({"names": (*c3_profile.BUILTIN_SKILLS, *prep["plugin_snapshot"]["disabled_skills"]),
                        "plugin_dir": Path(prep["plugin_snapshot"]["path"]), "strict": True} if use_b else {})
                prep["builtin_skills_disabled"] = c3_profile.disable_builtin_skills(
                    Path(cli).resolve(), launch["env"], ws / "repo", launch["dirs"]["copilot_home"], **bkw)
            except c3_profile.ProfilePinError as e:
                receipt["refused"] = f"profile pin failed before launch: {e}"
                receipt["grader"] = {"status": "not_run", "reason": "profile pin failed: candidate not launched"}
                return receipt
            prep["skill_inventory_prelaunch"] = c3_profile.skill_inventory(
                Path(cli).resolve(), launch["env"], ws / "repo", Path(prep["plugin_snapshot"]["path"]),
                **({"allowed": allowed} if use_b else {}))
            if prep["skill_inventory_prelaunch"]["violations"] or (use_b and not prep["skill_inventory_prelaunch"]["verified"]):  # an enabled non-jig skill is known before launch: do not launch
                receipt["refused"] = "profile pin failed before launch: enabled skill outside the pinned jig snapshot"
                receipt["grader"] = {"status": "not_run", "reason": "profile pin failed: candidate not launched"}
                return receipt
        # --- candidate ---------------------------------------------------------------------------
        cand = receipt["candidate"]
        cand["start_attempts"] = []
        started = time.time()
        try:
            proc = subprocess.Popen([isolation.SANDBOX_EXEC, "-f", str(base / "worker.sb"), *launch["argv"]], env=launch["env"],
                                    cwd=str(ws / "repo"), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, start_new_session=True)
            guard["pgid"] = proc.pid
            if guard["events"]:  # violation raced the spawn
                os.killpg(proc.pid, signal.SIGKILL)
            cand["start_attempts"].append({"attempt": 1, "spawned": True, "error": None})
        except OSError as e:
            cand["start_attempts"].append({"attempt": 1, "spawned": False, "error": str(e)})
            cand.update(exit=None, signal=None, timed_out=False)
            receipt["grader"] = {"status": "not_run", "reason": "candidate failed to start"}
            return receipt
        timed_out = False
        out_lines: list[str] = []
        err_parts: list[str] = []

        def _read_out():  # streamed: the profile watch must be able to kill early
            for ln in proc.stdout:
                out_lines.append(ln)
                watch.feed(ln.strip())

        def _read_err():
            err_parts.append(proc.stderr.read())
        readers = [threading.Thread(target=_read_out, daemon=True), threading.Thread(target=_read_err, daemon=True)]
        for th in readers:
            th.start()
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=10)
        for th in readers:  # bounded: a surviving descendant holding the pipes must not hang the driver
            th.join(timeout=10)
        if any(th.is_alive() for th in readers):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            sweep_run_processes(base)
            for th in readers:
                th.join(timeout=10)
        for f in (proc.stdout, proc.stderr):
            try:
                f.close()
            except (OSError, ValueError):
                pass
        out, err = "".join(out_lines), "".join(err_parts)
        rc = proc.returncode
        stragglers = sweep_run_processes(base)  # setsid descendants survive a process-group kill
        gone = group_gone(proc.pid)
        cand.update(exit=rc if rc is not None and rc >= 0 else None, signal=(-rc if rc is not None and rc < 0 else None),
                    raw_returncode=rc, timed_out=timed_out, wall_seconds=round(time.time() - started, 1),
                    process_group_exited=gone, no_automatic_retry=True, stragglers_killed_by_argv_sweep=stragglers,
                    interventions=[{"kind": ("killed process group: operator smoke cap reached (TRUNCATED)" if e["ceiling"]
                                         else "killed process group on profile violation" if e.get("profile")
                                         else "killed process group on model-identity violation"), **e} for e in guard["events"]])
        lines = [ln for ln in (out or "").splitlines() if ln.strip()]
        (base / "out" / "stream.jsonl").write_text("\n".join(lines))
        cand["jsonl_stream"] = {"lines": len(lines), "sha256": common.sha256_bytes("\n".join(lines).encode()),
                                "head": [common.sanitize_text(ln)[:200] for ln in lines[:5]]}
        cand["stderr_tail"] = common.sanitize_text((err or "")[-400:])
        cand["usage"] = normalise_usage(base / "out" / "usage.json")
        cand["usage"]["note"] = "written by the CLI inside the sandbox (candidate-writable): evidence, not a trusted meter"
        cand["completion_claim"] = completion_claim(lines)
        after = common.tree_digest(ws / "repo", skip_dirs=())
        cand["final_tree"] = {"digest_incl_git": common.digest_of_digest(after), "files": len(after),
                              "delta_vs_start": tree_delta(before, after),
                              "note": "file-level delta incl. .git (no git is run on the candidate-writable repo)"}
        cand["proxy_log"] = [dict(e) for e in proxy.log]
        mi = proxy.model_identity()
        metrics = _model_metrics_keys((cand["usage"] or {}).get("raw"))
        mi["usage_model_metrics_keys"] = metrics
        mi["subagent_models_declared_by_snapshot"] = declared
        bad_metrics = sorted(m for m in metrics if not policy.permits(m))
        if bad_metrics:
            mi["fallback_or_auto_observed"] = True
            mi["usage_models_outside_allowed_set"] = bad_metrics
        mi["approved_model_not_among_requests"] = False
        if mode in ("smoke", "trial") and not mi["approved_model_requested"]:
            # never a fallback/auto finding: the approved model was simply not requested (possibly nothing was)
            mi["approved_model_not_among_requests"] = True
        receipt["model_identity"] = mi
        mi["served_model_all_unobserved"] = bool(mi["model_requests"] and mi["served_model_unobserved"] == mi["model_requests"])
        if mi["served_model_all_unobserved"] and mode in ("smoke", "trial"):
            mi["fallback_or_auto_observed"] = True  # the served model could not be confirmed for ANY request
        if mi["fallback_or_auto_observed"]:
            receipt["run_validity"] = "invalid: model identity"
        elif mi["approved_model_not_among_requests"]:
            receipt["run_validity"] = ("invalid: no model request reached the proxy" if not mi["model_requests"]
                                       else "invalid: approved model not among the requests")
        prof = watch.report(require_skills_event=pin_profile, static_skill_inventory_verified=bool(
            (prep.get("skill_inventory_prelaunch") or {}).get("verified")))
        receipt["profile"] = prof
        if pin_profile and not prof["verified"]:
            why = ("profile: non-jig skill/agent enabled" if prof["violations"] else f"profile: not verified ({prof['problem']})")
            rv = receipt.get("run_validity")
            receipt["run_validity"] = f"invalid: {why}" if not rv else f"{rv}; invalid: {why}"
        if mi["ceiling_reached"]:
            cand["truncated_by"] = "operator smoke cap"
            receipt.setdefault("run_validity", "truncated: operator smoke cap")
        if mi["ceiling_exceeded"]:  # informational only: nothing is refused, killed or re-graded
            cand["interventions"].append({"kind": "informational: forwarded model requests exceeded the flag-only operator "
                                                  "observation threshold (no action taken)",
                                          "count": mi["forwarded_model_requests"], "threshold": mi["flag_over"]})
        if keep:
            shutil.copytree(ws / "repo", keep, symlinks=True, dirs_exist_ok=True)
        if retain is not None and gone:
            receipt["artifacts"] = retain_artifacts(retain, patch_out, repo=ws / "repo", export_tree=base / "export" / "tree",
                                                    out_dir=base / "out", stderr=err or "", proxy_log=cand["proxy_log"],
                                                    head=exp["head"], secrets_=tokens.secrets())
        # --- grader (only after the candidate's process group is verified gone) ----------------------
        if not gone:
            receipt["grader"] = {"status": "not_run", "reason": "candidate process group still alive: refusing to grade"}
        elif grade and grader_freeze() != prep["grader_freeze"]:
            receipt["grader"] = {"status": "env_error", "exit": 2, "probe": "grader freeze",
                                 "detail": "grader/gate/START_PLUGIN digest drifted between launch and grading: refusing to grade",
                                 "label": "ENVIRONMENT ERROR (grader not bound to launch-time hashes), not a quality failure",
                                 "frozen": prep["grader_freeze"], "now": grader_freeze()}
        elif grade:
            g = grading.grade(ws / "repo")
            receipt["grader"] = {"status": g.get("status"), "exit": g.get("exit"), "checks": g.get("checks"),
                                 "composite": (g.get("gate") or {}).get("composite"), "test_only_switches": g.get("test_only_switches"),
                                 "via": "standalone servo quality-gate (existing trusted grader)",
                                 "label": "grader score on the candidate tree" + (" (DRY RUN: not a model result)" if mode == "dry-run" else "")
                                          + (" [INVALID RUN: model identity]" if str(receipt.get("run_validity", "")).startswith("invalid") else "")
                                          + (" [TRUNCATED: operator smoke cap]" if cand.get("truncated_by") else "")}
        return receipt
    except DriverRefusal as e:
        receipt["refused"] = {"probe": e.probe, "detail": e.detail}
        return receipt
    finally:
        if proxy:
            proxy.close()
        shutil.rmtree(base, ignore_errors=True)


# ------------------------------------------------------------------ transport probe (real CLI, stub upstream)
PROBE_FAKE_CREDENTIAL = "FAKE-operator-credential-" + "0" * 12  # preflight/tests only: not a real credential
PROBE_FAKE_SESSION = "tid=stubtid;exp=4102444800;sku=stub:" + "ab" * 32


class StubCopilotUpstream:
    """Local stand-in for api.github.com in the preflight: answers the two auth endpoints with a FAKE session token and
    refuses everything else (no model, no network). Records what the operator side saw, never any secret value."""
    name = "local-stub (fake credential, no network)"

    def __init__(self, fake_cred: str = PROBE_FAKE_CREDENTIAL, fake_session: str = PROBE_FAKE_SESSION):
        self.fake_cred, self.fake_session, self.seen = fake_cred, fake_session, []

    def __call__(self, host, method, path, headers, body):
        a = headers.get("authorization", "")
        got = ("fake-credential" if a.endswith(self.fake_cred) else "fake-session" if a.endswith(self.fake_session)
               else "other")
        self.seen.append({"host": host, "method": method, "path": path.split("?")[0][:80], "upstream_saw": got})
        p = path.split("?")[0]
        if p.startswith("/copilot_internal/v2/token"):
            return 200, {"content-type": "application/json"}, json.dumps({
                "token": self.fake_session, "expires_at": 4102444800, "refresh_in": 1500,
                "endpoints": {"api": "https://api.individual.githubcopilot.com"}}).encode()
        if p.startswith("/copilot_internal/user"):
            return 200, {"content-type": "application/json"}, json.dumps({
                "login": "stub", "copilot_plan": "individual",
                "endpoints": {"api": "https://api.individual.githubcopilot.com"}}).encode()
        return 403, {"content-type": "application/json"}, b'{"message":"stub upstream: refused"}'


def transport_probe(cli: Path, plugin_cache: Path, plugin_src: Path, *, sandboxed: bool = True,
                    tls_permits: tuple[str, ...] = TLS_PERMITS, env_drop: tuple[str, ...] = (), profile: str = "a",
                    a_cache: Path | None = None) -> dict:
    """Real CLI, worker-shaped deny-default profile, per-run DUMMY token, FAKE credential, local stub upstream: does a
    TLS handshake through the operator proxy complete inside the sandbox, and does the swap work end to end?
    No real credential is read and nothing leaves the machine (the stub is in-process)."""
    base = Path(tempfile.mkdtemp(prefix="v3p-c3t-", dir="/tmp")).resolve()
    proxy = None
    try:
        snap = _snapshot(profile, plugin_src, plugin_cache, a_cache) if profile == "b" else snapshot_plugin(plugin_src, plugin_cache)
        ws = base / "ws"
        (ws / "repo").mkdir(parents=True)
        (ws / "fixture").mkdir()
        (ws / ".tmp").mkdir()
        for dname in ("home", "copilot-home", "logs", "out", "trust"):
            (base / dname).mkdir()
        ca_op = base / "ca-operator-only"
        shutil.copy2(mint_ca(ca_op), base / "trust" / "ca.pem")
        dummy = new_dummy_pat()
        stub = StubCopilotUpstream()
        tokens = TokenMap(FakeCredential(PROBE_FAKE_CREDENTIAL), dummy)
        proxy = InjectingProxy(ca_op, tokens, stub, HOST_PATTERNS)
        proxy.start()
        launch = build_launch(cli=cli, base=base, ws=ws, snapshot=Path(snap["path"]), ca_pem=base / "trust" / "ca.pem",
                              proxy_port=proxy.port, prompt="offline transport probe", model="none", max_ai_credits="30",
                              max_continues="1", reasoning_effort=None, dummy_token=dummy)
        (base / "worker.sb").write_text(worker_profile_for(cli=cli, base=base, ws=ws, snapshot=Path(snap["path"]),
                                                          ca_dir_public=base / "trust", proxy_port=proxy.port,
                                                          tls_permits=tls_permits))
        env = {k: v for k, v in launch["env"].items() if k not in env_drop}
        r = common.run([*([isolation.SANDBOX_EXEC, "-f", str(base / "worker.sb")] if sandboxed else []), *launch["argv"]],
                       timeout=90, env=env, cwd=str(ws / "repo"))
        text = (r["stdout"] or "") + (r["stderr"] or "")
        for f in sorted((base / "logs").glob("*")):
            if f.is_file():
                text += f.read_text(errors="replace")
        # dummy-token confinement: where can the (per-run, worthless-without-the-proxy) dummy be read from?
        in_files = sorted(str(f.relative_to(base)) for dname in ("logs", "copilot-home", "home", "out")
                          for f in (base / dname).rglob("*") if f.is_file() and not f.is_symlink()
                          and dummy.encode() in f.read_bytes())
        sh = common.run([isolation.SANDBOX_EXEC, "-f", str(base / "worker.sb"), "/bin/sh", "-c", "set"], timeout=20, env=env,
                        cwd=str(ws / "repo")) if sandboxed else {"stdout": "", "exit": None}
        sh_out = sh["stdout"] or ""
        confinement = {"dummy_in_cli_written_files": in_files, "sandboxed_shell_exec_exit": sh["exit"],
                       "dummy_visible_in_sandboxed_shell_env": dummy in sh_out,
                       "fake_real_secret_in_sandboxed_shell_env": PROBE_FAKE_CREDENTIAL in sh_out,
                       "fake_real_secret_in_cli_written_files": sorted(
                           str(f.relative_to(base)) for dname in ("logs", "copilot-home", "home", "out")
                           for f in (base / dname).rglob("*") if f.is_file() and not f.is_symlink()
                           and PROBE_FAKE_CREDENTIAL.encode() in f.read_bytes()),
                       "note": "the dummy is by design visible to the candidate (its own env/CLI dirs); it is worthless "
                               "off-proxy, so confinement rests on the proxy's host+method+path allowlist, not on hiding the dummy"}
        ev = [e["event"] for e in proxy.log]
        reqs = [e for e in proxy.log if e["event"] == "request"]
        return {"cli_exit": r["exit"], "timed_out": r["timed_out"], "proxy_events": sorted(set(ev)),
                "connect_hosts": sorted({e["host"] for e in proxy.log if e["event"] == "connect"}),
                "refused_requests": [e["request_line"] for e in proxy.log if e["event"] == "refused"],
                "tls_established_inside_sandbox": "tls-established" in ev, "requests_seen": len(reqs),
                "request_paths": [f'{e["host"]}{e["path"]}' for e in reqs],
                "client_auth_kinds": sorted({e["client_auth_kind"] for e in reqs}),
                "client_sent_dummy_only": bool(reqs) and all(e["client_auth_kind"] in ("pat", "session", "none") for e in reqs),
                "upstream_saw": sorted({s["upstream_saw"] for s in stub.seen}),
                "session_token_substituted": any(e.get("session_token_substituted") for e in reqs),
                "session_token_used_by_cli": any(e["client_auth_kind"] == "session" for e in reqs),
                "fake_secrets_in_candidate_output": any(sec in text for sec in (PROBE_FAKE_CREDENTIAL, PROBE_FAKE_SESSION,
                                                                                 "ab" * 32)),
                "dummy_confinement": confinement,
                "refused_endpoints": [f'{e["method"]} {e["host"]}{e["path"]}' for e in reqs if e.get("refused", "").startswith("endpoint")],
                "handshake_errors": [e.get("reason") for e in proxy.log if e["event"] == "tls-handshake-failed"][:3],
                "output_head": common.sanitize_text(text[:240]).replace("\n", " "),
                "model_call_made": False, "forwarded_to_real_upstream": 0}
    finally:
        if proxy:
            proxy.close()
        shutil.rmtree(base, ignore_errors=True)


def preflight_only(cli: Path, plugin_cache: Path, plugin_src: Path, *, profile: str = "a", a_cache: Path | None = None) -> dict:
    rec: dict = {"label": "c3_driver --preflight-only: real CLI, probe-only, NO MODEL CALL, NO REAL CREDENTIAL (not a trial result)",
                 "started": _iso(), "operator_prep": {}}
    try:
        rec["operator_prep"]["cli"] = check_identity(cli, PIN_CLI)
        ver, nocred = preflight.cli_probes()
        rec["operator_prep"]["cli_deny_default_probes"] = {"version": ver, "no_credential_probe": nocred}
        if profile == "b":
            rec["operator_prep"]["plugin_snapshot"] = _snapshot(profile, plugin_src, plugin_cache, a_cache)
            rec["transport"] = transport_probe(Path(cli).resolve(), plugin_cache, plugin_src, profile=profile, a_cache=a_cache)
        else:
            rec["operator_prep"]["plugin_snapshot"] = snapshot_plugin(plugin_src, plugin_cache)
            rec["transport"] = transport_probe(Path(cli).resolve(), plugin_cache, plugin_src)
    except DriverRefusal as e:
        rec.update(status="blocked", blocked_probe=e.probe, detail=e.detail, blocked_probes=[f"{e.probe}: {e.detail}"])
        return rec
    t = rec["transport"]
    blocked = []
    if ver.get("status") != "ok" or nocred.get("status") != "ok":
        blocked.append("cli deny-default probes")
    if not t["tls_established_inside_sandbox"]:
        blocked.append("transport: TLS through the operator proxy does not complete inside the deny-default sandbox")
    elif not t["requests_seen"] or not t["client_sent_dummy_only"] or "fake-credential" not in t["upstream_saw"]:
        blocked.append("transport: dummy->real credential substitution not observed end to end")
    c = t.get("dummy_confinement") or {}
    if c.get("fake_real_secret_in_sandboxed_shell_env") or c.get("fake_real_secret_in_cli_written_files"):
        blocked.append("transport: a (fake) real secret is reachable from a sandboxed shell or the CLI's own dirs")
    if t.get("refused_endpoints"):
        blocked.append(f"transport: the CLI needs endpoints outside the allowlist: {t['refused_endpoints']}")
    if t["fake_secrets_in_candidate_output"]:
        blocked.append("transport: a (fake) real secret reached the candidate's output")
    rec["status"] = "blocked" if blocked else "ready"
    rec["blocked_probes"] = blocked
    rec["credential_out_of_candidate_reach"] = not blocked
    rec["transport_mechanism"] = {"host_allowlist": list(HOST_PATTERNS), "ca_trust_env": ["NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"],
                                  "sandbox_permits_added": list(TLS_PERMITS),
                                  "endpoint_allowlist": [[h if isinstance(h, str) else list(h), [list(e) for e in eps]]
                                                         for h, eps in ENDPOINT_RULES]}
    return rec


# ------------------------------------------------------------------ smoke / trial
def _stamp() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


# github.com login, or an Enterprise Managed User login `<handle>_<shortcode>` (exactly one alphanumeric `_` suffix, ASCII only)
LOGIN_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}(?:_[A-Za-z0-9]{1,20})?")


def verify_identity(token: str, expected_login: str, upstream) -> tuple[str | None, str | None]:
    """GET api.github.com/user through an injectable upstream. -> (verified_login | None, problem | None). Only the login
    is ever returned/logged; the token is not kept."""
    try:
        status, _h, body = upstream("api.github.com", "GET", "/user",
                                    {"authorization": f"Bearer {token}", "accept": "application/vnd.github+json",
                                     "user-agent": "jig-c3-driver"}, b"")
        raw = body if isinstance(body, (bytes, bytearray)) else b"".join(body)
    except Exception as e:  # noqa: BLE001
        return None, f"identity check failed: {type(e).__name__}"
    if status != 200:
        return None, f"identity check returned HTTP {status}"
    try:
        login = json.loads(raw).get("login")
    except ValueError:
        return None, "identity check returned non-JSON"
    if not isinstance(login, str) or not login:
        return None, "identity check returned no login"
    if login.lower() != expected_login.lower():
        return login, f"credential identity mismatch: expected {expected_login!r}, token belongs to {login!r}"
    return login, None


def real_run(kind: str, a, cli: Path, cache: Path) -> int:
    """--smoke / --trial. Refuses (2) without the owner-approval reference, blocks (3) unless preflight is `ready` and
    an operator credential exists; the credential source is consulted only after both."""
    profile = getattr(a, "profile", "a") or "a"
    if profile == "b":
        # A live B run needs a pinned B digest AND its own approval reference; A's (and 125-01b's) reference does not carry over.
        if B_EXPECTED_DIGEST is None or B_APPROVAL_REF is None or a.i_have_owner_approval != B_APPROVAL_REF:
            print(json.dumps({"status": "refused", "detail": f"--{kind} --profile b is not approved: it needs the pinned B digest and "
                                                              f"--i-have-owner-approval {B_APPROVAL_REF}; credential source not consulted"}))
            return 2
    elif a.i_have_owner_approval != APPROVAL_REF:
        print(json.dumps({"status": "refused", "detail": f"--{kind} needs --i-have-owner-approval {APPROVAL_REF}"}))
        return 2
    bkw = {"profile": "b", "a_cache": getattr(a, "profile_a_cache", None) and Path(a.profile_a_cache)} if profile == "b" else {}
    sfx = "-b" if profile == "b" else ""
    expected = getattr(a, "expected_login", None) or ""  # validated raw: no stripping
    if not expected.strip():
        print(json.dumps({"status": "refused", "detail": f"--{kind} needs --expected-login LOGIN (the owner-chosen GitHub "
                                                          "account whose credential the proxy may hold); credential source not consulted"}))
        return 2
    if not LOGIN_RE.fullmatch(expected):
        print(json.dumps({"status": "refused", "detail": "--expected-login is not a valid GitHub login "
                                                          "(ASCII letters/digits/single hyphens, 1-39 chars, plus an optional single `_<alphanumeric shortcode>` "
                                                          "Enterprise Managed User suffix); credential source not consulted"}))
        return 2
    prompt = SMOKE["prompt"]
    if kind == "trial":
        if not a.prompt_file:
            print(json.dumps({"status": "refused", "detail": "--trial needs --prompt-file (frozen: c3_prompts/h02-current-jig.md)"}))
            return 2
        pf = Path(a.prompt_file)
        if not pf.is_file() or common.sha256_file(pf) != FROZEN_PROMPT_SHA256:
            print(json.dumps({"status": "refused", "detail": f"--trial accepts only the frozen prompt (sha256 {FROZEN_PROMPT_SHA256})"}))
            return 2
        prompt = pf.read_text()
    stamp = _stamp()
    pre = preflight_only(cli, cache, PLUGIN_SRC, **bkw)
    if pre.get("status") != "ready":
        out = Path(a.out) if a.out else EVIDENCE / f"{kind}{sfx}-blocked-{stamp}.json"
        common.write_json(out, pre)
        print(json.dumps({"status": "blocked", "blocked_probes": pre.get("blocked_probes"), "receipt": str(out),
                          "detail": "preflight not ready; credential source NOT consulted; nothing launched"}))
        return 3
    source = GhAuthToken(expected)
    tok = source.token()
    if not tok:
        print(json.dumps({"status": "blocked", "detail": f"operator-side `gh auth token --user {expected}` returned no credential; nothing launched"}))
        return 3
    upstream = RealUpstream()
    verified, problem = verify_identity(tok, expected, upstream)
    tok = None  # dropped: the proxy's CredentialSource holds the only in-memory copy
    if problem:
        print(json.dumps({"status": "blocked", "detail": f"{problem}; nothing launched",
                          "credential_identity": {"expected_login": expected, "verified_login": verified}}))
        return 3
    cfg = {**APPROVED, **({k: SMOKE[k] for k in ("max_ai_credits", "max_autopilot_continues", "timeout_s")} if kind == "smoke" else {})}
    rec = run_trial(mode=kind, cli=cli, pin=PIN_CLI, prompt=prompt, model=cfg["model"], max_ai_credits=cfg["max_ai_credits"],
                    max_continues=cfg["max_autopilot_continues"], reasoning_effort=cfg["reasoning_effort"],
                    timeout_s=cfg["timeout_s"], source=source, upstream=upstream, plugin_src=PLUGIN_SRC,
                    plugin_cache=cache, grade=(kind == "trial"), max_model_requests=MODEL_REQUEST_LIMITS[kind]["hard_cap"],
                    flag_model_requests_over=MODEL_REQUEST_LIMITS[kind]["flag_over"], pin_profile=True,
                    retain=common.CACHE / "c3-runs" / f"{kind}{sfx}-{stamp}", patch_out=EVIDENCE / f"{kind}{sfx}-{stamp}.patch",
                    **({"profile": "b", "profile_a_cache": bkw["a_cache"]} if profile == "b" else {}))
    rec["credential_identity"] = {"expected_login": expected, "verified_login": verified, "source": "gh auth token --user",
                                  "verified_via": "api.github.com/user"}
    rec["settings"] = {**cfg, "prompt_sha256": common.sha256_bytes(prompt.encode()), "approval": B_APPROVAL_REF if profile == "b" else APPROVAL_REF}
    rec["preflight"] = {"status": pre["status"], "transport_mechanism": pre.get("transport_mechanism")}
    rec["label"] = ("--smoke: ONE trivial authenticated call proving auth/model/usage through the isolation boundary "
                    "(preflight usage, NOT a trial)" if kind == "smoke" else "--trial: the single approved 125-01b H02 trial (C3)")
    if (rec.get("candidate") or {}).get("truncated_by"):
        rec["label"] = "[TRUNCATED: operator smoke cap] (not a clean success) " + rec["label"]
    out = Path(a.out) if a.out else EVIDENCE / f"{kind}{sfx}-{stamp}.json"
    common.write_json(out, redact(json.loads(json.dumps(rec).replace(str(Path.home()), "~")), []))
    c = rec.get("candidate") or {}
    print(json.dumps({"status": (rec.get("grader") or {}).get("status") or ("refused" if rec.get("refused") else "done"),
                      "candidate_exit": c.get("exit"), "receipt": str(out)}))
    ge = (rec.get("grader") or {}).get("exit")
    if kind == "trial" and not rec.get("refused") and ge in (0, 1, 2):
        return ge  # the trusted grader's own verdict: 0 pass / 1 quality fail / 2 environment error
    return 0 if c.get("exit") == 0 and not rec.get("refused") else 1


def profile_inventory(cli: Path, cache: Path, plugin_src: Path, *, profile: str = "a", a_cache: Path | None = None) -> dict:
    """Offline (dead proxy, no credential, no model call): disable the builtin skills in a temp COPILOT_HOME and inventory what the
    pinned CLI would load for the case repo. Writes nothing but the returned record."""
    base = Path(tempfile.mkdtemp(prefix="v3p-c3inv-", dir="/tmp")).resolve()
    try:
        try:
            ident = check_identity(cli, {"sha256": PIN_CLI["sha256"], "version": PIN_CLI["version"]})
            snap = _snapshot(profile, plugin_src, cache, a_cache) if profile == "b" else snapshot_plugin(plugin_src, cache)
        except DriverRefusal as e:
            if profile != "b":
                raise
            return {"status": "blocked", "profile": "b", "reason": str(e)}
        export_h02.export(base / "export")
        ws = base / "ws"
        ws.mkdir()
        shutil.copytree(base / "export" / "tree", ws / "repo", symlinks=True)
        for n in ("home", "copilot-home", "logs", "out"):
            (base / n).mkdir()
        ln = build_launch(cli=Path(cli).resolve(), base=base, ws=ws, snapshot=Path(snap["path"]), ca_pem=base / "ca.pem", proxy_port=9,
                          prompt="x", model="x", max_ai_credits="0", max_continues="0", reasoning_effort=None, dummy_token="dummy-inventory")
        rec = {"status": "ok", "label": "offline profile inventory: no credential, no network, no model call", "cli": ident,
               "plugin_snapshot_sha256": snap.get("sha256") or snap.get("digest")}
        bk, sk = {}, {}
        if profile == "b":
            rec["plugin_snapshot_sha256"] = snap["tree_digest"]
            rec["profile"] = {"id": "b", "a_digest": snap["a_tree_digest"], "b_digest": snap["tree_digest"],
                              "b_digest_status": snap["b_digest_status"], "enabled_set": snap["enabled_set"],
                              "disabled_skills": snap["disabled_skills"], "plugin_version": snap["plugin_version"],
                              "files": snap["files"], "source": snap["source"]}
            bk = {"names": (*c3_profile.BUILTIN_SKILLS, *snap["disabled_skills"]), "plugin_dir": Path(snap["path"]), "strict": True}
            sk = {"allowed": c3_profile.B_ALLOWED}
        try:
            rec["builtin_skills_disabled"] = c3_profile.disable_builtin_skills(Path(cli).resolve(), ln["env"], ws / "repo", ln["dirs"]["copilot_home"], **bk)
            rec["inventory"] = c3_profile.instruction_inventory(Path(cli).resolve(), ln["env"], ws / "repo")
            rec["skill_inventory"] = c3_profile.skill_inventory(Path(cli).resolve(), ln["env"], ws / "repo", Path(snap["path"]), **sk)
        except c3_profile.ProfilePinError as e:
            rec.update(status="blocked", reason=str(e))
        masked = json.dumps(rec).replace(str(base), "<run>").replace(str(Path(cache).resolve()), "<cache>")  # raw temp/cache paths out
        return json.loads(masked)
    finally:
        shutil.rmtree(base, ignore_errors=True)
        if profile != "b" and cache.exists():  # B never makes the cache root (and so A) writable
            _chmod_tree(cache, writable=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    for m in ("dry-run", "preflight-only", "profile-inventory", "smoke", "trial"):
        g.add_argument(f"--{m}", action="store_true")
    ap.add_argument("--prompt-file", help="--trial only: the task prompt (explicit; frozen file: c3_prompts/h02-current-jig.md)")
    ap.add_argument("--i-have-owner-approval", help=f"--smoke/--trial only: must be exactly {APPROVAL_REF}")
    ap.add_argument("--expected-login", help="--smoke/--trial only, REQUIRED: the owner-chosen GitHub login. The proxy credential is "
                    "`gh auth token --hostname github.com --user LOGIN` (env tokens ignored) and is verified against api.github.com/user "
                    "before anything launches; a mismatch blocks (exit 3)")
    ap.add_argument("--out", help="receipt path (default: evidence/c3/<mode>-<utc>.json; `-b` suffix under --profile b)")
    ap.add_argument("--profile", choices=("a", "b"), default="a", help="a (default): the installed jig plugin as snapshotted. b: the retained "
                    "A snapshot + the thin `start` skill (built offline); --smoke/--trial refuse under b until B is approved")
    ap.add_argument("--profile-a-cache", help="--profile b only: the retained A snapshot (default: .cache/jig-plugin-d80803ea045b)")
    a = ap.parse_args(argv)
    if a.profile != "b" and a.profile_a_cache:
        ap.error("--profile-a-cache needs --profile b")
    cache = common.CACHE
    stamp = _stamp()
    bkw = {"profile": "b", "a_cache": Path(a.profile_a_cache) if a.profile_a_cache else A_CACHE_DEFAULT} if a.profile == "b" else {}
    sfx = "-b" if a.profile == "b" else ""
    cli = Path(common.copilot_cli_path() or "")
    if a.smoke or a.trial:
        return real_run("smoke" if a.smoke else "trial", a, cli, cache)
    if a.profile_inventory:
        rec = profile_inventory(cli, cache, PLUGIN_SRC, **bkw)
        out = Path(a.out) if a.out else EVIDENCE / f"profile-inventory{sfx}.json"
        common.write_json(out, json.loads(json.dumps(rec).replace(str(Path.home()), "~")))
        print(json.dumps({"status": rec["status"], "receipt": str(out)}))
        return 0 if rec["status"] == "ok" else 1
    if a.preflight_only:
        rec = preflight_only(cli, cache, PLUGIN_SRC, **bkw)
        out = Path(a.out) if a.out else EVIDENCE / f"preflight-only{sfx}-{stamp}.json"
    else:
        dd = Path(tempfile.mkdtemp(prefix="v3p-c3f-", dir="/tmp")).resolve()
        fake = dd / "fake-copilot"
        fake.write_text(FAKE_CLI)
        fake.chmod(0o755)
        pin = {"sha256": common.sha256_file(fake), "version": "fake"}
        rec = run_trial(mode="dry-run", cli=fake, pin=pin, prompt="dry-run prompt (no model)", model="none", max_ai_credits="0",
                        max_continues="0", reasoning_effort=None, timeout_s=120, source=NoCredential(), upstream=RefusingUpstream(),
                        plugin_src=PLUGIN_SRC, plugin_cache=cache,
                        **({"profile": "b", "profile_a_cache": bkw["a_cache"]} if a.profile == "b" else {}))
        rec["label"] = "c3_driver --dry-run: FAKE CLI, no model, no network; exercises launch -> capture -> grade (not a trial result)"
        shutil.rmtree(dd, ignore_errors=True)
        out = Path(a.out) if a.out else EVIDENCE / f"dry-run{sfx}-{stamp}.json"
    common.write_json(out, json.loads(json.dumps(rec).replace(str(Path.home()), "~")))
    print(json.dumps({"status": rec.get("status") or (rec.get("grader") or {}).get("status") or ("refused" if rec.get("refused") else "done"),
                      "receipt": str(out)}))
    return 1 if rec.get("status") == "blocked" or rec.get("refused") else 0


if __name__ == "__main__":
    sys.exit(main())
