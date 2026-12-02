"""Q4: Chrome LaunchServices / host-escape probe under the grader (Chrome) Seatbelt profile. No operator side
effects: only an unregistered custom scheme is used, so no app could open even if the handoff were attempted.

    python3 experiments/v3-poc/q4_probe.py [--json OUT]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

LIMITATIONS = [
    "The Chrome profile allows launchservicesd/windowserver lookups for Chrome-bundle processes (Chrome cannot start without them), "
    "so the Seatbelt layer does NOT refuse a LaunchServices request; any refusal observed is Chrome policy (headless, no user gesture).",
    "Refusal for REGISTERED external-protocol handlers (mailto:, tel:, facetime:, x-apple.*) cannot be proven without risking an app "
    "opening for the operator, so it was not tried: disclosed limitation, profile not widened or narrowed.",
    "The grader drives Chrome over a DevTools pipe and the candidate page has no user gesture; a gesture-bearing handoff is unprobed.",
    "sandbox-exec is deprecated by Apple.",
]


def run_probe() -> dict:
    node, chrome = common.node_path(), common.chrome_path()
    r = common.run([node, str(HERE / "lib" / "q4_probe.mjs"), chrome, str(common.GRADER_PORT)], timeout=120)
    try:
        out = json.loads(r["stdout"].strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"label": "Q4 probe (offline)", "status": "blocked", "detail": f"probe produced no result: exit {r['exit']}"}
    scheme = "x-v3poc-q4-nohandler"
    attempts = []
    for a in out["attempts"]:
        urls = a["target_urls_after"]
        attempts.append({"name": a["name"], "target_created": a["created"],
                         "custom_scheme_target_appeared": any(u.startswith(scheme) for u in urls),
                         "extra_data_targets": max(0, sum(u.startswith("data:") for u in urls) - 1)})
    refused = all(not a["custom_scheme_target_appeared"] and a["extra_data_targets"] == 0 for a in attempts)
    return {"label": "Q4 Chrome external-handoff probe (offline; no operator side effects; unregistered scheme only)",
            "status": "ok", "chrome": out["chrome_version"], "attempts": attempts,
            "cannot_discriminate": "an absent effect is consistent with both 'handoff refused' and 'no handler registered for this scheme'; registered handlers / gesture handoff are unproven",
            "observed": "no navigation to the custom scheme, no popup target, page stayed on its data: URL" if refused else "UNEXPECTED handoff/popup effect",
            "no_effect_observed_unregistered_scheme": refused,
            "new_non_chrome_processes": [_p.replace(str(Path.home()), "~") for _p in out["new_processes_not_chrome"]],
            "new_process_note": "system daemons (e.g. mdworker_shared, spawned by launchd) may appear; not Chrome children",
            "unprovable_without_side_effects": LIMITATIONS}


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    rec = run_probe()
    if "--json" in argv:
        common.write_json(Path(argv[argv.index("--json") + 1]), rec)
    print(json.dumps({k: rec.get(k) for k in ("status", "no_effect_observed_unregistered_scheme")}))
    return 0 if rec["status"] == "ok" and rec.get("no_effect_observed_unregistered_scheme") else 1


if __name__ == "__main__":
    sys.exit(main())
