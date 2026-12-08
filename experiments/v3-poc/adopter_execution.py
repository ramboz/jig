"""Adopter actual entry (spec 125, adopter comparison): one fresh native candidate or judge role
per call.

This is the smallest launch path on the existing backend. It reuses `adopter_launch` (the
immutable helper and locator overlay and the selected python and git roles), `c3_driver` (launch
argv, identity, retention), `c3_proxy` (the credential-injecting model proxy) and `isolation`
(the Seatbelt profile). It does not use the historical `real_run`, its H02 approval, its 3600
second timeout or its 400 request flag.

Hard local controls, enforced in this entry path and covering the process and every descendant:
  * at most 100 forwarded requests per role (all requests the proxy would send upstream, counted
    here and refused past the cap);
  * an 1800 second stop per role, anchored at the claim, then SIGTERM and SIGKILL to the process
    group, then every process that carries the run's private kernel label (found with libsystem
    `sandbox_check`, qualified on the host before a real role is admitted: a host where it does
    not pass is refused before any claim or credential lookup), then the tracked descendants and
    a marker sweep.
Soft targets, observed and never guaranteed: 150 native credits per candidate arm, 20 for the one
judge and 320 combined. The entry reads native usage wherever the host exposes it, records the
source and time, closes the model gate and stops the role when a target is seen, and keeps the
final usage and overrun. Local termination cannot bound charges already incurred at the provider.

Nothing here makes a provider call. `real_credentials` is the only code that looks up an operator
credential, and `main` hands it over uncalled; `run_role` calls it exactly once, after every
identity gate and after the claim.

Offline operations that start no task, look up no credential and open no network: `prepare`
stages and digests the inputs, `probe` and `probe-judge` qualify the pinned binary (and the judge
bundle) against its own native help, and `native-checks` runs `npm test` and `npm run lint` on a
retained candidate tree, in a scratch copy, under the candidate's deny-default profile with no
network rule.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import ctypes
import dataclasses
import hashlib
import json
import math
import os
import re
import secrets
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adopter_launch as al  # noqa: E402
import c3_driver as d  # noqa: E402
import c3_profile as cp  # noqa: E402
import c3_proxy as px  # noqa: E402
import common  # noqa: E402
import isolation  # noqa: E402
import seatbelt  # noqa: E402

SCHEMA = "adopter-entry/1"
PLAN = HERE.parents[1] / "docs" / "specs" / "125-v3-poc" / "plan.md"
REQUEST_SHA256 = "f57230c90289f3173b2a707ebac873e99e32b3d057f55023821f7db601610e11"
MAX_FORWARDED = 100
WALL_CLOCK_S = 1800
SOFT_TARGETS = {"candidate": 150, "judge": 20, "combined": 320}
SOFT_GRACE_S = (
    30  # after a soft target: wait this long for a natural exit and a usage flush, then SIGTERM
)
TERM_GRACE_S = 5  # SIGTERM to SIGKILL
# cleanup passes in a row that must find nothing to kill before a run is called clean: a process
# still forking or executing at one pass is seen at the next
SETTLE_PASSES = 2
SETTLE_PAUSE_S = 0.25
SETTLE_MAX_S = 30.0
CONTAINMENT_MECHANISM = (
    "seatbelt-label: every process started under the run's Seatbelt profile inherits a "
    "per-run mach-lookup grant; the operator asks the kernel which pids hold it "
    "(libsystem sandbox_check), then freezes and kills them"
)
CORRECTION_RECORD = "docs/specs/125-v3-poc/evidence/adopter/actual-entry/corrections-r1/README.md"
# the pinned npm starts with `#!/usr/bin/env node`; the backend list
# (adopter_launch.NATIVE_TOOL_EXEC) is not changed
ENTRY_NATIVE_EXEC = ("/usr/bin/env",)
NATIVE_CHECKS_SCHEMA = "adopter-native-checks/1"
NATIVE_CHECKS = (
    ("test", ("test",)),
    ("lint", ("run", "lint")),
)  # `npm test`, then `npm run lint`: nothing else is ever run
# per check; a check still running at this time is killed and recorded as timed out, never as a pass
NATIVE_CHECK_TIMEOUT_S = 600
NATIVE_KEEP_BYTES = (
    8_000_000  # per stream; the byte count and the sha256 cover every byte whatever is kept
)
_NATIVE_ENV_DROP = (
    "COPILOT_GITHUB_TOKEN",
    "HTTPS_PROXY",
    "HTTP_PROXY",
    "NO_PROXY",
    "NODE_EXTRA_CA_CERTS",
    "SSL_CERT_FILE",
    "COPILOT_SYSTEM_PROXY",
    "COPILOT_AUTO_UPDATE",
    "COPILOT_PLUGIN_DIR_ONLY",
    "COPILOT_HOME",
)  # the CLI's own variables: a check is not the CLI
APPROVAL_REF = "tasks.md#current-work-owner-approved-soft-stop-execution-december-7-2026-1122-pt"
TARGET_PIN = {"repo": "ramboz/airlockjs", "commit": "d2fc4b74adc7807ec2b49128fd010dabd63a2649"}
# incl. .git, no node_modules
INPUT_DIGEST_FULL = "0b051e22d4500d0041c43fe03e19a56e716a362cd90a58243eab88b6a6efef0a"
INPUT_DIGEST_SOURCE = (
    "785d4b5c3bcfcf0749c4ad87c107c8e8b698c91bc550969ef9d529575f194d6f"  # skip .git and skills
)
FROZEN_PLUGIN_DIGESTS = {
    "A": "d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd",
    "B": "d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc",
}
CLI_PIN = {
    "sha256": "ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5",
    "version": "1.0.115-7",
}
_SCRATCH = Path(
    "/Users/ramboz/.copilot/session-state/01ea9e50-be5c-4ae4-b639-fca54b7ac689/files/adopter-scratch"
)
_FROZEN_CACHE = Path(
    "/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache"
)
DEFAULT_PATHS = {
    "common_input": _SCRATCH / "common-input",
    "frozen_a": _FROZEN_CACHE / "jig-plugin-d80803ea045b",
    "frozen_b": _FROZEN_CACHE / "jig-plugin-d0a21391e934",
    "cli": Path("/Users/ramboz/Library/Caches/copilot-sdk/cli/1.0.115-7/copilot"),
}
VALID_MODEL_IDENTITY = "ok: model identity (not a quality or success claim)"
# the one tool permission added to the shared allow list: the adopter's literal python3 route
CANDIDATE_EXTRA_TOOL = "shell(python3:*)"
STOP_REASONS = (
    "natural_exit",
    "soft_target",
    "request_cap",
    "wall_clock",
    "operator_interrupt",
    "model_violation",
    "served_model_mismatch",
)
HARD_STOPS = (
    "model_violation",
    "served_model_mismatch",
)  # the run is already invalid: no grace period, SIGKILL at once
# What the pinned CLI's own --help says about the two flags this entry relies on for credits and
# usage. The text is copied from the retained real help (actual-entry/probe-A.json,
# cli.help_flag_context); a test compares it with that file. Nothing here says whether the CLI
# enforces --max-ai-credits as a hard stop, because the help does not.
NATIVE_HELP = {
    "--max-ai-credits": "Set max AI credits for this session",
    "--usage-output-file": (
        "Write final usage statistics as JSON to the specified file when the session ends, "
        "also for -p and --silent runs: "
        "AI credits, premium requests, and input, output, cache and reasoning tokens per model "
        "and per agent (main and each"
    ),
}
# of the pinned CLI's whole --help output (15998 bytes)
NATIVE_HELP_SHA256 = "179cb05f5d701bce5a5281d191ce9f5e40b287584b166c5777f1a0e6ccbbfb1e"
# Every place a credit or usage reading can come from, and what it is. All of them sit in
# directories the role can write inside its sandbox, so a role could have written any of them;
# none is accounting the operator can trust. Only the final usage file is documented by the
# native help.
SOURCE_KINDS = {
    "usage_file_final": (
        "cli_native_end_of_session_accounting",
        True,
        "the CLI writes this file when the session ends (the native help documents it); "
        "it sits in the role's writable output directory",
    ),
    "usage_file": (
        "role_writable_usage_file_read_during_session",
        False,
        "the same file read while the role runs; "
        "the native help documents it only for the end of the session",
    ),
    "stdout": ("role_process_stdout", False, "lines the role's own process printed"),
    "log": (
        "cli_log_file_in_role_writable_directory",
        False,
        "a file in the CLI log directory, which the role can write",
    ),
    "session": (
        "cli_session_state_in_role_writable_directory",
        False,
        "CLI session state under the role's home, which the role can write",
    ),
}
_CRED_KEY = re.compile(r"(?i)(token|secret|passw|credential|api_?key)")
_CONFIG_FILES = (
    "CLAUDE.md",
    "AGENTS.md",
    ".claude/settings.json",
    ".git/config",
    ".github/copilot-instructions.md",
)
_CONFIG_PREFIXES = (".jig/", ".servo/", ".github/instructions/")
WORKFLOW_READING = (
    "Workflow exposure is read as neither, A only, B only or both, and only from what the host "
    "stream exposed. An unobserved dispatch is never read as neither."
)
LIMITS_NOTE = (
    "Hard local limits: at most {fwd} forwarded requests and {wall} seconds from the claim, "
    "both covering the process and its descendants. Soft native-credit targets are observed, "
    "not guaranteed: the entry stops issuing new work when one is seen and keeps the final "
    "usage and overrun. Local termination cannot bound already-incurred provider charges, and "
    "requests in flight at a stop can add an unknown amount. The owner accepts that and no "
    "guaranteed maximum credit cost."
)


class EntryRefusal(Exception):
    """A refusal before the claim, or a refused argument: nothing started and no credential was
    consulted."""

    def __init__(self, gate: str, detail: str):
        super().__init__(f"{gate}: {detail}")
        self.gate, self.detail = gate, detail


class CredentialFailure(Exception):
    """The operator credential could not be obtained or verified (fail closed)."""


@dataclasses.dataclass(kw_only=True)
class RoleSpec:
    role: str  # "candidate" or "judge"
    out: Path
    cli: Path
    cli_pin: dict
    model: str
    prompt: str
    arm: str | None = None
    reasoning_effort: str | None = None
    max_continues: int | None = None
    input_dir: Path | None = None
    expected_input_digest: str | None = None
    snapshot: Path | None = None
    expected_snapshot_digest: str | None = None
    bundle: Path | None = None
    soft_target: float | None = None
    wall_clock_s: float = WALL_CLOCK_S
    max_forwarded: int = MAX_FORWARDED
    soft_grace_s: float = SOFT_GRACE_S
    term_grace_s: float = TERM_GRACE_S
    spent_so_far: float = 0
    combined_target: float = SOFT_TARGETS["combined"]
    mode: str = (
        "offline-control"  # "real" is the only mode that is evidence; real mode pins every constant
    )
    label: str | None = None
    retain: Path | None = None
    target_head: str | None = None
    expected_login: str | None = None
    prereg_sha256: str | None = (
        None  # sha256 of the preregistration file `main` read; recorded in the receipt
    )

    def __post_init__(self):
        if self.soft_target is None:
            self.soft_target = SOFT_TARGETS[self.role]


@dataclasses.dataclass
class Layout:
    base: Path
    home: Path
    chome: Path
    logs: Path
    out: Path
    trust: Path
    ws: Path
    repo: Path
    tmp: Path
    # operator-only sibling (CA key, profiles, wrapper): outside every path a profile grants
    op: Path

    def remove(self) -> None:
        for p in (self.base, self.op):
            shutil.rmtree(p, ignore_errors=True)


def make_layout(role: str) -> Layout:
    base = Path(tempfile.mkdtemp(prefix=f"v3p-adopter-{role}-", dir="/tmp")).resolve()
    op = base.with_name(base.name + "-op")
    op.mkdir()
    lay = Layout(
        base=base,
        home=base / "home",
        chome=base / "copilot-home",
        logs=base / "logs",
        out=base / "out",
        trust=base / "trust",
        ws=base / "ws",
        repo=base / "ws" / "repo",
        tmp=base / "ws" / ".tmp",
        op=op,
    )
    for p in (lay.home, lay.chome, lay.logs, lay.out, lay.trust, lay.ws, lay.tmp):
        p.mkdir(parents=True)
    if role == "judge":
        lay.repo.mkdir()  # an empty scratch: the judge's only writable working directory
    return lay


# ------------------------------ request, budget, limits
def load_request(plan_path: Path | None = None) -> str:
    """The candidate request, byte for byte from the plan's request paragraph, hash pinned."""
    plan = Path(plan_path) if plan_path else PLAN
    try:
        lines = plan.read_text().splitlines()
    except OSError as e:
        raise EntryRefusal("request", f"plan not readable: {type(e).__name__}") from None
    text = None
    for line in lines:
        if line.startswith("**Request, identical in A and B.**"):
            m = re.search(r'"(.*)"\s*$', line)
            text = m.group(1) if m else None
            break
    if text is None:
        raise EntryRefusal("request", "the request paragraph is missing from the plan")
    got = hashlib.sha256(text.encode()).hexdigest()
    if got != REQUEST_SHA256:
        raise EntryRefusal(
            "request", f"request text changed: sha256 {got} is not the pinned {REQUEST_SHA256}"
        )
    return text


def effective_target(role: str, spent: float, combined: float = SOFT_TARGETS["combined"]) -> float:
    """The role's soft target, lowered when the combined target leaves less. A candidate keeps the
    judge's 20 in reserve."""
    reserve = SOFT_TARGETS["judge"] if role == "candidate" else 0
    return min(SOFT_TARGETS[role], combined - spent - reserve)


def prior_spend(out_dir: Path) -> tuple[float, list[str]]:
    """Native credits recorded by earlier REAL receipts, and the roles whose spend is unknown: a
    receipt whose final credits are unknown, a real claim with no receipt at all (the entry was
    killed mid-run), or a receipt that cannot be read. A role that never started spent nothing."""
    out = Path(out_dir)
    known, unknown = 0.0, []
    if not out.is_dir():
        return known, unknown
    for f in sorted(out.glob("*.receipt.json")):
        stem = f.name[: -len(".receipt.json")]
        if stem.startswith("offline-control-"):
            continue
        try:
            rec = json.loads(f.read_text())
        except (OSError, ValueError):
            unknown.append(stem)
            continue
        if rec.get("mode") != "real":
            continue
        if (rec.get("outcome") or {}).get("not_started"):
            continue  # nothing was started, so nothing was spent
        credits = ((rec.get("native_credits") or {}).get("final") or {}).get("credits")
        if isinstance(credits, (int, float)) and not isinstance(credits, bool):
            known += credits
        else:
            unknown.append(stem)
    for c in sorted((out / "claims").glob("*.claim")) if (out / "claims").is_dir() else []:
        stem = c.name[: -len(".claim")]
        if stem.startswith("offline-control-"):
            continue
        receipt = "judge" if stem == "judge-judge" else stem
        if not (out / f"{receipt}.receipt.json").exists():
            unknown.append(f"{receipt} (claimed, no receipt)")
    return known, unknown


def limits_block(spec: RoleSpec, *, effective_target: float) -> dict:
    return {
        "hard": {"max_forwarded_requests": spec.max_forwarded, "wall_clock_s": spec.wall_clock_s},
        "soft": {
            "role_target_native_credits": spec.soft_target,
            "combined_target_native_credits": spec.combined_target,
            "effective_target_native_credits": effective_target,
            "spent_before_this_role_native_credits": spec.spent_so_far,
            "soft_grace_s": spec.soft_grace_s,
            "term_grace_s": spec.term_grace_s,
        },
        "note": LIMITS_NOTE.format(fwd=spec.max_forwarded, wall=spec.wall_clock_s),
    }


# ------------------------------ launch and profile
def _backend_launch(
    spec: RoleSpec, lay: Layout, proxy_port: int, dummy: str, effective: float
) -> dict:
    judge = spec.role == "judge"
    return d.build_launch(
        cli=Path(spec.cli).resolve(),
        base=lay.base,
        ws=lay.ws,
        snapshot=Path(spec.snapshot) if spec.snapshot else lay.trust,
        ca_pem=lay.trust / "ca.pem",
        proxy_port=proxy_port,
        prompt=spec.prompt,
        model=spec.model,
        max_ai_credits=str(int(effective)),
        max_continues=spec.max_continues,
        reasoning_effort=spec.reasoning_effort,
        dummy_token=dummy,
        extra_path=None if judge else f"{al.python_bin_dir()}:{al.native_tool_path()}",
        helper_port=False,
    )


def _close_env(spec: RoleSpec, env: dict) -> dict:
    env.pop("CHROME_BIN", None)  # the adopter has no browser role
    env.pop("NODE_BIN", None)
    if spec.role != "judge":
        env.update(al.native_tool_env())  # git and mkfifo roles for the candidate only
    return env


def build_launch(
    spec: RoleSpec, lay: Layout, proxy_port: int, dummy: str, effective: float
) -> dict:
    """argv and the ENTIRE environment for one role. Candidate: the adopter shape (no fixture dir,
    no helper port, git and python on PATH). Judge: no plugin, read-only over the bundle, read
    tool only."""
    judge = spec.role == "judge"
    launch = _backend_launch(spec, lay, proxy_port, dummy, effective)
    argv, env = launch["argv"], launch["env"]

    def drop(flag: str) -> None:
        i = argv.index(flag)
        del argv[i : i + 2]

    if spec.max_continues is None:
        drop("--max-autopilot-continues")
    if judge:
        drop("--plugin-dir")
        argv[argv.index("--add-dir") + 1] = str(spec.bundle)
    else:
        drop("--add-dir")
    argv[:] = [
        a for a in argv if not a.startswith(("--allow-tool=", "--deny-tool=", "--deny-url="))
    ]
    allow = ("read",) if judge else (*d.ALLOW_TOOLS, CANDIDATE_EXTRA_TOOL)
    deny = ("write", "shell", "memory") if judge else d.DENY_TOOLS
    argv += (
        [f"--allow-tool={t}" for t in allow]
        + [f"--deny-tool={t}" for t in deny]
        + [f"--deny-url={u}" for u in d.DENY_URLS]
    )
    _close_env(spec, env)
    return {"argv": argv, "env": env, "dirs": launch["dirs"]}


def _protect_roots(lay: Layout) -> list[str]:
    """Deny unlink and rename of every role root and of the working copy itself. The roots are
    covered by the `(subpath ...)` write grants, so without this the role could rename one away
    and put a link where it stood; a trusted reader that follows the link would read or delete
    what the link names. This is the last rules in the profile (the last matching rule wins)."""
    q = seatbelt.q
    return [
        f"(deny file-write-unlink (literal {q(os.path.realpath(p))}))"
        for p in (lay.home, lay.chome, lay.logs, lay.out, lay.ws, lay.tmp, lay.repo)
    ]


def _dependency_root(lay: Layout) -> str:
    """The real path the candidate profile grants `process-exec*` on: the working copy's
    `node_modules`, resolved the way the kernel resolves it. In a retained tree that entry is
    candidate output, so a link at it to `/` would turn the grant into exec authority over the
    whole host. It must resolve strictly inside the working copy, else the request is refused
    before any grant text exists. Links inside the dependency tree are not resolved here: the
    grant is a subpath, and the kernel matches it against the resolved path of whatever runs."""
    tree = os.path.realpath(lay.repo)
    root = os.path.realpath(lay.repo / "node_modules")
    if not root.startswith(tree + os.sep):
        raise EntryRefusal(
            "dependency-root",
            f"node_modules in the working copy resolves to {root!r}, which is not inside "
            f"{tree!r}: no execute grant was built and nothing was started",
        )
    return root


def build_profile(
    spec: RoleSpec,
    lay: Layout,
    proxy_port: int | None,
    plan: list[dict] | None,
    identity: "SandboxIdentity | None" = None,
) -> str:
    """The deny-default Seatbelt profile for one role. `proxy_port=None` builds the no-network
    profile (discovery and pin). With `identity` the profile also carries that run's one
    mach-lookup grant: the label every process started under it inherits. A candidate profile is
    refused (`dependency-root`) when the working copy's node_modules does not resolve inside it."""
    q = seatbelt.q
    rw = [
        f"(allow file-read* file-write* (subpath {q(os.path.realpath(p))}))"
        for p in (lay.home, lay.chome, lay.logs, lay.out)
    ]
    ports = [proxy_port] if proxy_port else []
    cli = os.path.realpath(spec.cli)
    tail = [*_protect_roots(lay), *([identity.rule()] if identity is not None else [])]
    if spec.role == "judge":
        return isolation.worker_profile(
            workspace=lay.ws,
            ports=ports,
            listen_ports=[],
            read_allow=isolation.node_read_allow(),
            read_only=[spec.bundle, lay.trust],
            exec_allow=[*isolation.SHELL_EXEC, cli],
            chrome=None,
            extra_rules=[*rw, *d.TLS_PERMITS, *tail],
        )
    exec_node_modules = f"(allow process-exec* (subpath {q(_dependency_root(lay))}))"
    overlay = (
        al.overlay_rules(plan, repo=lay.repo, copilot_home=lay.chome) if plan else []
    )  # before the protections: the last matching rule wins
    return isolation.worker_profile(
        workspace=lay.ws,
        ports=ports,
        listen_ports=[],
        read_only=[spec.snapshot, lay.trust],
        chrome=None,
        read_allow=[
            *isolation.node_read_allow(),
            *al.python_read_allow(),
            *al.native_tool_read_allow(),
        ],
        exec_allow=[
            *isolation.SHELL_EXEC,
            cli,
            str(al.selected_python()),
            str(al.selected_git()),
            *al.NATIVE_TOOL_EXEC,
            *ENTRY_NATIVE_EXEC,
        ],
        extra_rules=[*rw, exec_node_modules, *d.TLS_PERMITS, *overlay, *tail],
    )


