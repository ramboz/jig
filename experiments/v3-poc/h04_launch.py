"""H04 launch wrapper: pure functions that return an arm's argv, environment and sandbox profile text. They start nothing.

This module holds no credential code and no network code. It reuses the driver's own two builders (`build_launch`,
`worker_profile_for`) and never edits them. `capture_h02` is the unmodified H02 launch, for the goldens and for the H02 preservation
check. A golden is written once and never regenerated from changed code (`write_golden` refuses to overwrite)."""
from __future__ import annotations

import hashlib
import json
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
