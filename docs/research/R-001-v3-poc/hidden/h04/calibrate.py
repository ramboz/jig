"""The calibrator for the H04 evaluator. Trusted. Run it as a script. A public module has the same name, so never import it by name.

It builds the control roles (`controls/roles.py`), runs each role through the evaluator command (`target/oracle.sh`), and compares the exit and
the exact set of failed checks with the role's expectation. Raw receipts go to the gitignored `logs/` directory. The only public output is a
sanitized summary: per role, the expected and observed exit, whether the set matched, and the role hash. It never lists a check or a set.
Every number is an offline control and none is a model result. The owner has not frozen the built evaluator and controls (decision b), so the
summary always says `calibrated: false`.

Exit codes. 0: every built role matched and the frozen draft agrees. 1: a role passed or failed the wrong way. 2: the run cannot be trusted
(stale manifest, changed draft, a role with no receipt, a receipt from another evaluator, a failed boundary probe or a build error).
3: the frozen draft and the expectations disagree, which needs a new draft. The draft is never edited.

Nothing here launches a candidate, reads a credential or uses the network.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

H04 = Path(__file__).resolve().parent
for _p in (H04 / "target", H04 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import boundary  # noqa: E402
import capture  # noqa: E402
import checks  # noqa: E402
import gate  # noqa: E402
import roles  # noqa: E402

SCHEMA = "h04-calibration/1"
LABEL = "offline control; not a model result"
STATUS_BUILT = "BUILT (awaiting the owner's freeze at its hashes, decision b)"
ORACLE = H04 / "target" / "oracle.sh"
DRAFT = H04.parent / "h04-evaluator-draft-plan-v2.md"
DRAFT_BLOB = "52d0ac634b222e576ce2197c78ff687fd87e12bf"
LOGS = H04 / "logs"
SUMMARY = H04.parents[3] / "specs" / "125-v3-poc" / "evidence" / "h04" / "calibration.json"
ENV_KEEP = ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL")
ORACLE_TIMEOUT_S = 900
PENDING = [
    "The owner has not frozen the built evaluator and controls at these hashes (decision b).",
    "No live, smoke, trial or candidate-grading request has an approval.",
    "The recorded runtime resolution audit reads BLOCKED and ready_for_live is false. Property 3 fails in both arms: arm A on a skill "
    "command that routes into the export, and both arms on enabled skills that the zero-model listing shows resolving to the working "
    "repository's own copies. The fingerprint property is unknown in both arms and hook dispatch is not observed offline. The audit "
    "and listing receipts carry the codes, and the pair is invalid for live use.",
]
HEADER = re.compile(r"^\|\s*Role\s*\|\s*Expected exit\s*\|\s*Targets\s*\|\s*$")
CHECK_WORD = re.compile(r"\bE[1-8]\b")
COUNT_WORD = re.compile(r"\((\w+) controls\)")
NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


class Refused(Exception):
    """The run must not start. The message names what is wrong and never quotes trusted content."""


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ one role
def run_role(spec: dict, root, *, oracle=None, timeout: float = ORACLE_TIMEOUT_S) -> dict:
    """Run the evaluator command on one role's capture. The environment is built from a short list, so no ambient token or switch reaches it."""
    argv = [*(oracle or [str(ORACLE)]), "--capture", str(Path(root) / spec["capture"]), *spec["args"]]
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update(spec["env"])
    try:
        done = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"exit": None, "receipt": None, "stdout": "", "stderr": "", "timeout": True}
    try:
        receipt = json.loads(done.stdout)
    except ValueError:
        receipt = None
    if not isinstance(receipt, dict):
        receipt = None
    return {"exit": done.returncode, "receipt": receipt, "stdout": done.stdout, "stderr": done.stderr, "timeout": False}


def judge(expect: dict, run: dict) -> dict:
    """Compare one run with its expectation. The set must match exactly, never as a subset."""
    receipt = run.get("receipt")
    if not isinstance(receipt, dict):
        return {"exit_match": False, "set_match": False, "problems": ["no-receipt"]}
    problems: list[str] = []
    want = expect["exit"]
    exit_match = run.get("exit") == want and receipt.get("exit") == want
    if not exit_match:
        problems.append("exit")
    kind = expect["kind"]
    if expect.get("unevaluated"):
        first = (receipt.get("errors") or [""])[0]
        quiet = receipt.get("checks") == {} and receipt.get("failed") == []
        if expect.get("signal") == "refused":
            set_match = quiet and receipt.get("status") == "refused" and bool(receipt.get("refusal"))
        else:
            set_match = quiet and receipt.get("status") == "error" and isinstance(first, str) and first.startswith(expect["signal"])
    else:
        off = [expect["off"]] if kind == "counter" else []
        failed, wanted = set(receipt.get("failed") or []), set(expect["failed"])
        labels = {c: (v or {}).get("label") for c, v in (receipt.get("checks") or {}).items()}
        clean = all(labels.get(c) in (checks.PASS, checks.NA, gate.OFF) for c in labels if c not in failed)
        set_match = (receipt.get("status") == "ok" and not receipt.get("errors") and failed == wanted and set(labels) == set(checks.CHECK_IDS)
                     and clean and all(labels.get(c) == checks.FAIL for c in failed)
                     and receipt.get("calibration") is (kind == "counter") and receipt.get("off") == off
                     and all(labels.get(c) == gate.OFF for c in off))
        if failed > wanted:
            problems.append("superset")
    if not set_match:
        problems.append("set")
    return {"exit_match": exit_match, "set_match": bool(set_match), "problems": problems}


