"""H04 H10a: the offline command and its zero-model listing switch.

Offline. By default it reads the sanitized calibration summary when one exists, runs the runtime and target audit on the frozen bytes,
runs one stand-in dry run with a stub grade and writes two receipts. It starts no pinned CLI, looks up no credential, opens no network
connection, makes no model request and runs no grader. It takes no kind, no approval and no prompt, and nothing it prints or writes is
a model result.

It prints two labels, `EVALUATOR:` and `CONTROLS:`. With no summary both read PENDING (not built). From a summary the evaluator reads
BUILT, or BUILT with a note that the calibration hit an environment error. The controls read PARTIAL, BUILT, ERROR (an environment
error) or NEW-DRAFT-NEEDED. A summary that cannot be used reads UNKNOWN for both, because nothing in the file can be trusted. It also
prints `LIVE: BLOCKED (no H04 approval)`, `calibrated: false`, `ready_for_live: false`, the problems and the audit outcome with its
reason codes. The exit code is 0 when every built role matched, 1 on a mismatch, 2 on an environment error, an unusable summary or a
refusal of the command itself and 3 when the draft needs a new version. When more than one applies the order is 2, 1, 3, 0. The audit
outcome is data and never the exit code.

`--cli-inventory` (first, with only `--evidence` after it) is the zero-model listing. For each arm it builds the launch as data, hands
the listing runner plain paths and names from it, and lists that arm's skills and instructions with the pinned CLI under a profile
without a network permit, with no prompt, no model and no credential, or it refuses and says why. The listings feed the audit as a host
report that is never complete. It writes one receipt, `cli-inventory.json`, prints a line per arm and then the block of the default report
(the two labels from the sanitized summary, the honest-state lines, the problems and the audit outcome that the listing fed). Its exit is
2 for any listing problem and otherwise the exit of the default report. It never touches the receipts of the default command, it never
changes the summary, and it starts no session.

Usage: `python3 run_h04_offline.py [--evidence DIR]` or `python3 run_h04_offline.py --cli-inventory [--evidence DIR]`. The receipts are
`audit.json` and `capture-schema.json` for the first and `cli-inventory.json` for the second, in DIR, which is the H04 evidence
directory by default and otherwise a temp directory."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import h04_audit as ha  # noqa: E402
import h04_inventory as hi  # noqa: E402
import h04_seam as hs  # noqa: E402
import h04_validate as hv  # noqa: E402

EVIDENCE_DIR = hv.EVIDENCE_DIR
SUMMARY, AUDIT, CAPTURE = "calibration.json", "audit.json", "capture-schema.json"
CLI_INVENTORY = "cli-inventory.json"
INVENTORY_SCHEMA = "h04-cli-inventory/1"
INVENTORY_LABEL = "offline zero-model listing; not a model result"
LISTING_TIMEOUT = 120
ARMS = ("A", "B")
SUMMARY_SCHEMA = "h04-calibration/1"
SUMMARY_LABEL = "offline control; not a model result"
PENDING = "PENDING (not built)"
BUILT = "BUILT (awaiting the owner's freeze at its hashes, decision b)"
BUILT_ERROR = "BUILT (the calibration hit an environment error, so no freeze is possible yet)"
CONTROLS_ERROR = "ERROR (calibration environment error)"
UNUSABLE = "UNKNOWN (calibration summary is unusable)"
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
    expected exit and the failed-check set matched. The summary's own status is never printed, so the labels follow the data. An
    environment error leaves the evaluator built and the controls in error, and an unusable summary is handled by the caller."""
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
        controls = CONTROLS_ERROR
    elif summary["partial"]:
        controls = f"PARTIAL ({summary['counts']['roles']} of {summary['counts']['total']} roles built; the rest pending)"
    else:
        controls = BUILT
    return {"evaluator": BUILT_ERROR if environment else BUILT, "controls": controls, "problems": problems,
            "exit": 2 if environment else 1 if mismatched else 3 if draft else 0}


def _stand_in() -> dict:
    """The capture-schema record of one stand-in dry run of arm A with the stub grade, without the digests that change between runs."""
    with tempfile.TemporaryDirectory(prefix="h04-offline-") as tmp:
        return hs.public_record(hs.capture_dry_run("A", Path(tmp) / "capture"))


def _dump(data) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def _report(directory) -> dict:
    """The labels, the problems and the exit code of the sanitized summary in `directory`, or of none. A summary that cannot be used
    gives UNKNOWN labels and exit 2, with a fixed phrase. It reads one file, writes none and starts nothing."""
    try:
        return assess(read_summary(directory))
    except Unusable as err:
        return {"evaluator": UNUSABLE, "controls": UNUSABLE, "problems": [f"calibration summary is unusable ({err})"], "exit": 2}


def _emit(result, audit) -> None:
    """Print the block that both commands end with: the two labels, the honest-state lines, the problems and the audit outcome."""
    print(f"EVALUATOR: {result['evaluator']}")
    print(f"CONTROLS: {result['controls']}")
    print("LIVE: BLOCKED (no H04 approval)")
    print("calibrated: false")
    print(f"problems: {json.dumps(result['problems'])}")
    print("\n".join(ha.render(audit) if audit is not None else ["AUDIT: NOT RUN", "ready_for_live: false"]))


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
    result = _report(directory)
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
    _emit(result, audit)
    return result["exit"]


