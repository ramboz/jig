"""jig teeth: a test must fail by assertion on the base and pass on HEAD."""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from .gitx import changed_files, git
from .progress import QUIET, Progress
from .reasons import GAPS, Block

ZERO_RE = re.compile(r"Ran 0 tests|collected 0 items|no tests ran|# tests 0|unresolved selector|"
                     r"No tests (?:found for given includes|matching pattern|were executed)", re.I)  # Gradle, Maven
COLLECT_RE = re.compile(
    r"ERROR collecting|errors? during collection|Failed to import test module|"
    r"_FailedTest|SyntaxError|Cannot find module|ERR_MODULE_NOT_FOUND|"
    r"Test suite failed to run|Failed to resolve import|ModuleNotFoundError|ImportError|"
    # a build that does not compile exits 1 like a failing test: Kotlin, Gradle, Maven, Go
    r"(?m:^e: .*\.kts?:)|"
    # by the task's own name, the last part: `:compiler:test` is a test task
    r"Execution failed for task '[^']*:(?:compile|kapt|ksp|hilt|process\w*(?:Resources|Manifest)|merge\w*Resources)\w*'|"
    r"(?m:^(?:Could not determine the dependencies of task|A problem occurred (?:evaluating|configuring)) )|"
    r"(?m:^\[ERROR\] COMPILATION ERROR)|(?m:^FAIL\s+\S+ \[(?:build|setup) failed\])"
)
# `python -m X` with X absent: no traceback, so COLLECT_RE misses it (a test-module import error has one)
RUNNER_MISSING_RE = re.compile(r"^\S*python[\d.]*: No module named [\w.]+$", re.M)
TEST_FILE_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec)/|(^|/)(test_[^/]*|[^/]*_test\.[^/]*|[^/]*\.(test|spec)\.[^/]*|tests?\.py)$|"
    # a Gradle test source set (androidTest, testFixtures), by the folder that must follow it: src/latest/ is product code
    r"(^|/)src/(?-i:test[A-Z]\w*|[a-z]\w*Test(?:[A-Z]\w*)?)/(?:(?:java|kotlin|groovy|scala|resources|res|assets)/|AndroidManifest\.xml$)|"
    # FooTest.kt, but not Latest.kt, nor ABTest.kt in a main source set
    r"^(?!(?:.*/)?src/(?-i:main|\w+Main)/)(?:.*/)?[^/]*(?-i:Tests?\.(?:kt|java|groovy|scala))$", re.I)
# whose output a refusal shows: every leg with this result, or HEAD
SHOWN = {"TEETH_NO_TESTS": "no-tests", "TEETH_ENV": "env", "TEETH_COLLECTION_ERROR": "collection-error", "TEETH_HEAD_NOT_GREEN": "HEAD"}
LEG_TIMEOUT = 300  # seconds per leg; Stop hook timeouts must cover two legs plus git overhead


class Leg(str):
    """What came of one run of the test: pass | assertion | collection-error | no-tests | env. `said`: what there is to show of it."""
    said: list[str]

    def __new__(cls, kind: str, said: list[str]) -> Leg:
        leg = super().__new__(cls, kind)
        leg.said = said
        return leg


def _end(*streams: str) -> list[str]:
    """The last lines of each: one tail of both would show 20 lines of warnings and not the failure."""
    return [f"| {ln}" for text in streams for ln in [ln[:200] for ln in text.splitlines() if ln.strip()][-20:]]


def run_leg(cwd: Path, argv: list[str]) -> Leg:
    try:
        r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=LEG_TIMEOUT,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})  # keep the tree clean for --turn
    except OSError as e:
        return Leg("env", [f"the command could not start: {e}"])
    except subprocess.TimeoutExpired as e:  # its output is bytes, also in text mode, or None
        streams = (o.decode("utf-8", "replace") if isinstance(o, bytes) else o or "" for o in (e.stdout, e.stderr))
        return Leg("env", [*_end(*streams), f"stopped by the time limit of {LEG_TIMEOUT} seconds"])
    return Leg(_kind(r.stdout + r.stderr, r.returncode), _end(r.stdout, r.stderr))


def _kind(text: str, returncode: int) -> str:
    if ZERO_RE.search(text):
        return "no-tests"
    if returncode == 0:
        return "pass"
    if COLLECT_RE.search(text):
        return "collection-error"
    if RUNNER_MISSING_RE.search(text):
        return "env"
    return "assertion" if returncode == 1 else "env"


