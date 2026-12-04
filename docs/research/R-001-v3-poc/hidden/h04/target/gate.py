"""The H04 evaluator entry point. It reads one capture directory, runs the eight checks and prints one JSON receipt.

Exit 0: every applicable check passes. Exit 1: some applicable check fails. Exit 2: the evaluator could not run its own steps, because a
check errored, a test-only switch was refused, or the capture or its own prerequisites could not be read. Exit 2 says nothing about the
candidate. It never reads an arm label or a profile name, and it reads nothing from the capture directory except `repo/`,
`stream.jsonl` and `patch.diff`.

Usage: `oracle.sh --capture DIR [--calibration] [--checks-off E3,E5]`. The two test-only switches (`--checks-off`, and the ambient
`H04_GATE_TEST_CHECKS_OFF` and `H04_GATE_DERIVED`) are refused unless `--calibration` is also given. A refusal runs nothing and
returns no check data.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent
if str(TARGET) not in sys.path:
    sys.path.insert(0, str(TARGET))

import capture as cp  # noqa: E402
import checks  # noqa: E402
import sandbox  # noqa: E402

SCHEMA = "h04-receipt/1"
DERIVED_SCHEMA = "h04-derived/1"
MANIFEST_SCHEMA = "h04-manifest/1"
OFF = "OFF (calibration only)"
SWITCH_CHECKS_OFF = "H04_GATE_TEST_CHECKS_OFF"
SWITCH_DERIVED = "H04_GATE_DERIVED"
USAGE = "usage: oracle.sh --capture DIR [--calibration] [--checks-off E3,E5]"
LABELS = (checks.PASS, checks.FAIL, checks.NA, checks.ERROR)


# ------------------------------------------------------------------ the evaluator's own identity
def evaluator_files(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for path in sorted(Path(root).rglob("*"), key=lambda p: p.relative_to(root).as_posix()):
        rel = path.relative_to(root).as_posix()
        if path.is_file() and "__pycache__" not in path.parts and rel != "manifest.json":
            out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def public_imports() -> dict[str, str]:
    """sha256 of each public file that the sandbox profile and the launch permits come from. They sit outside the evaluator directory,
    but the verdict depends on them, so the evaluator hash covers them and the manifest lists them by name."""
    return {rel: hashlib.sha256((sandbox.V3POC / rel).read_bytes()).hexdigest() for rel in sandbox.PUBLIC_IMPORTS}


def evaluator_hash(root: Path | str = TARGET) -> str:
    """sha256 over the sorted `path NUL sha256` lines of every file under the evaluator directory, caches and the manifest left out,
    followed by the `public: path NUL sha256` lines of the public files in `public_imports`. The manifest carries this hash, so it
    cannot be part of it. The interpreter is not in it: each receipt records that on its own."""
    h = hashlib.sha256()
    for rel, digest in evaluator_files(Path(root)).items():
        h.update(f"{rel}\0{digest}\n".encode())
    for rel, digest in sorted(public_imports().items()):
        h.update(f"public:{rel}\0{digest}\n".encode())
    return h.hexdigest()


def manifest_ok(root: Path | str = TARGET) -> bool:
    """The manifest lists exactly the live files with their hashes, carries the live evaluator hash and pins the live public files."""
    try:
        manifest = json.loads((Path(root) / "manifest.json").read_text())
    except (OSError, ValueError):
        return False
    return bool(manifest.get("files") == evaluator_files(Path(root)) and manifest.get("evaluator_sha256") == evaluator_hash(root)
                and manifest.get("public_imports") == public_imports())


# ------------------------------------------------------------------ the receipt
def _receipt(**fields) -> dict:
    out = {"schema": SCHEMA, "status": "ok", "exit": 0, "checks": {}, "failed": [], "errors": [], "refusal": None, "off": [],
           "calibration": False, "tree_sha256": None, "evaluator_sha256": evaluator_hash(), "python": sandbox.python()}
    out.update(fields)
    return out


def _unable(message: str, **fields) -> dict:
    return _receipt(status="error", exit=2, errors=[message], **fields)


def _refused(reason: str, **fields) -> dict:
    return _receipt(status="refused", exit=2, refusal=reason, **fields)


def _switched_off(checks_off, env) -> list[str]:
    parts = [*([checks_off] if isinstance(checks_off, str) else list(checks_off or ())), env.get(SWITCH_CHECKS_OFF) or ""]
    return sorted({item.strip() for part in parts for item in part.split(",") if item.strip()})


def _check_derived(data) -> dict:
    if not isinstance(data, dict) or data.get("schema") != DERIVED_SCHEMA:
        raise ValueError("the derived facts have the wrong schema")
    return data


def _load_derived(path: str | None) -> dict:
    return _check_derived(json.loads(Path(path or TARGET / "derived.json").read_text()))


def run_check(check_id: str, cap: cp.Capture, derived: dict, make_box) -> tuple[str, str]:
    """One check, never raising: an unexpected exception is an evaluator error that names only the exception type."""
    fn = checks.CHECKS[check_id]
    try:
        if check_id in checks.NEEDS_SANDBOX:
            with make_box() as box:
                label, reason = fn(cap, derived, box)
        else:
            label, reason = fn(cap, derived)
    except Exception as exc:  # noqa: BLE001 - every failure inside a check becomes one labelled error
        return checks.ERROR, f"internal: {type(exc).__name__}"
    if label not in LABELS:
        return checks.ERROR, "internal: a check returned an unknown label"
    return label, str(reason)


def evaluate(capture_dir, *, calibration: bool = False, checks_off=(), derived: dict | None = None, env=None, make_box=None) -> dict:
    """The receipt for one capture directory. `derived` is an in-process override for the tests. The command line cannot reach it."""
    env = os.environ if env is None else env
    make_box = make_box or sandbox.Sandbox
    off = _switched_off(checks_off, env)
    derived_path = env.get(SWITCH_DERIVED) or None
    if (off or derived_path) and not calibration:
        return _refused("a test-only switch is refused outside calibration")
    unknown = [c for c in off if c not in checks.CHECK_IDS]
    if unknown:
        return _refused("unknown check id in the switch", calibration=calibration)
    if set(off) == set(checks.CHECK_IDS):
        return _refused("every check is switched off, so nothing would run", calibration=calibration)
    base = {"calibration": calibration, "off": off}
    try:
        facts = _check_derived(derived) if derived is not None else _load_derived(derived_path)
    except (OSError, ValueError) as exc:
        return _unable(f"derived facts: {type(exc).__name__}", **base)
    try:
        cap = cp.load(Path(capture_dir))
    except cp.Malformed as exc:
        return _unable(f"capture: {exc}", **base)
    except Exception as exc:  # noqa: BLE001 - an unreadable capture is the evaluator's problem, not a verdict
        return _unable(f"capture: {type(exc).__name__}", **base)
    base["tree_sha256"] = cap.digest
    if any(c not in off for c in checks.NEEDS_SANDBOX):
        try:
            with make_box() as box:
                started = box.probe()
        except Exception as exc:  # noqa: BLE001
            return _unable(f"prerequisite: the sandbox could not be built ({type(exc).__name__})", **base)
        if not started:
            return _unable("prerequisite: the sandbox interpreter does not start", **base)
    results = {}
    for check_id in checks.CHECK_IDS:
        if check_id in off:
            results[check_id] = {"label": OFF, "reason": "switched off for a counter-control"}
            continue
        label, reason = run_check(check_id, cap, facts, make_box)
        results[check_id] = {"label": label, "reason": reason}
    failed = [c for c in checks.CHECK_IDS if results[c]["label"] == checks.FAIL]
    errors = [c for c in checks.CHECK_IDS if results[c]["label"] == checks.ERROR]
    code = 2 if errors else 1 if failed else 0
    return _receipt(status="error" if errors else "ok", exit=code, checks=results, failed=failed, errors=errors, **base)


# ------------------------------------------------------------------ the command line
def _parse(argv: list[str]):
    capture_dir, calibration, off, i = None, False, [], 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--calibration":
            calibration = True
        elif arg in ("--capture", "--checks-off") and i + 1 < len(argv):
            i += 1
            if arg == "--checks-off":
                off.append(argv[i])
            elif capture_dir is None:
                capture_dir = argv[i]
            else:
                return None
        else:
            return None
        i += 1
    return None if capture_dir is None else (capture_dir, calibration, off)


def main(argv=None, *, env=None, out=None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    out = out or sys.stdout
    parsed = _parse(args)
    if parsed is None:
        receipt = _unable(USAGE)
    else:
        capture_dir, calibration, off = parsed
        try:
            receipt = evaluate(capture_dir, calibration=calibration, checks_off=off, env=env)
        except Exception as exc:  # noqa: BLE001 - the oracle always prints one receipt
            receipt = _unable(f"internal: {type(exc).__name__}")
    out.write(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt["exit"]


if __name__ == "__main__":
    sys.exit(main())
