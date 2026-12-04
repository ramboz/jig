"""H04 H10a: the one offline command.

Offline. It reads the sanitized calibration summary when one exists, runs the runtime and target audit on the frozen bytes, runs one
stand-in dry run with a stub grade and writes two receipts. It starts no pinned CLI, looks up no credential, opens no network
connection, makes no model request and runs no grader. It takes no kind, no approval and no prompt, and nothing it prints or writes is
a model result.

It prints two labels, `EVALUATOR:` and `CONTROLS:`, that read PENDING (not built), PARTIAL, BUILT or NEW-DRAFT-NEEDED. It also prints
`LIVE: BLOCKED (no H04 approval)`, `calibrated: false`, `ready_for_live: false`, the problems and the audit outcome with its reason
codes. The exit code is 0 when every built role matched, 1 on a mismatch, 2 on an environment error or a refusal of the command itself
and 3 when the draft needs a new version. When more than one applies the order is 2, 1, 3, 0. The audit outcome is data and never the
exit code.

Usage: `python3 run_h04_offline.py [--evidence DIR]`. The receipts are `audit.json` and `capture-schema.json` in DIR, which is the H04
evidence directory by default and otherwise a temp directory."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import h04_audit as ha  # noqa: E402
import h04_seam as hs  # noqa: E402
import h04_validate as hv  # noqa: E402

EVIDENCE_DIR = hv.EVIDENCE_DIR
SUMMARY, AUDIT, CAPTURE = "calibration.json", "audit.json", "capture-schema.json"
SUMMARY_SCHEMA = "h04-calibration/1"
SUMMARY_LABEL = "offline control; not a model result"
PENDING = "PENDING (not built)"
BUILT = "BUILT (awaiting the owner's freeze at its hashes, decision b)"
STATUSES = frozenset({BUILT, "PARTIAL (not every role was built)", "MISMATCH", "NEW-DRAFT-NEEDED", "ENVIRONMENT"})
ROLE_KINDS = frozenset({"positive", "negative", "counter", "boundary", "environment", "refusal"})
ROLE_ID = re.compile(r"^C[A-Z]\d*[a-f]?(-counter)?$")
SHA256, BLOB = re.compile(r"^[0-9a-f]{64}$"), re.compile(r"^[0-9a-f]{40}$")
CHECK_ID = re.compile(r"\bE[1-8]\b")
TOP_KEYS = frozenset({"schema", "label", "calibrated", "status", "partial", "evaluator_sha256", "derived_sha256", "control_set_sha256", "draft",
                      "counts", "boundary", "roles", "pending_count", "pending"})
ROLE_KEYS = frozenset({"id", "kind", "expected_exit", "observed_exit", "set_match", "role_sha256"})


class Unusable(Exception):
    """The summary file cannot be used. The message is a fixed phrase and never quotes the file."""


def _count(value) -> bool:
    return type(value) is int and value >= 0


def _tally(value, keys) -> bool:
    return isinstance(value, dict) and set(value) == set(keys) and all(_count(v) for v in value.values())


def _defect(data, text) -> str:
    """The first way the summary departs from the schema, as a fixed phrase, or an empty string. The schema is an allowlist: no key
    outside it passes, so a failed-check list cannot ride along."""
    if CHECK_ID.search(text):
        return "a check id appears in the text"
    if not isinstance(data, dict) or set(data) != TOP_KEYS:
        return "the top-level keys are not the schema's"
    if data["schema"] != SUMMARY_SCHEMA or data["label"] != SUMMARY_LABEL or data["calibrated"] is not False:
        return "the schema, the label or the calibrated flag is wrong"
    if data["status"] not in STATUSES or not isinstance(data["partial"], bool):
        return "the status or the partial flag is wrong"
    if not all(isinstance(data[k], str) and SHA256.match(data[k]) for k in ("evaluator_sha256", "derived_sha256", "control_set_sha256")):
        return "a hash is malformed"
    draft, counts, boundary, roles = data["draft"], data["counts"], data["boundary"], data["roles"]
    if not (isinstance(draft, dict) and set(draft) == {"blob", "sha256", "agreement", "roles"}):
        return "the draft record is wrong"
    if not (isinstance(draft["blob"], str) and BLOB.match(draft["blob"]) and isinstance(draft["sha256"], str) and SHA256.match(draft["sha256"])):
        return "a draft hash is malformed"
    if draft["agreement"] not in ("agree", "disagree") or not isinstance(draft["roles"], list):
        return "the draft agreement is wrong"
    if not all(isinstance(r, str) and ROLE_ID.match(r) for r in draft["roles"]) or (draft["agreement"] == "agree") != (not draft["roles"]):
        return "the draft roles are wrong"
    if not (isinstance(counts, dict) and set(counts) == {"roles", "total", "matched", "mismatched", "by_kind"}
            and all(_count(counts[k]) for k in ("roles", "total", "matched", "mismatched")) and isinstance(counts["by_kind"], dict)):
        return "the counts are wrong"
    if not all(k in ROLE_KINDS and _tally(v, ("roles", "matched")) for k, v in counts["by_kind"].items()):
        return "the counts by kind are wrong"
    if not (isinstance(boundary, dict) and set(boundary) == {"probes", "failed", "by_property"} and _count(boundary["probes"])
            and _count(boundary["failed"]) and isinstance(boundary["by_property"], dict)):
        return "the boundary counts are wrong"
    if not all(re.match(r"^[a-z]+$", k) and _tally(v, ("probes", "failed")) for k, v in boundary["by_property"].items()):
        return "the boundary counts by property are wrong"
    if not isinstance(roles, list):
        return "the roles are wrong"
    for r in roles:
        ok = (isinstance(r, dict) and set(r) == ROLE_KEYS and isinstance(r["id"], str) and ROLE_ID.match(r["id"]) and r["kind"] in ROLE_KINDS
              and _count(r["expected_exit"]) and (r["observed_exit"] is None or _count(r["observed_exit"])) and isinstance(r["set_match"], bool)
              and isinstance(r["role_sha256"], str) and SHA256.match(r["role_sha256"]))
        if not ok:
            return "a role record is wrong"
    if len({r["id"] for r in roles}) != len(roles):
        return "a role appears twice"
    matched = sum(1 for r in roles if r["observed_exit"] == r["expected_exit"] and r["set_match"])
    if (counts["roles"], counts["matched"], counts["mismatched"]) != (len(roles), matched, len(roles) - matched) or counts["total"] < len(roles):
        return "the counts disagree with the roles"
    if data["partial"] != (len(roles) < counts["total"]):
        return "the partial flag disagrees with the counts"
    if (sum(v["roles"] for v in counts["by_kind"].values()), sum(v["matched"] for v in counts["by_kind"].values())) != (len(roles), matched):
        return "the counts by kind disagree with the roles"
    pending = data["pending"]
    if not (isinstance(pending, list) and all(isinstance(p, str) for p in pending) and data["pending_count"] == len(pending)):
        return "the pending list is wrong"
    return ""


def read_summary(directory):
    """The sanitized calibration summary in `directory` as data, or None when there is none. It raises Unusable for any file that is
    not the schema's, with a fixed phrase."""
    path = Path(directory) / SUMMARY
    if not path.is_file():
        return None
    try:
        text = path.read_text()
        data = json.loads(text)
    except (OSError, ValueError):
        raise Unusable("the file is not readable JSON") from None
    defect = _defect(data, text)
    if defect:
        raise Unusable(defect)
    return data