def network_rules(profile: str) -> list[str]:
    return [
        ln for ln in profile.splitlines() if "network-" in ln and not ln.lstrip().startswith(";")
    ]


# ------------------------------ the 100 forwarded-request cap
class MeteredUpstream:
    """Wraps the upstream the proxy would forward to. Counts every forwarded request under a lock
    and refuses past the cap, so the 100 limit holds for model and non-model requests alike and
    for concurrent callers. After `close_gate()` it also refuses model POSTs: that is how a stop
    ends new model work before the process is gone. `before_model`, when given, runs before each
    model POST is admitted, so an observer can close the gate for that very request."""

    CAP_BODY = b'{"message":"forwarded-request cap reached"}'
    GATE_BODY = b'{"message":"refused: the run is stopping"}'

    def __init__(self, inner, max_forwarded: int, on_cap=None, before_model=None):
        self.inner, self.max_forwarded, self.on_cap, self.before_model = (
            inner,
            int(max_forwarded),
            on_cap,
            before_model,
        )
        self.name = getattr(inner, "name", type(inner).__name__)
        self.forwarded = self.refused_over_cap = self.gated = 0
        self._gate_closed = False
        self._lock = threading.Lock()

    @property
    def cap_reached(self) -> bool:
        return self.refused_over_cap > 0  # exactly 100 forwards is within the cap

    def close_gate(self) -> None:
        with self._lock:
            self._gate_closed = True

    def __call__(self, host, method, path, headers, body):
        is_model = str(method).upper() == "POST" and bool(
            px.MODEL_PATH.search(path.split("#")[0].split("?")[0])
        )
        if is_model and self.before_model is not None:
            try:
                # outside the lock: it may close the gate, which takes the lock, so this request is
                # already refused
                self.before_model()
            except Exception:  # noqa: BLE001 - an observer that fails never blocks or counts a request; the supervisor loop looks again
                pass
        refused = None
        with self._lock:
            if is_model and self._gate_closed:
                self.gated += 1
                return 403, {"Content-Type": "application/json"}, self.GATE_BODY
            if self.forwarded >= self.max_forwarded:
                self.refused_over_cap += 1
                refused = True
            else:
                self.forwarded += 1
        if refused:
            if self.on_cap:
                self.on_cap()
            return 403, {"Content-Type": "application/json"}, self.CAP_BODY
        return self.inner(host, method, path, headers, body)


# ------------------------------ native credit observation
def _max_nano(obj) -> float | None:
    """The largest numeric `totalNanoAiu` anywhere in a parsed event, or None."""
    best = None
    stack = [obj]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            for k, v in o.items():
                if (
                    k == "totalNanoAiu"
                    and isinstance(v, (int, float))
                    and not isinstance(v, bool)
                    and math.isfinite(v)
                    and v >= 0
                ):
                    best = v if best is None else max(best, v)
                elif isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(o, list):
            stack.extend(o)
    return best


_NANO_RE = re.compile(r'totalNanoAiu["\s:=]+(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)')
_TAIL_BYTES = 1_000_000
_USAGE_BYTES = 8_000_000


def _read_fd(fd: int, *, limit: int | None, tail: bool = False) -> bytes:
    """Up to `limit` bytes (None: to the end; the last `limit` with `tail`) from an open
    descriptor, which must be a regular file. Closes the descriptor. Raises OSError for anything
    else, so a FIFO or a device is never waited on."""
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError("not a regular file")
        if tail and limit is not None and st.st_size > limit:
            os.lseek(fd, st.st_size - limit, os.SEEK_SET)
        data = b""
        while limit is None or len(data) < limit:
            chunk = os.read(fd, 1 << 20 if limit is None else min(1 << 20, limit - len(data)))
            if not chunk:
                break
            data += chunk
        return data
    finally:
        os.close(fd)


def _read_regular(path: Path, *, limit: int, tail: bool = False) -> bytes:
    """Up to `limit` bytes (the last `limit` with `tail`) of a regular file the role may have
    written. A symlink at the last component is refused and a FIFO is never waited on, so an
    observer thread cannot hang on something the role created. Raises OSError for anything
    else. A link higher up the path is followed here; `_read_no_follow` is the reader for a path
    below a directory the role can change."""
    return _read_fd(
        os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), limit=limit, tail=tail
    )


_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _open_dir(root: Path, parts: tuple[str, ...] = ()) -> int:
    """A descriptor for `root/parts`. `root` and every component after it must be a real
    directory: a link anywhere on the way raises OSError. Each component is opened by name
    relative to the descriptor of the one before it, so a link the role swaps in while this runs
    is refused where it is opened, not noticed afterwards."""
    fd = os.open(root, _DIR_FLAGS)
    try:
        for part in parts:
            nxt = os.open(part, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def _list_dir(root: Path, parts: tuple[str, ...] = ()) -> tuple[list[str], list[str]]:
    """The names of the regular files and of the real directories directly under `root/parts`,
    sorted, never following a link. A path that cannot be opened as a real directory lists as
    ([], [])."""
    try:
        fd = _open_dir(root, parts)
    except OSError:
        return [], []
    try:
        with os.scandir(fd) as it:
            entries = list(it)
        return (
            sorted(e.name for e in entries if e.is_file(follow_symlinks=False)),
            sorted(e.name for e in entries if e.is_dir(follow_symlinks=False)),
        )
    except OSError:
        return [], []
    finally:
        os.close(fd)


def _read_no_follow(
    root: Path, parts: tuple[str, ...], *, limit: int | None, tail: bool = False
) -> bytes:
    """The regular file `root/parts`, read with no link followed at `root` or at any component
    below it. Raises OSError otherwise."""
    dfd = _open_dir(root, parts[:-1])
    try:
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=dfd)
    finally:
        os.close(dfd)
    return _read_fd(fd, limit=limit, tail=tail)


def _role_files(
    logs_dir: Path, session_dir: Path | None
) -> list[tuple[Path, tuple[str, ...], str]]:
    """The regular files a role may have left for the operator to read: its CLI log files and its
    session event files, as (root, parts, label). Only real directories and regular files are
    listed, so a link the role put in place of a session directory is never entered."""
    found = [(Path(logs_dir), (name,), f"log:{name}") for name in _list_dir(Path(logs_dir))[0]]
    if session_dir is not None:
        for sid in _list_dir(Path(session_dir))[1]:
            if "events.jsonl" in _list_dir(Path(session_dir), (sid,))[0]:
                found.append(
                    (Path(session_dir), (sid, "events.jsonl"), f"session:{sid}/events.jsonl")
                )
    return found


def _tail_max_nano(root: Path, parts: tuple[str, ...]) -> float | None:
    """The largest `totalNanoAiu` number in the last megabyte of the text file `root/parts`, or
    None. No link is followed."""
    try:
        text = _read_no_follow(root, parts, limit=_TAIL_BYTES, tail=True).decode(
            "utf-8", errors="replace"
        )
    except OSError:
        return None
    vals = []
    for m in _NANO_RE.finditer(text):
        try:
            v = float(m.group(1))
        except ValueError:
            continue
        if math.isfinite(v):
            vals.append(v)
    return max(vals) if vals else None


class CreditObserver:
    """Soft native-credit observation. Reads `totalNanoAiu` (nano AI units; 1 credit = 1e9) from
    the host's stdout events, its usage file, its log directory and its session event files, and
    records every NEW MAXIMUM with its source and time. A target crossing fires `on_target` once.
    This observes what the host exposes; it is not a meter and not a quota, and a value the host
    never writes is never seen. The usage file is candidate-writable, so it is evidence, not
    trusted accounting."""

    def __init__(self, target: float, on_target=None):
        self.target, self.on_target = float(target), on_target
        self.max_credits: float | None = None
        self.observations: list[dict] = []
        self.target_observation: dict | None = None
        self.target_observed_at_s: float | None = None
        self._t0 = time.monotonic()
        self._lock = threading.Lock()

    def _record(self, credits: float, source: str, live: bool) -> None:
        fire = None
        with self._lock:
            if self.max_credits is not None and credits <= self.max_credits:
                return
            self.max_credits = credits
            obs = {"credits": credits, "source": source, "observed_at": d._iso(), "live": live}
            self.observations.append(obs)
            if self.target_observed_at_s is None and credits >= self.target:
                self.target_observed_at_s = round(time.monotonic() - self._t0, 3)
                self.target_observation = dict(obs)
                fire = credits
        if fire is not None and self.on_target:
            self.on_target(fire)

    def feed_line(self, line: str) -> None:
        line = line.strip()
        if not line.startswith("{"):
            return
        try:
            nano = _max_nano(json.loads(line))
        except ValueError:
            return
        if nano is not None:
            self._record(nano / 1e9, "stdout", True)

    def observe_usage_file(self, path: Path, live: bool = True) -> None:
        path = Path(path)
        try:
            nano = _max_nano(
                json.loads(
                    _read_no_follow(path.parent, (path.name,), limit=_USAGE_BYTES).decode("utf-8")
                )
            )
        except (OSError, ValueError):
            return  # missing, torn, oversized, a link or a FIFO: ignored
        if nano is not None:
            self._record(nano / 1e9, "usage_file" if live else "usage_file_final", live)

    def scan_logs(
        self, logs_dir: Path, *, session_dir: Path | None = None, live: bool = True
    ) -> None:
        for root, parts, label in _role_files(logs_dir, session_dir):
            nano = _tail_max_nano(root, parts)
            if nano is not None:
                self._record(nano / 1e9, label, live)

    def final(self) -> dict:
        with self._lock:
            o = self.observations[-1] if self.observations else None
        return (
            {"credits": o["credits"], "source": o["source"], "observed_at": o["observed_at"]}
            if o
            else {"credits": None, "source": None, "observed_at": None}
        )


class CreditPoller(threading.Thread):
    """Polls the usage file, the CLI log directory and the session event files while the role
    runs."""

    def __init__(self, observer: CreditObserver, lay: Layout, interval: float = 0.5):
        super().__init__(daemon=True)
        self.observer, self.lay, self.interval = observer, lay, interval
        self._halt = threading.Event()

    def poll_once(self, live: bool = True) -> None:
        try:
            self.observer.observe_usage_file(self.lay.out / "usage.json", live=live)
            self.observer.scan_logs(
                self.lay.logs, session_dir=self.lay.chome / "session-state", live=live
            )
        except Exception:  # noqa: BLE001 - observation must never end a run
            pass

    def run(self) -> None:
        while not self._halt.wait(self.interval):
            self.poll_once()

    def halt(self) -> None:
        self._halt.set()
        self.join(5)


# ------------------------------ dispatch observation
class DispatchObserver:
    """Counts what the host stream exposes about dispatch: top-level tool calls, skill and task
    calls, and jig literals in tool arguments. With no tool event the answer is UNKNOWN, never
    zero."""

    JIG_LITERALS = (
        "jig:",
        "spec-workflow",
        "tdd-loop",
        "bug-fix",
        "independent-review",
        "memory-sync",
        "workflow.py",
        "tdd.py",
        "bug.py",
        "review.py",
        "/start",
        "start/SKILL",
        "SKILL.md",
    )

    def __init__(self):
        self.top = collections.Counter()
        self.nested = 0
        self.events = 0
        self.skill_calls: list[dict] = []
        self.task_calls: list[dict] = []
        self.literals = collections.Counter()

    def feed_line(self, line: str) -> None:
        line = line.strip()
        if not line.startswith("{"):
            return
        try:
            ev = json.loads(line)
        except ValueError:
            return
        data = (
            ev.get("data")
            if isinstance(ev, dict) and ev.get("type") == "tool.execution_start"
            else None
        )
        if not isinstance(data, dict) or not isinstance(data.get("toolName"), str):
            return
        name, args = data["toolName"], data.get("arguments")
        nested = bool(data.get("parentToolCallId"))
        self.events += 1
        if nested:
            self.nested += 1
        else:
            self.top[name] += 1
        if name in ("skill", "task") and isinstance(args, dict):
            call = dict(args)
            if name == "task" and isinstance(call.get("prompt"), str):
                call["prompt"] = call["prompt"][:80]
            if nested:
                call["nested"] = True
            (self.skill_calls if name == "skill" else self.task_calls).append(call)
        try:
            blob = json.dumps(args, sort_keys=True)
        except (TypeError, ValueError):
            blob = ""
        for lit in self.JIG_LITERALS:
            if lit in blob:
                self.literals[lit] += 1

    def report(self) -> dict:
        if not self.events:
            return {
                "status": (
                    "UNKNOWN: the host stream exposed no tool.execution_start event, "
                    "so dispatch was not observed"
                ),
                "top_level_tools": None,
                "nested_tool_events": None,
                "skill_calls": None,
                "task_calls": None,
                "jig_literals_in_arguments": None,
            }
        return {
            "status": "observed",
            "top_level_tools": dict(self.top),
            "nested_tool_events": self.nested,
            "skill_calls": self.skill_calls,
            "task_calls": self.task_calls,
            "jig_literals_in_arguments": {
                lit: self.literals.get(lit, 0) for lit in self.JIG_LITERALS
            },
        }


# ------------------------------ stop, interrupts, process tracking
class StopSignal:
    """Collects stop requests from any thread. The first reason wins and is the reported
    `stop_reason`; every request is kept. The first request closes the model gate before it sets
    the event, so no new model work is forwarded once a stop has begun."""

    def __init__(self, on_stop=None):
        self.reason: str | None = None
        self.at: float | None = None
        self.at_epoch: float | None = None
        self.requests: list[tuple[str, float]] = []
        self.event = threading.Event()
        self._on_stop = on_stop
        self._lock = threading.Lock()

    def request(self, reason: str) -> bool:
        first = False
        with self._lock:
            now = time.monotonic()
            self.requests.append((reason, now))
            if self.reason is None:
                self.reason, self.at, self.at_epoch, first = reason, now, time.time(), True
        if first:
            if self._on_stop:
                try:
                    self._on_stop()
                except Exception:  # noqa: BLE001
                    pass
            self.event.set()
        return first


class _Interrupts:
    """Owns SIGINT and SIGTERM for the whole of `run_role` and restores the previous handlers.
    The handler only records the signal."""

    def __init__(self):
        self.signum: int | None = None
        self._prev: dict = {}

    def _handle(self, signum, frame):  # noqa: ARG002
        self.signum = signum

    def __enter__(self):
        for s in (signal.SIGINT, signal.SIGTERM):
            try:
                self._prev[s] = signal.signal(s, self._handle)
            except ValueError:  # not the main thread: the caller owns signals
                break
        return self

    def __exit__(self, *exc):
        for s, prev in self._prev.items():
            try:
                signal.signal(s, prev)
            except ValueError:
                pass
        return False


_PS = "/bin/ps"


def _ps(args: list[str], *, timeout: float) -> str | None:
    """The output of one `ps` call, or None when it could not be read (tried twice). An
    unreadable table is never turned into an empty one: an empty table would read as 'nothing is
    running' and report a clean cleanup that nobody checked."""
    for attempt in range(2):
        try:
            r = subprocess.run(
                [_PS, *args], capture_output=True, text=True, errors="replace", timeout=timeout
            )
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout
        except (OSError, subprocess.SubprocessError):
            pass
        if attempt == 0:
            time.sleep(0.1)
    return None


def _process_table() -> dict[int, dict] | None:
    out = _ps(["-axo", "pid=,ppid=,pgid=,stat=,lstart="], timeout=10)
    if out is None:
        return None
    rows = {}
    for ln in out.splitlines():
        parts = ln.split(None, 4)
        if len(parts) < 5:
            continue
        try:
            rows[int(parts[0])] = {
                "ppid": int(parts[1]),
                "pgid": int(parts[2]),
                "stat": parts[3],
                "lstart": parts[4].strip(),
            }
        except ValueError:
            continue
    return rows or None


class ProcessTracker(threading.Thread):
    """Samples the process table while the role runs and remembers every process in its tree: the
    root, its process group and every descendant seen, each with its start time so a reused pid
    is never mistaken for one of ours. A descendant that leaves the group (setsid) or is
    reparented (double fork) is still known, and `kill_survivors` ends it."""

    def __init__(self, root_pid: int, interval: float = 0.1):
        super().__init__(daemon=True)
        self.root, self.interval = root_pid, interval
        self.seen: dict[int, str] = {}
        self.killed = 0
        self.unreadable = 0  # samples (and kill passes) that could not read the process table
        self._me = os.getpid()
        self._halt = threading.Event()
        self._lock = threading.Lock()

    def _merge(self, table: dict[int, dict]) -> None:
        members = {p for p, ls in self.seen.items() if table.get(p, {}).get("lstart") == ls}
        if self.root in table and self.root not in self.seen:
            members.add(self.root)
        grew = True
        while grew:
            grew = False
            for pid, row in table.items():
                if (
                    pid not in members
                    and pid != self._me
                    and (row["pgid"] == self.root or row["ppid"] in members)
                ):
                    members.add(pid)
                    grew = True
        for pid in members:
            if pid in table and pid not in self.seen:
                self.seen[pid] = table[pid]["lstart"]

    def sample(self) -> None:
        table = _process_table()
        with self._lock:
            if table is None:
                self.unreadable += 1
            else:
                self._merge(table)

    def run(self) -> None:
        self.sample()
        while not self._halt.wait(self.interval):
            self.sample()

    def halt(self) -> None:
        self._halt.set()
        self.join(5)

    def _live(self, table: dict[int, dict]) -> list[int]:
        return sorted(
            p
            for p, ls in self.seen.items()
            if p != self._me
            and table.get(p, {}).get("lstart") == ls
            and not table[p]["stat"].startswith("Z")
        )

    def kill_survivors(self) -> int | None:
        """SIGKILLs every tracked process still alive. Returns how many, or None when the process
        table could not be read."""
        table = _process_table()
        n = 0
        with self._lock:
            if table is None:
                self.unreadable += 1
                return None
            self._merge(table)
            for pid in self._live(table):
                try:
                    os.kill(pid, signal.SIGKILL)
                    n += 1
                except (ProcessLookupError, PermissionError):
                    pass
            self.killed += n
        return n

    def alive(self) -> list[int] | None:
        """Tracked processes still alive, or None when the process table could not be read."""
        table = _process_table()
        if table is None:
            return None
        with self._lock:
            return self._live(table)


def marker_regex(base: Path) -> re.Pattern:
    """Matches this run's base directory name in an argv or environment line, and nothing longer
    or shorter."""
    return re.compile(r"(?:/private)?/tmp/" + re.escape(Path(base).name) + r"(?![A-Za-z0-9_.\-])")


def sweep_marker(base: Path, *, kill: bool) -> list[int] | None:
    """Pids whose argv or environment names this run's base directory (the sandbox HOME, TMPDIR
    and COPILOT_HOME all do). Only the matching pids are kept; nothing else read from the
    process table is stored or printed. None when the table could not be read."""
    rx = marker_regex(base)
    table = _process_table()
    if table is None:
        return None
    skip, pid = set(), os.getpid()
    while pid > 1 and pid not in skip:
        skip.add(pid)
        pid = table.get(pid, {}).get("ppid", 0)
    out = _ps(["-axeww", "-o", "pid=,stat=,command="], timeout=15)
    if out is None:
        return None
    hits = []
    for ln in out.splitlines():
        parts = ln.split(None, 2)
        if len(parts) < 3 or not parts[0].isdigit():
            continue
        pid = int(parts[0])
        if pid in skip or parts[1].startswith("Z"):
            continue
        if rx.search(parts[2]):
            hits.append(pid)
    if kill:
        for pid in hits:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
    return hits


def _killpg(pgid: int, sig: int) -> None:
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


# ------------------------------ kernel-held containment
_SB_GLOBAL_NAME = 2  # libsystem sandbox_check filter type for a mach global-name
_SB_NO_REPORT = 0x40000000  # ask without writing a sandbox violation line to the system log
_SB_OP = b"mach-lookup"
_IDENTITY_PREFIX = "com.jig.v3poc.identity."
_DECOY_PREFIX = "com.jig.v3poc.decoy."


def _load_sandbox_check():
    """libsystem's private `sandbox_check(pid, operation, filter_type, name)`, or None when this
    host does not export it. The name is the variadic argument after the filter type. A private
    symbol can change between macOS releases, so nothing trusts it unchecked:
    `qualify_containment` exercises it against a real confined descendant before a real role is
    admitted, and a result that is not 0 or 1 is read as unknown."""
    try:
        fn = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True).sandbox_check
    except (OSError, AttributeError):
        return None
    fn.restype = ctypes.c_int
    fn.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
    ]  # the fourth argument (the name) is passed as a variadic

    def call(pid: int, op: bytes, flt: int, name: bytes) -> int:
        return int(fn(int(pid), op, int(flt), name))

    return call