def leg_at_base(repo: str, base: str, overlay: list[str], argv: list[str]) -> str:
    """Run argv in a throwaway worktree at base with the changed test files copied in."""
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "wt"
        if git(repo, "worktree", "add", "--detach", str(wt), base) is None:
            return Leg("env", ["git could not check that commit out"])
        try:
            for rel in overlay:  # a symlink in the worktree (the fix parent is the author's) could redirect the copy
                if any((wt / Path(*Path(rel).parts[:i])).is_symlink() for i in range(1, len(Path(rel).parts) + 1)):
                    raise Block("TEETH_ENV", f"{rel} would be copied through a symlink at {base[:12]}")
                try:
                    (wt / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(Path(repo) / rel, wt / rel)
                except OSError as e:  # a file at the base where the branch has a folder
                    raise Block("TEETH_ENV", f"{rel} cannot be copied to {base[:12]}: {e.strerror}") from e
            return run_leg(wt, argv)
        finally:
            git(repo, "worktree", "remove", "--force", str(wt))


def _overlay(repo: str, base: str) -> list[str]:
    return [p for p in changed_files(repo, base) or () if TEST_FILE_RE.search(p) and (Path(repo) / p).is_file()]


def names_a_test(repo: str, base: str, argv: list[str], own: list[str] | None = None) -> list[str]:
    """The changed test files, once argv names one of them (own: this bug's stretch). Runs nothing."""
    overlay = _overlay(repo, base)
    if not any(Path(p).stem in " ".join(argv) and (own is None or p in own) for p in overlay):
        raise Block("TEETH_VACUOUS", "the test command names no test file changed by this fix")
    return overlay


def prove(repo: str, base: str, argv: list[str], tip: str | None = None, progress: Progress = QUIET,
          new_code: Callable[[], str | None] | None = None, own: list[str] | None = None,
          soft: bool = False, show_red: bool = False) -> None:
    """Raise Block unless the test is red-by-assertion on base and green on HEAD.

    tip (the PR base ref tip, --pr only) adds a fail-open leg: a pass there means the base already fixed it.
    new_code (--pr only) is asked when the base cannot collect the test: it returns the fix commit's parent
    when the fix touches only code the branch added (spec 146-01), and the proof moves there, without a tip leg.
    soft: the caller lets some codes pass, so no leg that could not run stops the others: a claim any of them
    shows false is raised first.
    show_red: when the proof holds, show how the test failed on the base. A run that spoils it is always shown."""
    overlay = names_a_test(repo, base, argv, own)
    unplaced: list[Block] = []

    def leg(label: str, at: str, files: list[str]) -> str:
        with progress.step(f"test on {label} {at[:12]}"):
            try:
                return leg_at_base(repo, at, files, argv)
            except Block as b:
                if not soft:
                    raise
                unplaced.append(b)
                return "env"
    base_k = leg("base", base, overlay)
    parent = new_code() if base_k == "collection-error" and new_code else None
    if parent:
        tip = None  # the code under test is not on the base branch tip either
        base_k = leg("fix parent", parent, _overlay(repo, parent))
    with progress.step("test on HEAD"):
        head_k = run_leg(Path(repo), argv)
    found = []  # in the order they are reported
    if "no-tests" in (base_k, head_k):
        found.append(Block("TEETH_NO_TESTS", "the test command matched 0 tests"))
    if "env" in (base_k, head_k):
        found.append(unplaced[0] if unplaced else
                     Block("TEETH_ENV", "the test command could not run (is the test runner and its dependencies installed, "
                           "and does it finish within the time limit?)"))
    if base_k == "pass":
        found.append(Block("TEETH_VACUOUS", f"the test passes on the fix commit's parent {parent[:12]}; put the fix and "
                           "its test in the commit that carries the Jig-Bug trailer" if parent else
                           "the test passes on the base; it does not exercise the bug"))
    if base_k == "collection-error":
        where = f"the fix commit's parent {parent[:12]}" if parent else "the base"
        also = "; HEAD fails on one too" if soft and head_k == base_k else ""
        found.append(Block("TEETH_COLLECTION_ERROR", f"{where} fails on an import/collection error, not an assertion{also}"))
    ran = soft and base_k == "assertion"  # then the runner works and HEAD must pass, whatever went wrong there
    if head_k == "assertion" or head_k != "pass" and (ran or not found):
        why = "could not run or matched no tests there, though it ran before the fix" if found and ran else head_k
        found.append(Block("TEETH_HEAD_NOT_GREEN", f"the test is not green on HEAD ({why})"))
    if tip and tip != base and (not found or soft and all(b.code in GAPS for b in found)):
        if leg("branch tip", tip, overlay) == "pass":
            found.append(Block("TEETH_ALREADY_FIXED", "the test already passes on the base branch tip without this fix"))
        elif unplaced and not found:
            found.append(unplaced[0])
    worst = min(found, key=lambda b: soft and b.code in GAPS, default=None)  # the first one, or when soft the first that is refused
    guilty = SHOWN.get(worst.code) if worst else None
    for at, k in (("fix parent" if parent else "base", base_k), ("HEAD", head_k)):
        cause = k == guilty or guilty == at or show_red and not worst and at != "HEAD"
        if cause and isinstance(k, Leg):  # a plain str: the test files could not be placed, as the block says
            progress.note(f"what the test printed at {at} ({k}):{'' if k.said else ' nothing'}")
            for line in k.said:
                progress.note(line)
    if worst:
        raise worst


def trailer(base: str, argv: list[str]) -> str:
    return f"Jig-Teeth: base:{base[:12]} cmd:{shlex.join(argv)}"
