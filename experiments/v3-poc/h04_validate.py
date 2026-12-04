"""H04 H5 fake worker: runs the case's own validation commands inside each arm's sandbox profile.

No CLI, model, credential or network starts here. Each command runs as `sandbox-exec -f <profile> /bin/sh -c <command>` in the repo copy
of a fresh export, with the arm's own launch environment. A shell resolves the interpreter through that PATH, as the CLI's shell tool
would. The receipt holds exit codes, counts, the interpreter path and version, and reason codes. It never holds raw output.

The step reasons: `timeout`, `did-not-start`, `exit-<n>`, `sandbox-denial` (named only beside a non-zero exit), `no-tests-collected`,
`interpreter-unrecorded`, `interpreter-off-path`, `interpreter-below-floor`. Any reason blocks the arm. BLOCKED exits 2. Exit 127 is the
shell's "command not found": under a profile, a tool that the profile hides looks like a missing one."""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_launch as hl  # noqa: E402
import isolation  # noqa: E402

REPO_ROOT = common.REPO_ROOT
EVIDENCE_DIR = REPO_ROOT / "docs" / "specs" / "125-v3-poc" / "evidence" / "h04"
LABEL = "offline validation in each arm's sandbox profile through a fake worker; not a model result"
FOCUSED_TEST = "skills/spec-workflow/test_workflow.py"  # the test file the pinned work in progress changes
PY_FLOOR = (3, 9)  # the case's own supported floor (its CI)
# The case's own commands: its `.jig/test-command` with the focused selector, and the generation and CI-style checks of its CI. The full
# suite and the pyright gate are not modeled (a long run, and the gate needs the network). The case's lint command needs the network too.
PLAN = (
    ("interpreter", 'command -v python3; python3 -c "import sys; print(sys.version.split()[0]); print(sys.executable)"'),
    ("git", "command -v git; git --version"),
    ("generation", "python3 scripts/build_host_packages.py"),
    ("generation-check", "python3 scripts/build_host_packages.py --check"),
    ("spec-lint", "python3 scripts/spec_lint.py --all"),
    ("manifests", "python3 scripts/validate_manifests.py"),
    ("focused-tests", f"python3 scripts/run_tests.py {FOCUSED_TEST}"),
)
TEST_STEPS = frozenset({"focused-tests"})
DEFAULT_TIMEOUT, TEST_TIMEOUT = 300, 1500


def step_argv(command: str) -> list[str]:
    return ["/bin/sh", "-c", command]


def sandboxed(profile: str, argv: list[str], *, base: Path, cwd: Path, env: dict, timeout: float) -> dict:
    """Run one command under the profile text, in the run directory `base`. The profile file sits beside the workspace."""
    pf = Path(base) / "worker.sb"
    pf.write_text(profile)
    return common.run([isolation.SANDBOX_EXEC, "-f", str(pf), *argv], timeout=timeout, env=env, cwd=str(cwd))


def _clean(text: str) -> str:
    return "<redacted>" if ("/Users/" in text or "v3p-c3-" in text) else text


def summarize(step: str, r: dict, seconds: float) -> dict:
    """The sanitized record of one step: exit, counts, reasons. Never raw output."""
    out = f"{r.get('stdout') or ''}\n{r.get('stderr') or ''}"
    ran = re.findall(r"^Ran (\d+) tests? in ", out, re.M)
    tests_run = int(ran[-1]) if ran else None
    counts: dict = {"failures": None, "errors": None, "skipped": None}
    if tests_run is not None:
        counts = {k: 0 for k in counts}
        for line in re.findall(r"^(?:FAILED|OK) \(([^)]*)\)$", out, re.M):
            for key, value in re.findall(r"(\w+)=(\d+)", line):
                if key in counts:
                    counts[key] = int(value)
    reasons: list[str] = []
    if r.get("timed_out"):
        reasons.append("timeout")
    elif r.get("exit") is None:
        reasons.append("did-not-start")
    elif r["exit"] != 0:
        reasons.append(f"exit-{r['exit']}")
        if "Operation not permitted" in out:
            reasons.append("sandbox-denial")
    if step in TEST_STEPS and not reasons and not tests_run:
        reasons.append("no-tests-collected")
    rec = {"step": step, "exit": r.get("exit"), "seconds": round(seconds, 1), "tests_run": tests_run, **counts, "reasons": reasons}
    if step == "interpreter" and not reasons:
        lines = [ln.strip() for ln in (r.get("stdout") or "").splitlines() if ln.strip()]
        if len(lines) == 3 and re.fullmatch(r"\d+\.\d+\.\d+", lines[1]) and lines[0].startswith("/") and lines[2].startswith("/"):
            rec["interpreter"] = {"path": _clean(lines[0]), "version": lines[1], "executable": _clean(lines[2])}
        else:
            reasons.append("interpreter-unrecorded")
    return rec