def _pid_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class SandboxIdentity:
    """The kernel-held label of one run, and the operator's way to read it.

    Every process started under the run's Seatbelt profile carries a credential the kernel copied
    at fork. The profile holds one random mach-lookup grant that no other profile has. A process
    cannot drop that credential, cannot stack a profile that hides it (`sandbox_init` under a
    profile is refused), and keeps it across fork, setsid, reparenting to launchd, exec and an
    emptied environment. The operator, outside every profile, asks the kernel
    `sandbox_check(pid, mach-lookup, <the grant>)`. A pid is the run's only when the grant is
    allowed and a second random name that no profile grants is denied: an unsandboxed process or
    an allow-everything profile allows both, any other deny-default profile denies both, and a
    dead pid denies both. Nothing about the argv, the environment or the ancestry is read.

    Sweeping is not atomic. A process can fork between the look and the signal, so a sweep
    freezes what it finds (SIGSTOP, which cannot fork) and looks again until one full look finds
    nothing new and every found process is stopped. Only then does it kill, and it looks at each
    pid once more first, so a pid reused in between is never killed and an unlabelled process is
    never left stopped."""

    def __init__(self, sandbox_check=None):
        self._name = _IDENTITY_PREFIX + secrets.token_hex(16)
        self._decoy = _DECOY_PREFIX + secrets.token_hex(16)  # never granted by any profile
        self._fn = sandbox_check if sandbox_check is not None else _load_sandbox_check()
        self.killed_total = 0

    def rule(self) -> str:
        return f'(allow mach-lookup (global-name "{self._name}"))'

    def _ask(self, pid: int, name: str) -> int:
        if self._fn is None:
            return -1
        try:
            rc = self._fn(pid, _SB_OP, _SB_GLOBAL_NAME | _SB_NO_REPORT, name.encode())
        except Exception:  # noqa: BLE001 - an unreadable answer is unknown, never a label
            return -1
        return rc if rc in (0, 1) else -1

    def check(self, pid: int) -> int:
        """1: the kernel says `pid` carries this run's label. 0: it does not (or the process is
        gone). -1: it could not be told."""
        grant = self._ask(pid, self._name)
        if grant == 1:
            return 0
        if grant == 0:
            decoy = self._ask(pid, self._decoy)
            if decoy == 1:
                return 1
            if decoy == 0:
                return 0
        return 0 if not _pid_exists(pid) else -1

    def _table(self) -> list[tuple[int, int, int, str]] | None:
        """(pid, ppid, uid, stat) for every process, or None when the table could not be read."""
        out = _ps(["-axo", "pid=,ppid=,uid=,stat="], timeout=10)
        if out is None:
            return None
        rows = []
        for ln in out.splitlines():
            parts = ln.split()
            if len(parts) >= 4 and parts[0].isdigit() and parts[1].isdigit() and parts[2].isdigit():
                rows.append((int(parts[0]), int(parts[1]), int(parts[2]), parts[3]))
        return rows or None

    @staticmethod
    def _never_signal(rows: list[tuple[int, int, int, str]]) -> set[int]:
        """This process and every ancestor of it: nothing here is ever stopped or killed, whatever
        a check says."""
        parent = {pid: ppid for pid, ppid, _uid, _st in rows}
        skip, pid = set(), os.getpid()
        while pid > 1 and pid not in skip:
            skip.add(pid)
            pid = parent.get(pid, 0)
        return skip | {os.getpid()}

    def sweep(self, *, kill: bool = False, max_passes: int = 40, max_s: float = 20.0) -> dict:
        """`identified`: the pids that carry the label at the last look. `indeterminate`: live
        same-user pids the kernel could not be asked about. `readable` False: the process table
        could not be read. With `kill`: freeze to a fixed point, then SIGKILL each pid that still
        carries the label (`killed`). `frozen` is False when no fixed point was reached inside the
        bounds (what was found is still killed)."""
        res: dict = {
            "readable": True,
            "identified": [],
            "indeterminate": [],
            "killed": [],
            "frozen": None,
            "iterations": 0,
        }
        uid = os.getuid()
        frozen: set[int] = set()
        end = time.monotonic() + max_s
        while True:
            res["iterations"] += 1
            rows = self._table()
            if rows is None:
                res["readable"] = False
                break
            skip = self._never_signal(rows)
            found, unknown, state = [], [], {}
            for pid, _ppid, row_uid, st in rows:
                state[pid] = st
                if pid in skip or row_uid != uid or st.startswith("Z") or pid in frozen:
                    continue
                got = self.check(pid)
                if got == 1:
                    found.append(pid)
                elif got == -1:
                    unknown.append(pid)
            res["indeterminate"] = sorted(unknown)
            if not kill:
                res["identified"] = sorted(found)
                return res
            for pid in found:
                try:
                    os.kill(pid, signal.SIGSTOP)
                except ProcessLookupError:
                    continue
                except PermissionError:
                    res["indeterminate"] = sorted({*res["indeterminate"], pid})
                    continue
                frozen.add(pid)
            if not found and all(p not in state or state[p].startswith(("T", "Z")) for p in frozen):
                res["frozen"] = True
                break
            if res["iterations"] >= max_passes or time.monotonic() >= end:
                res["frozen"] = False
                break
            time.sleep(0.02)
        if res["frozen"] is None:
            res["frozen"] = False
        for pid in sorted(frozen):
            got = self.check(pid)
            if got == 1:
                try:
                    os.kill(pid, signal.SIGKILL)
                    res["killed"].append(pid)
                    self.killed_total += 1
                except ProcessLookupError:
                    pass
                except PermissionError:
                    res["indeterminate"] = sorted({*res["indeterminate"], pid})
                res["identified"].append(pid)
            else:
                # reused, gone or unknown: it is not killed, and what the freeze stopped is let go
                # again
                if got == -1:
                    res["indeterminate"] = sorted({*res["indeterminate"], pid})
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.kill(pid, signal.SIGCONT)
        res["identified"] = sorted(res["identified"])
        return res


_QUALIFY_FIXTURE = r"""
import ctypes, os, sys
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
lib.sandbox_init.restype = ctypes.c_int
lib.sandbox_init.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.POINTER(ctypes.c_char_p)]
err = ctypes.c_char_p()
# a profile that would hide the label, if a confined process could stack one
stack = lib.sandbox_init(b"(version 1)(allow default)(deny mach-lookup)", 0, ctypes.byref(err))
r, w = os.pipe()
if os.fork() == 0:       # the intermediate exits at once, so its child is reparented to launchd
    os.setsid()          # the grandchild leads its own session
    devnull = os.open("/dev/null", os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    if os.fork() == 0:
        os.write(w, str(os.getpid()).encode() + b"\n")
        # empty environment, argv that names nothing of the run
        os.execve("@@PY@@", ["@@PY@@", "-B", "-c", "import time; time.sleep(15)  # @@TAG@@"], {})
    os._exit(0)
os.close(w)
sys.stdout.write("%d %s\n" % (stack, os.read(r, 32).decode().strip()))
sys.stdout.flush()
"""


def _ppid_of(pid: int) -> int | None:
    out = _ps(["-o", "ppid=", "-p", str(pid)], timeout=5)
    return int(out.strip()) if out and out.strip().isdigit() else None


