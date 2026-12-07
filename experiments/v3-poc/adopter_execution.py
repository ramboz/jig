"""Adopter actual entry (spec 125, adopter comparison): one fresh native candidate or judge role per call.

This is the smallest launch path on the existing backend. It reuses `adopter_launch` (the immutable helper and locator overlay and the
selected python and git roles), `c3_driver` (launch argv, identity, retention), `c3_proxy` (the credential-injecting model proxy) and
`isolation` (the Seatbelt profile). It does not use the historical `real_run`, its H02 approval, its 3600 second timeout or its 400
request flag.

Hard local controls, enforced in this entry path and covering the process and every descendant:
  * at most 100 forwarded requests per role (all requests the proxy would send upstream, counted here and refused past the cap);
  * an 1800 second stop per role, anchored at the claim, then SIGTERM and SIGKILL to the process group, the tracked descendants and a
    marker sweep.
Soft targets, observed and never guaranteed: 150 native credits per candidate arm, 20 for the one judge and 320 combined. The entry
reads native usage wherever the host exposes it, records the source and time, closes the model gate and stops the role when a target is
seen, and keeps the final usage and overrun. Local termination cannot bound charges already incurred at the provider.

Nothing here makes a provider call. `real_credentials` is the only code that looks up an operator credential, and `main` hands it over
uncalled; `run_role` calls it exactly once, after every identity gate and after the claim.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import dataclasses
import hashlib
import json
import math
import os
import re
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
SOFT_GRACE_S = 30  # after a soft target: wait this long for a natural exit and a usage flush, then SIGTERM
TERM_GRACE_S = 5  # SIGTERM to SIGKILL
SETTLE_PASSES = 2  # cleanup passes in a row that must find nothing to kill before a run is called clean: a process still forking or executing at one pass is seen at the next
SETTLE_PAUSE_S = 0.25
SETTLE_MAX_S = 30.0
APPROVAL_REF = "tasks.md#current-work-owner-approved-soft-stop-execution-december-7-2026-1122-pt"
TARGET_PIN = {"repo": "ramboz/airlockjs", "commit": "d2fc4b74adc7807ec2b49128fd010dabd63a2649"}
INPUT_DIGEST_FULL = "0b051e22d4500d0041c43fe03e19a56e716a362cd90a58243eab88b6a6efef0a"  # incl. .git, no node_modules
INPUT_DIGEST_SOURCE = "785d4b5c3bcfcf0749c4ad87c107c8e8b698c91bc550969ef9d529575f194d6f"  # skip .git and skills
FROZEN_PLUGIN_DIGESTS = {"A": "d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd",
                         "B": "d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc"}
CLI_PIN = {"sha256": "ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5", "version": "1.0.115-7"}
_SCRATCH = Path("/Users/ramboz/.copilot/session-state/01ea9e50-be5c-4ae4-b639-fca54b7ac689/files/adopter-scratch")
_FROZEN_CACHE = Path("/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache")
DEFAULT_PATHS = {"common_input": _SCRATCH / "common-input", "frozen_a": _FROZEN_CACHE / "jig-plugin-d80803ea045b",
                 "frozen_b": _FROZEN_CACHE / "jig-plugin-d0a21391e934",
                 "cli": Path("/Users/ramboz/Library/Caches/copilot-sdk/cli/1.0.115-7/copilot")}
VALID_MODEL_IDENTITY = "ok: model identity (not a quality or success claim)"
CANDIDATE_EXTRA_TOOL = "shell(python3:*)"  # the one tool permission added to the shared allow list: the adopter's literal python3 route
STOP_REASONS = ("natural_exit", "soft_target", "request_cap", "wall_clock", "operator_interrupt", "model_violation")
_CRED_KEY = re.compile(r"(?i)(token|secret|passw|credential|api_?key)")
_CONFIG_FILES = ("CLAUDE.md", "AGENTS.md", ".claude/settings.json", ".git/config", ".github/copilot-instructions.md")
_CONFIG_PREFIXES = (".jig/", ".servo/", ".github/instructions/")
WORKFLOW_READING = ("Workflow exposure is read as neither, A only, B only or both, and only from what the host stream exposed. "
                    "An unobserved dispatch is never read as neither.")
LIMITS_NOTE = ("Hard local limits: at most {fwd} forwarded requests and {wall} seconds from the claim, both covering the process and "
               "its descendants. Soft native-credit targets are observed, not guaranteed: the entry stops issuing new work when one is "
               "seen and keeps the final usage and overrun. Local termination cannot bound already-incurred provider charges, and "
               "requests in flight at a stop can add an unknown amount. The owner accepts that and no guaranteed maximum credit cost.")


class EntryRefusal(Exception):
    """A refusal before the claim, or a refused argument: nothing started and no credential was consulted."""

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
    mode: str = "offline-control"  # "real" is the only mode that is evidence; real mode pins every constant
    label: str | None = None
    retain: Path | None = None
    target_head: str | None = None
    expected_login: str | None = None
    prereg_sha256: str | None = None  # sha256 of the preregistration file `main` read; recorded in the receipt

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
    op: Path  # operator-only sibling (CA key, profiles, wrapper): outside every path a profile grants

    def remove(self) -> None:
        for p in (self.base, self.op):
            shutil.rmtree(p, ignore_errors=True)


def make_layout(role: str) -> Layout:
    base = Path(tempfile.mkdtemp(prefix=f"v3p-adopter-{role}-", dir="/tmp")).resolve()
    op = base.with_name(base.name + "-op")
    op.mkdir()
    lay = Layout(base=base, home=base / "home", chome=base / "copilot-home", logs=base / "logs", out=base / "out", trust=base / "trust",
                 ws=base / "ws", repo=base / "ws" / "repo", tmp=base / "ws" / ".tmp", op=op)
    for p in (lay.home, lay.chome, lay.logs, lay.out, lay.trust, lay.ws, lay.tmp):
        p.mkdir(parents=True)
    if role == "judge":
        lay.repo.mkdir()  # an empty scratch: the judge's only writable working directory
    return lay


# ------------------------------------------------------------------------------------------------------------- request, budget, limits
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
        raise EntryRefusal("request", f"request text changed: sha256 {got} is not the pinned {REQUEST_SHA256}")
    return text


def effective_target(role: str, spent: float, combined: float = SOFT_TARGETS["combined"]) -> float:
    """The role's soft target, lowered when the combined target leaves less. A candidate keeps the judge's 20 in reserve."""
    reserve = SOFT_TARGETS["judge"] if role == "candidate" else 0
    return min(SOFT_TARGETS[role], combined - spent - reserve)


def prior_spend(out_dir: Path) -> tuple[float, list[str]]:
    """Native credits recorded by earlier REAL receipts, and the roles whose spend is unknown: a receipt whose final credits are unknown, a
    real claim with no receipt at all (the entry was killed mid-run), or a receipt that cannot be read. A role that never started spent nothing."""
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
    return {"hard": {"max_forwarded_requests": spec.max_forwarded, "wall_clock_s": spec.wall_clock_s},
            "soft": {"role_target_native_credits": spec.soft_target, "combined_target_native_credits": spec.combined_target,
                     "effective_target_native_credits": effective_target, "spent_before_this_role_native_credits": spec.spent_so_far,
                     "soft_grace_s": spec.soft_grace_s, "term_grace_s": spec.term_grace_s},
            "note": LIMITS_NOTE.format(fwd=spec.max_forwarded, wall=spec.wall_clock_s)}


# ------------------------------------------------------------------------------------------------------------- launch and profile
def _backend_launch(spec: RoleSpec, lay: Layout, proxy_port: int, dummy: str, effective: float) -> dict:
    judge = spec.role == "judge"
    return d.build_launch(cli=Path(spec.cli).resolve(), base=lay.base, ws=lay.ws, snapshot=Path(spec.snapshot) if spec.snapshot else lay.trust,
                          ca_pem=lay.trust / "ca.pem", proxy_port=proxy_port, prompt=spec.prompt, model=spec.model,
                          max_ai_credits=str(int(effective)), max_continues=spec.max_continues, reasoning_effort=spec.reasoning_effort,
                          dummy_token=dummy, extra_path=None if judge else f"{al.python_bin_dir()}:{al.native_tool_path()}", helper_port=False)


def _close_env(spec: RoleSpec, env: dict) -> dict:
    env.pop("CHROME_BIN", None)  # the adopter has no browser role
    env.pop("NODE_BIN", None)
    if spec.role != "judge":
        env.update(al.native_tool_env())  # git and mkfifo roles for the candidate only
    return env


def build_launch(spec: RoleSpec, lay: Layout, proxy_port: int, dummy: str, effective: float) -> dict:
    """argv and the ENTIRE environment for one role. Candidate: the adopter shape (no fixture dir, no helper port, git and python on
    PATH). Judge: no plugin, read-only over the bundle, read tool only."""
    judge = spec.role == "judge"
    launch = _backend_launch(spec, lay, proxy_port, dummy, effective)
    argv, env = launch["argv"], launch["env"]

    def drop(flag: str) -> None:
        i = argv.index(flag)
        del argv[i:i + 2]
    if spec.max_continues is None:
        drop("--max-autopilot-continues")
    if judge:
        drop("--plugin-dir")
        argv[argv.index("--add-dir") + 1] = str(spec.bundle)
    else:
        drop("--add-dir")
    argv[:] = [a for a in argv if not a.startswith(("--allow-tool=", "--deny-tool=", "--deny-url="))]
    allow = ("read",) if judge else (*d.ALLOW_TOOLS, CANDIDATE_EXTRA_TOOL)
    deny = ("write", "shell", "memory") if judge else d.DENY_TOOLS
    argv += [f"--allow-tool={t}" for t in allow] + [f"--deny-tool={t}" for t in deny] + [f"--deny-url={u}" for u in d.DENY_URLS]
    _close_env(spec, env)
    return {"argv": argv, "env": env, "dirs": launch["dirs"]}


def build_profile(spec: RoleSpec, lay: Layout, proxy_port: int | None, plan: list[dict] | None) -> str:
    """The deny-default Seatbelt profile for one role. `proxy_port=None` builds the no-network profile (discovery and pin)."""
    q = seatbelt.q
    rw = [f"(allow file-read* file-write* (subpath {q(os.path.realpath(p))}))" for p in (lay.home, lay.chome, lay.logs, lay.out)]
    ports = [proxy_port] if proxy_port else []
    cli = os.path.realpath(spec.cli)
    if spec.role == "judge":
        return isolation.worker_profile(workspace=lay.ws, ports=ports, listen_ports=[], read_allow=isolation.node_read_allow(),
                                        read_only=[spec.bundle, lay.trust], exec_allow=[*isolation.SHELL_EXEC, cli], chrome=None,
                                        extra_rules=[*rw, *d.TLS_PERMITS])
    exec_node_modules = f"(allow process-exec* (subpath {q(os.path.realpath(lay.repo / 'node_modules'))}))"
    overlay = al.overlay_rules(plan, repo=lay.repo, copilot_home=lay.chome) if plan else []  # last: the last matching rule wins
    return isolation.worker_profile(
        workspace=lay.ws, ports=ports, listen_ports=[], read_only=[spec.snapshot, lay.trust], chrome=None,
        read_allow=[*isolation.node_read_allow(), *al.python_read_allow(), *al.native_tool_read_allow()],
        exec_allow=[*isolation.SHELL_EXEC, cli, str(al.selected_python()), str(al.selected_git()), *al.NATIVE_TOOL_EXEC],
        extra_rules=[*rw, exec_node_modules, *d.TLS_PERMITS, *overlay])


def network_rules(profile: str) -> list[str]:
    return [ln for ln in profile.splitlines() if "network-" in ln and not ln.lstrip().startswith(";")]


# ------------------------------------------------------------------------------------------------------------- the 100 forwarded-request cap
class MeteredUpstream:
    """Wraps the upstream the proxy would forward to. Counts every forwarded request under a lock and refuses past the cap, so the
    100 limit holds for model and non-model requests alike and for concurrent callers. After `close_gate()` it also refuses model POSTs:
    that is how a stop ends new model work before the process is gone."""

    CAP_BODY = b'{"message":"forwarded-request cap reached"}'
    GATE_BODY = b'{"message":"refused: the run is stopping"}'

    def __init__(self, inner, max_forwarded: int, on_cap=None):
        self.inner, self.max_forwarded, self.on_cap = inner, int(max_forwarded), on_cap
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
        is_model = str(method).upper() == "POST" and bool(px.MODEL_PATH.search(path.split("#")[0].split("?")[0]))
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


# ------------------------------------------------------------------------------------------------------------- native credit observation
def _max_nano(obj) -> float | None:
    """The largest numeric `totalNanoAiu` anywhere in a parsed event, or None."""
    best = None
    stack = [obj]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "totalNanoAiu" and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0:
                    best = v if best is None else max(best, v)
                elif isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(o, list):
            stack.extend(o)
    return best


_NANO_RE = re.compile(r'totalNanoAiu["\s:=]+(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)')
_TAIL_BYTES = 1_000_000
_USAGE_BYTES = 8_000_000


def _read_regular(path: Path, *, limit: int, tail: bool = False) -> bytes:
    """Up to `limit` bytes (the last `limit` with `tail`) of a regular file the role may have written. A symlink is refused and a FIFO is
    never waited on, so an observer thread cannot hang on something the role created. Raises OSError for anything else."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError("not a regular file")
        if tail and st.st_size > limit:
            os.lseek(fd, st.st_size - limit, os.SEEK_SET)
        data = b""
        while len(data) < limit:
            chunk = os.read(fd, min(1 << 20, limit - len(data)))
            if not chunk:
                break
            data += chunk
        return data
    finally:
        os.close(fd)