def _after(argv, flag):
    """The value that follows `flag` in an argument list. It raises ValueError when the flag is absent or has no value."""
    i = argv.index(flag)
    if i + 1 >= len(argv):
        raise ValueError("a flag has no value")
    return argv[i + 1]


def plan_from_launch(arm, launch) -> dict:
    """The plan that the listing runner takes, as plain data, from one arm's launch: the CLI, the working directory, the plugin
    directory and the run's home directories that the launch names, the skills it disables and its sandbox profile with every network
    permit removed, and the pinned CLI's hash. The launch's environment, argument list and context are read for those paths only and
    are never passed on, so no credential, proxy or certificate value, prompt, model or permission flag reaches the runner. A launch
    for another arm, or without a working directory, a plugin directory or a run home, raises."""
    if launch["arm"] != arm:
        raise ValueError("the launch is for another arm")
    argv, env = launch["argv"], launch["env"]
    cwd, plugin = _after(argv, "-C"), _after(argv, "--plugin-dir")
    copilot_home = env["COPILOT_HOME"]
    return {"arm": arm, "cli": argv[0], "cli_sha256": d.PIN_CLI["sha256"], "base": str(Path(copilot_home).parent), "home": env["HOME"],
            "copilot_home": copilot_home, "tmpdir": env["TMPDIR"], "cwd": cwd, "plugin_dir": plugin,
            "skill_disable": list(launch["skill_disable"]), "profile": hi.strip_network(launch["profile"])}


def _audit_summary(audit) -> dict:
    """What the listing receipt keeps of the audit it fed: the outcome, each property's status and codes, and what the host loading
    was in each arm (None for the count when nothing was observed)."""
    arms = {}
    for arm, result in audit["arms"].items():
        step = result["steps"]["target_configuration"]
        arms[arm] = {"properties": result["properties"], "host_loading": step["host_loading"], "loaded_by_host": step["loaded_by_host"]}
    return {"outcome": audit["outcome"], "arms": arms}


def _line(arm, entry) -> str:
    if entry["status"] == "listed":
        return f"CLI-INVENTORY {arm}: listed (skills {entry['skills']['count']}, instructions {entry['instructions']['count']})"
    return f"CLI-INVENTORY {arm}: {entry['status']} [{', '.join(entry['blockers'] or entry['problems'])}]"


def cli_inventory(argv=None) -> int:
    """The zero-model listing of both arms. It takes the evidence directory and nothing else. The audit asks for each arm's host
    report in turn, A then B; the callback below makes the plan, runs the listing (or the runner's refusal) and returns the report.
    It prints one line per arm, then the block of the default report: the two labels from the sanitized calibration summary (it reads
    that file and writes nothing to it), the honest-state lines, the problems and the audit outcome that the listing fed. The exit is
    2 for an arm that did not list, a command refusal, a receipt that could not be written, an unusable summary or an audit or listing
    that could not run, otherwise the exit of the default report (1 for a mismatch, 3 for a draft that needs a new version, else 0).
    Only the error type is printed. The audit receipt of the default command is never touched."""
    ap = argparse.ArgumentParser(prog="run_h04_offline.py --cli-inventory",
                                 description="The zero-model listing of both arms (no session, model, credential or network permit).")
    ap.add_argument("--evidence", default=str(EVIDENCE_DIR),
                    help="where the receipt is written (the H04 evidence directory or a temp directory)")
    args = ap.parse_args(sys.argv[2:] if argv is None else list(argv))
    directory = Path(args.evidence)
    try:
        hv.check_out(directory / CLI_INVENTORY)
    except ValueError as err:
        print(json.dumps({"status": "refused", "detail": str(err)}))
        return 2
    result = _report(directory)
    records = {}

    def list_arm(arm, launch):
        plan = plan_from_launch(arm, launch)
        record = hi.run_listing(plan, timeout=LISTING_TIMEOUT)
        records[arm] = hi.public(record, plan)
        return hi.host_report(record, plan)

    try:
        audit = ha.audit_actual(inventory=list_arm)
    except Exception as exc:  # noqa: BLE001 - the message names only the type, since the text may hold a path
        print("CLI-INVENTORY: NOT RUN")
        result["problems"].append(f"the audit or the listing could not run ({type(exc).__name__})")
        _emit(result, None)
        return 2
    problems = [f"arm {arm} {records[arm]['status']}" for arm in ARMS if arm in records and records[arm]["status"] != "listed"]
    missing = [arm for arm in ARMS if arm not in records]
    if missing:
        problems.append(f"no listing was requested for arm {', '.join(missing)}")
    receipt = {"schema": INVENTORY_SCHEMA, "label": INVENTORY_LABEL, "calibrated": False, "ready_for_live": False,
               "cli": {"version": d.PIN_CLI["version"], "sha256": d.PIN_CLI["sha256"]}, "arms": dict(records), "audit": _audit_summary(audit)}
    try:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / CLI_INVENTORY).write_text(_dump(receipt))
    except OSError as exc:
        problems.append(f"a receipt could not be written ({type(exc).__name__})")
    for arm in ARMS:
        if arm in records:
            print(_line(arm, records[arm]))
    result["problems"].extend(problems)
    _emit(result, audit)
    return 2 if problems else result["exit"]


if __name__ == "__main__":
    sys.exit(cli_inventory(sys.argv[2:]) if sys.argv[1:2] == ["--cli-inventory"] else main())