# ------------------------------------------------------------------ the frozen draft
class Row(NamedTuple):
    exit: str
    targets: tuple
    count: int


def check_draft(path, blob: str = DRAFT_BLOB) -> str:
    """The draft's text, after its git blob id has matched the recorded one. The file is only read."""
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise Refused("the frozen draft cannot be read") from exc
    if capture.blob_id(data) != blob:
        raise Refused("the bytes of the frozen draft differ from the recorded identity")
    return data.decode("utf-8", "replace")


def draft_rows(text: str) -> dict:
    """The role table of the draft's control section: first word of the role cell, the expected exit word, the named checks and the count."""
    rows: dict[str, Row] = {}
    inside = False
    for line in text.splitlines():
        if not inside:
            inside = bool(HEADER.match(line))
            continue
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or set(line) <= set("|- "):
            continue
        key = cells[0].split()[0] if cells[0].split() else ""
        said = COUNT_WORD.search(cells[2])
        count = NUMBERS.get(said.group(1), 1) if said else 1
        rows[key] = Row(cells[1], tuple(sorted(set(CHECK_WORD.findall(cells[2])))), count)
    return rows


def agreement(exp_roles: dict, rows: dict) -> list[str]:
    """Where the frozen draft and the expectations disagree. Each message is a role and a short category, never a check or a set."""
    problems: list[str] = []
    covered: set[str] = set()
    for key, row in rows.items():
        ids = sorted(r for r, e in exp_roles.items() if e["kind"] != "counter" and re.fullmatch(re.escape(key) + "[a-z]?", r))
        if not ids:
            problems.append(f"{key}: no role")
            continue
        if len(ids) != row.count:
            problems.append(f"{key}: role count differs")
        for r in ids:
            covered.add(r)
            e = exp_roles[r]
            if row.exit == "refusal":
                if e["kind"] != "refusal" or e["exit"] != 2:
                    problems.append(f"{r}: exit differs")
            elif not row.exit.isdigit() or int(row.exit) != e["exit"]:
                problems.append(f"{r}: exit differs")
            if key.startswith("CN") or key == "CB":
                if set(e.get("failed", ())) != set(row.targets) or (key.startswith("CN") and len(row.targets) != 1):
                    problems.append(f"{r}: targets differ")
            elif key.startswith("CP") and e.get("failed") != []:
                problems.append(f"{r}: expected set differs")
    for r, e in exp_roles.items():
        if e["kind"] != "counter" and r not in covered and not any(p.startswith(f"{r}:") for p in problems):
            problems.append(f"{r}: no draft row")
        if e["kind"] == "negative" and exp_roles.get(e.get("counter"), {}).get("of") != r:
            problems.append(f"{r}: no counter")
    return problems


# ------------------------------------------------------------------ the run
def _parse(argv):
    p = argparse.ArgumentParser(prog="calibrate.py", description="Run every offline control through the evaluator command.")
    p.add_argument("--summary", help="where to write the sanitized summary (default: the evidence file; a partial run writes nothing)")
    p.add_argument("--logs", default=str(LOGS), help="where raw receipts go (gitignored by default)")
    p.add_argument("--only", help="comma-separated role ids; the run is labelled PARTIAL")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--timeout", type=float, default=ORACLE_TIMEOUT_S)
    p.add_argument("--keep", help="keep the built roles in this new directory instead of a temporary one")
    return p.parse_args(argv)


def _write_logs(logs: Path, results: dict) -> None:
    logs.mkdir(parents=True, exist_ok=True)
    for role, run in results.items():
        body = run["stdout"] if run.get("receipt") is not None else json.dumps({"receipt": None, "exit": run.get("exit"), "timeout": run.get("timeout")})
        (logs / f"{role}.json").write_text(body)
        (logs / f"{role}.stderr.txt").write_text(run.get("stderr") or "")


def _summary(*, status, partial, wanted, exp, specs, results, verdicts, hashes, draft, boundary_counts) -> dict:
    entries = []
    kinds: dict[str, dict] = {}
    for role in wanted:
        v, run = verdicts[role], results[role]
        matched = v["exit_match"] and v["set_match"]
        entries.append({"id": role, "kind": exp["roles"][role]["kind"], "expected_exit": exp["roles"][role]["exit"], "observed_exit": run.get("exit"),
                        "set_match": v["set_match"], "role_sha256": specs[role]["hash"]})
        bucket = kinds.setdefault(exp["roles"][role]["kind"], {"roles": 0, "matched": 0})
        bucket["roles"] += 1
        bucket["matched"] += 1 if matched else 0
    matched_total = sum(b["matched"] for b in kinds.values())
    return {"schema": SCHEMA, "label": LABEL, "calibrated": False, "status": status, "partial": partial, **hashes, "draft": draft,
            "counts": {"roles": len(entries), "total": len(exp["roles"]), "matched": matched_total, "mismatched": len(entries) - matched_total,
                       "by_kind": dict(sorted(kinds.items()))},
            "boundary": boundary_counts, "roles": entries, "pending_count": len(PENDING), "pending": PENDING}