def _tail_max_nano(path: Path) -> float | None:
    """The largest `totalNanoAiu` number in the last megabyte of a text file, or None."""
    try:
        text = _read_regular(path, limit=_TAIL_BYTES, tail=True).decode("utf-8", errors="replace")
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
    """Soft native-credit observation. Reads `totalNanoAiu` (nano AI units; 1 credit = 1e9) from the host's stdout events, its usage
    file, its log directory and its session event files, and records every NEW MAXIMUM with its source and time. A target crossing
    fires `on_target` once. This observes what the host exposes; it is not a meter and not a quota, and a value the host never writes
    is never seen. The usage file is candidate-writable, so it is evidence, not trusted accounting."""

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
        try:
            nano = _max_nano(json.loads(_read_regular(Path(path), limit=_USAGE_BYTES).decode("utf-8")))
        except (OSError, ValueError):
            return  # missing, torn, oversized, a link or a FIFO: ignored
        if nano is not None:
            self._record(nano / 1e9, "usage_file" if live else "usage_file_final", live)

    def scan_logs(self, logs_dir: Path, *, session_dir: Path | None = None, live: bool = True) -> None:
        files = []
        try:
            files += [(f, f"log:{f.name}") for f in sorted(Path(logs_dir).iterdir()) if f.is_file()]
        except OSError:
            pass
        if session_dir is not None:
            try:
                files += [(f, f"session:{f.parent.name}/{f.name}") for f in sorted(Path(session_dir).glob("*/events.jsonl")) if f.is_file()]
            except OSError:
                pass
        for f, label in files:
            nano = _tail_max_nano(f)
            if nano is not None:
                self._record(nano / 1e9, label, live)

    def final(self) -> dict:
        with self._lock:
            o = self.observations[-1] if self.observations else None
        return {"credits": o["credits"], "source": o["source"], "observed_at": o["observed_at"]} if o else {"credits": None, "source": None, "observed_at": None}


class CreditPoller(threading.Thread):
    """Polls the usage file, the CLI log directory and the session event files while the role runs."""

    def __init__(self, observer: CreditObserver, lay: Layout, interval: float = 0.5):
        super().__init__(daemon=True)
        self.observer, self.lay, self.interval = observer, lay, interval
        self._halt = threading.Event()

    def poll_once(self, live: bool = True) -> None:
        try:
            self.observer.observe_usage_file(self.lay.out / "usage.json", live=live)
            self.observer.scan_logs(self.lay.logs, session_dir=self.lay.chome / "session-state", live=live)
        except Exception:  # noqa: BLE001 - observation must never end a run
            pass

    def run(self) -> None:
        while not self._halt.wait(self.interval):
            self.poll_once()

    def halt(self) -> None:
        self._halt.set()
        self.join(5)


# ------------------------------------------------------------------------------------------------------------- dispatch observation
class DispatchObserver:
    """Counts what the host stream exposes about dispatch: top-level tool calls, skill and task calls, and jig literals in tool
    arguments. With no tool event the answer is UNKNOWN, never zero."""

    JIG_LITERALS = ("jig:", "spec-workflow", "tdd-loop", "bug-fix", "independent-review", "memory-sync", "workflow.py", "tdd.py", "bug.py",
                    "review.py", "/start", "start/SKILL", "SKILL.md")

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
        data = ev.get("data") if isinstance(ev, dict) and ev.get("type") == "tool.execution_start" else None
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
            return {"status": "UNKNOWN: the host stream exposed no tool.execution_start event, so dispatch was not observed",
                    "top_level_tools": None, "nested_tool_events": None, "skill_calls": None, "task_calls": None, "jig_literals_in_arguments": None}
        return {"status": "observed", "top_level_tools": dict(self.top), "nested_tool_events": self.nested, "skill_calls": self.skill_calls,
                "task_calls": self.task_calls, "jig_literals_in_arguments": {lit: self.literals.get(lit, 0) for lit in self.JIG_LITERALS}}


# ------------------------------------------------------------------------------------------------------------- stop, interrupts, process tracking
class StopSignal:
    """Collects stop requests from any thread. The first reason wins and is the reported `stop_reason`; every request is kept. The
    first request closes the model gate before it sets the event, so no new model work is forwarded once a stop has begun."""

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
    """Owns SIGINT and SIGTERM for the whole of `run_role` and restores the previous handlers. The handler only records the signal."""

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
    """The output of one `ps` call, or None when it could not be read (tried twice). An unreadable table is never turned into an empty one:
    an empty table would read as 'nothing is running' and report a clean cleanup that nobody checked."""
    for attempt in range(2):
        try:
            r = subprocess.run([_PS, *args], capture_output=True, text=True, errors="replace", timeout=timeout)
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
            rows[int(parts[0])] = {"ppid": int(parts[1]), "pgid": int(parts[2]), "stat": parts[3], "lstart": parts[4].strip()}
        except ValueError:
            continue
    return rows or None


class ProcessTracker(threading.Thread):
    """Samples the process table while the role runs and remembers every process in its tree: the root, its process group and every
    descendant seen, each with its start time so a reused pid is never mistaken for one of ours. A descendant that leaves the group
    (setsid) or is reparented (double fork) is still known, and `kill_survivors` ends it."""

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
                if pid not in members and pid != self._me and (row["pgid"] == self.root or row["ppid"] in members):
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
        return sorted(p for p, ls in self.seen.items()
                      if p != self._me and table.get(p, {}).get("lstart") == ls and not table[p]["stat"].startswith("Z"))

    def kill_survivors(self) -> int | None:
        """SIGKILLs every tracked process still alive. Returns how many, or None when the process table could not be read."""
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
    """Matches this run's base directory name in an argv or environment line, and nothing longer or shorter."""
    return re.compile(r"(?:/private)?/tmp/" + re.escape(Path(base).name) + r"(?![A-Za-z0-9_.\-])")


