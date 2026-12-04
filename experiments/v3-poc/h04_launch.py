"""H04 launch wrapper: pure functions that return an arm's argv, environment and sandbox profile text. They start nothing.

This module holds no credential code and no network code. It reuses the driver's own two builders (`build_launch`,
`worker_profile_for`) and never edits them. `capture_h02` is the unmodified H02 launch, for the goldens and for the H02 preservation
check. A golden is written once and never regenerated from changed code (`write_golden` refuses to overwrite).

`build_h04_launch` is the H04 launch: the H02 launcher's output plus the H04 request, the new allow entries and the new sandbox
permits (`validation_permits`), and nothing else. `compare_to_golden` and `compare_arms` are the two comparisons that prove it."""
from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import c3_profile  # noqa: E402
import common  # noqa: E402
import h04_norm as hn  # noqa: E402
import isolation  # noqa: E402
import seatbelt  # noqa: E402

ARMS = ("A", "B")
GOLDEN_DIR = HERE / "h04_golden"
GOLDEN_FILES = tuple(f"{arm.lower()}.{ext}" for arm in ARMS for ext in ("json", "sb"))
GOLDEN_LABEL = "offline golden of the unmodified H02 launch after G1 to G5; not a model result"
# The one H04 request. It is the candidate-safe packet byte for byte plus a fixed operator appendix. Both arms read this file.
H04_REQUEST = HERE / "c3_prompts" / "h04-interrupted-handoff.md"
H04_REQUEST_SHA256 = "74639b6de61a7ec8c23dc377cf7db3b1adc8fb6cc46882021ea8a0f63596c6c6"
# The new CLI allow entries, inserted after the last allow entry. Git is allowed at the CLI layer already (`shell(git:*)`).
H04_ALLOW_ENTRIES = ("--allow-tool=shell(python3:*)",)
H02_VALUES_LABEL = "H02 value carried; decision (a) pending"
# The one interpreter directory PATH may gain after the golden entries. `/usr/bin/python3` is on the H02 PATH already, so none.
INTERPRETER_DIR = None
XCODE_SELECT_LINK = "/private/var/db/xcode_select_link"
DEFAULT_DEVELOPER_DIR = "/Library/Developer/CommandLineTools"
RUN_DIRS = ("home", "copilot-home", "logs", "out")
FIVE_VALUES = (("the request", "-p"), ("the model", "--model"), ("the effort pair", "--reasoning-effort"),
               ("the credit limit", "--max-ai-credits"), ("the autopilot continues", "--max-autopilot-continues"))


def request_text() -> str:
    """The H04 request text. It refuses a file whose sha256 is not the recorded one, as the driver pins the H02 request."""
    raw = Path(H04_REQUEST).read_bytes()
    if hashlib.sha256(raw).hexdigest() != H04_REQUEST_SHA256:
        raise ValueError("the H04 request differs from its recorded sha256")
    return raw.decode()


def arm_snapshot(arm: str) -> Path:
    """The arm's frozen plugin snapshot in the retained cache (read-only; this module never builds or edits one)."""
    if arm == "A":
        return d.A_CACHE_DEFAULT
    if arm == "B":
        return common.CACHE / f"jig-plugin-{d.B_EXPECTED_DIGEST[:12]}"
    raise ValueError(f"unknown arm {arm!r}")


def skill_disable(arm: str) -> list[str]:
    """The skills the run home disables. It lives outside argv, env and the profile, so it is compared apart, never normalized.
    A disables the built-in skills. B also disables every skill of its snapshot that profile B does not allow."""
    names = list(c3_profile.BUILTIN_SKILLS)
    if arm == "A":
        return names
    skills = arm_snapshot("B") / ".github" / "skills"
    have = sorted(p.name for p in skills.iterdir() if (p / "SKILL.md").is_file()) if skills.is_dir() else []
    return [*names, *sorted(set(have) - set(c3_profile.B_ALLOWED))]


def machine_context(*, base: Path, cli: Path, proxy_port: int, dummy_token: str) -> dict:
    """The machine-specific strings of one capture. It stays in memory and is never stored."""
    node, chrome = common.node_path() or "", common.chrome_path() or ""
    tmp = seatbelt.user_tmp()
    return {"run_base": str(base), "checkout_root": str(common.REPO_ROOT), "cli": str(cli), "node_bin": str(node),
            "node_bin_dir": str(Path(node).parent) if node else "", "node_read_roots": [str(p) for p in isolation.node_read_allow()],
            "chrome_bin": str(chrome), "chrome_app": seatbelt.chrome_app(chrome) if chrome else "", "user_tmp": list(tmp) if tmp else [],
            "proxy_port": int(proxy_port), "dummy_token": dummy_token, "home": str(Path.home())}