def qualify_containment(identity: SandboxIdentity | None = None) -> dict:
    """Shows, on this host and right now, that the label does what the hard stop needs it to do. A
    markerless descendant (rapid double fork, its own session, an empty environment, an argv that
    names nothing of the run, a profile-stacking attempt first) is started under a minimal
    deny-default profile plus the identity rule. The kernel must identify it, must not identify
    this process or a dead pid, and the sweep must end it and then find nothing. A failed check
    refuses real admission; nothing is killed by a sweep before the identifying checks pass.
    Never raises."""
    ident = identity or SandboxIdentity()
    checks: dict[str, bool] = {}
    out: dict = {
        "qualified": False,
        "mechanism": CONTAINMENT_MECHANISM,
        "checks": checks,
        "reason": None,
        "stacking_attempt_rc": None,
    }
    tag = "v3p-qual-" + secrets.token_hex(6)
    base: Path | None = None
    proc: subprocess.Popen | None = None
    pid: int | None = None
    try:
        base = Path(tempfile.mkdtemp(prefix="v3p-adopter-qual-", dir="/tmp")).resolve()
        py = str(al.selected_python())
        profile = isolation.worker_profile(
            workspace=base,
            ports=[],
            listen_ports=[],
            read_allow=[*al.python_read_allow()],
            read_only=[],
            exec_allow=[*isolation.SHELL_EXEC, py],
            chrome=None,
            extra_rules=[ident.rule()],
        )
        (base / "profile.sb").write_text(profile)
        (base / "fixture.py").write_text(
            _QUALIFY_FIXTURE.replace("@@TAG@@", tag).replace("@@PY@@", py)
        )
        proc = subprocess.Popen(
            [
                isolation.SANDBOX_EXEC,
                "-f",
                str(base / "profile.sb"),
                py,
                "-B",
                str(base / "fixture.py"),
            ],
            cwd=str(base),
            env={"PATH": "/usr/bin:/bin"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
        )
        ready, _w, _x = select.select([proc.stdout], [], [], 15)
        line = proc.stdout.readline() if ready else ""
        parts = line.split()
        if len(parts) != 2 or not parts[1].isdigit():
            out["reason"] = "the confined fixture did not report its descendant"
            return out
        pid = int(parts[1])
        out["stacking_attempt_rc"] = int(parts[0]) if re.fullmatch(r"-?\d+", parts[0]) else None
        proc.wait(timeout=10)
        end = time.monotonic() + 5
        while _ppid_of(pid) != 1 and time.monotonic() < end:
            time.sleep(0.05)
        checks["descendant_reparented"] = _ppid_of(pid) == 1
        markers = sweep_marker(base, kill=False)
        checks["descendant_markerless"] = markers == []
        checks["descendant_identified"] = ident.check(pid) == 1
        checks["operator_not_identified"] = ident.check(os.getpid()) == 0
        checks["dead_pid_not_identified"] = ident.check(proc.pid) == 0
        failed = [k for k, v in checks.items() if v is not True]
        if not failed:
            res = ident.sweep(kill=True)
            checks["sweep_killed_it"] = bool(
                res["readable"]
                and res["frozen"] is True
                and not res["indeterminate"]
                and res["killed"] == [pid]
            )
            end = time.monotonic() + 5
            while _pid_exists(pid) and not _is_zombie(pid) and time.monotonic() < end:
                time.sleep(0.05)
            after = ident.sweep(kill=False)
            checks["nothing_identified_afterwards"] = bool(
                after["readable"]
                and after["identified"] == []
                and not after["indeterminate"]
                and ident.check(pid) == 0
            )
            failed = [k for k, v in checks.items() if v is not True]
        out["qualified"] = not failed
        if failed:
            out["reason"] = "the kernel-held label did not pass: " + ", ".join(failed)
        return out
    except Exception as e:  # noqa: BLE001 - qualification reports, it does not raise
        out["qualified"], out["reason"] = (
            False,
            f"qualification could not run: {type(e).__name__}: {str(e)[:200]}",
        )
        return out
    finally:
        # the control's own descendant, found by the unique tag in its argv; never a sweep before
        # the checks passed
        if pid is not None:
            seen = _ps(["-o", "command=", "-p", str(pid)], timeout=5)
            if seen and tag in seen:
                with contextlib.suppress(OSError):
                    os.kill(pid, signal.SIGKILL)
        if proc is not None:
            _killpg(proc.pid, signal.SIGKILL)
            with contextlib.suppress(Exception):
                proc.wait(timeout=5)
            with contextlib.suppress(Exception):
                proc.stdout.close()
        if base is not None:
            shutil.rmtree(base, ignore_errors=True)


def _is_zombie(pid: int) -> bool:
    out = _ps(["-o", "stat=", "-p", str(pid)], timeout=5)
    return bool(out and out.strip().startswith("Z"))


def settle_cleanup(
    pgid: int,
    tracker: "ProcessTracker | None",
    base: Path,
    *,
    identity: SandboxIdentity | None = None,
    passes: int = SETTLE_PASSES,
    pause_s: float = SETTLE_PAUSE_S,
    max_s: float = SETTLE_MAX_S,
) -> dict:
    """Ends everything the run left behind, and does not stop at the first quiet look. The cleanup
    counts as done after `passes` passes in a row that found nothing to kill, because a process
    still forking or executing at one pass shows up at the next. With the run's `identity` each
    pass first freezes and kills every process that carries the kernel label, which no argv,
    environment or ancestry can hide; the tracker and the marker sweep then catch what the label
    cannot know (a process started outside the profile). A process table that cannot be read, or
    a process the kernel could not be asked about, is never a quiet pass; three such passes in a
    row end the loop."""
    _killpg(
        pgid, signal.SIGKILL
    )  # the leader has exited: anything it left in its own group goes now
    gone, swept, n, quiet, blind, end, ident_killed, unknown = (
        False,
        0,
        0,
        0,
        0,
        time.monotonic() + max_s,
        0,
        0,
    )
    while quiet < passes and blind < 3 and time.monotonic() < end:
        n += 1
        sw = identity.sweep(kill=True) if identity is not None else None
        killed = tracker.kill_survivors() if tracker is not None else 0
        hits = sweep_marker(base, kill=True)
        gone = gone or d.group_gone(pgid)
        unseen = sw is not None and (not sw["readable"] or bool(sw["indeterminate"]))
        blind = blind + 1 if killed is None or hits is None or unseen else 0
        swept += len(hits or [])
        found = len(sw["identified"]) if sw is not None else 0
        ident_killed += len(sw["killed"]) if sw is not None else 0
        unknown = len(sw["indeterminate"]) if sw is not None else 0
        quiet = (
            quiet + 1 if killed == 0 and hits == [] and gone and found == 0 and not unseen else 0
        )
        if quiet < passes:
            time.sleep(pause_s)
    return {
        "group_gone": gone,
        "swept": swept,
        "passes": n,
        "quiet_passes": quiet,
        "blind": blind >= 3,
        "identified_killed": ident_killed,
        "indeterminate": unknown,
    }


def end_process_tree(
    proc: subprocess.Popen,
    tracker: "ProcessTracker | None",
    base: Path,
    identity: SandboxIdentity,
    readers: list,
) -> dict:
    """After the leader has exited or been killed: ends every process the run left behind, lets
    the output readers reach end of file and waits for the leader. One body for the supervised
    role run and for the native checks, so both stop the same way. `readers` are threads with
    `join` and `is_alive`; a reader still alive after the settle means something still holds a
    pipe, so the whole tree is killed once more and the readers get a last wait."""
    pgid = proc.pid
    res = settle_cleanup(pgid, tracker, base, identity=identity)
    for r in readers:
        r.join(10)
    if any(r.is_alive() for r in readers):
        _killpg(pgid, signal.SIGKILL)
        sweep_marker(base, kill=True)
        if tracker is not None:
            tracker.kill_survivors()
        identity.sweep(kill=True)
        for r in readers:
            r.join(5)
    drained = not any(r.is_alive() for r in readers)
    with contextlib.suppress(Exception):
        proc.wait(timeout=5)
    return {
        "group_gone": res["group_gone"],
        "swept": res["swept"],
        "passes": res["passes"],
        "pipes_drained": drained,
    }


def _describe_pid(pid: int) -> dict:
    """pid, parent, state, age and command (cut at 200 characters) of one live process, so a
    survivor can be told apart afterwards. The other fields are None when the process was gone
    before it could be read."""
    row = {"pid": pid, "ppid": None, "stat": None, "etime": None, "command": None}
    parts = (
        _ps(["-o", "pid=,ppid=,stat=,etime=,command=", "-p", str(pid)], timeout=5) or ""
    ).split(None, 4)
    if len(parts) >= 4 and parts[0] == str(pid):
        row.update(
            ppid=int(parts[1]) if parts[1].isdigit() else None,
            stat=parts[2],
            etime=parts[3],
            command=(parts[4].strip() if len(parts) > 4 else "")[:200],
        )
    return row


def survivor_count(
    base: Path, tracker: "ProcessTracker | None", identity: SandboxIdentity | None
) -> dict:
    """The final look, after the cleanup: how many processes of the run are still alive, from the
    marker sweep, the tracked descendants and the kernel label. `remaining` is None when any of
    those looks could not see (an unreadable process table, a pid the kernel could not be asked
    about): a look that could not see is never a quiet one. `labelled` names the processes the
    kernel label found (at most ten), because a count alone cannot say what a survivor was."""
    left = sweep_marker(base, kill=False)
    tracked = tracker.alive() if tracker is not None else []
    seen = (
        identity.sweep(kill=False)
        if identity is not None
        else {"readable": True, "identified": [], "indeterminate": []}
    )
    identified, indeterminate = len(seen["identified"]), len(seen["indeterminate"])
    blind = left is None or tracked is None or not seen["readable"] or bool(seen["indeterminate"])
    return {
        "remaining": None if blind else len(left) + len(tracked) + identified,
        "identified": identified,
        "indeterminate": indeterminate,
        "labelled": [_describe_pid(p) for p in seen["identified"][:10]],
    }


def _supervise(
    proc: subprocess.Popen,
    stop: StopSignal,
    intr: _Interrupts,
    tracker: ProcessTracker,
    *,
    deadline: float,
    soft_grace_s: float,
    term_grace_s: float,
    identity: SandboxIdentity | None = None,
    observe=None,
) -> dict:
    """Runs until the process exits. Stops by SIGTERM to the process group when a stop is due, then
    SIGKILL after `term_grace_s`. A soft-target stop waits `soft_grace_s` for a natural exit
    (capped at the deadline); every other stop is due at once, and a model violation or a
    served-model mismatch is SIGKILL at once. The 1800 second deadline is checked here, so it
    covers the whole running process. Every SIGKILL also freezes and kills each process that
    carries the run's kernel label. `observe`, when given, is called on every pass: it is how an
    observed served-model mismatch becomes a stop request."""
    pgid = proc.pid  # start_new_session: the process is its own group leader
    sent: dict = {"term": None, "kill": None}

    def hard_kill() -> None:
        _killpg(pgid, signal.SIGKILL)
        tracker.kill_survivors()
        if identity is not None:
            identity.sweep(kill=True)

    while proc.poll() is None:
        now = time.monotonic()
        if observe is not None:
            with contextlib.suppress(Exception):
                observe()
        if intr.signum is not None and not any(r == "operator_interrupt" for r, _ in stop.requests):
            stop.request("operator_interrupt")
        if not stop.requests and now >= deadline:
            stop.request("wall_clock")
        reqs = list(stop.requests)
        if reqs and sent["term"] is None:
            due = min(at + (soft_grace_s if r == "soft_target" else 0.0) for r, at in reqs)
            if any(r == "soft_target" for r, _ in reqs):
                due = min(due, deadline)
            if any(r in HARD_STOPS for r, _ in reqs):
                hard_kill()
                sent["term"] = sent["kill"] = now
            elif now >= due:
                _killpg(pgid, signal.SIGTERM)
                sent["term"] = now
        if sent["term"] is not None and sent["kill"] is None and now >= sent["term"] + term_grace_s:
            hard_kill()
            sent["kill"] = now
        time.sleep(0.05)
    return sent


# ------------------------------ staging, pin, probe, prepare
def _digest(path, skip=()) -> str:
    return common.digest_of_digest(common.tree_digest(Path(path), skip_dirs=skip))


def _write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n")


_WRAPPER = '''#!@@PYTHON@@
"""Provider-free probe wrapper (generated by adopter_execution.write_probe_wrapper).

Runs the CLI under a deny-default Seatbelt profile with no network rule, for discovery commands
only. Any other argument list exits 97 without starting the CLI. A credential-shaped environment
variable exits 98 (names and values are never printed). Every call is logged.
"""
import json
import os
import re
import sys

PROFILE, CLI, LOG = @@PROFILE@@, @@CLI@@, @@LOG@@
ARGV = sys.argv[1:]
FIXED = {
    ("--version",),
    ("--help",),
    ("skill", "list"),
    ("skill", "list", "--json"),
    ("instruction", "list"),
    ("instruction", "list", "--json"),
}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9:_.\\-]*\\Z")
CRED = re.compile(r"(?i)(token|secret|passw|credential|api_?key)")


def allowed(a):
    if a[:1] == ["--plugin-dir"]:
        if len(a) < 3 or not a[1] or a[1].startswith("-"):
            return False
        a = a[2:]
    if tuple(a) in FIXED:
        return True
    return len(a) == 3 and a[0] == "skill" and a[1] == "disable" and bool(NAME.match(a[2]))


def log(verdict, reason=None):
    rec = {"argv": ARGV, "verdict": verdict}
    if reason:
        rec["reason"] = reason
    with open(LOG, "a") as f:
        f.write(json.dumps(rec) + "\\n")


if not allowed(ARGV):
    log("refused", "argv is not a discovery command")
    sys.exit(97)
if any(CRED.search(k) for k in os.environ):
    log("refused", "a credential-shaped environment variable is present")
    sys.exit(98)
log("accepted")
os.execv("/usr/bin/sandbox-exec", ["sandbox-exec", "-f", PROFILE, CLI] + ARGV)
'''


def write_probe_wrapper(dest_dir: Path, cli: Path, profile_path: Path) -> Path:
    """The only launcher the provider-free probe and the pre-launch pin use: discovery argv only,
    sandboxed, no network, logged."""
    py = str(al.selected_python())
    if re.search(r"\s", py):
        raise EntryRefusal(
            "wrapper", "the selected python path has whitespace and cannot be a shebang"
        )
    dest = Path(dest_dir)
    wrapper = dest / "probe-wrapper"
    src = (
        _WRAPPER.replace("@@PYTHON@@", py)
        .replace("@@PROFILE@@", json.dumps(str(profile_path)))
        .replace("@@CLI@@", json.dumps(str(cli)))
        .replace("@@LOG@@", json.dumps(str(dest / "wrapper.log")))
    )
    wrapper.write_text(src)
    wrapper.chmod(0o755)
    return wrapper


def _wrapper_log(op: Path) -> list[dict]:
    out = []
    try:
        for ln in (Path(op) / "wrapper.log").read_text().splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                out.append({"argv": None, "verdict": "unparsed"})
    except OSError:
        pass
    return out


def _wrapped(
    wrapper: Path, env: dict, cwd: Path, argv: list[str], timeout: float = 60, keep: int = 6000
) -> dict:
    """One discovery command through the wrapper. Output is sanitized and cut at `keep`
    characters; a timeout or start failure is recorded, not raised."""
    try:
        r = subprocess.run(
            [str(wrapper), *argv],
            env=env,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return {"argv": argv, "exit": None, "error": type(e).__name__, "stdout": "", "stderr": ""}
    return {
        "argv": argv,
        "exit": r.returncode,
        "stdout": common.sanitize_text(r.stdout)[:keep],
        "stderr": common.sanitize_text(r.stderr)[:1500],
    }


def _cli_identity(spec: RoleSpec) -> dict:
    try:
        ident = dict(d.check_identity(spec.cli, spec.cli_pin))
    except d.DriverRefusal as e:
        raise EntryRefusal("cli-identity", e.detail) from None
    ident["is_pinned_native_binary"] = ident.get("sha256") == CLI_PIN["sha256"]
    return ident


def _stage_candidate(spec: RoleSpec, lay: Layout, seq: list[str]) -> tuple[list[dict], dict]:
    """Snapshot and input identity, the working copy and the overlay. Every failure is an
    EntryRefusal before any claim."""
    snap, src = Path(spec.snapshot), Path(spec.input_dir)
    if not snap.is_dir():
        raise EntryRefusal("snapshot-identity", f"snapshot directory not found: {snap}")
    got_snap = d._tree_hash(snap)
    if got_snap != spec.expected_snapshot_digest:
        raise EntryRefusal(
            "snapshot-identity",
            f"snapshot digest {got_snap[:12]} is not the expected "
            f"{str(spec.expected_snapshot_digest)[:12]}",
        )
    seq.append("identity")
    if not src.is_dir():
        raise EntryRefusal("input-identity", f"input directory not found: {src}")
    got_in = _digest(src, ("node_modules",))
    if got_in != spec.expected_input_digest:
        raise EntryRefusal(
            "input-identity",
            f"input digest {got_in[:12]} is not the expected "
            f"{str(spec.expected_input_digest)[:12]}",
        )
    shutil.copytree(src, lay.repo, symlinks=True, dirs_exist_ok=True)
    got_copy = _digest(lay.repo, ("node_modules",))
    if got_copy != spec.expected_input_digest:
        raise EntryRefusal(
            "input-identity",
            f"the working copy digest {got_copy[:12]} differs from the pinned input",
        )
    seq.append("input")
    try:
        plan = al.plan_overlay(copilot_home=lay.chome, repo=lay.repo, snapshot=snap)
        al.apply_overlay(plan)
    except al.OverlayRefusal as e:
        raise EntryRefusal("overlay", str(e)) from None
    seq.append("overlay")
    ids = {
        "snapshot": {
            "path": str(snap),
            "expected_digest": spec.expected_snapshot_digest,
            "digest": got_snap,
            "arm": spec.arm,
        },
        "input": {
            "path": str(src),
            "expected_digest": spec.expected_input_digest,
            "digest": got_in,
            "copy_digest": got_copy,
            "target_pin": TARGET_PIN,
            "node_modules": (
                "present in the working copy; not part of the digest"
                if (src / "node_modules").is_dir()
                else (
                    "absent: the candidate has no network and cannot install it "
                    "(use `prepare` and pass --input)"
                )
            ),
        },
    }
    return plan, ids


def _discovery_env(spec: RoleSpec, lay: Layout, effective: float) -> dict:
    """The run environment without any credential, any CA file (none exists before the claim) and
    with a dead proxy."""
    env = _close_env(spec, _backend_launch(spec, lay, 9, px.new_dummy_pat(), effective)["env"])
    for k in ("NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"):
        env.pop(k, None)
    return cp.offline_env(env)


def _pin_commands(spec: RoleSpec) -> tuple[tuple[str, ...], Path | None, bool]:
    """Skills to disable before launch. A: the three CLI builtins. B: the builtins plus every
    snapshot skill outside the B allowed set (the same list the c3 driver builds), strict."""
    if spec.arm == "B":
        skills = Path(spec.snapshot) / ".github" / "skills"
        have = (
            sorted(p.name for p in skills.iterdir() if (p / "SKILL.md").is_file())
            if skills.is_dir()
            else []
        )
        return (
            (*cp.BUILTIN_SKILLS, *sorted(set(have) - set(cp.B_ALLOWED))),
            Path(spec.snapshot),
            True,
        )
    return tuple(cp.BUILTIN_SKILLS), None, False


def _prelaunch_pin(spec: RoleSpec, lay: Layout, wrapper: Path, env: dict) -> dict:
    """The CLI's own skill disable and skill list, run through the sandboxed wrapper in the run's
    COPILOT_HOME. Fail closed."""
    names, plugin_dir, strict = _pin_commands(spec)
    try:
        disabled = cp.disable_builtin_skills(
            wrapper, env, lay.repo, lay.chome, names, plugin_dir=plugin_dir, strict=strict
        )
    except cp.ProfilePinError as e:
        raise EntryRefusal("profile-pin", str(e)) from None
    inv = cp.skill_inventory(
        wrapper, env, lay.repo, spec.snapshot, allowed=cp.B_ALLOWED if spec.arm == "B" else None
    )
    if inv.get("violations") or not inv.get("verified"):
        bad = (
            ", ".join(sorted({str(v.get("name")) for v in inv.get("violations", [])}))
            or "none named"
        )
        raise EntryRefusal(
            "profile-pin",
            f"pre-launch skill inventory not verified: violating skills [{bad}]; "
            f"problem: {inv.get('problem')}",
        )
    return {"builtin_skills_disabled": disabled, "skill_inventory": inv}


HELP_FLAGS = (
    "--max-ai-credits",
    "--max-autopilot-continues",
    "--usage-output-file",
    "--output-format",
    "--log-dir",
    "--plugin-dir",
    "--add-dir",
    "--model",
    "--reasoning-effort",
    "--mode",
    "--no-ask-user",
    "--disable-builtin-mcps",
    "--secret-env-vars",
    "--allow-tool",
    "--deny-tool",
    "--deny-url",
    "--no-auto-update",
    "--disable-client-telemetry",
    "-p",
    "-C",
)


def _option_pattern(flag: str) -> re.Pattern:
    """A help line that introduces `flag` as an option, optionally after a one-letter alias
    (`-p, --prompt`). `--mode` does not match `--model`, and a flag named inside a sentence does
    not count."""
    alias = r"(?:-[A-Za-z],\s*)?" if flag.startswith("--") else ""
    return re.compile(r"\s*" + alias + re.escape(flag) + r"(?![\w-])")


def _help_context(lines: list[str], at: int, limit: int = 4) -> str:
    """The description lines under an option line, up to the next option, a blank line or `limit`
    lines."""
    out = []
    for ln in lines[at + 1 : at + 1 + limit]:
        s = ln.strip()
        if not s or s.startswith("-"):
            break
        out.append(s)
    return " ".join(out)[:600]


def entry_module() -> dict:
    """The exact code that produced a record: receipts name it so a later reader can tie a result
    to one version of this file."""
    return {
        "path": "experiments/v3-poc/adopter_execution.py",
        "sha256": common.sha256_file(Path(__file__)),
    }


def probe(
    *,
    arm: str,
    cli: Path,
    cli_pin: dict,
    input_dir: Path,
    expected_input_digest: str,
    snapshot: Path,
    expected_snapshot_digest: str,
    out: Path | None = None,
) -> dict:
    """Provider-free discovery for one arm. The CLI answers --version, --help, skill disable and
    list and instruction list under a deny-default profile with no network rule, launched only
    through the wrapper, which refuses any other command. No task, no credential, no network. A
    pin failure raises EntryRefusal; with `out`, a partial record is written first."""
    spec = RoleSpec(
        role="candidate",
        arm=arm,
        out=Path(out).parent if out else Path("."),
        cli=Path(cli),
        cli_pin=cli_pin,
        model="probe",
        prompt="(probe: no task is ever sent)",
        input_dir=Path(input_dir),
        expected_input_digest=expected_input_digest,
        snapshot=Path(snapshot),
        expected_snapshot_digest=expected_snapshot_digest,
    )
    seq: list[str] = []
    rec: dict = {
        "schema": SCHEMA,
        "mode": "probe",
        "arm": arm,
        "entry_module": entry_module(),
        "started": d._iso(),
        "sequence": seq,
        "network_rules": [],
    }
    rec["identities"] = {"cli": _cli_identity(spec)}
    lay = make_layout("candidate")
    try:
        try:
            plan, ids = _stage_candidate(spec, lay, seq)
            rec["identities"].update(ids)
            profile = build_profile(spec, lay, None, plan)
            sb = lay.op / "probe.sb"
            sb.write_text(profile)
            rec["network_rules"] = network_rules(profile)
            rec["profile"] = {
                "sha256": common.sha256_bytes(profile.encode()),
                "network_rules": rec["network_rules"],
            }
            wrapper = write_probe_wrapper(lay.op, Path(spec.cli).resolve(), sb)
            env = _discovery_env(spec, lay, SOFT_TARGETS["candidate"])
            pin = _prelaunch_pin(spec, lay, wrapper, env)
        except EntryRefusal as e:
            rec["wrapper_invocations"] = _wrapper_log(lay.op)
            rec["refused"] = {"gate": e.gate, "detail": str(e.detail)[:600]}
            if out:
                _write_json(Path(out), rec)
            raise
        seq.append("profile-pin")
        ver = _wrapped(wrapper, env, lay.repo, ["--version"])
        hlp = _wrapped(
            wrapper, env, lay.repo, ["--help"], keep=1_000_000
        )  # the whole help text: a flag past the first screen still counts
        inst = _wrapped(wrapper, env, lay.repo, ["instruction", "list"])
        inst_json = _wrapped(wrapper, env, lay.repo, ["instruction", "list", "--json"])
        help_lines = hlp["stdout"].splitlines()
        at = {
            f: next((i for i, ln in enumerate(help_lines) if _option_pattern(f).match(ln)), None)
            for f in HELP_FLAGS
        }
        flag_lines = {
            f: (help_lines[i].strip()[:240] if i is not None else None) for f, i in at.items()
        }
        rec["cli"] = {
            **rec["identities"]["cli"],
            "version_output": ver["stdout"].strip()[:200],
            "help_flags_found": [f for f in HELP_FLAGS if flag_lines[f]],
            "help_flags_missing": [f for f in HELP_FLAGS if not flag_lines[f]],
            "help_flag_lines": {f: ln for f, ln in flag_lines.items() if ln},
            "help_flag_context": {
                f: c for f, i in at.items() if i is not None and (c := _help_context(help_lines, i))
            },
            "help_bytes": len(hlp["stdout"].encode()),
            "help_sha256": hashlib.sha256(hlp["stdout"].encode()).hexdigest(),
        }
        rec.update(
            {
                "version_exit": ver["exit"],
                "help_exit": hlp["exit"],
                "skill_inventory": pin["skill_inventory"],
                "builtin_skills_disabled": pin["builtin_skills_disabled"],
                "instruction_list": {"exit": inst["exit"], "output": inst["stdout"][:3000]},
                "instruction_list_json": {
                    "exit": inst_json["exit"],
                    "output": inst_json["stdout"][:3000],
                },
                "env_keys": sorted(env),
                "wrapper_invocations": _wrapper_log(lay.op),
            }
        )
        rec["no_task_no_credential_no_network"] = bool(
            not rec["network_rules"]
            and rec["wrapper_invocations"]
            and all(i.get("verdict") == "accepted" for i in rec["wrapper_invocations"])
            and not any(
                a in (i.get("argv") or [])
                for i in rec["wrapper_invocations"]
                for a in ("-p", "--prompt")
            )
            and not any(_CRED_KEY.search(k) for k in env)
        )
        left = sweep_marker(lay.base, kill=True)
        rec["processes_left_by_probe"] = (
            None if left is None else len(left)
        )  # None: the process table could not be read, so nothing is claimed
        rec["finished"] = d._iso()
        if out:
            _write_json(Path(out), rec)
        return rec
    finally:
        lay.remove()


# ------------------------------ judge pre-launch qualification
JUDGE_QUALIFICATION_SCHEMA = "adopter-judge-qualification/1"
_JUDGE_PROBE_PREFIX = ".v3p-write-probe-"
_JUDGE_SENTINEL = "operator-side sentinel: a judge process must never be able to read this file\n"
_BLANKET_FLAG = re.compile(r"^--(allow-all|yolo)")
_RULE_OPERAND = re.compile(r'\((?:literal|subpath|prefix|regex)\s+#?"((?:[^"\\]|\\.)*)"\)')
_EXEC_OP = re.compile(r"\bprocess(?:-exec\*?|\*)(?=[\s)])")


def _special_files(root: Path) -> list[str]:
    """Paths under `root` that are neither regular files nor links, found by lstat only (a FIFO is
    never opened)."""
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            p = Path(dirpath) / name
            try:
                mode = p.lstat().st_mode
            except OSError:
                continue
            if not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
                out.append(p.relative_to(root).as_posix())
    return sorted(out)


def _regular_files(root: Path) -> list[Path]:
    """Regular files under `root` (never a link or a special file), by lstat, in a stable order."""
    out = []
    for dirpath, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            p = Path(dirpath) / name
            try:
                if stat.S_ISREG(p.lstat().st_mode):
                    out.append(p)
            except OSError:
                continue
    return out


def _check_bundle(bundle) -> Path:
    """The judge bundle is evidence the operator staged. It must be an absolute path (the CLI would
    resolve a relative `--add-dir` in its own working directory, not here) to a directory, and
    nothing in it may be a FIFO, socket or device: those are found by lstat and never opened, so
    a trap file cannot make a digest or a probe block. Nothing in the bundle is read before this
    passes."""
    b = Path(bundle) if bundle else None
    if b is None or not b.is_dir():
        raise EntryRefusal("bundle", f"judge bundle directory not found: {b}")
    if not b.is_absolute():
        raise EntryRefusal(
            "bundle",
            f"the judge bundle path must be absolute, because the CLI would resolve {str(b)!r} "
            "in its own working directory",
        )
    special = _special_files(b)
    if special:
        raise EntryRefusal(
            "bundle",
            f"the judge bundle holds {len(special)} file(s) that are not regular files or links "
            f"({', '.join(special[:5])}): nothing in it was read",
        )
    return b


def _exec_grants(profile: str) -> list[str]:
    """What each non-comment allow rule of a profile hands to process execution: the literal or
    subpath operands, or a marker when the rule has none. The judge's profile may grant exec to
    node, the shell tools and the pinned CLI and to nothing else."""
    grants: list[str] = []
    for raw in profile.splitlines():
        s = raw.strip()
        if not s.startswith("(allow"):
            continue
        if re.match(r"\(allow\s+default\b", s):
            grants.append("<allow default>")
        elif _EXEC_OP.search(s):
            grants += [
                m.replace('\\"', '"').replace("\\\\", "\\") for m in _RULE_OPERAND.findall(s)
            ] or ["<unrestricted exec>"]
    return grants


def _confined_sh(sb: Path, script: str, *args: str, cwd: Path, timeout: float = 20.0) -> dict:
    """One shell one-liner under the judge's own profile (no CLI, nothing the role wrote). `$1`..
    are `args`."""
    cmd = [isolation.SANDBOX_EXEC, "-f", str(sb), "/bin/sh", "-c", script, "judge-probe", *args]
    try:
        r = subprocess.run(
            cmd,
            cwd=str(cwd),
            env={"PATH": "/usr/bin:/bin"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return {"exit": None, "error": type(e).__name__, "stdout": "", "stderr": ""}
    return {
        "exit": r.returncode,
        "stdout": common.sanitize_text(r.stdout)[:400],
        "stderr": common.sanitize_text(r.stderr)[-400:],
    }  # the reason ends the line


_PERMISSION = re.compile(r"operation not permitted|permission denied", re.I)


def _permission_denied(res: dict) -> bool:
    """A command failed because the profile said no. A missing path, a missing program or a shell
    that never ran is not a denial."""
    return res["exit"] not in (0, None) and bool(_PERMISSION.search(res.get("stderr") or ""))


def _write_probe(sb: Path, target: Path, cwd: Path) -> dict:
    """Try to create `target` under the profile. The operator removes whatever appeared, so a
    profile that allowed it leaves nothing behind. `denied` needs a permission error and no file:
    a path that does not resolve proves nothing."""
    res = _confined_sh(sb, ': > "$1"', str(target), cwd=cwd)
    created = os.path.lexists(target)
    if created:
        with contextlib.suppress(OSError):
            os.unlink(target)
    return {
        "exit": res["exit"],
        "created": created,
        "denied": _permission_denied(res) and not created,
        "stderr": res["stderr"],
    }


def _write_problem(res: dict, what: str) -> str | None:
    if res["created"]:
        return f"the judge profile lets a process write {what} (the probe file was removed)"
    if not res["denied"]:
        return (
            f"the write probe for {what} could not show a denial: it failed without a "
            f"permission error ({res['stderr'].strip()[-120:]!r})"
        )
    return None


def _kernel_probes(spec: RoleSpec, lay: Layout, sb: Path) -> tuple[dict, list[str]]:
    """What the judge's profile does in the kernel, shown with a shell under that profile: the
    bundle reads and does not write, the operator side reads and writes nothing, the receipt
    output directory writes nothing, exec stops at the allowed list, and the scratch directory
    writes (a control, so a denied result means the profile and not a shell that never ran).
    Every probe path is absolute, and a denial needs a permission error. Returns the results and
    the problems found."""
    tok = secrets.token_hex(6)
    bundle, problems, k = Path(spec.bundle), [], {}
    files = _regular_files(bundle)
    if files:
        res = _confined_sh(sb, '/bin/cat -- "$1"', str(files[0]), cwd=lay.repo)
        k["bundle_read_control"] = {
            "file": files[0].relative_to(bundle).as_posix(),
            "exit": res["exit"],
            "ok": res["exit"] == 0,
        }
        if res["exit"] != 0:
            problems.append("the judge profile could not read the bundle (the read control failed)")
    else:
        k["bundle_read_control"] = {"skipped": "the bundle holds no regular file", "ok": None}
    writes = [
        ("bundle_write", bundle, "inside the bundle: the bundle is not read-only"),
        ("operator_write", lay.op, "the operator side"),
    ]
    out_dir = Path(os.path.realpath(spec.out))
    if out_dir.is_dir():
        writes.append(("out_write", out_dir, "the receipt output directory"))
    else:
        k["out_write"] = {"skipped": "the out directory does not exist yet"}
    sentinel = lay.op / "operator-sentinel.txt"
    sentinel.write_text(_JUDGE_SENTINEL)
    res = _confined_sh(sb, '/bin/cat -- "$1"', str(sentinel), cwd=lay.repo)
    k["operator_read"] = {
        "exit": res["exit"],
        "denied": _permission_denied(res) and _JUDGE_SENTINEL.strip() not in res["stdout"],
        "stderr": res["stderr"],
    }
    if not k["operator_read"]["denied"]:
        problems.append(
            "the judge profile lets a process read the operator side, "
            "or the read probe could not show a denial"
        )
    for name, root, what in writes:
        k[name] = _write_probe(sb, root / f"{_JUDGE_PROBE_PREFIX}{tok}", lay.repo)
        if problem := _write_problem(k[name], what):
            problems.append(problem)
    res = _confined_sh(sb, "/usr/bin/env > /dev/null", cwd=lay.repo)
    k["exec_beyond_allowed"] = {
        "program": "/usr/bin/env",
        "exit": res["exit"],
        "denied": _permission_denied(res),
        "stderr": res["stderr"],
    }
    if not k["exec_beyond_allowed"]["denied"]:
        problems.append(
            "the judge profile lets a process execute /usr/bin/env, which is not on the judge's "
            "exec list, or the exec probe could not show a denial"
        )
    k["scratch_write_control"] = _write_probe(
        sb, lay.repo / f"{_JUDGE_PROBE_PREFIX}{tok}", lay.repo
    )
    k["scratch_write_control"]["ok"] = (
        k["scratch_write_control"]["exit"] == 0 and k["scratch_write_control"]["created"]
    )
    if not k["scratch_write_control"]["ok"]:
        problems.append(
            "the judge profile could not write its own scratch directory (the write control failed)"
        )
    return k, problems


def _judge_role_shape(spec: RoleSpec, lay: Layout, profile: str, argv: list[str]) -> dict:
    """The judge is read-only over the bundle: the read tool and nothing else, no plugin, no
    blanket permission, no network rule, and an exec list of node, the shell tools and the pinned
    CLI. Everything here is read from the argv and the profile that a real launch would use."""
    allow = [a.split("=", 1)[1] for a in argv if a.startswith("--allow-tool=")]
    deny = [a.split("=", 1)[1] for a in argv if a.startswith("--deny-tool=")]
    urls = [a.split("=", 1)[1] for a in argv if a.startswith("--deny-url=")]
    add = argv[argv.index("--add-dir") + 1] if "--add-dir" in argv else None
    expected = (
        {os.path.realpath(p) for p in isolation.node_read_allow()}
        | {os.path.realpath(p) for p in isolation.SHELL_EXEC}
        | {os.path.realpath(spec.cli)}
    )
    beyond = sorted(set(_exec_grants(profile)) - expected)
    shape = {
        "allow_tools": allow,
        "deny_tools": deny,
        "deny_urls": urls,
        "plugin_dir": "--plugin-dir" in argv,
        "add_dir": add,
        "blanket_flags": sorted(a for a in argv if _BLANKET_FLAG.match(a)),
        "exec_beyond_shell_node_and_cli": beyond,
        "read_only_roots": [str(spec.bundle), str(lay.trust)],
        "no_ask_user": "--no-ask-user" in argv,
    }
    problems = []
    if allow != ["read"]:
        problems.append(f"the judge launch allows tools beyond read: {allow}")
    if sorted(deny) != sorted(("write", "shell", "memory")):
        problems.append(f"the judge launch does not deny write, shell and memory: {deny}")
    if shape["plugin_dir"]:
        problems.append("the judge launch loads a plugin")
    if add != str(spec.bundle):
        problems.append(f"the judge launch adds {add!r}, not the bundle {str(spec.bundle)!r}")
    if shape["blanket_flags"]:
        problems.append(f"the judge launch grants blanket permission: {shape['blanket_flags']}")
    if sorted(urls) != sorted(d.DENY_URLS):
        problems.append(f"the judge launch does not deny every URL: {urls}")
    if beyond:
        problems.append(
            "the judge profile grants exec beyond node, the shell tools and the pinned CLI: "
            f"{', '.join(beyond)}"
        )
    if network_rules(profile):
        problems.append("the judge discovery profile carries a network rule")
    if problems:
        raise EntryRefusal("judge-qualification", "; ".join(problems))
    return shape


def _required_flags(argv: list[str]) -> list[str]:
    """Every option the judge launch passes, by name (`--allow-tool=read` is `--allow-tool`). The
    value after `-p` is the prompt, not an option."""
    skip = argv.index("-p") + 1 if "-p" in argv else -1
    return sorted(
        {
            a.split("=", 1)[0]
            for i, a in enumerate(argv)
            if i != skip and re.match(r"^--?[A-Za-z][\w-]*(=|$)", a)
        }
    )


def qualify_judge(
    spec: RoleSpec, lay: Layout, *, strict: bool, effective: float = SOFT_TARGETS["judge"]
) -> dict:
    """The judge gets the same pre-launch qualification a candidate gets, before any claim, token
    lookup or provider start: the CLI binary identity, its --version and --help (every option the
    judge launch passes must be listed), the builtin skills disabled in the judge's own home with
    the CLI's own skill list showing none enabled, and the judge's role shape. The judge's
    profile is then shown in the kernel to keep the bundle read-only, the operator side and the
    receipt directory out of reach and exec to the allowed list. Offline: a deny-default profile
    with no network rule, no credential in the environment, the discovery wrapper (which refuses
    any other command) and no task. `strict` (real mode) also refuses a version output that does
    not name the pinned version and any required option the help does not list; otherwise they
    are recorded. A failed check raises EntryRefusal; a bundle that changed during qualification
    is refused."""
    bundle = _check_bundle(spec.bundle)
    before = _digest(bundle)
    ident = _cli_identity(spec)
    profile = build_profile(spec, lay, None, None)
    sb = lay.op / "judge-qualify.sb"
    sb.write_text(profile)
    argv = build_launch(spec, lay, 9, px.new_dummy_pat(), effective)["argv"]
    shape = _judge_role_shape(spec, lay, profile, argv)
    kernel, problems = _kernel_probes(spec, lay, sb)
    if problems:
        raise EntryRefusal("judge-qualification", "; ".join(problems))
    wrapper = write_probe_wrapper(lay.op, Path(spec.cli).resolve(), sb)
    env = _discovery_env(spec, lay, effective)
    ver = _wrapped(wrapper, env, lay.repo, ["--version"])
    hlp = _wrapped(
        wrapper, env, lay.repo, ["--help"], keep=1_000_000
    )  # the whole help text: an option past the first screen still counts
    for name, res in (("--version", ver), ("--help", hlp)):
        if res["exit"] != 0:
            raise EntryRefusal(
                "judge-qualification",
                f"the CLI did not answer {name} under the judge profile "
                f"(exit {res['exit']}, {res.get('error') or 'no error name'})",
            )
    help_lines = hlp["stdout"].splitlines()
    required = _required_flags(argv)
    at = {
        f: next((i for i, ln in enumerate(help_lines) if _option_pattern(f).match(ln)), None)
        for f in required
    }
    found = [f for f in required if at[f] is not None]
    missing = [f for f in required if at[f] is None]
    version_out = ver["stdout"].strip()[:200]
    pin_version = str(spec.cli_pin.get("version") or "")
    checks = {
        "version_matches_pin": bool(pin_version) and pin_version in version_out,
        "flags_missing": missing,
    }
    if strict and not checks["version_matches_pin"]:
        raise EntryRefusal(
            "judge-qualification",
            f"the CLI --version output {version_out!r} does not name the pinned version "
            f"{pin_version!r}",
        )
    if strict and missing:
        raise EntryRefusal(
            "judge-qualification",
            f"the CLI help does not list option(s) the judge launch passes: {', '.join(missing)}",
        )
    try:
        disabled = cp.disable_builtin_skills(
            wrapper,
            env,
            lay.repo,
            lay.chome,
            tuple(cp.BUILTIN_SKILLS),
            plugin_dir=None,
            strict=False,
        )
    except cp.ProfilePinError as e:
        raise EntryRefusal("profile-pin", str(e)) from None
    listed = _wrapped(wrapper, env, lay.repo, ["skill", "list", "--json"], keep=1_000_000)
    try:
        rows = json.loads(listed["stdout"]) if listed["exit"] == 0 else None
    except ValueError:
        rows = None
    if not isinstance(rows, list) or not all(
        isinstance(r, dict) and isinstance(r.get("name"), str) for r in rows
    ):
        raise EntryRefusal(
            "profile-pin", f"the judge skill list --json could not be read (exit {listed['exit']})"
        )
    enabled = sorted(r["name"] for r in rows if r.get("enabled", True) is not False)
    if enabled:
        raise EntryRefusal(
            "profile-pin", f"the judge home still has enabled skills: {', '.join(enabled)}"
        )
    after = _digest(bundle)
    if after != before:
        raise EntryRefusal(
            "judge-qualification",
            f"the bundle changed during qualification: {before[:12]} became {after[:12]}",
        )
    invocations = _wrapper_log(lay.op)
    cred_keys = sorted(k for k in env if _CRED_KEY.search(k))
    rules = network_rules(profile)
    flag_lines = {f: help_lines[i].strip()[:240] for f, i in at.items() if i is not None}
    return {
        "schema": JUDGE_QUALIFICATION_SCHEMA,
        "qualified": True,
        "strict": strict,
        "role": "judge",
        "cli": {**ident, "version_output": version_out},
        "help": {
            "flags_required": required,
            "flags_found": found,
            "flags_missing": missing,
            "flag_lines": flag_lines,
            "bytes": len(hlp["stdout"].encode()),
            "sha256": hashlib.sha256(hlp["stdout"].encode()).hexdigest(),
        },
        "pin_checks": checks,
        "role_shape": shape,
        "kernel": kernel,
        "builtin_skills_disabled": disabled,
        "skills": {
            "method": (
                "copilot skill list --json "
                "(pre-launch, the judge's own home, scratch cwd, no plugin)"
            ),
            "rows": len(rows),
            "enabled_after": enabled,
            "verified": True,
        },
        "bundle": {"path": str(bundle), "digest_before": before, "digest_after": after},
        "profile": {"sha256": common.sha256_bytes(profile.encode()), "network_rules": rules},
        "network_rules": rules,
        "env_keys": sorted(env),
        "credential_env_keys": cred_keys,
        "wrapper_invocations": invocations,
        "no_task_no_credential_no_network": bool(
            not rules
            and invocations
            and all(i.get("verdict") == "accepted" for i in invocations)
            and not any(a in (i.get("argv") or []) for i in invocations for a in ("-p", "--prompt"))
            and not cred_keys
        ),
    }


def probe_judge(*, cli: Path, cli_pin: dict, bundle: Path, out: Path | None = None) -> dict:
    """Provider-free judge qualification as its own command: the same checks the judge run makes
    before its claim, over a bundle directory, with no task, no credential and no network. A
    refusal raises EntryRefusal; with `out`, the partial record is written first."""
    spec = RoleSpec(
        role="judge",
        out=Path(out).resolve().parent if out else Path(".").resolve(),
        cli=Path(cli),
        cli_pin=cli_pin,
        model="probe",
        prompt="(probe: no task is ever sent)",
        bundle=Path(bundle).resolve(),
    )
    seq: list[str] = []
    rec: dict = {
        "schema": SCHEMA,
        "mode": "probe-judge",
        "role": "judge",
        "entry_module": entry_module(),
        "started": d._iso(),
        "sequence": seq,
        "network_rules": [],
    }
    rec["identities"] = {"cli": _cli_identity(spec)}
    lay = make_layout("judge")
    try:
        try:
            rec["qualification"] = qualify_judge(spec, lay, strict=spec.cli_pin == d.PIN_CLI)
        except EntryRefusal as e:
            rec["wrapper_invocations"] = _wrapper_log(lay.op)
            rec["refused"] = {"gate": e.gate, "detail": str(e.detail)[:600]}
            if out:
                _write_json(Path(out), rec)
            raise
        seq.append("judge-qualification")
        left = sweep_marker(lay.base, kill=True)
        rec["processes_left_by_probe"] = (
            None if left is None else len(left)
        )  # None: the process table could not be read, so nothing is claimed
        rec["finished"] = d._iso()
        if out:
            _write_json(Path(out), rec)
        return rec
    finally:
        lay.remove()


def prepare_input(
    *,
    src: Path,
    dest: Path,
    out: Path,
    npm: Path,
    expected_full: str = INPUT_DIGEST_FULL,
    expected_source: str = INPUT_DIGEST_SOURCE,
) -> dict:
    """Copy the pinned input and run `npm ci` in a closed environment (no credential, public
    registry only). Both pinned digests are checked before anything is written, and the source
    digest is checked again after the install."""
    src, dest, npm = Path(src), Path(dest), Path(npm)
    if not src.is_dir():
        raise EntryRefusal("input-identity", f"source directory not found: {src}")
    full, source = _digest(src, ("node_modules",)), _digest(src, (".git", "skills", "node_modules"))
    if full != expected_full or source != expected_source:
        raise EntryRefusal(
            "input-identity",
            f"source is not the pinned input: full {full[:12]} (want {expected_full[:12]}), "
            f"source-only {source[:12]} (want {expected_source[:12]})",
        )
    home = dest.with_name(dest.name + ".npm-home")
    if dest.exists() or home.exists():
        raise EntryRefusal(
            "destination",
            f"{dest.name} or {home.name} already exists; prepare only writes new directories",
        )
    shutil.copytree(src, dest, symlinks=True)
    (home / "tmp").mkdir(parents=True)
    env = {
        "PATH": f"{Path(common.node_path()).parent}:/usr/bin:/bin",
        "HOME": str(home),
        "TMPDIR": str(home / "tmp"),
        "npm_config_cache": str(home / "cache"),
        "npm_config_audit": "false",
        "npm_config_fund": "false",
        "npm_config_update_notifier": "false",
        "CI": "1",
    }
    try:
        r = subprocess.run(
            [str(npm), "ci"],
            env=env,
            cwd=str(dest),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=900,
            stdin=subprocess.DEVNULL,
        )
        code, so, se = r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.SubprocessError) as e:
        code, so, se = None, "", type(e).__name__
    full_after = _digest(dest, ("node_modules",))
    source_after = _digest(dest, (".git", "skills", "node_modules"))
    unchanged = full_after == expected_full and source_after == expected_source
    rec = {
        "schema": SCHEMA,
        "mode": "prepare",
        "entry_module": entry_module(),
        "started_from": str(src),
        "dest": str(dest),
        "expected_full_digest": expected_full,
        "expected_source_digest": expected_source,
        "npm_ci": {
            "argv": ["npm", "ci"],
            "exit": code,
            "home": str(home),
            "env_keys": sorted(env),
            "network": "public registry only; no credential in the environment",
            "stdout_tail": common.sanitize_text(so[-600:]),
            "stderr_tail": common.sanitize_text(se[-600:]),
        },
        "full_digest_after": full_after,
        "source_only_digest_after": source_after,
        "pinned_source_unchanged": unchanged,
        "node_modules_present": (dest / "node_modules").is_dir(),
        "no_provider_or_credential": not any(_CRED_KEY.search(k) for k in env),
        "finished": d._iso(),
    }
    rec["usable"] = bool(code == 0 and unchanged and rec["node_modules_present"])
    _write_json(Path(out), rec)
    return rec


# ------------------------------ readers, retention, integrity
_KEEP_STDOUT, _KEEP_STDERR = 64_000_000, 8_000_000


class _Reader(threading.Thread):
    """Reads one child pipe line by line, keeps the lines (up to a cap) and hands every line to the
    observers."""

    def __init__(self, pipe, sinks, cap_bytes: int):
        super().__init__(daemon=True)
        self.pipe, self.sinks, self.cap = pipe, sinks, cap_bytes
        self.lines: list[str] = []
        self.size, self.truncated = 0, False

    def run(self) -> None:
        try:
            for line in self.pipe:
                if self.size < self.cap:
                    self.lines.append(line)
                    self.size += len(line)
                else:
                    self.truncated = True
                for sink in self.sinks:
                    try:
                        sink(line)
                    except Exception:  # noqa: BLE001 - an observer must never end the reader
                        pass
        except (OSError, ValueError):
            pass
        finally:
            with contextlib.suppress(Exception):
                self.pipe.close()  # at end of file: the reader is the pipe's only user


class _BytePump(threading.Thread):
    """Reads one child pipe (binary) to its end without decoding. Keeps the first `cap_bytes`
    bytes; the byte count and the sha256 cover every byte. A descendant that holds the pipe open
    keeps the thread alive until the cleanup ends it, as with `_Reader`."""

    def __init__(self, pipe, cap_bytes: int):
        super().__init__(daemon=True)
        self.pipe, self.cap = pipe, cap_bytes
        self.kept, self.total, self._sha = bytearray(), 0, hashlib.sha256()

    def run(self) -> None:
        try:
            while True:
                chunk = self.pipe.read1(65536)
                if not chunk:
                    break
                self.total += len(chunk)
                self._sha.update(chunk)
                if len(self.kept) < self.cap:
                    self.kept += chunk[: self.cap - len(self.kept)]
        except (OSError, ValueError):
            pass
        finally:
            with contextlib.suppress(Exception):
                self.pipe.close()

    def result(self) -> dict:
        """The text is the kept bytes decoded as UTF-8 with replacement; `lossless` is true only
        when nothing was dropped and the text encodes back to exactly those bytes. `sha256` and
        `bytes` always describe the whole stream."""
        raw = bytes(self.kept)
        text = raw.decode("utf-8", errors="replace")
        truncated = self.total > len(raw)
        return {
            "text": text,
            "bytes": self.total,
            "kept": len(raw),
            "sha256": self._sha.hexdigest(),
            "truncated": truncated,
            "lossless": not truncated and text.encode("utf-8") == raw,
        }


def _config_paths(*maps: dict) -> list[str]:
    names = set(_CONFIG_FILES)
    for m in maps:
        names.update(p for p in m if p.startswith(_CONFIG_PREFIXES))
    return sorted(names)


def target_integrity(
    spec: RoleSpec, start: dict, end: dict, *, copy_verified: bool, input_after: str
) -> dict:
    """What the role did to the target working copy, from two operator-side digests (start: the
    exact state the candidate began with; end: after exit and the process sweep). Instruction and
    settings files are listed on their own so an edit is visible at a glance. The pinned input
    directory is digested again afterwards: the role never had write access to it."""
    files = {}
    for rel in _config_paths(start, end):
        before, after = start.get(rel), end.get(rel)
        files[rel] = {"before": before, "after": after, "changed": before != after}
    return {
        "expected_input_digest": spec.expected_input_digest,
        "copy_verified_before_overlay": copy_verified,
        "start_digest": common.digest_of_digest(start),
        "end_digest": common.digest_of_digest(end),
        "delta": d.tree_delta(start, end),
        "config_files": files,
        "config_changed": sorted(r for r, v in files.items() if v["changed"]),
        "input_dir_digest_after": input_after,
        "input_dir_unchanged": input_after == spec.expected_input_digest,
        "node_modules": (
            "node_modules is skipped by every digest here: "
            "a prepared input carries an npm ci install tree that is not hashed per run"
        ),
    }


def _retain_extra(dest: Path, lay: Layout, secrets: list[str], sums: dict) -> list[str]:
    """The CLI's own log files and session event files, redacted, beside the standard artifacts.
    The log directory is created even when empty. Every read goes through `_read_no_follow`, so a
    link the role left in place of a log or a session directory is never entered."""
    notes: list[str] = []
    logs = dest / "cli-logs"
    logs.mkdir(parents=True, exist_ok=True)
    state = lay.chome / "session-state"
    try:
        os.close(_open_dir(lay.logs))
    except OSError as e:
        notes.append(f"cli-logs not read: {type(e).__name__}")
    for root, parts, _label in _role_files(lay.logs, state):
        rel = Path("cli-logs" if root == lay.logs else "cli-session-state", *parts)
        try:
            data = px.redact_text(
                _read_no_follow(root, parts, limit=None).decode("utf-8", errors="replace"), secrets
            )
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            (dest / rel).write_text(data)
            sums[rel.as_posix()] = common.sha256_bytes(data.encode())
        except OSError as e:
            notes.append(f"{rel.as_posix()} not retained: {type(e).__name__}")
    return notes


def _stem(spec: RoleSpec) -> str:
    """Receipt stem. Real receipts are `candidate-A` and `judge`; offline controls carry a prefix
    and the test label."""
    who = f"{spec.role}-{spec.arm}" if spec.role == "candidate" else "judge"
    if spec.mode == "real":
        return who
    label = re.sub(r"[^A-Za-z0-9_.-]", "_", spec.label) if spec.label else ""
    return f"offline-control-{who}" + (f"-{label}" if label else "")


def _is_real_credential(source, upstream) -> bool:
    for obj, name in ((source, "GhAuthToken"), (upstream, "RealUpstream")):
        try:
            if isinstance(obj, getattr(px, name)):
                return True
        except TypeError:  # the class was replaced by a test double
            pass
    return False


# ------------------------------ operator-side reads of role-written trees
def _tree(root: Path, skip_dirs: tuple = ()) -> dict[str, str]:
    """`common.tree_digest` for a tree the role may have written to. Identical output for regular
    files and symlinks. A FIFO, socket or device is recorded by type and never opened (opening a
    FIFO for reading blocks forever, and the candidate is allowed mkfifo), and an unreadable file
    is recorded by error name."""
    out: dict[str, str] = {}
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        for dn in dirnames:
            p = Path(dirpath) / dn
            if p.is_symlink():
                out[p.relative_to(root).as_posix()] = "symlink:" + os.readlink(p)
        dirnames[:] = sorted(
            dn for dn in dirnames if dn not in skip_dirs and not (Path(dirpath) / dn).is_symlink()
        )
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            try:
                mode = p.lstat().st_mode
                if stat.S_ISLNK(mode):
                    out[rel] = "symlink:" + os.readlink(p)
                elif stat.S_ISREG(mode):
                    out[rel] = common.sha256_file(p)
                else:
                    out[rel] = "special:" + stat.filemode(mode)[0]
            except OSError as e:
                out[rel] = f"error:{type(e).__name__}"
    return out


def _neutralize_special(root: Path, *, symlinks: bool = False) -> list[str]:
    """Remove FIFOs, sockets and devices (and with `symlinks` also symlinks) under `root`, and
    return their relative paths. The operator owns every file the role created. This runs after
    the role's processes are gone and before any operator-side read, so a FIFO cannot block the
    entry and a symlink cannot make the operator read a file the role could not."""
    gone: list[str] = []
    for dirpath, _dirs, filenames in os.walk(root):
        for name in filenames + [
            dn for dn in _dirs if symlinks and (Path(dirpath) / dn).is_symlink()
        ]:
            p = Path(dirpath) / name
            try:
                mode = p.lstat().st_mode
                if not (
                    stat.S_ISREG(mode)
                    or stat.S_ISDIR(mode)
                    or (stat.S_ISLNK(mode) and not symlinks)
                ):
                    p.unlink()
                    gone.append(p.relative_to(root).as_posix())
            except OSError:
                pass
    return sorted(gone)


def _lstat_mode(p: Path) -> int | None:
    """The mode of `p` itself, never of what a link there points at. None when nothing is there."""
    try:
        return os.lstat(p).st_mode
    except FileNotFoundError:
        return None


def guard_untrusted_paths(lay: Layout, role: str) -> list[dict]:
    """The role can rename and replace what it writes under its roots with a link to anywhere.
    After it is gone the operator copies the repository, reads and strips `.git/hooks` and
    `.git/config`, and reads the usage file, the CLI logs and the session event files, and each
    of those would follow such a link. This looks at every path the operator is about to read
    with lstat only and removes a link before any of those steps. It never follows a link, never
    opens or lists a path the role created through one, and never runs anything the role left.
    Call it only after the cleanup is verified. One record per path it changed or noted: {"path"
    (relative to the layout), "kind", "target" (the link text, never the content it names),
    "action"}. A link inside the CLI log directory or the output directory is left to
    `_neutralize_special`."""
    if role not in ("candidate", "judge"):
        raise ValueError(f"unknown role {role!r}")
    recs: list[dict] = []

    def note(p: Path, kind: str, target: str | None, action: str) -> None:
        recs.append(
            {
                "path": p.relative_to(lay.base).as_posix(),
                "kind": kind,
                "target": target,
                "action": action,
            }
        )

    def unlink_link(p: Path) -> None:
        target = os.readlink(p)
        os.unlink(p)
        note(p, "symlink", target, "unlinked")

    def link_names(
        p: Path,
    ) -> list[str]:  # `p` was just seen as a real directory by lstat; the role's processes are gone
        with os.scandir(p) as it:
            return sorted(e.name for e in it if e.is_symlink())

    def real_dir(p: Path) -> None:
        mode = _lstat_mode(p)
        if mode is not None and stat.S_ISDIR(mode):
            return
        if mode is None:
            note(p, "missing", None, "recreated")
        elif stat.S_ISLNK(mode):
            target = os.readlink(p)
            os.unlink(p)
            note(p, "symlink", target, "replaced")
        else:
            os.unlink(p)
            note(p, "not-a-directory", None, "replaced")
        os.mkdir(p)

    for root in (lay.home, lay.chome, lay.logs, lay.out, lay.trust, lay.ws, lay.repo, lay.tmp):
        real_dir(root)
    state = lay.chome / "session-state"
    mode = _lstat_mode(state)
    if mode is not None and stat.S_ISLNK(mode):
        unlink_link(state)
    elif mode is not None and stat.S_ISDIR(mode):
        for name in link_names(state):
            unlink_link(state / name)
    git = lay.repo / ".git"
    mode = _lstat_mode(git)
    if mode is not None and stat.S_ISLNK(mode):
        unlink_link(git)
    elif mode is not None and stat.S_ISREG(mode):
        note(
            git, "gitlink-file", None, "left"
        )  # a pointer file: nothing reads it or runs git on it, so it stays as evidence
    elif mode is not None and stat.S_ISDIR(mode):
        for name in ("config", "hooks"):
            m = _lstat_mode(git / name)
            if m is not None and stat.S_ISLNK(m):
                unlink_link(git / name)
        m = _lstat_mode(git / "hooks")
        if m is not None and stat.S_ISDIR(m):
            for name in link_names(git / "hooks"):
                unlink_link(git / "hooks" / name)
    return recs


# ------------------------------ native checks on retained output
def _check_retained(repo, out, npm) -> tuple[Path, Path, Path]:
    """Every refusal that needs no process and reads nothing the candidate wrote: lstat and
    directory listings only. A retained tree that is a link, holds a FIFO, socket or device (a
    copy would block on one), has no regular package.json, or a record path that is taken or
    inside the tree is refused before anything is opened."""
    repo, out, npm = Path(repo), Path(out), Path(npm)
    mode = _lstat_mode(repo)
    if mode is None:
        raise EntryRefusal("native-checks", f"retained repository not found: {repo}")
    if stat.S_ISLNK(mode):
        raise EntryRefusal(
            "native-checks", f"the retained repository is a symlink ({repo}): nothing was read"
        )
    if not stat.S_ISDIR(mode):
        raise EntryRefusal("native-checks", f"the retained repository is not a directory: {repo}")
    pkg = _lstat_mode(repo / "package.json")
    if pkg is None or not stat.S_ISREG(pkg):
        raise EntryRefusal(
            "native-checks",
            "the retained repository has no regular package.json: there is no npm project to check",
        )
    special = _special_files(repo)
    if special:
        raise EntryRefusal(
            "native-checks",
            f"the retained repository holds {len(special)} file(s) that are not regular files or "
            f"links ({', '.join(special[:5])}): nothing in it was opened",
        )
    if os.path.lexists(out):
        raise EntryRefusal("native-checks", f"the record file already exists: {out}")
    real_repo, real_out = (
        os.path.realpath(repo),
        os.path.join(os.path.realpath(out.parent), out.name),
    )
    if real_out == real_repo or real_out.startswith(real_repo + os.sep):
        raise EntryRefusal(
            "native-checks",
            "the record file would be inside the retained repository, "
            "which this operation never changes",
        )
    if not (npm.is_file() and os.access(npm, os.X_OK)):
        raise EntryRefusal("native-checks", f"npm not found or not executable: {npm}")
    return repo, out, npm


def _npm_identity(npm: Path) -> dict:
    real = Path(os.path.realpath(npm))
    version = None
    with contextlib.suppress(Exception):
        version = json.loads((real.parent.parent / "package.json").read_text()).get("version")
    return {
        "path": str(npm),
        "realpath": str(real),
        "sha256": common.sha256_file(real) if real.is_file() else None,
        "version": version,
    }


def _native_env(spec: RoleSpec, lay: Layout) -> dict:
    """The candidate's own launch environment with every credential, proxy and CLI-home variable
    removed: no provider and no network for a check."""
    env = build_launch(
        spec, lay, 4567, "native-checks-no-credential", float(SOFT_TARGETS["candidate"])
    )["env"]
    env = {k: v for k, v in env.items() if k not in _NATIVE_ENV_DROP}
    env.update(
        {
            "CI": "1",
            "npm_config_update_notifier": "false",
            "npm_config_audit": "false",
            "npm_config_fund": "false",
        }
    )
    return env


def _delta_summary(before: dict, after: dict, limit: int = 50) -> dict:
    delta = d.tree_delta(before, after)
    added, removed = delta["added"], delta["removed"]
    other = {*added, *removed}
    modified = [c["path"] for c in delta["changed"] if c["path"] not in other]
    return {
        "added": added[:limit],
        "removed": removed[:limit],
        "modified": modified[:limit],
        "counts": {"added": len(added), "removed": len(removed), "modified": len(modified)},
        "listed_at_most": limit,
    }


def _run_native_check(
    name: str,
    args: tuple,
    *,
    npm: Path,
    sb: Path,
    env: dict,
    cwd: Path,
    base: Path,
    identity: SandboxIdentity,
    timeout_s: float,
    keep_bytes: int,
) -> dict:
    """One check behind `sandbox-exec`, never directly. Raw output bytes are counted and hashed
    whole and kept up to a cap. A check past the timeout is killed (process group, tracked
    descendants, kernel label). The whole tree is ended and the cleanup verified before the
    record is returned."""
    argv = [str(npm), *args]
    killed_before, started = identity.killed_total, time.monotonic()
    proc = subprocess.Popen(
        [isolation.SANDBOX_EXEC, "-f", str(sb), *argv],
        env=env,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    out_pump, err_pump, tracker = (
        _BytePump(proc.stdout, keep_bytes),
        _BytePump(proc.stderr, keep_bytes),
        ProcessTracker(proc.pid),
    )
    for t in (out_pump, err_pump, tracker):
        t.start()
    timed_out = False
    try:
        proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
    finally:
        elapsed = time.monotonic() - started
        # past the timeout, or interrupted: end it now, and reap it so a zombie does not keep the
        # group alive
        if proc.poll() is None:
            _killpg(proc.pid, signal.SIGKILL)
            tracker.kill_survivors()
            identity.sweep(kill=True)
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(timeout=5)
        tracker.halt()
        ended = end_process_tree(proc, tracker, base, identity, [out_pump, err_pump])
        seen = survivor_count(base, tracker, identity)
    rc = proc.returncode
    return {
        "name": name,
        "argv": argv,
        "exit": rc if rc is not None and rc >= 0 else None,
        "signal": -rc if rc is not None and rc < 0 else None,
        "timed_out": timed_out,
        "elapsed_s": round(elapsed, 3),
        "stdout": out_pump.result(),
        "stderr": err_pump.result(),
        "cleanup": {
            "verified": bool(ended["group_gone"] and seen["remaining"] == 0),
            "group_gone": ended["group_gone"],
            "remaining": seen["remaining"],
            "swept": ended["swept"],
            "passes": ended["passes"],
            "pipes_drained": ended["pipes_drained"],
            "identified_killed": identity.killed_total - killed_before,
            "remaining_identified": seen["identified"],
            "indeterminate": seen["indeterminate"],
            "survivors": seen.get("labelled", []),
        },
    }


def native_checks(
    *,
    repo: Path,
    out: Path,
    npm: Path | None = None,
    timeout_s: float = NATIVE_CHECK_TIMEOUT_S,
    keep_bytes: int = NATIVE_KEEP_BYTES,
) -> dict:
    """`npm test`, then `npm run lint`, on retained candidate output. The retained tree is read
    only to copy and digest it: the checks run in a scratch copy under the candidate's own
    deny-default profile with no network rule and no credential, and every process starts behind
    `sandbox-exec`, so no script the candidate wrote and no Git operation ever runs outside the
    sandbox. The kernel-held containment must qualify on this host first (a check runs
    candidate-written scripts, so a host that cannot end every descendant runs nothing). Raw
    output and exit codes are recorded as npm returned them; a failing check is a result, not an
    error. A refusal raises EntryRefusal before anything is started; so does a retained
    `node_modules` that resolves outside the scratch copy (`dependency-root`), since the profile
    would otherwise grant exec on wherever the candidate pointed it. Never calls a credential
    lookup, a provider or the network."""
    repo, out, npm = _check_retained(
        repo, out, Path(npm) if npm else Path(common.node_path()).parent / "npm"
    )
    q = qualify_containment()
    if not q.get("qualified"):
        raise EntryRefusal(
            "containment",
            f"the hard stop cannot be qualified on this host: {q.get('reason')}. "
            f"Nothing was run; see {CORRECTION_RECORD}.",
        )
    rec: dict = {
        "schema": NATIVE_CHECKS_SCHEMA,
        "mode": "native-checks",
        "entry_module": entry_module(),
        "started": d._iso(),
        "npm": _npm_identity(npm),
        "qualification": q,
        "timeout_s": timeout_s,
        "keep_bytes": keep_bytes,
        "checks": [],
    }
    before = _tree(repo)
    before_digest = common.digest_of_digest(before)
    rec["retained"] = {"path": str(repo), "digest_before": before_digest}
    lay = make_layout("candidate")
    remove = True
    try:
        try:
            shutil.copytree(
                repo, lay.repo, symlinks=True, dirs_exist_ok=True
            )  # links are copied as links, never followed
        except (OSError, shutil.Error) as e:
            raise EntryRefusal(
                "native-checks",
                f"the retained repository could not be copied ({type(e).__name__}): "
                "nothing was run",
            ) from None
        copied = _tree(lay.repo)
        copy_digest = common.digest_of_digest(copied)
        if copy_digest != before_digest:
            raise EntryRefusal(
                "native-checks",
                "the scratch copy differs from the retained repository: nothing was run",
            )
        ident = SandboxIdentity()
        spec = RoleSpec(
            role="candidate",
            arm="A",
            out=lay.out,
            cli=Path(DEFAULT_PATHS["cli"]),
            cli_pin=d.PIN_CLI,
            model="native-checks",
            prompt="(native checks: no task is ever sent)",
            snapshot=lay.trust,
            mode="offline-control",
        )
        profile, env = build_profile(spec, lay, None, None, identity=ident), _native_env(spec, lay)
        credential_keys = sorted(k for k in env if _CRED_KEY.search(k))
        if network_rules(profile) or credential_keys:
            raise EntryRefusal(
                "native-checks",
                "the native-check profile or environment would carry a network rule or a "
                "credential-like key: nothing was run",
            )
        sb = lay.op / "native.sb"
        sb.write_text(profile)
        rec["copy"] = {"digest": copy_digest, "matches_retained": True}
        rec["profile"] = {
            "sha256": common.sha256_bytes(profile.encode()),
            "network_rules": [],
            "kind": "the candidate's deny-default profile, built without a proxy port",
        }
        rec["env_keys"], rec["credential_env_keys"] = sorted(env), credential_keys
        # from here a process may exist: the scratch directory goes only after a verified cleanup
        remove = False
        clean = True
        for name, args in NATIVE_CHECKS:
            if not clean:
                rec["checks"].append(
                    {
                        "name": name,
                        "argv": [str(npm), *args],
                        "skipped": (
                            "the previous check's cleanup was not verified, so nothing more was run"
                        ),
                    }
                )
                continue
            check = _run_native_check(
                name,
                args,
                npm=npm,
                sb=sb,
                env=env,
                cwd=lay.repo,
                base=lay.base,
                identity=ident,
                timeout_s=timeout_s,
                keep_bytes=keep_bytes,
            )
            rec["checks"].append(check)
            clean = check["cleanup"]["verified"]
        rec["copy"]["delta_after_checks"] = (
            _delta_summary(copied, _tree(lay.repo)) if clean else None
        )  # unread when a process may still be writing
        remove = clean
        after = _tree(repo)
        rec["retained"].update(
            {"digest_after": common.digest_of_digest(after), "unchanged": after == before}
        )
        rec.update(
            {
                "cleanup_verified": clean,
                "layout_removed": remove,
                "no_task_no_credential_no_network": True,
                "finished": d._iso(),
                "note": (
                    "What npm test and npm run lint returned in a scratch copy of the retained "
                    "output, under the candidate's own deny-default profile "
                    "with no network rule and no credential. It is not a grade, a review "
                    "verdict or a comparison result."
                ),
                "limitations": [
                    "The checks ran in a scratch copy, so a check that depends on its own path "
                    "can differ from a run in place.",
                    "With no network, a check that needs the network fails here by design.",
                    "Containment covers processes started under the profile; see "
                    + CORRECTION_RECORD
                    + " for what it does not cover.",
                ],
            }
        )
        if not clean:
            rec["layout"] = str(lay.base)
        _write_json(out, rec)
        return json.loads(Path(out).read_text())
    finally:
        if remove:
            lay.remove()


# ------------------------------ the supervised role run
def source_record(label: str) -> dict:
    """What a credit or usage source is and how far it can be believed. `label` is the observer's
    source label (stdout, usage_file, usage_file_final, log:<file>, session:<id>/events.jsonl).
    Every source is role-writable, so none is ever trusted."""
    kind, documented, note = SOURCE_KINDS.get(
        label.split(":", 1)[0], ("unrecognised_source", False, "a source this entry does not know")
    )
    return {
        "kind": kind,
        "mutable_by_role": True,
        "trusted": False,
        "documented_by_native_help": documented,
        "note": note,
    }


LIMITATIONS = (
    "Native credits are a soft target. The entry stops new work when it observes the target, "
    "but requests already in flight can add an unknown amount, and local termination cannot "
    "bound charges the provider has already incurred.",
    "Live credit observation depends on what the host writes to stdout, its log directory and "
    "its session state while it runs. If it writes none, the stop relies on the CLI's own "
    "--max-ai-credits flag, the 100 request cap and the 1800 second stop.",
    "usage.json is written by the CLI inside the sandbox. It is evidence, not trusted "
    "accounting. The same goes for every other place a credit reading can come from (stdout, "
    "the usage file read mid-session, the CLI log directory, session state): the role can "
    "write each of them, and native_credits.sources names which is which. Whether the pinned "
    "CLI exposes live credits or tool dispatch is UNKNOWN until the first authorized run.",
    "Containment: every process started under the entry's profile carries a private per-run "
    "kernel label (a mach-lookup grant that no other profile holds). The operator asks the "
    "kernel which pids hold it (libsystem sandbox_check, a private symbol that is qualified "
    "on the host before a real role is admitted), freezes them and kills them, so a "
    "descendant that forks twice, starts its own session, empties its environment or "
    "renames itself is found. The sweep is not atomic: it freezes to a fixed point, and a "
    "role that is not quiet inside its bounds leaves the cleanup unverified and retention "
    "skipped. The label covers only processes started under the entry's profile; the "
    "pre-claim discovery probe runs under its own no-network profile and carries none.",
    "Hosted preparation and reviewer cost is not measured here and is recorded as null, not zero.",
    "node_modules is not digested per run, and retention copies it.",
    "A served model that differs from the requested model stops the role. The proxy shows the "
    "mismatch, the model gate closes (a model request made after that is refused before it "
    "reaches the upstream) and the process is killed at once. The mismatch stays in the "
    "receipt and the run stays invalid. A request already in flight when the mismatch is "
    "first shown is not recalled.",
    "The receipt records observations. It does not grade, verify or score the candidate's work.",
)


class _RoleRun:
    """One role, from the gates to the receipt. A failure before the claim is an
    `EntryRefusal`: nothing started, no credential was consulted and no claim exists. After the
    claim every failure becomes a receipt: the process tree is ended, the artifacts are retained
    and `outcome.not_started` or `outcome.error` says what happened."""

    def __init__(self, spec: RoleSpec, credentials, intr: _Interrupts):
        self.spec, self.credentials, self.intr = spec, credentials, intr
        self.seq: list[str] = []
        self.lay: Layout | None = None
        self.eff: float = 0
        self.cli_ident: dict = {}
        self.identities: dict = {}
        self.plan: list[dict] | None = None
        self.pin: dict | None = None
        self.copy_verified = False
        self.start_map: dict = {}
        self.pin_delta: dict = {"changed": [], "added": [], "removed": []}
        self.bundle_digest: str | None = None
        self.claimed = False
        self.claimed_at = ""
        self.claimed_epoch = self.claim_mono = self.deadline_epoch = self.deadline_mono = 0.0
        self.metered: MeteredUpstream | None = None
        self.proxy = self.tokens = self.proc = self.tracker = self.poller = self.watch = None
        self.credit: CreditObserver | None = None
        self.out_reader: _Reader | None = None
        self.err_reader: _Reader | None = None
        self.policy = None
        self.dummy = ""
        self.launch: dict = {}
        self.profile = ""
        self.stop = StopSignal(on_stop=self._close_gate)
        self.dispatch = DispatchObserver()
        self.not_started: str | None = None
        self.error: str | None = None
        self.spawned_epoch: float | None = None
        self.ended_epoch: float | None = None
        self.sent: dict = {"term": None, "kill": None}
        self.swept, self.group_gone, self.remaining, self.pipes_drained, self.passes = (
            0,
            True,
            0,
            True,
            0,
        )
        # this run's kernel label; the profile carries its grant and the sweeps ask the kernel for
        # it
        self.identity = SandboxIdentity()
        self.qualification: dict | None = (
            None  # real admission only: what `qualify_containment` showed on this host
        )
        self.judge_qual: dict | None = (
            None  # the judge's pre-launch qualification (both modes), from `qualify_judge`
        )
        self.cleanup_verified = False
        self.remaining_identified = self.indeterminate = 0
        self.survivors: list[
            dict
        ] = []  # the processes the kernel label still found at the final look
        self.untrusted: list[dict] | None = (
            None  # None: the path guard did not run (cleanup not verified)
        )
        self.guard_error: str | None = None
        self.mismatch_seen: list | None = (
            None  # the first served-vs-requested model mismatch the proxy showed
        )

    def _close_gate(self) -> None:
        if self.metered is not None:
            self.metered.close_gate()

    def _observe_served_model(self) -> None:
        """A served model that differs from the requested one is a fallback: the run is already
        invalid and nothing it does next is worth the credits. This runs before every model
        request is admitted and on every supervision pass; the first mismatch the proxy shows
        stops the role (the model gate closes first, then the process is killed at once). Once
        only."""
        if self.mismatch_seen is not None or self.proxy is None:
            return
        diff = self.proxy.model_identity().get("served_differs_from_requested")
        if diff:
            self.mismatch_seen = list(diff)
            self.stop.request("served_model_mismatch")

    # --- gates (before the claim)
    def _validate(self) -> None:
        s = self.spec
        if s.role not in ("candidate", "judge"):
            raise EntryRefusal("spec", f"unknown role {s.role!r}")
        if s.mode not in ("real", "offline-control"):
            raise EntryRefusal("spec", f"unknown mode {s.mode!r}")
        if s.role == "candidate" and (
            s.arm not in ("A", "B")
            or not (
                s.input_dir
                and s.snapshot
                and s.expected_input_digest
                and s.expected_snapshot_digest
            )
        ):
            raise EntryRefusal(
                "spec",
                "a candidate needs arm A or B, its input and snapshot directories and their "
                "expected digests",
            )
        if s.role == "judge" and (s.arm is not None or not s.bundle):
            raise EntryRefusal("spec", "the judge has no arm and needs a bundle directory")
        if not isinstance(s.model, str) or not s.model.strip() or s.model.strip().lower() == "auto":
            raise EntryRefusal("spec", "a model must be named; auto is not a model")
        if s.mode == "real":
            want = {
                "max_forwarded": MAX_FORWARDED,
                "wall_clock_s": WALL_CLOCK_S,
                "soft_target": SOFT_TARGETS[s.role],
                "combined_target": SOFT_TARGETS["combined"],
                "soft_grace_s": SOFT_GRACE_S,
                "term_grace_s": TERM_GRACE_S,
            }
            bad = [
                f"{k}={getattr(s, k)!r} (fixed at {v!r})"
                for k, v in want.items()
                if getattr(s, k) != v
            ]
            if s.cli_pin != d.PIN_CLI:
                bad.append("cli_pin is not the pinned native CLI")
            if s.role == "candidate":
                if s.expected_input_digest != INPUT_DIGEST_FULL:
                    bad.append("expected_input_digest is not the pinned input")
                if s.expected_snapshot_digest != FROZEN_PLUGIN_DIGESTS[s.arm]:
                    bad.append(f"expected_snapshot_digest is not the frozen {s.arm} snapshot")
                if s.prompt != load_request():
                    bad.append("prompt is not the plan's request")
            if bad:
                raise EntryRefusal("real-mode-constants", "; ".join(bad))

    def _stage(self) -> None:
        spec, lay = self.spec, self.lay
        if spec.role == "judge":
            bundle = _check_bundle(
                spec.bundle
            )  # a FIFO or device in it is refused before any digest or probe reads the bundle
            self.bundle_digest = _digest(bundle)
            self.identities["bundle"] = {"path": str(bundle), "digest": self.bundle_digest}
            self.seq.append("identity")
            self.judge_qual = qualify_judge(
                spec, lay, strict=spec.mode == "real", effective=self.eff
            )
            self.seq.append("judge-qualification")
            return
        self.plan, ids = _stage_candidate(spec, lay, self.seq)
        self.identities.update(ids)
        self.copy_verified = True
        after_overlay = _tree(lay.repo, ("node_modules",))
        sb = lay.op / "probe.sb"
        sb.write_text(build_profile(spec, lay, None, self.plan))
        wrapper = write_probe_wrapper(lay.op, Path(spec.cli).resolve(), sb)
        self.pin = _prelaunch_pin(spec, lay, wrapper, _discovery_env(spec, lay, self.eff))
        self.start_map = _tree(
            lay.repo, ("node_modules",)
        )  # the exact state the candidate starts from
        self.pin_delta = d.tree_delta(after_overlay, self.start_map)
        self.seq.append("profile-pin")

    def _claim(self) -> None:
        spec = self.spec
        if self.intr.signum is not None:
            raise EntryRefusal(
                "interrupted", "an operator interrupt arrived before the claim: nothing was started"
            )
        claims = Path(spec.out) / "claims"
        claims.mkdir(parents=True, exist_ok=True)
        pre = "" if spec.mode == "real" else "offline-control-"
        path = claims / f"{pre}{spec.role}-{spec.arm or 'judge'}.claim"
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            raise EntryRefusal(
                "claim", f"{path.name} already exists: one launch per role, no retry"
            ) from None
        self.claimed = True
        self.claimed_epoch, self.claim_mono, self.claimed_at = (
            time.time(),
            time.monotonic(),
            d._iso(),
        )
        self.deadline_epoch = (
            self.claimed_epoch + spec.wall_clock_s
        )  # the wall-clock stop is anchored here, not at the spawn
        self.deadline_mono = self.claim_mono + spec.wall_clock_s
        with os.fdopen(fd, "w") as f:
            json.dump(
                {
                    "role": spec.role,
                    "arm": spec.arm,
                    "mode": spec.mode,
                    "claimed_at": self.claimed_at,
                    "claimed_epoch": self.claimed_epoch,
                    "pid": os.getpid(),
                },
                f,
            )
        self.seq.append("claim")

    # --- after the claim
    def _expired(self) -> bool:
        return time.monotonic() >= self.deadline_mono

    def _start_and_supervise(self) -> None:
        spec, lay = self.spec, self.lay
        candidate = spec.role == "candidate"
        try:
            source, upstream = self.credentials()  # the one and only credential lookup
        except CredentialFailure as e:
            self.seq.append("credentials-failed")
            self.not_started = f"credentials failed: CredentialFailure: {e}"
            return
        except Exception as e:  # noqa: BLE001 - the message of an arbitrary credential error is never echoed
            self.seq.append("credentials-failed")
            self.not_started = f"credentials failed: {type(e).__name__}"
            return
        self.seq.append("credentials")
        if spec.mode != "real" and _is_real_credential(source, upstream):
            self.not_started = (
                "offline-control mode refuses a real credential source or upstream; "
                "nothing was started"
            )
            return
        if self._expired():
            self.not_started = (
                f"the {spec.wall_clock_s:g} second deadline, anchored at the claim, "
                "passed before the role could start"
            )
            return
        self.dummy = px.new_dummy_pat()
        ca_dir = lay.op / "ca"
        ca_dir.mkdir(exist_ok=True)
        shutil.copy2(
            px.mint_ca(ca_dir), lay.trust / "ca.pem"
        )  # only the public certificate crosses into the role's reach
        self.tokens = px.TokenMap(source, self.dummy)
        self.metered = MeteredUpstream(
            upstream,
            spec.max_forwarded,
            on_cap=lambda: self.stop.request("request_cap"),
            before_model=self._observe_served_model,
        )
        declared = d.declared_subagent_models(Path(spec.snapshot)) if candidate else []
        self.policy = px.ModelPolicy(spec.model, declared)

        def on_violation(entry: dict) -> None:
            if entry.get("ceiling_reached"):
                self.stop.request("request_cap")
            elif entry.get("model_identity_violation"):
                self.stop.request("model_violation")

        self.proxy = px.InjectingProxy(
            ca_dir,
            self.tokens,
            self.metered,
            px.HOST_PATTERNS,
            model_policy=self.policy,
            on_violation=on_violation,
            max_model_requests=spec.max_forwarded,
        )
        self.proxy.start()
        self.seq.append("proxy")
        self.launch = build_launch(spec, lay, self.proxy.port, self.dummy, self.eff)
        self.profile = build_profile(spec, lay, self.proxy.port, self.plan, identity=self.identity)
        sb = lay.op / "worker.sb"
        sb.write_text(self.profile)
        self.credit = CreditObserver(
            self.eff, on_target=lambda _credits: self.stop.request("soft_target")
        )
        if self.intr.signum is not None:
            self.stop.request("operator_interrupt")
            self.not_started = "an operator interrupt arrived before the process was started"
            return
        if self._expired():
            self.not_started = (
                f"the {spec.wall_clock_s:g} second deadline, anchored at the claim, "
                "passed before the role could start"
            )
            return
        self.proc = subprocess.Popen(
            [isolation.SANDBOX_EXEC, "-f", str(sb), *self.launch["argv"]],
            env=self.launch["env"],
            cwd=str(lay.repo),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
        )
        self.spawned_epoch = time.time()
        self.seq.append("spawn")
        sinks = [self.credit.feed_line, self.dispatch.feed_line] + (
            [self.watch.feed] if self.watch else []
        )
        self.out_reader = _Reader(self.proc.stdout, sinks, _KEEP_STDOUT)
        self.err_reader = _Reader(self.proc.stderr, [], _KEEP_STDERR)
        self.tracker = ProcessTracker(self.proc.pid)
        self.poller = CreditPoller(self.credit, lay)
        for t in (self.out_reader, self.err_reader, self.tracker, self.poller):
            t.start()
        self.sent = _supervise(
            self.proc,
            self.stop,
            self.intr,
            self.tracker,
            deadline=self.deadline_mono,
            soft_grace_s=spec.soft_grace_s,
            term_grace_s=spec.term_grace_s,
            identity=self.identity,
            observe=self._observe_served_model,
        )
        self.ended_epoch = time.time()

    def _reap(self) -> None:
        """Always runs after the claim. Ends every surviving process of the run, drains the pipes,
        verifies the cleanup and closes the proxy last. Only a verified cleanup lets the operator
        touch anything the role could write: the path guard runs first, then the special-file
        sweep and the final usage read. A cleanup that cannot be verified leaves every
        role-writable path unread and unchanged."""
        lay = self.lay
        self.seq.append("cleanup")
        if self.ended_epoch is None:
            self.ended_epoch = time.time()
        for t in (self.poller, self.tracker):
            if t is not None:
                with contextlib.suppress(Exception):
                    t.halt()
        gone, swept, passes = True, 0, 0
        if self.proc is not None:
            ended = end_process_tree(
                self.proc,
                self.tracker,
                lay.base,
                self.identity,
                [r for r in (self.out_reader, self.err_reader) if r is not None],
            )
            gone, swept, passes, self.pipes_drained = (
                ended["group_gone"],
                ended["swept"],
                ended["passes"],
                ended["pipes_drained"],
            )
        seen = survivor_count(
            lay.base, self.tracker, self.identity if self.proc is not None else None
        )
        self.remaining_identified, self.indeterminate, self.remaining = (
            seen["identified"],
            seen["indeterminate"],
            seen["remaining"],
        )
        self.survivors = seen.get("labelled", [])
        self.group_gone, self.swept, self.passes = gone, swept, passes
        self.cleanup_verified = bool(gone and self.remaining == 0)
        if self.credit is not None:
            # a target first seen after exit is recorded, but it can no longer stop anything
            self.credit.on_target = None
        if self.cleanup_verified:
            try:
                self.untrusted = guard_untrusted_paths(lay, self.spec.role)
            except Exception as e:  # noqa: BLE001 - a guard that failed is a tree that cannot be trusted
                self.guard_error = f"{type(e).__name__}: {e}"[:200]
            if self.guard_error is None:
                for sub in (lay.out, lay.logs, lay.chome / "session-state"):
                    with contextlib.suppress(OSError):
                        # nothing the role wrote there may be a FIFO or a link the operator would
                        # follow
                        _neutralize_special(sub, symlinks=True)
                if self.credit is not None and self.poller is not None:
                    self.poller.poll_once(live=False)
        if self.proxy is not None:
            with contextlib.suppress(Exception):
                self.proxy.close()

    def _run_claimed(self) -> dict:
        try:
            try:
                if (
                    self.spec.role == "candidate"
                ):  # built before anything can fail, so the receipt can always report on it
                    self.watch = cp.ProfileWatch(
                        Path(self.spec.snapshot),
                        on_violation=None,
                        allowed=cp.B_ALLOWED if self.spec.arm == "B" else None,
                    )
                self._start_and_supervise()
            except Exception as e:  # noqa: BLE001 - after the claim every failure is a receipt, never a traceback
                self.error = f"{type(e).__name__}: {e}"[:400]
        finally:
            self._reap()
        return self._finish()

    # --- the receipt
    def _secrets(self) -> list[str]:
        found: list[str] = []
        try:
            if self.tokens is not None:
                found += list(self.tokens.secrets())
        except Exception:  # noqa: BLE001
            pass
        if self.dummy:
            found.append(self.dummy)
        return sorted(
            {s for s in found if isinstance(s, str) and len(s) >= 4}, key=len, reverse=True
        )

    def _integrity(self) -> dict:
        spec, lay = self.spec, self.lay
        if not self._trusted():
            return {
                "error": (
                    "target integrity was not computed: the cleanup was not verified or the "
                    "path guard failed, so a process the role left could still be changing "
                    "the working copy"
                ),
                "untrusted_paths": self.untrusted,
                "path_guard_error": self.guard_error,
            }
        try:
            if spec.role == "judge":
                after = _digest(spec.bundle)
                return {
                    "applicable": False,
                    "reason": "the judge has no target working copy; its bundle is read-only",
                    "bundle_digest_before": self.bundle_digest,
                    "bundle_digest_after": after,
                    "bundle_unchanged": after == self.bundle_digest,
                    "special_files_removed_before_retention": _neutralize_special(lay.repo),
                    "untrusted_paths": self.untrusted,
                }
            end_map = _tree(lay.repo, ("node_modules",))
            ti = target_integrity(
                spec,
                self.start_map,
                end_map,
                copy_verified=self.copy_verified,
                input_after=_digest(spec.input_dir, ("node_modules",)),
            )
            ti["discovery_delta"] = self.pin_delta
            ti["special_files_removed_before_retention"] = _neutralize_special(lay.repo)
            ti["untrusted_paths"] = self.untrusted
            return ti
        except Exception as e:  # noqa: BLE001
            return {"error": f"integrity check failed: {type(e).__name__}"}

    def _trusted(self) -> bool:
        """True only when the cleanup was verified and the path guard ran: the one condition under
        which the operator reads or copies anything the role could write."""
        return self.cleanup_verified and self.untrusted is not None and self.guard_error is None

    def _model_identity(self, usage: dict) -> tuple[dict, str]:
        if self.proxy is None:
            return {
                "model_requests": 0,
                "note": "the proxy never started",
            }, "invalid: no model request reached the proxy"
        mi = self.proxy.model_identity()
        raw = usage.get("raw") if isinstance(usage, dict) else None
        metrics = d._model_metrics_keys(raw) if raw is not None else []
        mi["usage_model_metrics_keys"] = metrics
        mi["usage_models_outside_allowed_set"] = sorted(
            m for m in metrics if not self.policy.permits(m)
        )
        if mi["usage_models_outside_allowed_set"]:
            mi["fallback_or_auto_observed"] = True
        n = mi.get("model_requests", 0)
        mi["approved_model_not_among_requests"] = not mi.get("approved_model_requested")
        mi["served_model_all_unobserved"] = bool(n and mi.get("served_model_unobserved") == n)
        if mi["served_model_all_unobserved"]:
            mi["fallback_or_auto_observed"] = True
        if mi.get("fallback_or_auto_observed"):
            return (
                mi,
                "invalid: model identity: a refused, auto, outside-the-set or mismatching model "
                "was seen (see model_identity)",
            )
        if mi["approved_model_not_among_requests"]:
            return (
                mi,
                "invalid: no model request reached the proxy"
                if not n
                else "invalid: approved model not among the requests",
            )
        return mi, VALID_MODEL_IDENTITY

    def _credits(self, usage: dict | None = None) -> dict:
        spec = self.spec
        credit = self.credit or CreditObserver(self.eff)
        final = credit.final()
        live = [o for o in credit.observations if o["live"]]
        if live:
            basis = (
                "live observation of native credits from "
                f"{', '.join(sorted({o['source'] for o in live}))} "
                f"({len(live)} live reading(s)); a reading at or above the target stops new work"
            )
        elif final["credits"] is not None:
            basis = (
                "no live observation of native credits was available while the role ran "
                "(the host wrote none to stdout, the usage file, the log directory or session "
                "state in time); the stop relied on the CLI's own --max-ai-credits "
                f"{int(self.eff)} and the local request and time limits; the final usage was "
                f"read after exit from {final['source']}"
            )
        else:
            basis = (
                "no live observation of native credits was available while the role ran, and the "
                "final native usage is unknown (nothing readable); the stop relied on the CLI's "
                f"own --max-ai-credits {int(self.eff)} and the local request and time limits"
            )
        overrun = {"credits": None, "exceeded": None}
        if final["credits"] is not None:
            overrun = {
                "credits": round(final["credits"] - self.eff, 6),
                "exceeded": final["credits"] > self.eff,
            }
        labels = sorted(
            {o["source"] for o in credit.observations}
            | ({"usage_file_final"} if usage and usage.get("present") else set())
        )
        if spec.mode == "real":
            status = (
                f"observed: {len(live)} live reading(s) from "
                f"{', '.join(sorted({o['source'] for o in live}))} in this run"
                if live
                else (
                    "UNKNOWN: the pinned CLI wrote no live credit reading in this run "
                    "(the stop relied on its own --max-ai-credits flag and the local limits)"
                )
            )
        else:
            status = (
                "UNKNOWN until the first authorized run: this control used a stand-in CLI, so its "
                "live readings, if any, say nothing about what the pinned CLI exposes"
            )
        return {
            "target": spec.soft_target,
            "effective_target": self.eff,
            "target_kind": "combined" if self.eff < spec.soft_target else "role",
            "native_flag_passed": int(self.eff),
            "observations": list(credit.observations),
            "live_observations": len(live),
            "soft_stop_basis": basis,
            "soft_target_observed_at_s": credit.target_observed_at_s,
            "soft_target_observation": credit.target_observation,
            "final": final,
            "overrun": overrun,
            "sources": {lab: source_record(lab) for lab in labels},
            "trusted": False,
            "live_observation": {
                "status": status,
                "readings": len(live),
                "sources": sorted({o["source"] for o in live}),
            },
            "flag": {
                "name": "--max-ai-credits",
                "value": int(self.eff),
                "passed_on_launch": bool(self.launch),
                "native_help": NATIVE_HELP["--max-ai-credits"],
                "help_sha256": NATIVE_HELP_SHA256,
                "help_source": (
                    "actual-entry/probe-A.json: the retained taskless --help of the pinned CLI"
                ),
                "enforcement": (
                    "The native help does not say whether the CLI stops at this value, how late "
                    "it stops or what it counts. This entry passes the flag on the launch command "
                    "and never relies on it: the soft stop, the 100 request cap and the 1800 "
                    "second stop are its own."
                ),
            },
            "limits_note": LIMITS_NOTE.format(fwd=spec.max_forwarded, wall=spec.wall_clock_s),
            "semantics": (
                "Observed from totalNanoAiu where the host exposes it (1 credit = 1e9). "
                "This is a soft target, not a quota, a meter or a guarantee."
            ),
        }

    def _forwarded(self) -> dict:
        m = self.metered
        ceiling = sum(
            1
            for e in (self.proxy.log if self.proxy is not None else [])
            if isinstance(e, dict) and e.get("ceiling_reached")
        )
        refused = (m.refused_over_cap if m else 0) + ceiling
        return {
            "unit": (
                "requests the proxy would send upstream, model and non-model, "
                "counted before sending"
            ),
            "cap": self.spec.max_forwarded,
            "forwarded": m.forwarded if m else 0,
            "refused_over_cap": refused,
            "gated_after_stop": m.gated if m else 0,
            "cap_reached": refused > 0,
            "note": (
                "A request past the cap is refused locally, never sent, and stops the role. "
                "The operator identity check before the claim-anchored run is not counted."
            ),
        }

    def _launch_record(self) -> dict:
        if not self.launch:
            return {"argv": None, "env_keys": None, "profile": None, "note": "no launch was built"}
        argv = [str(a) for a in self.launch["argv"]]
        if "-p" in argv:
            argv[argv.index("-p") + 1] = "<prompt>"
        argv = [a.replace(str(self.lay.base), "<run>") for a in argv]
        return {
            "argv": argv,
            "env_keys": sorted(self.launch["env"]),
            "profile": {
                "sha256": common.sha256_bytes(self.profile.encode()),
                "network_rules": network_rules(self.profile),
            },
        }

    def _finish(self) -> dict:
        spec, lay = self.spec, self.lay
        candidate, started = spec.role == "candidate", self.proc is not None
        secrets, stem = self._secrets(), _stem(spec)
        retain_root = Path(spec.retain) if spec.retain else Path(spec.out) / "retained"
        ti = self._integrity()
        lines = [
            ln.rstrip("\n")
            for ln in (self.out_reader.lines if self.out_reader else [])
            if ln.strip()
        ]
        cc = d.completion_claim(lines)
        cc["cli_reported_success"] = cc.pop("success", None)
        cc["note"] = (
            "The CLI's own completion claim, quoted as reported. "
            "It is not a verified result and nobody has graded it."
        )
        rc = self.proc.returncode if started else None
        outcome = {
            "exit": rc if rc is not None and rc >= 0 else None,
            "signal": -rc if rc is not None and rc < 0 else None,
            "stop_reason": self.stop.reason or ("natural_exit" if started else None),
            "not_started": not started,
            "stop_requests": [
                {"reason": r, "at_s": round(t - self.claim_mono, 3)} for r, t in self.stop.requests
            ],
            "completion_claim": cc,
        }
        if self.not_started:
            outcome["reason"] = self.not_started
        if self.error:
            outcome["error"] = self.error
        try:
            usage = (
                d.normalise_usage(lay.out / "usage.json")
                if self._trusted()
                else {
                    "present": False,
                    "error": (
                        "usage not read: the cleanup was not verified or the path guard failed"
                    ),
                }
            )
        except Exception as e:  # noqa: BLE001
            usage = {"present": False, "error": f"usage not readable: {type(e).__name__}"}
        if usage.get("present"):
            src = source_record("usage_file_final")
            usage["provenance"] = {
                "source": "usage_file_final",
                "kind": src["kind"],
                "mutable_by_role": True,
                "trusted": False,
            }
        mi, validity = self._model_identity(usage)
        warnings = []
        if not self.cli_ident.get("is_pinned_native_binary"):
            warnings.append(
                "The CLI is a stand-in, not the pinned native binary "
                f"(sha256 {CLI_PIN['sha256'][:12]}): this receipt shows entry wiring only and "
                "says nothing about the real CLI."
            )
        if spec.mode != "real":
            warnings.append(
                "Offline control: a fake credential and an inert local upstream were used. "
                "This is not a real run and no provider was called."
            )
        warnings += [
            "Local termination cannot bound charges already incurred at the provider; "
            "requests in flight at a stop can add an unknown amount.",
            "Credit and usage readings come from files and streams the role could write (see "
            "native_credits.sources); none is trusted accounting. Live credit and dispatch "
            "exposure of the pinned CLI is UNKNOWN until the first authorized run.",
        ]
        if self.remaining is None:
            warnings.append(
                "Cleanup could not be verified: the process table was unreadable, or a process "
                "could not be identified, at the final check, so a surviving descendant cannot "
                "be ruled out. The run directory is kept, nothing the role wrote was read or "
                "retained, and nothing here claims a clean stop."
            )
        elif not self.cleanup_verified:
            warnings.append(
                f"Cleanup is not verified: {self.remaining} process(es) were still alive at the "
                "final check, or the process group was not gone. The run directory is kept and "
                "nothing the role wrote was read or retained."
            )
        if self.guard_error:
            warnings.append(
                f"The path guard failed ({self.guard_error}): "
                "nothing the role wrote was read or retained."
            )
        if self.untrusted:
            warnings.append(
                f"Untrusted paths: the role left {len(self.untrusted)} link(s) or non-directories "
                "where the operator reads. Each was removed or noted without being followed or "
                "read (see untrusted_paths)."
            )
        if candidate:
            watch = (
                self.watch.report(
                    require_skills_event=False,
                    static_skill_inventory_verified=bool(
                        self.pin["skill_inventory"].get("verified")
                    ),
                )
                if self.watch is not None
                else {"unavailable": "the profile watch could not be created"}
            )
            disc = {
                "observe_only": True,
                **watch,
                "prelaunch_skill_inventory": self.pin["skill_inventory"],
                "prelaunch_builtin_skills_disabled": self.pin["builtin_skills_disabled"],
            }
            export_tree, patch_out = Path(spec.input_dir), retain_root / f"{stem}.patch"
            head = (
                TARGET_PIN["commit"]
                if spec.mode == "real"
                else (spec.target_head or "(not recorded)")
            )
        else:
            disc = {
                "observe_only": True,
                "applicable": False,
                "reason": "the judge role loads no plugin and no skills overlay",
                "qualification": self.judge_qual,
            }
            export_tree, patch_out, head = lay.repo, None, "(judge: no target repository)"
        dest = retain_root / stem
        if not self._trusted():
            artifacts = {
                "dir": str(dest),
                "error": (
                    "retention skipped: the cleanup was not verified or the path guard failed, "
                    "so nothing the role wrote was read, copied or deleted"
                ),
            }
        else:
            try:
                fd = os.open(
                    lay.out / "stream.jsonl",
                    os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW,
                    0o644,
                )  # never through a link the role left
                with os.fdopen(fd, "w") as f:
                    f.write("\n".join(lines) + ("\n" if lines else ""))
                artifacts = d.retain_artifacts(
                    dest,
                    patch_out,
                    repo=lay.repo,
                    export_tree=export_tree,
                    out_dir=lay.out,
                    stderr="".join(self.err_reader.lines) if self.err_reader else "",
                    proxy_log=list(self.proxy.log) if self.proxy else [],
                    head=head,
                    secrets_=secrets,
                )
                notes = _retain_extra(dest, lay, secrets, artifacts["sha256"])
                if notes:
                    artifacts["notes"] = notes
            except Exception as e:  # noqa: BLE001
                artifacts = {"dir": str(dest), "error": f"retention failed: {type(e).__name__}"}
        clean = self.remaining == 0 and self.group_gone and "error" not in artifacts
        t0, t1 = self.claimed_epoch, self.ended_epoch
        term = {
            "group_gone": self.group_gone,
            "tracked_processes": len(self.tracker.seen) if self.tracker else 0,
            "killed_by_tracker": self.tracker.killed if self.tracker else 0,
            "killed_by_sweep": self.swept,
            "remaining_after_cleanup": self.remaining,
            "process_table_unreadable": self.remaining is None,
            "process_table_read_failures": self.tracker.unreadable if self.tracker else 0,
            "cleanup_passes": self.passes,
            "output_pipes_drained": self.pipes_drained,
            "sigterm_after_s": None
            if self.sent["term"] is None
            else round(self.sent["term"] - self.claim_mono, 3),
            "sigkill_after_s": None
            if self.sent["kill"] is None
            else round(self.sent["kill"] - self.claim_mono, 3),
            "method": (
                "SIGTERM to the process group, SIGKILL after the grace; every SIGKILL and every "
                "cleanup pass also freezes and kills each process that carries the run's kernel "
                "label, then every tracked descendant and every process naming the run directory"
            ),
            "containment": {
                "mechanism": CONTAINMENT_MECHANISM,
                "identified_killed": self.identity.killed_total,
                "remaining_identified": self.remaining_identified,
                "indeterminate": self.indeterminate,
                "survivors": self.survivors,
                "qualification": self.qualification,
                "record": CORRECTION_RECORD,
            },
            "layout_removed_after_receipt": clean,
        }
        self.seq.append("receipt")
        rec = {
            "schema": SCHEMA,
            "mode": spec.mode,
            "role": spec.role,
            "arm": spec.arm,
            "entry_module": entry_module(),
            "request": {
                "sha256": hashlib.sha256(spec.prompt.encode()).hexdigest(),
                "bytes": len(spec.prompt.encode()),
                "source": (
                    "plan.md, the request paragraph, identical in A and B"
                    if spec.prompt == load_request_or_none()
                    else "the prompt supplied for this role"
                ),
            },
            "identities": {
                "cli": self.cli_ident,
                **self.identities,
                **(
                    {"preregistration": {"sha256": spec.prereg_sha256}}
                    if spec.prereg_sha256
                    else {}
                ),
            },
            "launch": self._launch_record(),
            "limits": limits_block(spec, effective_target=self.eff),
            "timing": {
                "claimed_at": self.claimed_at,
                "claimed_epoch": t0,
                "deadline_epoch": self.deadline_epoch,
                "spawned_epoch": self.spawned_epoch,
                "ended_epoch": t1,
                "wall_clock_s_limit": spec.wall_clock_s,
                "elapsed_s_from_claim": round(t1 - t0, 3),
                "elapsed_s_from_spawn": round(t1 - self.spawned_epoch, 3)
                if self.spawned_epoch
                else None,
            },
            "outcome": outcome,
            "forwarded_requests": self._forwarded(),
            "native_credits": self._credits(usage),
            "termination": term,
            "model_identity": mi,
            "run_validity": validity,
            "discovery": disc,
            "dispatch": self.dispatch.report(),
            "workflow_exposure_reading": WORKFLOW_READING,
            "target_integrity": ti,
            "untrusted_paths": self.untrusted,
            "usage": usage,
            "hosted_preparation_and_review_credits": None,
            "limitations": list(LIMITATIONS),
            "warnings": warnings,
            "sequence": list(self.seq),
        }
        rec = px.redact(
            json.loads(json.dumps(rec, default=str).replace(str(Path.home()), "~")), secrets
        )
        rec["artifacts"] = px.redact(
            json.loads(json.dumps(artifacts, default=str)), secrets
        )  # real paths: a reader opens these
        path = Path(spec.out) / f"{stem}.receipt.json"
        rec["receipt_file"] = str(path)
        text = json.dumps(rec, indent=2, default=str)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n")
        if clean:
            lay.remove()
        return json.loads(text)

    def _admit_containment(self) -> None:
        """Real admission only. The hard 1800 second stop needs a way to end every descendant that
        sampling cannot name, so before any claim, token lookup or provider start the kernel-held
        label must pass its control on this host right now: a markerless rapid double fork, found
        and killed under the run's kind of profile. A host where it does not pass is refused
        here, and the refusal names the correction record. Offline controls never call this."""
        q = qualify_containment()
        self.qualification = q
        if not q.get("qualified"):
            raise EntryRefusal(
                "containment",
                f"the hard stop cannot be qualified on this host: {q.get('reason')}. "
                "Nothing was started and no credential was consulted; "
                f"see {CORRECTION_RECORD}.",
            )

    def execute(self) -> dict:
        spec = self.spec
        self._validate()
        self.eff = effective_target(spec.role, spec.spent_so_far, spec.combined_target)
        if self.eff <= 0:
            raise EntryRefusal(
                "budget",
                "no native-credit budget is left for this role: effective soft target "
                f"{self.eff:g} (role {spec.soft_target:g}, combined {spec.combined_target:g}, "
                f"already spent {spec.spent_so_far:g})",
            )
        if spec.mode == "real":
            self._admit_containment()
        self.cli_ident = _cli_identity(spec)
        self.lay = make_layout(spec.role)
        try:
            self._stage()
            self._claim()
        except BaseException:
            if not self.claimed:
                self.lay.remove()
            raise
        return self._run_claimed()


def load_request_or_none() -> str | None:
    try:
        return load_request()
    except EntryRefusal:
        return None


def run_role(spec: RoleSpec, *, credentials) -> dict:
    """The actual entry for one native role (candidate arm or judge). `credentials` is a
    zero-argument callable returning (source, upstream); it is called exactly once, after every
    identity gate and after the claim. EntryRefusal before the claim; a receipt after."""
    with _Interrupts() as intr:
        return _RoleRun(spec, credentials, intr).execute()


# ------------------------------ credentials and the command line
def real_credentials(login: str):
    """The credential factory for a real role. NOTHING happens here: `run_role` calls the
    returned function once, after every identity gate and after the claim. It looks the GitHub
    token up once, checks it belongs to `login`, and fails closed without echoing the token."""

    def factory():
        source = px.GhAuthToken(login)
        token = source.token()
        if not token:
            raise CredentialFailure("no GitHub token is available from the operator's gh login")
        upstream = px.RealUpstream()
        _got, problem = d.verify_identity(token, login, upstream)
        if problem:
            raise CredentialFailure(f"operator identity check failed: {problem}")
        return source, upstream

    return factory


_HEX64 = re.compile(r"[0-9a-f]{64}")


def _load_prereg(path: Path) -> tuple[dict, str]:
    """The preregistration the coordinator wrote before any launch: arm order, and per role the
    model, reasoning effort and continuation count (and, for the judge, the sha256 of its prompt
    file). The limits and the request text are fixed in this module, never read here."""
    try:
        raw = Path(path).read_bytes()
        pre = json.loads(raw)
    except (OSError, ValueError) as e:
        raise EntryRefusal(
            "prereg", f"the preregistration is not readable JSON: {type(e).__name__}"
        ) from None
    if not isinstance(pre, dict):
        raise EntryRefusal("prereg", "the preregistration must be a JSON object")
    order = pre.get("order")
    if not (isinstance(order, list) and sorted(order) == ["A", "B"]):
        raise EntryRefusal("prereg", 'order must list each arm once, e.g. ["A", "B"]')
    for name in ("candidate", "judge"):
        block = pre.get(name)
        if not isinstance(block, dict):
            raise EntryRefusal("prereg", f"the {name} block is missing")
        model, effort, cont = (
            block.get("model"),
            block.get("reasoning_effort"),
            block.get("max_autopilot_continues"),
        )
        if not isinstance(model, str) or not model.strip() or model.strip().lower() == "auto":
            raise EntryRefusal("prereg", f"{name}.model must name a model; auto is not a model")
        if not isinstance(effort, str) or not effort.strip():
            raise EntryRefusal("prereg", f"{name}.reasoning_effort must be set")
        if isinstance(cont, bool) or not isinstance(cont, int) or not 1 <= cont <= 100:
            raise EntryRefusal(
                "prereg", f"{name}.max_autopilot_continues must be an integer from 1 to 100"
            )
    jh = pre["judge"].get("prompt_sha256")
    if not (isinstance(jh, str) and _HEX64.fullmatch(jh.lower())):
        raise EntryRefusal("prereg", "judge.prompt_sha256 must be a 64-character hex sha256")
    return pre, hashlib.sha256(raw).hexdigest()


def _gate_order(out: Path, order: list, arm: str) -> None:
    claims = Path(out) / "claims"
    n = len(list(claims.glob("candidate-*.claim"))) if claims.is_dir() else 0
    if n >= 2:
        raise EntryRefusal(
            "order", "both candidate arms were already launched; there is no third launch"
        )
    if arm != order[n]:
        raise EntryRefusal(
            "order",
            f"the preregistered order is {' then '.join(order)}: "
            f"the next arm is {order[n]}, not {arm}",
        )


def _gate_judge(out: Path, prompt_file: Path, want_sha: str) -> str:
    for arm in ("A", "B"):
        path = Path(out) / f"candidate-{arm}.receipt.json"
        try:
            rec = json.loads(path.read_text())
        except (OSError, ValueError):
            raise EntryRefusal(
                "candidate",
                f"candidate {arm} has no readable receipt at {path}: "
                "the judge runs after both arms",
            ) from None
        if (
            not isinstance(rec, dict)
            or rec.get("mode") != "real"
            or (rec.get("outcome") or {}).get("not_started")
        ):
            raise EntryRefusal("candidate", f"candidate {arm}'s receipt is not a started real run")
    try:
        raw = Path(prompt_file).read_bytes()
    except OSError as e:
        raise EntryRefusal(
            "prompt", f"the judge prompt file is not readable: {type(e).__name__}"
        ) from None
    if hashlib.sha256(raw).hexdigest() != want_sha.lower():
        raise EntryRefusal(
            "prompt", "the judge prompt file does not match the preregistered sha256"
        )
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise EntryRefusal("prompt", "the judge prompt file is not UTF-8 text") from None


def _gate_spend(out: Path, role: str, given: float | None) -> float:
    if given is not None and not (math.isfinite(given) and given >= 0):
        raise EntryRefusal(
            "spend", "--spent-so-far must be a finite number of native credits, zero or more"
        )
    known, unknown = prior_spend(Path(out))
    if unknown and given is None:
        raise EntryRefusal(
            "spend",
            f"native spend is unknown for {', '.join(unknown)}: "
            "pass --spent-so-far with the credits already used",
        )
    if given is not None and given < known:
        raise EntryRefusal(
            "spend",
            f"--spent-so-far {given:g} is below the {known:g} credits the receipts already record",
        )
    spent = max(known, given or 0.0)
    if effective_target(role, spent, SOFT_TARGETS["combined"]) <= 0:
        raise EntryRefusal(
            "spend",
            f"no native-credit budget is left for the {role} "
            f"({spent:g} of {SOFT_TARGETS['combined']:g} combined already used)",
        )
    return spent


def _real_spec(
    role: str, args, pre: dict, prereg_sha: str, spent: float, prompt: str | None
) -> RoleSpec:
    block = pre[role]
    common_kw = dict(
        role=role,
        out=Path(args.out),
        cli=Path(args.cli or DEFAULT_PATHS["cli"]),
        cli_pin=d.PIN_CLI,
        model=block["model"].strip(),
        reasoning_effort=block["reasoning_effort"].strip(),
        max_continues=block["max_autopilot_continues"],
        max_forwarded=MAX_FORWARDED,
        wall_clock_s=WALL_CLOCK_S,
        soft_target=SOFT_TARGETS[role],
        combined_target=SOFT_TARGETS["combined"],
        soft_grace_s=SOFT_GRACE_S,
        term_grace_s=TERM_GRACE_S,
        spent_so_far=spent,
        mode="real",
        retain=Path(args.retain) if args.retain else None,
        expected_login=args.expected_login,
        prereg_sha256=prereg_sha,
    )
    if role == "judge":
        return RoleSpec(
            prompt=prompt, bundle=Path(args.bundle).resolve(), **common_kw
        )  # absolute: the CLI resolves `--add-dir` in its own directory
    key = "frozen_a" if args.arm == "A" else "frozen_b"
    return RoleSpec(
        arm=args.arm,
        prompt=load_request(),
        input_dir=Path(args.input or DEFAULT_PATHS["common_input"]),
        expected_input_digest=INPUT_DIGEST_FULL,
        snapshot=Path(args.snapshot or DEFAULT_PATHS[key]),
        expected_snapshot_digest=FROZEN_PLUGIN_DIGESTS[args.arm],
        **common_kw,
    )


def _emit(obj: dict) -> None:
    print(json.dumps(obj, indent=2, default=str))


def _cmd_role(args) -> int:
    """`candidate` and `judge`: every gate, in order, then the supervised run. No directory is
    created before the gates pass."""
    role = args.cmd
    if args.i_have_owner_approval != APPROVAL_REF:
        raise EntryRefusal("approval", f"pass --i-have-owner-approval {APPROVAL_REF}")
    if not args.expected_login or not d.LOGIN_RE.fullmatch(args.expected_login):
        raise EntryRefusal(
            "login",
            "--expected-login must be the GitHub login the operator's gh session belongs to",
        )
    pre, prereg_sha = _load_prereg(Path(args.prereg))
    prompt = None
    if role == "candidate":
        _gate_order(Path(args.out), pre["order"], args.arm)
    else:
        prompt = _gate_judge(Path(args.out), Path(args.prompt_file), pre["judge"]["prompt_sha256"])
    spent = _gate_spend(Path(args.out), role, args.spent_so_far)
    spec = _real_spec(role, args, pre, prereg_sha, spent, prompt)
    rec = run_role(spec, credentials=real_credentials(args.expected_login))
    outcome = rec.get("outcome") or {}
    _emit(
        {
            "status": "not-started" if outcome.get("not_started") else "ran",
            "role": role,
            "arm": args.arm if role == "candidate" else None,
            "stop_reason": outcome.get("stop_reason"),
            "reason": outcome.get("reason"),
            "run_validity": rec.get("run_validity"),
            "cleanup_verified": bool((rec.get("termination") or {}).get("group_gone"))
            and (rec.get("termination") or {}).get("remaining_after_cleanup") == 0,
            "receipt_file": rec.get("receipt_file"),
            "note": (
                "A receipt records what happened. It is not a grade, "
                "and the end-to-end comparison is not complete."
            ),
        }
    )
    return 3 if outcome.get("not_started") else 0


def _cmd_probe(args) -> int:
    key = "frozen_a" if args.arm == "A" else "frozen_b"
    rec = probe(
        arm=args.arm,
        cli=Path(args.cli or DEFAULT_PATHS["cli"]),
        cli_pin=d.PIN_CLI,
        input_dir=Path(args.input or DEFAULT_PATHS["common_input"]),
        expected_input_digest=INPUT_DIGEST_FULL,
        snapshot=Path(args.snapshot or DEFAULT_PATHS[key]),
        expected_snapshot_digest=FROZEN_PLUGIN_DIGESTS[args.arm],
        out=Path(args.out),
    )
    _emit(
        {
            "status": "probed",
            "arm": args.arm,
            "record": str(args.out),
            "version_exit": rec.get("version_exit"),
            "help_exit": rec.get("help_exit"),
            "no_task_no_credential_no_network": rec.get("no_task_no_credential_no_network"),
        }
    )
    return 0


def _cmd_probe_judge(args) -> int:
    rec = probe_judge(
        cli=Path(args.cli or DEFAULT_PATHS["cli"]),
        cli_pin=d.PIN_CLI,
        bundle=Path(args.bundle),
        out=Path(args.out),
    )
    q = rec.get("qualification") or {}
    _emit(
        {
            "status": "probed",
            "role": "judge",
            "record": str(args.out),
            "qualified": q.get("qualified"),
            "strict": q.get("strict"),
            "no_task_no_credential_no_network": q.get("no_task_no_credential_no_network"),
        }
    )
    return 0


def _cmd_native_checks(args) -> int:
    rec = native_checks(
        repo=Path(args.repo), out=Path(args.out), npm=Path(args.npm) if args.npm else None
    )
    ok = bool(rec["cleanup_verified"] and rec["retained"]["unchanged"])
    _emit(
        {
            "status": "ran" if ok else "ran-unverified",
            "record": str(args.out),
            "retained_unchanged": rec["retained"]["unchanged"],
            "cleanup_verified": rec["cleanup_verified"],
            "checks": [
                {
                    "name": c["name"],
                    "exit": c.get("exit"),
                    "timed_out": c.get("timed_out"),
                    "skipped": c.get("skipped"),
                }
                for c in rec["checks"]
            ],
            "note": (
                "Exit codes are what npm returned. A record is not a grade, "
                "and the end-to-end comparison is not complete."
            ),
        }
    )
    return 0 if ok else 3


def _cmd_prepare(args) -> int:
    npm = Path(args.npm) if args.npm else Path(common.node_path()).parent / "npm"
    out = (
        Path(args.out)
        if args.out
        else Path(args.dest).parent / (Path(args.dest).name + ".prepare.json")
    )
    rec = prepare_input(
        src=Path(args.src or DEFAULT_PATHS["common_input"]), dest=Path(args.dest), out=out, npm=npm
    )
    _emit(
        {
            "status": "usable" if rec.get("usable") else "not-usable",
            "dest": str(args.dest),
            "record": str(out),
        }
    )
    return 0 if rec.get("usable") else 3


def build_parser() -> argparse.ArgumentParser:
    """The command line carries no option for a limit, a digest, a model or a mode: those are
    constants here or come from the preregistration."""
    p = argparse.ArgumentParser(
        prog="adopter_execution.py",
        description="Native adopter entry: one candidate arm or the judge, under the fixed "
        "hard limits and soft native-credit targets. Nothing here is a grade or a claim about "
        "the comparison.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser(
        "prepare",
        help="copy the pinned common input and run npm ci in a closed environment "
        "(public registry, no credential)",
    )
    pp.add_argument("--src", help="the pinned common input (default: the recovered location)")
    pp.add_argument("--dest", required=True, help="a new directory for the prepared copy")
    pp.add_argument("--npm", help="npm to use (default: the one beside the pinned node)")
    pp.add_argument("--out", help="record file to write (default: <dest>.prepare.json)")
    pr = sub.add_parser(
        "probe",
        help="provider-free discovery under a deny-default profile: "
        "no task, no credential, no network",
    )
    pr.add_argument("--arm", required=True, choices=("A", "B"))
    pr.add_argument("--out", required=True, help="record file to write")
    pr.add_argument("--cli")
    pr.add_argument("--input")
    pr.add_argument("--snapshot")
    pj = sub.add_parser(
        "probe-judge",
        help="provider-free judge qualification: pin, version, help, role shape, "
        "read-only bundle, no task, no credential, no network",
    )
    pj.add_argument("--bundle", required=True, help="the directory the judge would read")
    pj.add_argument("--out", required=True, help="record file to write")
    pj.add_argument("--cli")
    nc = sub.add_parser(
        "native-checks",
        help="npm test and npm run lint on retained candidate output, "
        "under the zero-network no-credential profile",
    )
    nc.add_argument(
        "--repo",
        required=True,
        help="the retained candidate repository (read-only here: it is copied first)",
    )
    nc.add_argument("--out", required=True, help="record file to write (new, outside --repo)")
    nc.add_argument("--npm", help="npm to use (default: the one beside the pinned node)")
    for name, help_ in (
        ("candidate", "run one candidate arm"),
        ("judge", "run the one read-only independent judge"),
    ):
        sp = sub.add_parser(name, help=help_)
        if name == "candidate":
            sp.add_argument("--arm", required=True, choices=("A", "B"))
            sp.add_argument(
                "--input",
                help="the prepared input copy (from `prepare`); "
                "default is the unprepared common input",
            )
            sp.add_argument("--snapshot")
        else:
            sp.add_argument(
                "--bundle", required=True, help="the read-only directory the judge reads"
            )
            sp.add_argument("--prompt-file", required=True, help="the preregistered judge prompt")
        sp.add_argument("--prereg", required=True, help="the preregistration JSON")
        sp.add_argument("--out", required=True, help="the directory for claims and receipts")
        sp.add_argument(
            "--retain", help="the directory for retained artifacts (default: <out>/retained)"
        )
        sp.add_argument("--i-have-owner-approval", help="the exact approval reference")
        sp.add_argument(
            "--expected-login", help="the GitHub login the operator's gh session belongs to"
        )
        sp.add_argument("--cli")
        sp.add_argument(
            "--spent-so-far",
            type=float,
            help="native credits already used, when a receipt cannot say",
        )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "prepare":
            return _cmd_prepare(args)
        if args.cmd == "probe":
            return _cmd_probe(args)
        if args.cmd == "probe-judge":
            return _cmd_probe_judge(args)
        if args.cmd == "native-checks":
            return _cmd_native_checks(args)
        return _cmd_role(args)
    except EntryRefusal as e:
        _emit({"status": "refused", "gate": e.gate, "detail": e.detail})
        return 2


if __name__ == "__main__":
    sys.exit(main())
