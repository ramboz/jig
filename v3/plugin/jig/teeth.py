"""jig teeth: a test must fail by assertion on the base and pass on HEAD."""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from .gitx import changed_files, git
from .progress import QUIET, Progress
from .reasons import Block

ZERO_RE = re.compile(r"Ran 0 tests|collected 0 items|no tests ran|# tests 0|unresolved selector", re.I)
COLLECT_RE = re.compile(
    r"ERROR collecting|errors? during collection|Failed to import test module|"
    r"_FailedTest|SyntaxError|Cannot find module|ERR_MODULE_NOT_FOUND|"
    r"Test suite failed to run|Failed to resolve import|ModuleNotFoundError|ImportError"
)
# `python -m X` with X absent: no traceback, so COLLECT_RE misses it (a test-module import error has one)
RUNNER_MISSING_RE = re.compile(r"^\S*python[\d.]*: No module named [\w.]+$", re.M)
TEST_FILE_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec)/|(^|/)(test_[^/]*|[^/]*_test\.[^/]*|[^/]*\.(test|spec)\.[^/]*|tests?\.py)$", re.I)
LEG_TIMEOUT = 300  # seconds per leg; Stop hook timeouts must cover two legs plus git overhead


def run_leg(cwd: Path, argv: list[str]) -> str:
    """pass | assertion | collection-error | no-tests | env"""
    try:
        r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=LEG_TIMEOUT,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})  # keep the tree clean for --turn
    except (OSError, subprocess.TimeoutExpired):
        return "env"
    text = r.stdout + r.stderr
    if ZERO_RE.search(text):
        return "no-tests"
    if r.returncode == 0:
        return "pass"
    if COLLECT_RE.search(text):
        return "collection-error"
    if RUNNER_MISSING_RE.search(text):
        return "env"
    return "assertion" if r.returncode == 1 else "env"


def leg_at_base(repo: str, base: str, overlay: list[str], argv: list[str]) -> str:
    """Run argv in a throwaway worktree at base with the changed test files copied in."""
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "wt"
        if git(repo, "worktree", "add", "--detach", str(wt), base) is None:
            return "env"
        try:
            for rel in overlay:
                (wt / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path(repo) / rel, wt / rel)
            return run_leg(wt, argv)
        finally:
            git(repo, "worktree", "remove", "--force", str(wt))


def _tests_since(repo: str, ref: str) -> list[str]:
    return [p for p in changed_files(repo, ref) if TEST_FILE_RE.search(p) and (Path(repo) / p).is_file()]


def prove(repo: str, base: str, argv: list[str], tip: str | None = None, progress: Progress = QUIET,
          fix: str | None = None) -> None:
    """Raise Block unless the test is red-by-assertion on base and green on HEAD.

    tip (the PR base ref tip, --pr only) adds a fail-open leg: a pass there means the base already fixed it.
    fix (--pr only, spec 146-01): the fix commit, when it touches only code the branch added. A collection
    error on the base is then proven on its parent instead, and the test must also be green on the fix
    commit itself, so a later commit cannot be the real fix. The tip leg is skipped: the code is not there."""
    overlay = _tests_since(repo, base)
    named = [p for p in overlay if Path(p).stem in " ".join(argv)]
    if not named:
        raise Block("TEETH_VACUOUS", "the test command names no test file changed by this fix")
    with progress.step(f"test on base {base[:12]}"):
        base_k = leg_at_base(repo, base, overlay, argv)
    fix_parent = git(repo, "rev-parse", f"{fix}^1") if fix and base_k == "collection-error" else None
    if fix_parent:
        fix_tests = _tests_since(repo, fix_parent)
        with progress.step(f"test on fix parent {fix_parent[:12]}"):
            base_k = leg_at_base(repo, fix_parent, fix_tests, argv)
        with progress.step(f"test on fix commit {fix[:12]}"):
            fix_k = leg_at_base(repo, fix, fix_tests, argv)
    with progress.step("test on HEAD"):
        head_k = run_leg(Path(repo), argv)
    legs = (base_k, head_k, fix_k) if fix_parent else (base_k, head_k)
    if "no-tests" in legs:
        raise Block("TEETH_NO_TESTS", "the test command matched 0 tests")
    if "env" in legs:
        raise Block("TEETH_ENV", "the test command could not run (is the test runner and its dependencies installed, and does it finish within the time limit?)")
    if base_k == "pass":
        raise Block("TEETH_VACUOUS", "the test passes on the fix commit's parent; put the fix and its test in the commit "
                    "that carries the trailer (squash them)" if fix_parent else "the test passes on the base; it does not exercise the bug")
    if base_k == "collection-error":
        where = "the fix commit's parent" if fix_parent else "the base"
        raise Block("TEETH_COLLECTION_ERROR", f"{where} fails on an import/collection error, not an assertion")
    if head_k != "pass":
        raise Block("TEETH_HEAD_NOT_GREEN", f"the test is not green on HEAD ({head_k})")
    if fix_parent and fix_k != "pass":
        raise Block("TEETH_HEAD_NOT_GREEN", f"the test is not green on the fix commit {fix[:12]} ({fix_k}); "
                    "the fix and its test must be in the commit that carries the trailer")
    if tip and tip != base and not fix_parent:
        with progress.step(f"test on branch tip {tip[:12]}"):
            tip_k = leg_at_base(repo, tip, overlay, argv)
        if tip_k == "pass":
            raise Block("TEETH_ALREADY_FIXED", "the test already passes on the base branch tip without this fix")


def trailer(base: str, argv: list[str]) -> str:
    return f"Jig-Teeth: base:{base[:12]} cmd:{shlex.join(argv)}"