def sweep_marker(base: Path, *, kill: bool) -> list[int] | None:
    """Pids whose argv or environment names this run's base directory (the sandbox HOME, TMPDIR and COPILOT_HOME all do). Only the
    matching pids are kept; nothing else read from the process table is stored or printed. None when the table could not be read."""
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


def settle_cleanup(pgid: int, tracker: "ProcessTracker | None", base: Path, *, passes: int = SETTLE_PASSES, pause_s: float = SETTLE_PAUSE_S,
                   max_s: float = SETTLE_MAX_S) -> dict:
    """Ends everything the run left behind, and does not stop at the first quiet look. The cleanup counts as done after `passes` passes in
    a row that found nothing to kill, because a process still forking or executing at one pass shows up at the next. A process table that
    cannot be read is never a quiet pass; three unreadable passes in a row end the loop."""
    _killpg(pgid, signal.SIGKILL)  # the leader has exited: anything it left in its own group goes now
    gone, swept, n, quiet, blind, end = False, 0, 0, 0, 0, time.monotonic() + max_s
    while quiet < passes and blind < 3 and time.monotonic() < end:
        n += 1
        killed = tracker.kill_survivors() if tracker is not None else 0
        hits = sweep_marker(base, kill=True)
        gone = gone or d.group_gone(pgid)
        blind = blind + 1 if killed is None or hits is None else 0
        swept += len(hits or [])
        quiet = quiet + 1 if killed == 0 and hits == [] and gone else 0
        if quiet < passes:
            time.sleep(pause_s)
    return {"group_gone": gone, "swept": swept, "passes": n, "quiet_passes": quiet, "blind": blind >= 3}

def _supervise(proc: subprocess.Popen, stop: StopSignal, intr: _Interrupts, tracker: ProcessTracker, *, deadline: float, soft_grace_s: float,
               term_grace_s: float) -> dict:
    """Runs until the process exits. Stops by SIGTERM to the process group when a stop is due, then SIGKILL after `term_grace_s`.
    A soft-target stop waits `soft_grace_s` for a natural exit (capped at the deadline); every other stop is due at once, and a model
    violation is SIGKILL at once. The 1800 second deadline is checked here, so it covers the whole running process."""
    pgid = proc.pid  # start_new_session: the process is its own group leader
    sent: dict = {"term": None, "kill": None}
    while proc.poll() is None:
        now = time.monotonic()
        if intr.signum is not None and not any(r == "operator_interrupt" for r, _ in stop.requests):
            stop.request("operator_interrupt")
        if not stop.requests and now >= deadline:
            stop.request("wall_clock")
        reqs = list(stop.requests)
        if reqs and sent["term"] is None:
            due = min(at + (soft_grace_s if r == "soft_target" else 0.0) for r, at in reqs)
            if any(r == "soft_target" for r, _ in reqs):
                due = min(due, deadline)
            if any(r == "model_violation" for r, _ in reqs):
                _killpg(pgid, signal.SIGKILL)
                tracker.kill_survivors()
                sent["term"] = sent["kill"] = now
            elif now >= due:
                _killpg(pgid, signal.SIGTERM)
                sent["term"] = now
        if sent["term"] is not None and sent["kill"] is None and now >= sent["term"] + term_grace_s:
            _killpg(pgid, signal.SIGKILL)
            tracker.kill_survivors()
            sent["kill"] = now
        time.sleep(0.05)
    return sent


# ------------------------------------------------------------------------------------------------------------- staging, pin, probe, prepare
def _digest(path, skip=()) -> str:
    return common.digest_of_digest(common.tree_digest(Path(path), skip_dirs=skip))


def _write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str) + "\n")


