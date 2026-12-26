"""Slice 161-04: the lean tests don't need the v3 beta. Here they run in a copy without it."""

import re
import shutil
import sys

import pytest
from conftest import ROOT, call

GONE = ("v3/plugin", "v3/ci", "v3/tools")
FINDINGS = ("LINT_FRONTMATTER", "LINT_STATUS", "LINT_NO_ACS", "LINT_DUP_NUMBER", "LINT_SLICE_NAME",
            "LINT_NO_SLICES", "LINT_RELEASE", "LINT_REPOS", "LINT_MISSING", "LINT_PROJECTS")


@pytest.fixture
def copy(tmp_path):
    """What the lean tests can reach: v3 without the beta, and the marketplaces at the top."""
    to = tmp_path / "copy"
    skip = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache")
    for name in ("v3", ".claude-plugin", ".agents", ".github", "acceptance"):
        shutil.copytree(ROOT / name, to / name, ignore=skip)
    for name in ("servo.json", "README.md"):
        shutil.copy(ROOT / name, to / name)
    for name in GONE:
        if (to / name).exists():  # they go for good later
            shutil.rmtree(to / name)
    return to


def lean_tests(copy, *args):
    files = sorted(path.name for path in (copy / "v3" / "tests").glob("test_lean_*.py"))
    command = [sys.executable, "-m", "pytest", "-q", "-rs", "-n", "3", "-p", "no:cacheprovider"]
    done = call([*command, *args, *files], copy / "v3" / "tests")
    return done.code, done.out


# 1 and 3. They pass, and none is left out because the beta is gone.
def test_1_and_3_all_pass_without_the_beta(copy):
    code, out = lean_tests(copy, "-k", "not 2_seconds")  # too hard for a busy computer
    assert code == 0, out[-3000:]
    assert "is not in this clone" not in out
    assert int(re.search(r"(\d+) passed", out).group(1)) >= 61  # 63 but for two


# 2. They still notice when what a person reads changes: here the command words each finding
# differently, and one status in the data.
REWORDED = """#!/usr/bin/env python3
import re, subprocess, sys
from pathlib import Path
real = str(Path(__file__).with_name("real"))
out = subprocess.run([sys.executable, real, *sys.argv[1:]], stdout=subprocess.PIPE)
text = re.sub(rb"(LINT_[A-Z_]+: )", rb"\\1now ", out.stdout)
sys.stdout.buffer.write(text.replace(b'"status": "?"', b'"status": "now"'))
sys.exit(out.returncode)
"""


def test_2_other_words_are_noticed_for_each_finding(copy):
    those = ("-k", "lint and not Reader")  # Reader would fail because of REWORDED itself
    code, out = lean_tests(copy, *those)
    assert code == 0, out[-3000:]  # else the failures below would say nothing
    command = copy / "v3" / "lean" / "bin" / "jig"
    command.rename(command.with_name("real"))
    command.write_text(REWORDED)
    command.chmod(0o755)
    code, out = lean_tests(copy, *those)
    assert code == 1, out[-3000:]
    failed = int(re.search(r"(\d+) failed", out).group(1))
    assert failed >= len(FINDINGS) + 1  # one test for each finding, and one for the data