def capture_h02(arm: str, *, base: Path, proxy_port: int, dummy_token: str) -> dict:
    """The H02 launch of the UNMODIFIED driver for one arm: argv and env from `build_launch`, the sandbox profile text from
    `worker_profile_for`, with the approved values and the frozen H02 request. Pure: nothing starts."""
    base = Path(base)
    cli = Path(common.copilot_cli_path()).resolve()
    snapshot = arm_snapshot(arm)
    ws, ca_dir_public = base / "ws", base / "trust"
    launch = d.build_launch(cli=cli, base=base, ws=ws, snapshot=snapshot, ca_pem=ca_dir_public / "ca.pem", proxy_port=proxy_port,
                            prompt=d.FROZEN_PROMPT.read_text(), model=d.APPROVED["model"],
                            max_ai_credits=d.APPROVED["max_ai_credits"], max_continues=d.APPROVED["max_autopilot_continues"],
                            reasoning_effort=d.APPROVED["reasoning_effort"], dummy_token=dummy_token)
    profile = d.worker_profile_for(cli=cli, base=base, ws=ws, snapshot=snapshot, ca_dir_public=ca_dir_public, proxy_port=proxy_port)
    return {"arm": arm, "argv": launch["argv"], "env": launch["env"], "profile": profile, "skill_disable": skill_disable(arm),
            "context": machine_context(base=base, cli=cli, proxy_port=proxy_port, dummy_token=dummy_token)}


def load_golden(arm: str) -> dict:
    """The stored golden of one arm (normalized by G1 to G5). Refuses a profile file whose hash differs from the recorded one."""
    meta = json.loads((GOLDEN_DIR / f"{arm.lower()}.json").read_text())
    profile = (GOLDEN_DIR / meta["profile_file"]).read_text()
    if hashlib.sha256(profile.encode()).hexdigest() != meta["profile_sha256"]:
        raise ValueError(f"golden {arm}: the profile file differs from its recorded hash")
    return {"arm": meta["arm"], "argv": meta["argv"], "env": meta["env"], "profile": profile, "skill_disable": meta["skill_disable"]}