_WRAPPER = '''#!@@PYTHON@@
"""Provider-free probe wrapper (generated by adopter_execution.write_probe_wrapper).

Runs the CLI under a deny-default Seatbelt profile with no network rule, for discovery commands only. Any other argument list exits 97
without starting the CLI. A credential-shaped environment variable exits 98 (names and values are never printed). Every call is logged.
"""
import json
import os
import re
import sys

PROFILE, CLI, LOG = @@PROFILE@@, @@CLI@@, @@LOG@@
ARGV = sys.argv[1:]
FIXED = {("--version",), ("--help",), ("skill", "list"), ("skill", "list", "--json"), ("instruction", "list"), ("instruction", "list", "--json")}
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
    """The only launcher the provider-free probe and the pre-launch pin use: discovery argv only, sandboxed, no network, logged."""
    py = str(al.selected_python())
    if re.search(r"\s", py):
        raise EntryRefusal("wrapper", "the selected python path has whitespace and cannot be a shebang")
    dest = Path(dest_dir)
    wrapper = dest / "probe-wrapper"
    src = (_WRAPPER.replace("@@PYTHON@@", py).replace("@@PROFILE@@", json.dumps(str(profile_path))).replace("@@CLI@@", json.dumps(str(cli)))
           .replace("@@LOG@@", json.dumps(str(dest / "wrapper.log"))))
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


def _wrapped(wrapper: Path, env: dict, cwd: Path, argv: list[str], timeout: float = 60, keep: int = 6000) -> dict:
    """One discovery command through the wrapper. Output is sanitized and cut at `keep` characters; a timeout or start failure is recorded,
    not raised."""
    try:
        r = subprocess.run([str(wrapper), *argv], env=env, cwd=str(cwd), capture_output=True, text=True, errors="replace", timeout=timeout,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return {"argv": argv, "exit": None, "error": type(e).__name__, "stdout": "", "stderr": ""}
    return {"argv": argv, "exit": r.returncode, "stdout": common.sanitize_text(r.stdout)[:keep], "stderr": common.sanitize_text(r.stderr)[:1500]}


def _cli_identity(spec: RoleSpec) -> dict:
    try:
        ident = dict(d.check_identity(spec.cli, spec.cli_pin))
    except d.DriverRefusal as e:
        raise EntryRefusal("cli-identity", e.detail) from None
    ident["is_pinned_native_binary"] = ident.get("sha256") == CLI_PIN["sha256"]
    return ident


def _stage_candidate(spec: RoleSpec, lay: Layout, seq: list[str]) -> tuple[list[dict], dict]:
    """Snapshot and input identity, the working copy and the overlay. Every failure is an EntryRefusal before any claim."""
    snap, src = Path(spec.snapshot), Path(spec.input_dir)
    if not snap.is_dir():
        raise EntryRefusal("snapshot-identity", f"snapshot directory not found: {snap}")
    got_snap = d._tree_hash(snap)
    if got_snap != spec.expected_snapshot_digest:
        raise EntryRefusal("snapshot-identity", f"snapshot digest {got_snap[:12]} is not the expected {str(spec.expected_snapshot_digest)[:12]}")
    seq.append("identity")
    if not src.is_dir():
        raise EntryRefusal("input-identity", f"input directory not found: {src}")
    got_in = _digest(src, ("node_modules",))
    if got_in != spec.expected_input_digest:
        raise EntryRefusal("input-identity", f"input digest {got_in[:12]} is not the expected {str(spec.expected_input_digest)[:12]}")
    shutil.copytree(src, lay.repo, symlinks=True, dirs_exist_ok=True)
    got_copy = _digest(lay.repo, ("node_modules",))
    if got_copy != spec.expected_input_digest:
        raise EntryRefusal("input-identity", f"the working copy digest {got_copy[:12]} differs from the pinned input")
    seq.append("input")
    try:
        plan = al.plan_overlay(copilot_home=lay.chome, repo=lay.repo, snapshot=snap)
        al.apply_overlay(plan)
    except al.OverlayRefusal as e:
        raise EntryRefusal("overlay", str(e)) from None
    seq.append("overlay")
    ids = {"snapshot": {"path": str(snap), "expected_digest": spec.expected_snapshot_digest, "digest": got_snap, "arm": spec.arm},
           "input": {"path": str(src), "expected_digest": spec.expected_input_digest, "digest": got_in, "copy_digest": got_copy,
                     "target_pin": TARGET_PIN,
                     "node_modules": ("present in the working copy; not part of the digest" if (src / "node_modules").is_dir() else
                                      "absent: the candidate has no network and cannot install it (use `prepare` and pass --input)")}}
    return plan, ids


def _discovery_env(spec: RoleSpec, lay: Layout, effective: float) -> dict:
    """The run environment without any credential, any CA file (none exists before the claim) and with a dead proxy."""
    env = _close_env(spec, _backend_launch(spec, lay, 9, px.new_dummy_pat(), effective)["env"])
    for k in ("NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"):
        env.pop(k, None)
    return cp.offline_env(env)


def _pin_commands(spec: RoleSpec) -> tuple[tuple[str, ...], Path | None, bool]:
    """Skills to disable before launch. A: the three CLI builtins. B: the builtins plus every snapshot skill outside the B allowed set
    (the same list the c3 driver builds), strict."""
    if spec.arm == "B":
        skills = Path(spec.snapshot) / ".github" / "skills"
        have = sorted(p.name for p in skills.iterdir() if (p / "SKILL.md").is_file()) if skills.is_dir() else []
        return (*cp.BUILTIN_SKILLS, *sorted(set(have) - set(cp.B_ALLOWED))), Path(spec.snapshot), True
    return tuple(cp.BUILTIN_SKILLS), None, False


def _prelaunch_pin(spec: RoleSpec, lay: Layout, wrapper: Path, env: dict) -> dict:
    """The CLI's own skill disable and skill list, run through the sandboxed wrapper in the run's COPILOT_HOME. Fail closed."""
    names, plugin_dir, strict = _pin_commands(spec)
    try:
        disabled = cp.disable_builtin_skills(wrapper, env, lay.repo, lay.chome, names, plugin_dir=plugin_dir, strict=strict)
    except cp.ProfilePinError as e:
        raise EntryRefusal("profile-pin", str(e)) from None
    inv = cp.skill_inventory(wrapper, env, lay.repo, spec.snapshot, allowed=cp.B_ALLOWED if spec.arm == "B" else None)
    if inv.get("violations") or not inv.get("verified"):
        bad = ", ".join(sorted({str(v.get("name")) for v in inv.get("violations", [])})) or "none named"
        raise EntryRefusal("profile-pin", f"pre-launch skill inventory not verified: violating skills [{bad}]; problem: {inv.get('problem')}")
    return {"builtin_skills_disabled": disabled, "skill_inventory": inv}


HELP_FLAGS = ("--max-ai-credits", "--max-autopilot-continues", "--usage-output-file", "--output-format", "--log-dir", "--plugin-dir",
              "--add-dir", "--model", "--reasoning-effort", "--mode", "--no-ask-user", "--disable-builtin-mcps", "--secret-env-vars",
              "--allow-tool", "--deny-tool", "--deny-url", "--no-auto-update", "--disable-client-telemetry", "-p", "-C")


def _option_pattern(flag: str) -> re.Pattern:
    """A help line that introduces `flag` as an option, optionally after a one-letter alias (`-p, --prompt`). `--mode` does not match
    `--model`, and a flag named inside a sentence does not count."""
    alias = r"(?:-[A-Za-z],\s*)?" if flag.startswith("--") else ""
    return re.compile(r"\s*" + alias + re.escape(flag) + r"(?![\w-])")


def _help_context(lines: list[str], at: int, limit: int = 4) -> str:
    """The description lines under an option line, up to the next option, a blank line or `limit` lines."""
    out = []
    for ln in lines[at + 1:at + 1 + limit]:
        s = ln.strip()
        if not s or s.startswith("-"):
            break
        out.append(s)
    return " ".join(out)[:600]


def entry_module() -> dict:
    """The exact code that produced a record: receipts name it so a later reader can tie a result to one version of this file."""
    return {"path": "experiments/v3-poc/adopter_execution.py", "sha256": common.sha256_file(Path(__file__))}


def probe(*, arm: str, cli: Path, cli_pin: dict, input_dir: Path, expected_input_digest: str, snapshot: Path, expected_snapshot_digest: str,
          out: Path | None = None) -> dict:
    """Provider-free discovery for one arm. The CLI answers --version, --help, skill disable and list and instruction list under a
    deny-default profile with no network rule, launched only through the wrapper, which refuses any other command. No task, no
    credential, no network. A pin failure raises EntryRefusal; with `out`, a partial record is written first."""
    spec = RoleSpec(role="candidate", arm=arm, out=Path(out).parent if out else Path("."), cli=Path(cli), cli_pin=cli_pin, model="probe",
                    prompt="(probe: no task is ever sent)", input_dir=Path(input_dir), expected_input_digest=expected_input_digest,
                    snapshot=Path(snapshot), expected_snapshot_digest=expected_snapshot_digest)
    seq: list[str] = []
    rec: dict = {"schema": SCHEMA, "mode": "probe", "arm": arm, "entry_module": entry_module(), "started": d._iso(), "sequence": seq,
                 "network_rules": []}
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
            rec["profile"] = {"sha256": common.sha256_bytes(profile.encode()), "network_rules": rec["network_rules"]}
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
        hlp = _wrapped(wrapper, env, lay.repo, ["--help"], keep=1_000_000)  # the whole help text: a flag past the first screen still counts
        inst = _wrapped(wrapper, env, lay.repo, ["instruction", "list"])
        inst_json = _wrapped(wrapper, env, lay.repo, ["instruction", "list", "--json"])
        help_lines = hlp["stdout"].splitlines()
        at = {f: next((i for i, ln in enumerate(help_lines) if _option_pattern(f).match(ln)), None) for f in HELP_FLAGS}
        flag_lines = {f: (help_lines[i].strip()[:240] if i is not None else None) for f, i in at.items()}
        rec["cli"] = {**rec["identities"]["cli"], "version_output": ver["stdout"].strip()[:200],
                      "help_flags_found": [f for f in HELP_FLAGS if flag_lines[f]],
                      "help_flags_missing": [f for f in HELP_FLAGS if not flag_lines[f]],
                      "help_flag_lines": {f: ln for f, ln in flag_lines.items() if ln},
                      "help_flag_context": {f: c for f, i in at.items() if i is not None and (c := _help_context(help_lines, i))},
                      "help_bytes": len(hlp["stdout"].encode()), "help_sha256": hashlib.sha256(hlp["stdout"].encode()).hexdigest()}
        rec.update({"version_exit": ver["exit"], "help_exit": hlp["exit"], "skill_inventory": pin["skill_inventory"],
                    "builtin_skills_disabled": pin["builtin_skills_disabled"],
                    "instruction_list": {"exit": inst["exit"], "output": inst["stdout"][:3000]},
                    "instruction_list_json": {"exit": inst_json["exit"], "output": inst_json["stdout"][:3000]},
                    "env_keys": sorted(env), "wrapper_invocations": _wrapper_log(lay.op)})
        rec["no_task_no_credential_no_network"] = bool(
            not rec["network_rules"] and rec["wrapper_invocations"] and all(i.get("verdict") == "accepted" for i in rec["wrapper_invocations"])
            and not any(a in (i.get("argv") or []) for i in rec["wrapper_invocations"] for a in ("-p", "--prompt"))
            and not any(_CRED_KEY.search(k) for k in env))
        left = sweep_marker(lay.base, kill=True)
        rec["processes_left_by_probe"] = None if left is None else len(left)  # None: the process table could not be read, so nothing is claimed
        rec["finished"] = d._iso()
        if out:
            _write_json(Path(out), rec)
        return rec
    finally:
        lay.remove()


def prepare_input(*, src: Path, dest: Path, out: Path, npm: Path, expected_full: str = INPUT_DIGEST_FULL,
                  expected_source: str = INPUT_DIGEST_SOURCE) -> dict:
    """Copy the pinned input and run `npm ci` in a closed environment (no credential, public registry only). Both pinned digests are
    checked before anything is written, and the source digest is checked again after the install."""
    src, dest, npm = Path(src), Path(dest), Path(npm)
    if not src.is_dir():
        raise EntryRefusal("input-identity", f"source directory not found: {src}")
    full, source = _digest(src, ("node_modules",)), _digest(src, (".git", "skills", "node_modules"))
    if full != expected_full or source != expected_source:
        raise EntryRefusal("input-identity", f"source is not the pinned input: full {full[:12]} (want {expected_full[:12]}), "
                                             f"source-only {source[:12]} (want {expected_source[:12]})")
    home = dest.with_name(dest.name + ".npm-home")
    if dest.exists() or home.exists():
        raise EntryRefusal("destination", f"{dest.name} or {home.name} already exists; prepare only writes new directories")
    shutil.copytree(src, dest, symlinks=True)
    (home / "tmp").mkdir(parents=True)
    env = {"PATH": f"{Path(common.node_path()).parent}:/usr/bin:/bin", "HOME": str(home), "TMPDIR": str(home / "tmp"),
           "npm_config_cache": str(home / "cache"), "npm_config_audit": "false", "npm_config_fund": "false",
           "npm_config_update_notifier": "false", "CI": "1"}
    try:
        r = subprocess.run([str(npm), "ci"], env=env, cwd=str(dest), capture_output=True, text=True, errors="replace", timeout=900,
                           stdin=subprocess.DEVNULL)
        code, so, se = r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.SubprocessError) as e:
        code, so, se = None, "", type(e).__name__
    full_after = _digest(dest, ("node_modules",))
    source_after = _digest(dest, (".git", "skills", "node_modules"))
    unchanged = full_after == expected_full and source_after == expected_source
    rec = {"schema": SCHEMA, "mode": "prepare", "entry_module": entry_module(), "started_from": str(src), "dest": str(dest),
           "expected_full_digest": expected_full,
           "expected_source_digest": expected_source,
           "npm_ci": {"argv": ["npm", "ci"], "exit": code, "home": str(home), "env_keys": sorted(env),
                      "network": "public registry only; no credential in the environment", "stdout_tail": common.sanitize_text(so[-600:]),
                      "stderr_tail": common.sanitize_text(se[-600:])},
           "full_digest_after": full_after, "source_only_digest_after": source_after, "pinned_source_unchanged": unchanged,
           "node_modules_present": (dest / "node_modules").is_dir(),
           "no_provider_or_credential": not any(_CRED_KEY.search(k) for k in env), "finished": d._iso()}
    rec["usable"] = bool(code == 0 and unchanged and rec["node_modules_present"])
    _write_json(Path(out), rec)
    return rec


# ------------------------------------------------------------------------------------------------------------- readers, retention, integrity
_KEEP_STDOUT, _KEEP_STDERR = 64_000_000, 8_000_000


class _Reader(threading.Thread):
    """Reads one child pipe line by line, keeps the lines (up to a cap) and hands every line to the observers."""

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


def _config_paths(*maps: dict) -> list[str]:
    names = set(_CONFIG_FILES)
    for m in maps:
        names.update(p for p in m if p.startswith(_CONFIG_PREFIXES))
    return sorted(names)


def target_integrity(spec: RoleSpec, start: dict, end: dict, *, copy_verified: bool, input_after: str) -> dict:
    """What the role did to the target working copy, from two operator-side digests (start: the exact state the candidate began with;
    end: after exit and the process sweep). Instruction and settings files are listed on their own so an edit is visible at a glance.
    The pinned input directory is digested again afterwards: the role never had write access to it."""
    files = {}
    for rel in _config_paths(start, end):
        before, after = start.get(rel), end.get(rel)
        files[rel] = {"before": before, "after": after, "changed": before != after}
    return {"expected_input_digest": spec.expected_input_digest, "copy_verified_before_overlay": copy_verified,
            "start_digest": common.digest_of_digest(start), "end_digest": common.digest_of_digest(end), "delta": d.tree_delta(start, end),
            "config_files": files, "config_changed": sorted(r for r, v in files.items() if v["changed"]),
            "input_dir_digest_after": input_after, "input_dir_unchanged": input_after == spec.expected_input_digest,
            "node_modules": "node_modules is skipped by every digest here: a prepared input carries an npm ci install tree that is not hashed per run"}


def _retain_extra(dest: Path, lay: Layout, secrets: list[str], sums: dict) -> list[str]:
    """The CLI's own log files and session event files, redacted, beside the standard artifacts. The log directory is created even when empty."""
    notes: list[str] = []
    logs = dest / "cli-logs"
    logs.mkdir(parents=True, exist_ok=True)
    pairs = []
    try:
        pairs += [(f, logs / f.name, f"cli-logs/{f.name}") for f in sorted(lay.logs.iterdir()) if f.is_file() and not f.is_symlink()]
    except OSError as e:
        notes.append(f"cli-logs not read: {type(e).__name__}")
    try:
        for f in sorted((lay.chome / "session-state").glob("*/events.jsonl")):
            if f.is_file() and not f.is_symlink():
                pairs.append((f, dest / "cli-session-state" / f.parent.name / f.name, f"cli-session-state/{f.parent.name}/{f.name}"))
    except OSError as e:
        notes.append(f"session state not read: {type(e).__name__}")
    for src, out, label in pairs:
        try:
            data = px.redact_text(src.read_text(errors="replace"), secrets)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(data)
            sums[label] = common.sha256_bytes(data.encode())
        except OSError as e:
            notes.append(f"{label} not retained: {type(e).__name__}")
    return notes


def _stem(spec: RoleSpec) -> str:
    """Receipt stem. Real receipts are `candidate-A` and `judge`; offline controls carry a prefix and the test label."""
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


# ------------------------------------------------------------------------------------------------------------- operator-side reads of role-written trees
def _tree(root: Path, skip_dirs: tuple = ()) -> dict[str, str]:
    """`common.tree_digest` for a tree the role may have written to. Identical output for regular files and symlinks. A FIFO, socket or
    device is recorded by type and never opened (opening a FIFO for reading blocks forever, and the candidate is allowed mkfifo), and
    an unreadable file is recorded by error name."""
    out: dict[str, str] = {}
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        for dn in dirnames:
            p = Path(dirpath) / dn
            if p.is_symlink():
                out[p.relative_to(root).as_posix()] = "symlink:" + os.readlink(p)
        dirnames[:] = sorted(dn for dn in dirnames if dn not in skip_dirs and not (Path(dirpath) / dn).is_symlink())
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
    """Remove FIFOs, sockets and devices (and with `symlinks` also symlinks) under `root`, and return their relative paths. The operator
    owns every file the role created. This runs after the role's processes are gone and before any operator-side read, so a FIFO cannot
    block the entry and a symlink cannot make the operator read a file the role could not."""
    gone: list[str] = []
    for dirpath, _dirs, filenames in os.walk(root):
        for name in filenames + [dn for dn in _dirs if symlinks and (Path(dirpath) / dn).is_symlink()]:
            p = Path(dirpath) / name
            try:
                mode = p.lstat().st_mode
                if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode) or (stat.S_ISLNK(mode) and not symlinks)):
                    p.unlink()
                    gone.append(p.relative_to(root).as_posix())
            except OSError:
                pass
    return sorted(gone)


# ------------------------------------------------------------------------------------------------------------- the supervised role run
LIMITATIONS = (
    "Native credits are a soft target. The entry stops new work when it observes the target, but requests already in flight can add an "
    "unknown amount, and local termination cannot bound charges the provider has already incurred.",
    "Live credit observation depends on what the host writes to stdout, its log directory and its session state while it runs. If it "
    "writes none, the stop relies on the CLI's own --max-ai-credits flag, the 100 request cap and the 1800 second stop.",
    "usage.json is written by the CLI inside the sandbox. It is evidence, not trusted accounting.",
    "A descendant that detaches, is never seen by the process table sampler and never names the run directory can escape the sweep.",
    "Hosted preparation and reviewer cost is not measured here and is recorded as null, not zero.",
    "node_modules is not digested per run, and retention copies it.",
    "A served model that differs from the requested model is flagged in the receipt. It does not stop the run.",
    "The receipt records observations. It does not grade, verify or score the candidate's work.",
)


class _RoleRun:
    """One role, from the gates to the receipt. A failure before the claim is an `EntryRefusal`: nothing started, no credential was
    consulted and no claim exists. After the claim every failure becomes a receipt: the process tree is ended, the artifacts are retained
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
        self.swept, self.group_gone, self.remaining, self.pipes_drained, self.passes = 0, True, 0, True, 0

    def _close_gate(self) -> None:
        if self.metered is not None:
            self.metered.close_gate()

    # --- gates (before the claim)
    def _validate(self) -> None:
        s = self.spec
        if s.role not in ("candidate", "judge"):
            raise EntryRefusal("spec", f"unknown role {s.role!r}")
        if s.mode not in ("real", "offline-control"):
            raise EntryRefusal("spec", f"unknown mode {s.mode!r}")
        if s.role == "candidate" and (s.arm not in ("A", "B") or not (s.input_dir and s.snapshot and s.expected_input_digest and s.expected_snapshot_digest)):
            raise EntryRefusal("spec", "a candidate needs arm A or B, its input and snapshot directories and their expected digests")
        if s.role == "judge" and (s.arm is not None or not s.bundle):
            raise EntryRefusal("spec", "the judge has no arm and needs a bundle directory")
        if not isinstance(s.model, str) or not s.model.strip() or s.model.strip().lower() == "auto":
            raise EntryRefusal("spec", "a model must be named; auto is not a model")
        if s.mode == "real":
            want = {"max_forwarded": MAX_FORWARDED, "wall_clock_s": WALL_CLOCK_S, "soft_target": SOFT_TARGETS[s.role],
                    "combined_target": SOFT_TARGETS["combined"], "soft_grace_s": SOFT_GRACE_S, "term_grace_s": TERM_GRACE_S}
            bad = [f"{k}={getattr(s, k)!r} (fixed at {v!r})" for k, v in want.items() if getattr(s, k) != v]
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
            bundle = Path(spec.bundle)
            if not bundle.is_dir():
                raise EntryRefusal("bundle", f"judge bundle directory not found: {bundle}")
            self.bundle_digest = _digest(bundle)
            self.identities["bundle"] = {"path": str(bundle), "digest": self.bundle_digest}
            self.seq.append("identity")
            return
        self.plan, ids = _stage_candidate(spec, lay, self.seq)
        self.identities.update(ids)
        self.copy_verified = True
        after_overlay = _tree(lay.repo, ("node_modules",))
        sb = lay.op / "probe.sb"
        sb.write_text(build_profile(spec, lay, None, self.plan))
        wrapper = write_probe_wrapper(lay.op, Path(spec.cli).resolve(), sb)
        self.pin = _prelaunch_pin(spec, lay, wrapper, _discovery_env(spec, lay, self.eff))
        self.start_map = _tree(lay.repo, ("node_modules",))  # the exact state the candidate starts from
        self.pin_delta = d.tree_delta(after_overlay, self.start_map)
        self.seq.append("profile-pin")

    def _claim(self) -> None:
        spec = self.spec
        if self.intr.signum is not None:
            raise EntryRefusal("interrupted", "an operator interrupt arrived before the claim: nothing was started")
        claims = Path(spec.out) / "claims"
        claims.mkdir(parents=True, exist_ok=True)
        pre = "" if spec.mode == "real" else "offline-control-"
        path = claims / f"{pre}{spec.role}-{spec.arm or 'judge'}.claim"
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            raise EntryRefusal("claim", f"{path.name} already exists: one launch per role, no retry") from None
        self.claimed = True
        self.claimed_epoch, self.claim_mono, self.claimed_at = time.time(), time.monotonic(), d._iso()
        self.deadline_epoch = self.claimed_epoch + spec.wall_clock_s  # the wall-clock stop is anchored here, not at the spawn
        self.deadline_mono = self.claim_mono + spec.wall_clock_s
        with os.fdopen(fd, "w") as f:
            json.dump({"role": spec.role, "arm": spec.arm, "mode": spec.mode, "claimed_at": self.claimed_at, "claimed_epoch": self.claimed_epoch,
                       "pid": os.getpid()}, f)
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
            self.not_started = "offline-control mode refuses a real credential source or upstream; nothing was started"
            return
        if self._expired():
            self.not_started = f"the {spec.wall_clock_s:g} second deadline, anchored at the claim, passed before the role could start"
            return
        self.dummy = px.new_dummy_pat()
        ca_dir = lay.op / "ca"
        ca_dir.mkdir(exist_ok=True)
        shutil.copy2(px.mint_ca(ca_dir), lay.trust / "ca.pem")  # only the public certificate crosses into the role's reach
        self.tokens = px.TokenMap(source, self.dummy)
        self.metered = MeteredUpstream(upstream, spec.max_forwarded, on_cap=lambda: self.stop.request("request_cap"))
        declared = d.declared_subagent_models(Path(spec.snapshot)) if candidate else []
        self.policy = px.ModelPolicy(spec.model, declared)

        def on_violation(entry: dict) -> None:
            if entry.get("ceiling_reached"):
                self.stop.request("request_cap")
            elif entry.get("model_identity_violation"):
                self.stop.request("model_violation")
        self.proxy = px.InjectingProxy(ca_dir, self.tokens, self.metered, px.HOST_PATTERNS, model_policy=self.policy, on_violation=on_violation,
                                       max_model_requests=spec.max_forwarded)
        self.proxy.start()
        self.seq.append("proxy")
        self.launch = build_launch(spec, lay, self.proxy.port, self.dummy, self.eff)
        self.profile = build_profile(spec, lay, self.proxy.port, self.plan)
        sb = lay.op / "worker.sb"
        sb.write_text(self.profile)
        self.credit = CreditObserver(self.eff, on_target=lambda _credits: self.stop.request("soft_target"))
        if self.intr.signum is not None:
            self.stop.request("operator_interrupt")
            self.not_started = "an operator interrupt arrived before the process was started"
            return
        if self._expired():
            self.not_started = f"the {spec.wall_clock_s:g} second deadline, anchored at the claim, passed before the role could start"
            return
        self.proc = subprocess.Popen([isolation.SANDBOX_EXEC, "-f", str(sb), *self.launch["argv"]], env=self.launch["env"], cwd=str(lay.repo),
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                                     start_new_session=True)
        self.spawned_epoch = time.time()
        self.seq.append("spawn")
        sinks = [self.credit.feed_line, self.dispatch.feed_line] + ([self.watch.feed] if self.watch else [])
        self.out_reader = _Reader(self.proc.stdout, sinks, _KEEP_STDOUT)
        self.err_reader = _Reader(self.proc.stderr, [], _KEEP_STDERR)
        self.tracker = ProcessTracker(self.proc.pid)
        self.poller = CreditPoller(self.credit, lay)
        for t in (self.out_reader, self.err_reader, self.tracker, self.poller):
            t.start()
        self.sent = _supervise(self.proc, self.stop, self.intr, self.tracker, deadline=self.deadline_mono, soft_grace_s=spec.soft_grace_s,
                               term_grace_s=spec.term_grace_s)
        self.ended_epoch = time.time()

    def _reap(self) -> None:
        """Always runs after the claim. Ends every surviving process of the run, reads the final usage, drains the pipes and closes the proxy last."""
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
            pgid = self.proc.pid
            res = settle_cleanup(pgid, self.tracker, lay.base)
            gone, swept, passes = res["group_gone"], res["swept"], res["passes"]
            readers = [r for r in (self.out_reader, self.err_reader) if r is not None]
            for r in readers:
                r.join(10)
            if any(r.is_alive() for r in readers):  # something still holds an output pipe: end it, then wait once more
                _killpg(pgid, signal.SIGKILL)
                sweep_marker(lay.base, kill=True)
                if self.tracker is not None:
                    self.tracker.kill_survivors()
                for r in readers:
                    r.join(5)
            self.pipes_drained = not any(r.is_alive() for r in readers)
            with contextlib.suppress(Exception):
                self.proc.wait(timeout=5)
        for sub in (lay.out, lay.logs, lay.chome / "session-state"):
            with contextlib.suppress(OSError):
                _neutralize_special(sub, symlinks=True)  # nothing the role wrote there may be a FIFO or a link the operator would follow
        if self.credit is not None:
            self.credit.on_target = None  # a target first seen after exit is recorded, but it can no longer stop anything
            if self.poller is not None:
                self.poller.poll_once(live=False)
        left, tracked = sweep_marker(lay.base, kill=False), (self.tracker.alive() if self.tracker is not None else [])
        self.remaining = None if left is None or tracked is None else len(left) + len(tracked)  # None: the final check could not read the process table
        self.group_gone, self.swept, self.passes = gone, swept, passes
        if self.proxy is not None:
            with contextlib.suppress(Exception):
                self.proxy.close()

    def _run_claimed(self) -> dict:
        try:
            try:
                if self.spec.role == "candidate":  # built before anything can fail, so the receipt can always report on it
                    self.watch = cp.ProfileWatch(Path(self.spec.snapshot), on_violation=None,
                                                 allowed=cp.B_ALLOWED if self.spec.arm == "B" else None)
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
        return sorted({s for s in found if isinstance(s, str) and len(s) >= 4}, key=len, reverse=True)

    def _integrity(self) -> dict:
        spec, lay = self.spec, self.lay
        try:
            if spec.role == "judge":
                after = _digest(spec.bundle)
                return {"applicable": False, "reason": "the judge has no target working copy; its bundle is read-only",
                        "bundle_digest_before": self.bundle_digest, "bundle_digest_after": after, "bundle_unchanged": after == self.bundle_digest,
                        "special_files_removed_before_retention": _neutralize_special(lay.repo)}
            end_map = _tree(lay.repo, ("node_modules",))
            ti = target_integrity(spec, self.start_map, end_map, copy_verified=self.copy_verified,
                                  input_after=_digest(spec.input_dir, ("node_modules",)))
            ti["discovery_delta"] = self.pin_delta
            ti["special_files_removed_before_retention"] = _neutralize_special(lay.repo)
            return ti
        except Exception as e:  # noqa: BLE001
            return {"error": f"integrity check failed: {type(e).__name__}"}

    def _model_identity(self, usage: dict) -> tuple[dict, str]:
        if self.proxy is None:
            return {"model_requests": 0, "note": "the proxy never started"}, "invalid: no model request reached the proxy"
        mi = self.proxy.model_identity()
        raw = usage.get("raw") if isinstance(usage, dict) else None
        metrics = d._model_metrics_keys(raw) if raw is not None else []
        mi["usage_model_metrics_keys"] = metrics
        mi["usage_models_outside_allowed_set"] = sorted(m for m in metrics if not self.policy.permits(m))
        if mi["usage_models_outside_allowed_set"]:
            mi["fallback_or_auto_observed"] = True
        n = mi.get("model_requests", 0)
        mi["approved_model_not_among_requests"] = not mi.get("approved_model_requested")
        mi["served_model_all_unobserved"] = bool(n and mi.get("served_model_unobserved") == n)
        if mi["served_model_all_unobserved"]:
            mi["fallback_or_auto_observed"] = True
        if mi.get("fallback_or_auto_observed"):
            return mi, "invalid: model identity: a refused, auto, outside-the-set or mismatching model was seen (see model_identity)"
        if mi["approved_model_not_among_requests"]:
            return mi, "invalid: no model request reached the proxy" if not n else "invalid: approved model not among the requests"
        return mi, VALID_MODEL_IDENTITY

    def _credits(self) -> dict:
        spec = self.spec
        credit = self.credit or CreditObserver(self.eff)
        final = credit.final()
        live = [o for o in credit.observations if o["live"]]
        if live:
            basis = (f"live observation of native credits from {', '.join(sorted({o['source'] for o in live}))} "
                     f"({len(live)} live reading(s)); a reading at or above the target stops new work")
        elif final["credits"] is not None:
            basis = ("no live observation of native credits was available while the role ran (the host wrote none to stdout, the usage file, "
                     f"the log directory or session state in time); the stop relied on the CLI's own --max-ai-credits {int(self.eff)} and the "
                     f"local request and time limits; the final usage was read after exit from {final['source']}")
        else:
            basis = ("no live observation of native credits was available while the role ran, and the final native usage is unknown (nothing "
                     f"readable); the stop relied on the CLI's own --max-ai-credits {int(self.eff)} and the local request and time limits")
        overrun = {"credits": None, "exceeded": None}
        if final["credits"] is not None:
            overrun = {"credits": round(final["credits"] - self.eff, 6), "exceeded": final["credits"] > self.eff}
        return {"target": spec.soft_target, "effective_target": self.eff, "target_kind": "combined" if self.eff < spec.soft_target else "role",
                "native_flag_passed": int(self.eff), "observations": list(credit.observations), "live_observations": len(live),
                "soft_stop_basis": basis, "soft_target_observed_at_s": credit.target_observed_at_s,
                "soft_target_observation": credit.target_observation, "final": final, "overrun": overrun,
                "limits_note": LIMITS_NOTE.format(fwd=spec.max_forwarded, wall=spec.wall_clock_s),
                "semantics": "Observed from totalNanoAiu where the host exposes it (1 credit = 1e9). This is a soft target, not a quota, a meter "
                             "or a guarantee."}

    def _forwarded(self) -> dict:
        m = self.metered
        ceiling = sum(1 for e in (self.proxy.log if self.proxy is not None else []) if isinstance(e, dict) and e.get("ceiling_reached"))
        refused = (m.refused_over_cap if m else 0) + ceiling
        return {"unit": "requests the proxy would send upstream, model and non-model, counted before sending", "cap": self.spec.max_forwarded,
                "forwarded": m.forwarded if m else 0, "refused_over_cap": refused, "gated_after_stop": m.gated if m else 0,
                "cap_reached": refused > 0,
                "note": "A request past the cap is refused locally, never sent, and stops the role. The operator identity check before the "
                        "claim-anchored run is not counted."}

    def _launch_record(self) -> dict:
        if not self.launch:
            return {"argv": None, "env_keys": None, "profile": None, "note": "no launch was built"}
        argv = [str(a) for a in self.launch["argv"]]
        if "-p" in argv:
            argv[argv.index("-p") + 1] = "<prompt>"
        argv = [a.replace(str(self.lay.base), "<run>") for a in argv]
        return {"argv": argv, "env_keys": sorted(self.launch["env"]),
                "profile": {"sha256": common.sha256_bytes(self.profile.encode()), "network_rules": network_rules(self.profile)}}

    def _finish(self) -> dict:
        spec, lay = self.spec, self.lay
        candidate, started = spec.role == "candidate", self.proc is not None
        secrets, stem = self._secrets(), _stem(spec)
        retain_root = Path(spec.retain) if spec.retain else Path(spec.out) / "retained"
        ti = self._integrity()
        lines = [ln.rstrip("\n") for ln in (self.out_reader.lines if self.out_reader else []) if ln.strip()]
        cc = d.completion_claim(lines)
        cc["cli_reported_success"] = cc.pop("success", None)
        cc["note"] = "The CLI's own completion claim, quoted as reported. It is not a verified result and nobody has graded it."
        rc = self.proc.returncode if started else None
        outcome = {"exit": rc if rc is not None and rc >= 0 else None, "signal": -rc if rc is not None and rc < 0 else None,
                   "stop_reason": self.stop.reason or ("natural_exit" if started else None), "not_started": not started,
                   "stop_requests": [{"reason": r, "at_s": round(t - self.claim_mono, 3)} for r, t in self.stop.requests], "completion_claim": cc}
        if self.not_started:
            outcome["reason"] = self.not_started
        if self.error:
            outcome["error"] = self.error
        try:
            usage = d.normalise_usage(lay.out / "usage.json")
        except Exception as e:  # noqa: BLE001
            usage = {"present": False, "error": f"usage not readable: {type(e).__name__}"}
        mi, validity = self._model_identity(usage)
        warnings = []
        if not self.cli_ident.get("is_pinned_native_binary"):
            warnings.append(f"The CLI is a stand-in, not the pinned native binary (sha256 {CLI_PIN['sha256'][:12]}): this receipt shows entry "
                            "wiring only and says nothing about the real CLI.")
        if spec.mode != "real":
            warnings.append("Offline control: a fake credential and an inert local upstream were used. This is not a real run and no provider was called.")
        warnings += ["Local termination cannot bound charges already incurred at the provider; requests in flight at a stop can add an unknown amount.",
                     "usage.json is written by the CLI inside the sandbox: evidence, not trusted accounting."]
        if self.remaining is None:
            warnings.append("Cleanup could not be verified: the process table was unreadable at the final check, so a surviving descendant cannot be "
                            "ruled out. The run directory is kept and nothing here claims a clean stop.")
        if candidate:
            watch = (self.watch.report(require_skills_event=False, static_skill_inventory_verified=bool(self.pin["skill_inventory"].get("verified")))
                     if self.watch is not None else {"unavailable": "the profile watch could not be created"})
            disc = {"observe_only": True, **watch, "prelaunch_skill_inventory": self.pin["skill_inventory"],
                    "prelaunch_builtin_skills_disabled": self.pin["builtin_skills_disabled"]}
            export_tree, patch_out = Path(spec.input_dir), retain_root / f"{stem}.patch"
            head = TARGET_PIN["commit"] if spec.mode == "real" else (spec.target_head or "(not recorded)")
        else:
            disc = {"observe_only": True, "applicable": False, "reason": "the judge role loads no plugin and no skills overlay"}
            export_tree, patch_out, head = lay.repo, None, "(judge: no target repository)"
        dest = retain_root / stem
        try:
            (lay.out / "stream.jsonl").write_text("\n".join(lines) + ("\n" if lines else ""))
            artifacts = d.retain_artifacts(dest, patch_out, repo=lay.repo, export_tree=export_tree, out_dir=lay.out,
                                           stderr="".join(self.err_reader.lines) if self.err_reader else "", proxy_log=list(self.proxy.log) if self.proxy else [],
                                           head=head, secrets_=secrets)
            notes = _retain_extra(dest, lay, secrets, artifacts["sha256"])
            if notes:
                artifacts["notes"] = notes
        except Exception as e:  # noqa: BLE001
            artifacts = {"dir": str(dest), "error": f"retention failed: {type(e).__name__}"}
        clean = self.remaining == 0 and self.group_gone and "error" not in artifacts
        t0, t1 = self.claimed_epoch, self.ended_epoch
        term = {"group_gone": self.group_gone, "tracked_processes": len(self.tracker.seen) if self.tracker else 0,
                "killed_by_tracker": self.tracker.killed if self.tracker else 0, "killed_by_sweep": self.swept,
                "remaining_after_cleanup": self.remaining, "process_table_unreadable": self.remaining is None,
                "process_table_read_failures": self.tracker.unreadable if self.tracker else 0, "cleanup_passes": self.passes,
                "output_pipes_drained": self.pipes_drained,
                "sigterm_after_s": None if self.sent["term"] is None else round(self.sent["term"] - self.claim_mono, 3),
                "sigkill_after_s": None if self.sent["kill"] is None else round(self.sent["kill"] - self.claim_mono, 3),
                "method": "SIGTERM to the process group, SIGKILL after the grace; after exit every tracked descendant and every process naming the "
                          "run directory is SIGKILLed",
                "layout_removed_after_receipt": clean}
        self.seq.append("receipt")
        rec = {"schema": SCHEMA, "mode": spec.mode, "role": spec.role, "arm": spec.arm, "entry_module": entry_module(),
               "request": {"sha256": hashlib.sha256(spec.prompt.encode()).hexdigest(), "bytes": len(spec.prompt.encode()),
                           "source": ("plan.md, the request paragraph, identical in A and B" if spec.prompt == load_request_or_none() else
                                      "the prompt supplied for this role")},
               "identities": {"cli": self.cli_ident, **self.identities,
                              **({"preregistration": {"sha256": spec.prereg_sha256}} if spec.prereg_sha256 else {})},
               "launch": self._launch_record(),
               "limits": limits_block(spec, effective_target=self.eff),
               "timing": {"claimed_at": self.claimed_at, "claimed_epoch": t0, "deadline_epoch": self.deadline_epoch,
                          "spawned_epoch": self.spawned_epoch, "ended_epoch": t1, "wall_clock_s_limit": spec.wall_clock_s,
                          "elapsed_s_from_claim": round(t1 - t0, 3),
                          "elapsed_s_from_spawn": round(t1 - self.spawned_epoch, 3) if self.spawned_epoch else None},
               "outcome": outcome, "forwarded_requests": self._forwarded(), "native_credits": self._credits(), "termination": term,
               "model_identity": mi, "run_validity": validity, "discovery": disc, "dispatch": self.dispatch.report(),
               "workflow_exposure_reading": WORKFLOW_READING, "target_integrity": ti, "usage": usage,
               "hosted_preparation_and_review_credits": None, "limitations": list(LIMITATIONS), "warnings": warnings, "sequence": list(self.seq)}
        rec = px.redact(json.loads(json.dumps(rec, default=str).replace(str(Path.home()), "~")), secrets)
        rec["artifacts"] = px.redact(json.loads(json.dumps(artifacts, default=str)), secrets)  # real paths: a reader opens these
        path = Path(spec.out) / f"{stem}.receipt.json"
        rec["receipt_file"] = str(path)
        text = json.dumps(rec, indent=2, default=str)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n")
        if clean:
            lay.remove()
        return json.loads(text)

    def execute(self) -> dict:
        spec = self.spec
        self._validate()
        self.eff = effective_target(spec.role, spec.spent_so_far, spec.combined_target)
        if self.eff <= 0:
            raise EntryRefusal("budget", f"no native-credit budget is left for this role: effective soft target {self.eff:g} (role "
                                         f"{spec.soft_target:g}, combined {spec.combined_target:g}, already spent {spec.spent_so_far:g})")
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
    """The actual entry for one native role (candidate arm or judge). `credentials` is a zero-argument callable returning (source,
    upstream); it is called exactly once, after every identity gate and after the claim. EntryRefusal before the claim; a receipt after."""
    with _Interrupts() as intr:
        return _RoleRun(spec, credentials, intr).execute()


# ------------------------------------------------------------------------------------------------------------- credentials and the command line
def real_credentials(login: str):
    """The credential factory for a real role. NOTHING happens here: `run_role` calls the returned function once, after every identity gate
    and after the claim. It looks the GitHub token up once, checks it belongs to `login`, and fails closed without echoing the token."""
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
    """The preregistration the coordinator wrote before any launch: arm order, and per role the model, reasoning effort and continuation
    count (and, for the judge, the sha256 of its prompt file). The limits and the request text are fixed in this module, never read here."""
    try:
        raw = Path(path).read_bytes()
        pre = json.loads(raw)
    except (OSError, ValueError) as e:
        raise EntryRefusal("prereg", f"the preregistration is not readable JSON: {type(e).__name__}") from None
    if not isinstance(pre, dict):
        raise EntryRefusal("prereg", "the preregistration must be a JSON object")
    order = pre.get("order")
    if not (isinstance(order, list) and sorted(order) == ["A", "B"]):
        raise EntryRefusal("prereg", "order must list each arm once, e.g. [\"A\", \"B\"]")
    for name in ("candidate", "judge"):
        block = pre.get(name)
        if not isinstance(block, dict):
            raise EntryRefusal("prereg", f"the {name} block is missing")
        model, effort, cont = block.get("model"), block.get("reasoning_effort"), block.get("max_autopilot_continues")
        if not isinstance(model, str) or not model.strip() or model.strip().lower() == "auto":
            raise EntryRefusal("prereg", f"{name}.model must name a model; auto is not a model")
        if not isinstance(effort, str) or not effort.strip():
            raise EntryRefusal("prereg", f"{name}.reasoning_effort must be set")
        if isinstance(cont, bool) or not isinstance(cont, int) or not 1 <= cont <= 100:
            raise EntryRefusal("prereg", f"{name}.max_autopilot_continues must be an integer from 1 to 100")
    jh = pre["judge"].get("prompt_sha256")
    if not (isinstance(jh, str) and _HEX64.fullmatch(jh.lower())):
        raise EntryRefusal("prereg", "judge.prompt_sha256 must be a 64-character hex sha256")
    return pre, hashlib.sha256(raw).hexdigest()


def _gate_order(out: Path, order: list, arm: str) -> None:
    claims = Path(out) / "claims"
    n = len(list(claims.glob("candidate-*.claim"))) if claims.is_dir() else 0
    if n >= 2:
        raise EntryRefusal("order", "both candidate arms were already launched; there is no third launch")
    if arm != order[n]:
        raise EntryRefusal("order", f"the preregistered order is {' then '.join(order)}: the next arm is {order[n]}, not {arm}")


def _gate_judge(out: Path, prompt_file: Path, want_sha: str) -> str:
    for arm in ("A", "B"):
        path = Path(out) / f"candidate-{arm}.receipt.json"
        try:
            rec = json.loads(path.read_text())
        except (OSError, ValueError):
            raise EntryRefusal("candidate", f"candidate {arm} has no readable receipt at {path}: the judge runs after both arms") from None
        if not isinstance(rec, dict) or rec.get("mode") != "real" or (rec.get("outcome") or {}).get("not_started"):
            raise EntryRefusal("candidate", f"candidate {arm}'s receipt is not a started real run")
    try:
        raw = Path(prompt_file).read_bytes()
    except OSError as e:
        raise EntryRefusal("prompt", f"the judge prompt file is not readable: {type(e).__name__}") from None
    if hashlib.sha256(raw).hexdigest() != want_sha.lower():
        raise EntryRefusal("prompt", "the judge prompt file does not match the preregistered sha256")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise EntryRefusal("prompt", "the judge prompt file is not UTF-8 text") from None


def _gate_spend(out: Path, role: str, given: float | None) -> float:
    if given is not None and not (math.isfinite(given) and given >= 0):
        raise EntryRefusal("spend", "--spent-so-far must be a finite number of native credits, zero or more")
    known, unknown = prior_spend(Path(out))
    if unknown and given is None:
        raise EntryRefusal("spend", f"native spend is unknown for {', '.join(unknown)}: pass --spent-so-far with the credits already used")
    if given is not None and given < known:
        raise EntryRefusal("spend", f"--spent-so-far {given:g} is below the {known:g} credits the receipts already record")
    spent = max(known, given or 0.0)
    if effective_target(role, spent, SOFT_TARGETS["combined"]) <= 0:
        raise EntryRefusal("spend", f"no native-credit budget is left for the {role} ({spent:g} of {SOFT_TARGETS['combined']:g} combined already used)")
    return spent


def _real_spec(role: str, args, pre: dict, prereg_sha: str, spent: float, prompt: str | None) -> RoleSpec:
    block = pre[role]
    common_kw = dict(role=role, out=Path(args.out), cli=Path(args.cli or DEFAULT_PATHS["cli"]), cli_pin=d.PIN_CLI, model=block["model"].strip(),
                     reasoning_effort=block["reasoning_effort"].strip(), max_continues=block["max_autopilot_continues"], max_forwarded=MAX_FORWARDED,
                     wall_clock_s=WALL_CLOCK_S, soft_target=SOFT_TARGETS[role], combined_target=SOFT_TARGETS["combined"], soft_grace_s=SOFT_GRACE_S,
                     term_grace_s=TERM_GRACE_S, spent_so_far=spent, mode="real", retain=Path(args.retain) if args.retain else None,
                     expected_login=args.expected_login, prereg_sha256=prereg_sha)
    if role == "judge":
        return RoleSpec(prompt=prompt, bundle=Path(args.bundle), **common_kw)
    key = "frozen_a" if args.arm == "A" else "frozen_b"
    return RoleSpec(arm=args.arm, prompt=load_request(), input_dir=Path(args.input or DEFAULT_PATHS["common_input"]),
                    expected_input_digest=INPUT_DIGEST_FULL, snapshot=Path(args.snapshot or DEFAULT_PATHS[key]),
                    expected_snapshot_digest=FROZEN_PLUGIN_DIGESTS[args.arm], **common_kw)


def _emit(obj: dict) -> None:
    print(json.dumps(obj, indent=2, default=str))


def _cmd_role(args) -> int:
    """`candidate` and `judge`: every gate, in order, then the supervised run. No directory is created before the gates pass."""
    role = args.cmd
    if args.i_have_owner_approval != APPROVAL_REF:
        raise EntryRefusal("approval", f"pass --i-have-owner-approval {APPROVAL_REF}")
    if not args.expected_login or not d.LOGIN_RE.fullmatch(args.expected_login):
        raise EntryRefusal("login", "--expected-login must be the GitHub login the operator's gh session belongs to")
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
    _emit({"status": "not-started" if outcome.get("not_started") else "ran", "role": role, "arm": args.arm if role == "candidate" else None,
           "stop_reason": outcome.get("stop_reason"), "reason": outcome.get("reason"), "run_validity": rec.get("run_validity"),
           "cleanup_verified": bool((rec.get("termination") or {}).get("group_gone")) and (rec.get("termination") or {}).get("remaining_after_cleanup") == 0,
           "receipt_file": rec.get("receipt_file"),
           "note": "A receipt records what happened. It is not a grade, and the end-to-end comparison is not complete."})
    return 3 if outcome.get("not_started") else 0


def _cmd_probe(args) -> int:
    key = "frozen_a" if args.arm == "A" else "frozen_b"
    rec = probe(arm=args.arm, cli=Path(args.cli or DEFAULT_PATHS["cli"]), cli_pin=d.PIN_CLI,
                input_dir=Path(args.input or DEFAULT_PATHS["common_input"]), expected_input_digest=INPUT_DIGEST_FULL,
                snapshot=Path(args.snapshot or DEFAULT_PATHS[key]), expected_snapshot_digest=FROZEN_PLUGIN_DIGESTS[args.arm], out=Path(args.out))
    _emit({"status": "probed", "arm": args.arm, "record": str(args.out), "version_exit": rec.get("version_exit"), "help_exit": rec.get("help_exit"),
           "no_task_no_credential_no_network": rec.get("no_task_no_credential_no_network")})
    return 0


def _cmd_prepare(args) -> int:
    npm = Path(args.npm) if args.npm else Path(common.node_path()).parent / "npm"
    out = Path(args.out) if args.out else Path(args.dest).parent / (Path(args.dest).name + ".prepare.json")
    rec = prepare_input(src=Path(args.src or DEFAULT_PATHS["common_input"]), dest=Path(args.dest), out=out, npm=npm)
    _emit({"status": "usable" if rec.get("usable") else "not-usable", "dest": str(args.dest), "record": str(out)})
    return 0 if rec.get("usable") else 3


def build_parser() -> argparse.ArgumentParser:
    """The command line carries no option for a limit, a digest, a model or a mode: those are constants here or come from the preregistration."""
    p = argparse.ArgumentParser(prog="adopter_execution.py", description="Native adopter entry: one candidate arm or the judge, under the fixed "
                                "hard limits and soft native-credit targets. Nothing here is a grade or a claim about the comparison.")
    sub = p.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("prepare", help="copy the pinned common input and run npm ci in a closed environment (public registry, no credential)")
    pp.add_argument("--src", help="the pinned common input (default: the recovered location)")
    pp.add_argument("--dest", required=True, help="a new directory for the prepared copy")
    pp.add_argument("--npm", help="npm to use (default: the one beside the pinned node)")
    pp.add_argument("--out", help="record file to write (default: <dest>.prepare.json)")
    pr = sub.add_parser("probe", help="provider-free discovery under a deny-default profile: no task, no credential, no network")
    pr.add_argument("--arm", required=True, choices=("A", "B"))
    pr.add_argument("--out", required=True, help="record file to write")
    pr.add_argument("--cli")
    pr.add_argument("--input")
    pr.add_argument("--snapshot")
    for name, help_ in (("candidate", "run one candidate arm"), ("judge", "run the one read-only independent judge")):
        sp = sub.add_parser(name, help=help_)
        if name == "candidate":
            sp.add_argument("--arm", required=True, choices=("A", "B"))
            sp.add_argument("--input", help="the prepared input copy (from `prepare`); default is the unprepared common input")
            sp.add_argument("--snapshot")
        else:
            sp.add_argument("--bundle", required=True, help="the read-only directory the judge reads")
            sp.add_argument("--prompt-file", required=True, help="the preregistered judge prompt")
        sp.add_argument("--prereg", required=True, help="the preregistration JSON")
        sp.add_argument("--out", required=True, help="the directory for claims and receipts")
        sp.add_argument("--retain", help="the directory for retained artifacts (default: <out>/retained)")
        sp.add_argument("--i-have-owner-approval", help="the exact approval reference")
        sp.add_argument("--expected-login", help="the GitHub login the operator's gh session belongs to")
        sp.add_argument("--cli")
        sp.add_argument("--spent-so-far", type=float, help="native credits already used, when a receipt cannot say")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "prepare":
            return _cmd_prepare(args)
        if args.cmd == "probe":
            return _cmd_probe(args)
        return _cmd_role(args)
    except EntryRefusal as e:
        _emit({"status": "refused", "gate": e.gate, "detail": e.detail})
        return 2


if __name__ == "__main__":
    sys.exit(main())