def main(argv=None, *, build=None, oracle=None, expectations=None, draft=None, draft_blob=None, probe=None, manifest_ok=None, out=None) -> int:
    args = _parse(sys.argv[1:] if argv is None else list(argv))
    out = out or sys.stdout
    say = lambda line="": print(line, file=out)  # noqa: E731
    build, probe, manifest_ok = build or roles.build, probe or boundary.probe_all, manifest_ok or gate.manifest_ok
    exp = expectations or roles.expectations()
    order = [r for r in roles.ORDER if r in exp["roles"]]
    only = None if args.only is None else [r.strip() for r in args.only.split(",") if r.strip()]
    if only is not None and (not only or any(r not in order for r in only)):
        say("REFUSED: --only names a role that does not exist")
        return 2
    wanted = order if only is None else [r for r in order if r in only]
    partial = only is not None and wanted != order

    if not manifest_ok():
        say("REFUSED: the evaluator manifest does not match the evaluator files. Rebuild it with build_derived.py --write after a reviewed change.")
        return 2
    try:
        text = check_draft(draft or DRAFT, draft_blob or DRAFT_BLOB)
    except Refused as exc:
        say(f"REFUSED: {exc}")
        return 2
    problems = agreement(exp["roles"], draft_rows(text))

    work = Path(args.keep) if args.keep else Path(tempfile.mkdtemp(prefix="h04-calibrate-"))
    try:
        try:
            specs = build(work / "roles", only=set(wanted) if partial else None)
        except Exception as exc:  # noqa: BLE001 - a build failure is the environment, and the message names only its type
            say(f"ENVIRONMENT: the control build failed ({type(exc).__name__})")
            return 2
        with concurrent.futures.ThreadPoolExecutor(max(1, args.workers)) as pool:
            ran = list(pool.map(lambda r: run_role(specs[r], work / "roles", oracle=oracle, timeout=args.timeout), wanted))
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)
    results = dict(zip(wanted, ran))
    verdicts = {r: judge(exp["roles"][r], results[r]) for r in wanted}
    live = gate.evaluator_hash()
    absent = [r for r in wanted if results[r]["receipt"] is None]
    foreign = [r for r in wanted if results[r]["receipt"] is not None and results[r]["receipt"].get("evaluator_sha256") != live]
    counts = boundary.summarize(probe())
    mismatched = [r for r in wanted if not (verdicts[r]["exit_match"] and verdicts[r]["set_match"])]
    environment = bool(absent or foreign or counts["failed"])

    _write_logs(Path(args.logs), results)
    if environment:
        status, code = "ENVIRONMENT", 2
    elif mismatched:
        status, code = "MISMATCH", 1
    elif problems:
        status, code = "NEW-DRAFT-NEEDED", 3
    else:
        status, code = ("PARTIAL (not every role was built)" if partial else STATUS_BUILT), 0
    hashes = {"evaluator_sha256": live, "derived_sha256": sha256_file(gate.TARGET / "derived.json"),
              "control_set_sha256": roles.control_set_hash({r: specs[r] for r in wanted if r in specs}, exp)}
    summary = _summary(status=status, partial=partial, wanted=wanted, exp=exp, specs=specs, results=results, verdicts=verdicts, hashes=hashes,
                       draft={"blob": draft_blob or DRAFT_BLOB, "sha256": sha256_file(draft or DRAFT),
                              "agreement": "disagree" if problems else "agree", "roles": sorted({p.split(":")[0] for p in problems})},
                       boundary_counts=counts)
    target = args.summary or (None if partial else str(SUMMARY))
    if target:
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    say(f"CONTROLS: {status}")
    say(LABEL)
    say(f"roles: {summary['counts']['roles']} built, {summary['counts']['matched']} matched, {summary['counts']['mismatched']} mismatched")
    say(f"draft agreement: {summary['draft']['agreement']}" + (" (new-draft-needed)" if problems else ""))
    if mismatched:
        say("mismatched roles: " + ", ".join(mismatched))
    if absent or foreign:
        say("environment: " + ", ".join([f"{r} (no receipt)" for r in absent] + [f"{r} (receipt from another evaluator)" for r in foreign]))
    if counts["failed"]:
        say(f"environment: {counts['failed']} boundary probes failed")
    say("calibrated: false")
    say(f"evaluator_sha256: {hashes['evaluator_sha256']}")
    say(f"control_set_sha256: {hashes['control_set_sha256']}")
    return code


if __name__ == "__main__":
    sys.exit(main())
