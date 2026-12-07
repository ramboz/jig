#!/usr/bin/env python3
"""Summarize and cross-check the offline-control receipts of the adopter entry.

Read-only: no network, no credential, no provider call. Output goes to stdout. It reports what the receipts say and runs a few
mechanical checks over them. It does not grade anything and it is not a gate.

    python3 -B summarize_offline_receipts.py receipts <receipts-dir>   > offline-control-summary.json
    python3 -B summarize_offline_receipts.py hashes   <directory>      > <index>.json
"""
import collections
import hashlib
import json
import sys
from pathlib import Path

NEEDLE = "FAKE-credential-adopter-test-" + "0" * 12  # the one fake credential every offline control used
BANNED = {"success", "succeeded", "passed", "pass", "grade", "grader", "score", "solved", "correct", "verdict"}  # same set as the tests
BLIND = "UnverifiedCleanupTests."  # the control that makes `ps` unreadable on purpose, so its cleanup is expected to be unverified
CONFIG_EDIT = "ClosedRoleTests.test_target_integrity_observes_config_edits_and_keeps_the_pinned_input"  # edits config on purpose
REPO = Path(__file__).resolve().parents[6]
MODULE = REPO / "experiments" / "v3-poc" / "adopter_execution.py"
CAP_CONTROLS = {
    "RequestCapTests.test_exactly_100_requests_do_not_stop_the_run": (100, 0, "natural_exit"),
    "RequestCapTests.test_the_101st_model_request_is_refused_and_the_run_is_stopped": (100, 1, "request_cap"),
    "RequestCapTests.test_the_101st_non_model_request_is_refused_and_the_run_is_stopped": (100, 1, "request_cap"),
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def key_names(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from key_names(v)
    elif isinstance(o, list):
        for v in o:
            yield from key_names(v)


def at(o, *path):
    for p in path:
        if not isinstance(o, dict) or p not in o:
            return None
        o = o[p]
    return o


def row(path: Path) -> dict:
    raw = path.read_bytes()
    r = json.loads(raw)
    term = r.get("termination") or {}
    nc = r.get("native_credits") or {}
    return {
        "id": path.stem, "bytes": len(raw), "sha256": sha(raw), "role": r.get("role"), "arm": r.get("arm"), "mode": r.get("mode"),
        "entry_module_sha256": at(r, "entry_module", "sha256"),
        "stop_reason": at(r, "outcome", "stop_reason"), "exit": at(r, "outcome", "exit"), "signal": at(r, "outcome", "signal"),
        "not_started": at(r, "outcome", "not_started"),
        "forwarded": at(r, "forwarded_requests", "forwarded"), "refused_over_cap": at(r, "forwarded_requests", "refused_over_cap"),
        "gated_after_stop": at(r, "forwarded_requests", "gated_after_stop"), "model_requests": at(r, "model_identity", "model_requests"),
        "hard_max_forwarded_requests": at(r, "limits", "hard", "max_forwarded_requests"),
        "hard_wall_clock_s": at(r, "limits", "hard", "wall_clock_s"), "elapsed_s_from_claim": at(r, "timing", "elapsed_s_from_claim"),
        "soft_effective_target_credits": at(r, "limits", "soft", "effective_target_native_credits"),
        "live_credit_observations": nc.get("live_observations"), "soft_target_observed_at_s": nc.get("soft_target_observed_at_s"),
        "final_credits": at(nc, "final", "credits"), "final_credits_source": at(nc, "final", "source"), "overrun_exceeded": at(nc, "overrun", "exceeded"),
        "group_gone": term.get("group_gone"), "remaining_after_cleanup": term.get("remaining_after_cleanup"),
        "cleanup_passes": term.get("cleanup_passes"), "process_table_unreadable": term.get("process_table_unreadable"),
        "killed_by_tracker": term.get("killed_by_tracker"), "killed_by_sweep": term.get("killed_by_sweep"),
        "run_validity": (r.get("run_validity") or "")[:60],
        "config_changed": at(r, "target_integrity", "config_changed"), "input_dir_unchanged": at(r, "target_integrity", "input_dir_unchanged"),
        "discovery_violations": len(at(r, "discovery", "violations") or []), "dispatch_status": (at(r, "dispatch", "status") or "")[:70],
        "hosted_cost_key_present_and_null": "hosted_preparation_and_review_credits" in r and r["hosted_preparation_and_review_credits"] is None,
        "fake_credential_in_text": NEEDLE in raw.decode(errors="replace"), "banned_keys": sorted({k.lower() for k in key_names(r)} & BANNED),
        "schema": r.get("schema"),
    }


def check(name: str, ok: bool, detail=None) -> dict:
    return {"check": name, "ok": bool(ok), **({"detail": detail} if detail is not None else {})}


def receipts(directory: Path) -> dict:
    rows = [row(p) for p in sorted(directory.glob("*.json"))]
    by_id = {r["id"]: r for r in rows}
    started = [r for r in rows if not r["not_started"]]
    modules = sorted({r["entry_module_sha256"] for r in rows if r["entry_module_sha256"]})
    current = sha(MODULE.read_bytes()) if MODULE.exists() else None
    unclean = [r["id"] for r in started if not (r["group_gone"] is True and r["remaining_after_cleanup"] == 0 and r["process_table_unreadable"] is False
                                              and (r["cleanup_passes"] or 0) >= 2)]
    cap = {i: {"want": list(w), "got": [by_id[i]["forwarded"], by_id[i]["refused_over_cap"], by_id[i]["stop_reason"]]} if i in by_id else None
           for i, w in CAP_CONTROLS.items()}
    checks = [
        check("every receipt is adopter-entry/1 in offline-control mode", all(r["schema"] == "adopter-entry/1" and r["mode"] == "offline-control" for r in rows)),
        check("every receipt names the same entry module, and it is the module in this checkout", len(modules) == 1 and modules[0] == current,
              {"receipt_module_sha256": modules, "checkout_module_sha256": current}),
        check("no receipt contains the fake credential", not any(r["fake_credential_in_text"] for r in rows)),
        check("no receipt has a result, grade or success key", not any(r["banned_keys"] for r in rows)),
        check("hosted preparation and review credits are null in every receipt", all(r["hosted_cost_key_present_and_null"] for r in rows)),
        check("every receipt records the 100-request hard cap", all(r["hard_max_forwarded_requests"] == 100 for r in rows)),
        check("no receipt forwarded more than 100 requests", all((r["forwarded"] or 0) <= 100 for r in rows)),
        check("the three request-cap controls: 100 requests end naturally, and a 101st model or non-model request is refused and stops the run", all(
            c and c["want"] == c["got"] for c in cap.values()), cap),
        check("every started role has a verified cleanup (group gone, nothing left, readable table, two quiet passes), except the blind control",
              set(unclean) <= {i for i in by_id if i.startswith(BLIND)}, {"unverified_or_unclean": unclean}),
        check("the blind control reports its cleanup as unverified (remaining_after_cleanup is null)", all(by_id[i]["remaining_after_cleanup"] is None for i in by_id if i.startswith(BLIND))
              and any(i.startswith(BLIND) for i in by_id)),
        check("target config is unchanged in every receipt except the control that edits it on purpose",
              all(r["config_changed"] == [] for r in rows if r["id"] != CONFIG_EDIT and r["config_changed"] is not None)
              and bool(by_id.get(CONFIG_EDIT, {}).get("config_changed")),
              {"edited_on_purpose": by_id.get(CONFIG_EDIT, {}).get("config_changed")}),
    ]
    return {
        "note": "Offline controls only: stand-in CLI, fake credential, inert local upstream. This says how the entry behaves, not how the real CLI does.",
        "receipts_directory": directory.name, "receipt_count": len(rows), "started": len(started),
        "stop_reasons": dict(collections.Counter(r["stop_reason"] for r in rows)),
        "wall_clock_limits_s_in_these_controls": sorted({r["hard_wall_clock_s"] for r in rows if r["hard_wall_clock_s"] is not None}),
        "checks": checks, "all_checks_ok": all(c["ok"] for c in checks), "receipts": rows,
    }


def hashes(directory: Path) -> dict:
    files = sorted(p for p in directory.rglob("*") if p.is_file())
    return {"directory": directory.name, "files": [{"path": str(p.relative_to(directory)), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in files]}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("receipts", "hashes"):
        sys.exit(__doc__)
    out = (receipts if sys.argv[1] == "receipts" else hashes)(Path(sys.argv[2]))
    print(json.dumps(out, indent=2))