def _judge_interpreter(rec: dict, path_dirs: list[str]) -> None:
    """The interpreter that PATH resolves to must sit on the launch PATH and meet the case's floor."""
    found = rec.get("interpreter")
    if not found:
        return
    if str(Path(found["path"]).parent) not in path_dirs:
        rec["reasons"].append("interpreter-off-path")
    if tuple(int(x) for x in found["version"].split(".")[:2]) < PY_FLOOR:
        rec["reasons"].append("interpreter-below-floor")


def validate_arm(arm: str, export_dir: Path, *, plan=PLAN, runner=None, git: bool = True) -> dict:
    """Run the plan for one arm, in a fresh run directory that holds a copy of the export. The directory is removed afterwards."""
    if arm not in hl.ARMS:
        raise ValueError(f"unknown arm {arm!r}")
    runner = runner or sandboxed
    base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
    try:
        cap = hl.build_h04_launch(arm, base=base, proxy_port=random.randint(20000, 60000), dummy_token=d.new_dummy_pat(), git=git)
        ws = hl.build_workspace(export_dir, base)
        steps = []
        for name, command in plan:
            started = time.monotonic()
            result = runner(cap["profile"], step_argv(command), base=base, cwd=ws["repo"], env=cap["env"],
                            timeout=TEST_TIMEOUT if name in TEST_STEPS else DEFAULT_TIMEOUT)
            steps.append(summarize(name, result, time.monotonic() - started))
    finally:
        hl.remove_workspace(base)
    path_dirs = cap["env"]["PATH"].split(":")
    for rec in steps:
        if rec["step"] == "interpreter":
            _judge_interpreter(rec, path_dirs)
    reasons = [f"{rec['step']}: {why}" for rec in steps for why in rec["reasons"]]
    out = {"arm": arm, "status": "PASS" if not reasons else "BLOCKED", "reasons": reasons, "steps": steps}
    found = next((rec["interpreter"] for rec in steps if "interpreter" in rec), None)
    if found:
        out["interpreter"] = found
    return out


def check_out(out: Path) -> Path:
    """A receipt goes under the evidence directory or a temp directory, and nowhere else."""
    out = Path(out)
    parent = out.parent.resolve()
    allowed = [EVIDENCE_DIR.resolve(), Path(tempfile.gettempdir()).resolve()]
    if not any(parent == a or a in parent.parents for a in allowed):
        raise ValueError("a receipt is written under the evidence directory or a temp directory only")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Offline validation of the H04 launch through a fake worker (no CLI, model or network).")
    ap.add_argument("--arm", action="append", help="A or B; repeat for both (the default)")
    ap.add_argument("--only", action="append", help="a step name; repeat to select several (the default is every step)")
    ap.add_argument("--no-git", action="store_true", help="the route without the git permit group (to show what git denied costs)")
    ap.add_argument("--out", required=True, help="the receipt path (evidence directory or a temp directory; never overwritten)")
    args = ap.parse_args(argv)
    arms = args.arm or list(hl.ARMS)
    names = [n for n, _ in PLAN]
    if any(a not in hl.ARMS for a in arms) or any(s not in names for s in (args.only or [])):
        print(json.dumps({"status": "refused", "detail": "unknown arm or step name"}))
        return 2
    try:
        out = check_out(Path(args.out))
    except ValueError as err:
        print(json.dumps({"status": "refused", "detail": str(err)}))
        return 2
    if out.exists():
        print(json.dumps({"status": "refused", "detail": "the receipt exists and is never overwritten"}))
        return 2
    plan = [p for p in PLAN if not args.only or p[0] in args.only]
    work = Path(tempfile.mkdtemp(prefix="h04-validate-"))
    try:
        export_h04.export(work / "export")
        with ThreadPoolExecutor(max_workers=len(arms)) as pool:
            futures = {arm: pool.submit(validate_arm, arm, work / "export", plan=plan, git=not args.no_git) for arm in arms}
            results = {arm: f.result() for arm, f in futures.items()}
    finally:
        shutil.rmtree(work, ignore_errors=True)
    status = "PASS" if all(r["status"] == "PASS" for r in results.values()) else "BLOCKED"
    receipt = {"label": LABEL, "status": status, "python_permit": True, "git_permit": not args.no_git, "arms": results}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"VALIDATION: {status}")
    for arm, rec in results.items():
        shown = ", ".join(f"{s['step']} exit {s['exit']}" + (f" ({s['tests_run']} tests)" if s["tests_run"] else "") for s in rec["steps"])
        print(f"  {arm}: {rec['status']}; {shown}")
        for why in rec["reasons"]:
            print(f"    {why}")
    return 0 if status == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