def assess(summary) -> dict:
    """The two labels, the problems and the exit code for a summary, or for none. Roles match when the observed exit equals the
    expected exit and the failed-check set matched. The summary's own status is never printed, so the labels follow the data."""
    if summary is None:
        return {"evaluator": PENDING, "controls": PENDING, "problems": [], "exit": 0}
    roles, draft = summary["roles"], summary["draft"]["roles"]
    mismatched = [r["id"] for r in roles if not (r["observed_exit"] == r["expected_exit"] and r["set_match"])]
    environment = summary["status"] == "ENVIRONMENT" or summary["boundary"]["failed"] > 0
    problems = (["calibration environment error"] if environment else []) + ([f"mismatch: {', '.join(mismatched)}"] if mismatched else []) \
        + ([f"new-draft-needed: {', '.join(draft)}"] if draft else [])
    if draft:
        controls = f"NEW-DRAFT-NEEDED ({', '.join(draft)})"
    elif environment:
        controls = PENDING
    elif summary["partial"]:
        controls = f"PARTIAL ({summary['counts']['roles']} of {summary['counts']['total']} roles built; the rest pending)"
    else:
        controls = BUILT
    return {"evaluator": PENDING if environment else BUILT, "controls": controls, "problems": problems,
            "exit": 2 if environment else 1 if mismatched else 3 if draft else 0}


def _stand_in() -> dict:
    """The capture-schema record of one stand-in dry run of arm A with the stub grade, without the digests that change between runs."""
    with tempfile.TemporaryDirectory(prefix="h04-offline-") as tmp:
        return hs.public_record(hs.capture_dry_run("A", Path(tmp) / "capture"))


def _dump(data) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The offline H04 setup report: labels, audit and two sanitized receipts (no CLI, model or network).")
    ap.add_argument("--evidence", default=str(EVIDENCE_DIR),
                    help="where the summary is read and the receipts are written (the H04 evidence directory or a temp directory)")
    args = ap.parse_args(sys.argv[1:] if argv is None else list(argv))
    directory = Path(args.evidence)
    try:
        hv.check_out(directory / AUDIT)
    except ValueError as err:
        print(json.dumps({"status": "refused", "detail": str(err)}))
        return 2
    try:
        result = assess(read_summary(directory))
    except Unusable as err:
        result = {**assess(None), "problems": [f"calibration summary is unusable ({err})"], "exit": 2}
    audit = record = None
    try:
        audit = ha.audit_actual()
        record = _stand_in()
    except Exception as exc:  # noqa: BLE001 - the message names only the type, since the text may hold a path
        result["problems"].append(f"the audit or the stand-in dry run could not run ({type(exc).__name__})")
        result["exit"] = 2
    if record is not None:
        try:
            directory.mkdir(parents=True, exist_ok=True)
            (directory / AUDIT).write_text(_dump(audit))
            (directory / CAPTURE).write_text(_dump(record))
        except OSError as exc:
            result["problems"].append(f"a receipt could not be written ({type(exc).__name__})")
            result["exit"] = 2
    print(f"EVALUATOR: {result['evaluator']}")
    print(f"CONTROLS: {result['controls']}")
    print("LIVE: BLOCKED (no H04 approval)")
    print("calibrated: false")
    print(f"problems: {json.dumps(result['problems'])}")
    print("\n".join(ha.render(audit) if audit is not None else ["AUDIT: NOT RUN", "ready_for_live: false"]))
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main())