def write_golden(dest: Path) -> list[str]:
    """Capture both arms from the unmodified driver and write `a.json`, `a.sb`, `b.json` and `b.sb` under `dest`. Never overwrites: a
    golden is not regenerated from changed code. Nothing is written if any target exists."""
    dest = Path(dest)
    existing = [n for n in GOLDEN_FILES if (dest / n).exists()]
    if existing:
        raise FileExistsError(f"a golden is never regenerated; already present: {existing}")
    shots = {}
    for arm in ARMS:
        base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
        try:
            cap = capture_h02(arm, base=base, proxy_port=random.randint(20000, 60000), dummy_token=d.new_dummy_pat())
            shots[arm] = hn.normalize(cap, hn.H02_PRESERVATION)
        finally:
            shutil.rmtree(base, ignore_errors=True)
    dest.mkdir(parents=True, exist_ok=True)
    for arm, norm in shots.items():
        name = arm.lower()
        (dest / f"{name}.sb").write_text(norm["profile"])
        meta = {"arm": arm, "label": GOLDEN_LABEL, "classes": list(hn.H02_PRESERVATION), "argv": norm["argv"], "env": norm["env"],
                "skill_disable": norm["skill_disable"], "profile_file": f"{name}.sb",
                "profile_sha256": hashlib.sha256(norm["profile"].encode()).hexdigest()}
        (dest / f"{name}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return list(GOLDEN_FILES)


# ------------------------------------------------------------------ H5: the H04 launch
def developer_dir() -> str:
    """The Command Line Tools directory that the /usr/bin shims forward to: the xcode-select link, else the default."""
    try:
        return os.readlink(XCODE_SELECT_LINK)
    except OSError:
        return DEFAULT_DEVELOPER_DIR


def _metadata(paths) -> str:
    return seatbelt.ancestor_metadata(paths).rstrip("\n")


def python_permits(dev) -> list[str]:
    """Sandbox lines that let `/usr/bin/python3` start: the shim, its forward to the developer directory's stub, the framework
    interpreter behind it, the SDK settings file it reads at start, and `/dev/urandom`. Read and exec only; nothing is written."""
    dev = str(dev)
    q = seatbelt.q
    return [
        _metadata(["/usr/bin/python3", f"{dev}/usr/bin/python3", f"{dev}/usr/bin", f"{dev}/usr/lib", f"{dev}/SDKs",
                   f"{dev}/Library/Frameworks/Python3.framework", os.path.dirname(XCODE_SELECT_LINK)]),
        '(allow file-read* process-exec* (literal "/usr/bin/python3"))',
        f"(allow file-read* (literal {q(XCODE_SELECT_LINK)}))",
        f"(allow file-read* (literal {q(dev)}))",
        f"(allow file-read* process-exec* (literal {q(dev + '/usr/bin/python3')}))",
        f"(allow file-read* (subpath {q(dev + '/usr/lib')}))",
        f"(allow file-read* (literal {q(dev + '/SDKs')}))",
        f"(allow file-read-metadata (subpath {q(dev + '/SDKs')}))",
        f'(allow file-read* (regex #"^{seatbelt.rx(dev)}/SDKs/[^/]+/SDKSettings[.]plist$"))',
        f"(allow file-read* process-exec* (subpath {q(dev + '/Library/Frameworks/Python3.framework')}))",
        '(allow file-read* (literal "/dev/urandom"))',
    ]


def git_permits(dev) -> list[str]:
    """Sandbox lines that let `/usr/bin/git` start: the shim, the developer directory's binary, its system config and its helpers."""
    dev = str(dev)
    q = seatbelt.q
    return [
        _metadata(["/usr/bin/git", f"{dev}/usr/bin/git", f"{dev}/usr/share/git-core", f"{dev}/usr/libexec/git-core"]),
        '(allow file-read* process-exec* (literal "/usr/bin/git"))',
        f"(allow file-read* process-exec* (literal {q(dev + '/usr/bin/git')}))",
        f"(allow file-read* (subpath {q(dev + '/usr/share/git-core')}))",
        f"(allow file-read* process-exec* (subpath {q(dev + '/usr/libexec/git-core')}))",
    ]


def validation_permits(dev=None, *, git: bool = True) -> list[str]:
    """The new sandbox permits of the H04 launch, in two groups. Git is a separate group because it is decided on its own."""
    dev = dev or developer_dir()
    return python_permits(dev) + (git_permits(dev) if git else [])


def _with_allow(argv: list[str], entries) -> list[str]:
    last = max(i for i, a in enumerate(argv) if a.startswith("--allow-tool="))
    return [*argv[:last + 1], *entries, *argv[last + 1:]]


def build_h04_launch(arm: str, *, base: Path, proxy_port: int, dummy_token: str, developer=None, git: bool = True) -> dict:
    """The H04 launch of one arm, in the schema of `capture_h02`: the H02 launcher's argv and environment with the H04 request and
    the new allow entries, and the worker profile text with the new permits appended. It carries H02's values for the items that
    decision (a) leaves open (H02_VALUES_LABEL). Pure: nothing starts."""
    base = Path(base)
    cli = Path(common.copilot_cli_path()).resolve()
    snapshot = arm_snapshot(arm)
    ws, ca_dir_public = base / "ws", base / "trust"
    launch = d.build_launch(cli=cli, base=base, ws=ws, snapshot=snapshot, ca_pem=ca_dir_public / "ca.pem", proxy_port=proxy_port,
                            prompt=request_text(), model=d.APPROVED["model"],
                            max_ai_credits=d.APPROVED["max_ai_credits"], max_continues=d.APPROVED["max_autopilot_continues"],
                            reasoning_effort=d.APPROVED["reasoning_effort"], dummy_token=dummy_token)
    profile = d.worker_profile_for(cli=cli, base=base, ws=ws, snapshot=snapshot, ca_dir_public=ca_dir_public, proxy_port=proxy_port,
                                   extra_permits=tuple(validation_permits(developer, git=git)))
    return {"arm": arm, "argv": _with_allow(launch["argv"], H04_ALLOW_ENTRIES), "env": launch["env"], "profile": profile,
            "skill_disable": skill_disable(arm),
            "context": machine_context(base=base, cli=cli, proxy_port=proxy_port, dummy_token=dummy_token)}


def _value(argv: list[str], flag: str):
    i = argv.index(flag) if flag in argv else -1
    return argv[i + 1] if 0 <= i < len(argv) - 1 else None


def compare_to_golden(cap: dict, *, golden: dict | None = None, interpreter_dir=INTERPRETER_DIR, developer=None, git: bool = True) -> list[str]:
    """Where an H04 launch differs from what the H2a golden of its arm allows, as places only (never content). Empty means equal.
    After the golden normalization (G1 to G7, applied to the golden and to the capture in the same way) the argv is the golden argv
    plus exactly the new allow entries, the env is the golden env, and its PATH is the golden PATH or the golden PATH plus exactly
    the recorded interpreter directory appended after the golden entries, and the profile is the golden profile plus exactly the
    new permit lines. The request is the one raw difference and is checked apart. G7 hides the values of decision (a) here."""
    gold = hn.hide(golden or load_golden(cap["arm"]))
    norm = hn.normalize(cap, hn.H04_COMPARISON)
    want = {"arm": cap["arm"], "argv": _with_allow(gold["argv"], H04_ALLOW_ENTRIES), "env": dict(gold["env"]),
            "profile": gold["profile"] + "\n".join(validation_permits(developer, git=git)) + "\n",
            "skill_disable": gold["skill_disable"]}
    if interpreter_dir and norm["env"].get("PATH") == gold["env"]["PATH"] + ":" + str(interpreter_dir):
        want["env"]["PATH"] = norm["env"]["PATH"]
    found = hn.diff(want, norm)
    if _value(cap["argv"], "-p") != request_text():
        found.append("the request is not the H04 request")
    return found


def _scrub_snapshot(norm: dict, snapshot: Path) -> dict:
    forms: list[str] = []
    for p in (str(snapshot), os.path.realpath(str(snapshot))):
        for s in (p, seatbelt.rx(p)):
            if s not in forms:
                forms.append(s)
    forms.sort(key=lambda s: -len(s))

    def sub(text: str) -> str:
        for f in forms:
            text = text.replace(f, "<SNAPSHOT>")
        return text
    return {**norm, "argv": [sub(a) for a in norm["argv"]], "env": {k: sub(v) for k, v in norm["env"].items()},
            "profile": sub(norm["profile"])}


def compare_arms(a: dict, b: dict) -> list[str]:
    """Problems found when arm A is compared with arm B, as places only. Empty means the arms are equal where they must be.
    The request, the model, the effort pair, the credit limit and the autopilot continues must be byte-equal on the raw argv. After
    the cross-arm normalization (G1, G4, G5 only) the argv, environment and profile may differ only where they name the arm's
    own plugin snapshot. The run-home skill-disable list differs by design and is not compared here."""
    problems = [f"{label} differs between the arms" for label, flag in FIVE_VALUES if _value(a["argv"], flag) != _value(b["argv"], flag)]
    na = _scrub_snapshot(hn.normalize(a, hn.CROSS_ARM), arm_snapshot(a["arm"]))
    nb = _scrub_snapshot(hn.normalize(b, hn.CROSS_ARM), arm_snapshot(b["arm"]))
    problems += [f"outside the snapshot path: {place}" for place in hn.diff(na, nb) if place != "skill_disable"]
    return problems


def build_workspace(export_dir: Path, base: Path) -> dict:
    """The run directory of one arm, in the driver's layout: `ws/repo` is a copy of the export's `tree` (`.git` included), `ws/fixture`
    is empty, `ws/.tmp` is the temp dir, and the four run directories exist. The export's trusted metadata is never copied. It
    refuses an existing `ws/repo`."""
    export_dir, base = Path(export_dir), Path(base)
    if not (export_dir / "tree").is_dir():
        raise FileNotFoundError("the export has no tree directory")
    ws = base / "ws"
    if (ws / "repo").exists():
        raise FileExistsError("the run directory already holds a workspace")
    ws.mkdir(parents=True, exist_ok=True)
    shutil.copytree(export_dir / "tree", ws / "repo", symlinks=True)
    (ws / "fixture").mkdir(exist_ok=True)
    (ws / ".tmp").mkdir(exist_ok=True)
    for name in RUN_DIRS:
        (base / name).mkdir(exist_ok=True)
    return {"base": base, "ws": ws, "repo": ws / "repo", "fixture": ws / "fixture", "tmp": ws / ".tmp"}


def remove_workspace(base: Path) -> None:
    """Remove a run directory, read-only git objects included. A missing directory is fine."""
    base = Path(base)
    if base.exists():
        d._chmod_tree(base, writable=True)
        shutil.rmtree(base, ignore_errors=True)
