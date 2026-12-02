"""Drop-one minimality proof for the deny-default Chrome profile (offline; spec 125-01a).

For each `(allow ...)` rule of the REAL profile (lib/cdp.mjs chromeSandboxProfile, rendered through node), remove
just that rule and try to start headless Chrome inside it (`--dump-dom about:blank`). A rule is NEEDED if Chrome
then fails to render. Rules that are not individually needed are listed as `redundant` (kept only because a
neighbouring rule or a macOS alias covers the same path, or for stability) so a reviewer can see exactly which
permits are load-bearing. Not part of the unit suite (about 60 Chrome starts); run:

    python3 experiments/v3-poc/isolation_minimality.py [--json OUT]
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import isolation  # noqa: E402

RENDER_JS = """
import { chromeSandboxProfile } from %s;
process.stdout.write(chromeSandboxProfile({ port: 18810, chrome: process.argv[1], userDataDir: process.argv[2] }));
"""


def render_profile(ud: Path) -> str:
    node, chrome = common.node_path(), common.chrome_path()
    js = RENDER_JS % json.dumps((HERE / "lib" / "cdp.mjs").as_uri())
    r = common.run([node, "--input-type=module", "-e", js, chrome, str(ud)], timeout=60)
    if r["exit"] != 0:
        raise RuntimeError(r["stderr"][-300:])
    return r["stdout"]


def rules_of(profile: str) -> list[tuple[int, str]]:
    """(line index, rule text) for every top-level `(allow ...)` form (single-line forms only)."""
    out = []
    for i, line in enumerate(profile.splitlines()):
        if line.startswith("(allow"):
            out.append((i, line))
    return out


def starts(profile_text: str, work: Path) -> bool:
    chrome = common.chrome_path()
    ud = work / "ud"
    shutil.rmtree(ud, ignore_errors=True)
    ud.mkdir()
    pf = work / "m.sb"
    pf.write_text(profile_text)
    r = common.run([isolation.SANDBOX_EXEC, "-f", str(pf), chrome, "--headless", "--no-sandbox", "--disable-gpu",
                    "--no-first-run", "--use-mock-keychain", "--password-store=basic", f"--user-data-dir={ud}",
                    "--dump-dom", "about:blank"], timeout=40)
    return r["exit"] == 0 and "<html" in r["stdout"]


def run() -> dict:
    work = Path(tempfile.mkdtemp(prefix="v3p-min-", dir="/tmp")).resolve()
    try:
        ud = work / "ud"
        ud.mkdir()
        profile = render_profile(ud)
        lines = profile.splitlines()
        full = starts(profile, work)
        res = {"label": "offline; Chrome profile drop-one minimality", "full_profile_starts_chrome": full, "rules": []}
        if not full:
            res["status"] = "fail"
            return res
        for idx, text in rules_of(profile):
            trial = "\n".join(l for i, l in enumerate(lines) if i != idx) + "\n"
            needed = not starts(trial, work)
            res["rules"].append({"rule": common.sanitize_text(re.sub(r"\s+", " ", text))[:200], "needed": needed})
        res["needed"] = sum(r["needed"] for r in res["rules"])
        res["redundant"] = [r["rule"] for r in res["rules"] if not r["needed"]]
        res["status"] = "pass"
        return res
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    rec = run()
    if "--json" in sys.argv:
        (Path(sys.argv[sys.argv.index("--json") + 1])).write_text(json.dumps(rec, indent=2) + "\n")
    print(json.dumps({k: v for k, v in rec.items() if k != "rules"}, indent=2))
    sys.exit(0 if rec["status"] == "pass" else 1)
