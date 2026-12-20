"""Shared fixtures for the v3 kernel tests: a tiny repo with a seeded bug."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

V3 = Path(__file__).resolve().parent.parent
JIG = V3 / "plugin" / "bin" / "jig"
ENV_KEYS = ("JIG_BASE", "GITHUB_BASE_REF", "JIG_SECRET_SCAN_APPROVED", "JIG_PROTECTED_APPROVED", "JIG_SECRET_ALLOW_FILE",
            "PEGBOARD_UNATTENDED", "JIG_WORKSPACE", "GITHUB_REPOSITORY", "GITHUB_SERVER_URL",
            "GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY")

BUG_SRC = "def add(a, b):\n    return a - b\n"
FIXED_SRC = "def add(a, b):\n    return a + b\n\n\ndef mul(a, b):\n    return a * b\n"
TESTS = (
    "import unittest\nimport mod\n\n\n"
    "class TestAdd(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(mod.add(2, 3), 5)\n\n\n"
    "class TestVac(unittest.TestCase):\n    def test_vac(self):\n        self.assertEqual(1, 1)\n\n\n"
    "class TestImp(unittest.TestCase):\n    def test_imp(self):\n        from mod import mul\n        self.assertEqual(mul(2, 3), 6)\n"
)
REAL = ["python3", "-m", "unittest", "test_mod.TestAdd"]
VACUOUS = ["python3", "-m", "unittest", "test_mod.TestVac"]
not_on_macos = unittest.skipIf(sys.platform == "darwin", "macOS file systems refuse a name that is not UTF-8")
UNATTENDED = {"PEGBOARD_UNATTENDED": "1"}  # the Stop hook is strict only in such a run (ADR-0085)
IMPORT_ERR = ["python3", "-m", "unittest", "test_mod.TestImp"]


def clean_env(env=None):
    e = {k: v for k, v in os.environ.items() if k not in ENV_KEYS}
    e["JIG_SECRET_ALLOW_FILE"] = "/nonexistent/jig-secret-allow"  # never read the developer's real approvals
    e.update(env or {})
    return e


# No global hook, ignore file or identity of the developer reaches a test repo, however a test starts git (spec 153).
# GIT_*: an inherited GIT_DIR would point a test's git at a real repo (spec 154).
for _k in [k for k in os.environ if k.startswith("GIT_")]:
    del os.environ[_k]
# XDG_CONFIG_HOME: git reads ~/.config/git/ignore and attributes whatever the other two say.
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", XDG_CONFIG_HOME=os.devnull)


def run(args, cwd, env=None, stdin=None):
    return subprocess.run(args, cwd=cwd, env=clean_env(env), input=stdin, capture_output=True, text=True)


def jig(cwd, *args, env=None, stdin=None, strict=True):
    """Every `check --pr` gets --strict, the hard gate most tests are about; `strict=False` leaves it out (test_gaps)."""
    if strict and args[:1] == ("check",) and "--pr" in args and "--strict" not in args:
        args = (*args, "--strict")
    return run([sys.executable, str(JIG), *args], cwd, env, stdin)


class Repo(unittest.TestCase):
    """main has the bug; branch `fix` is checked out."""
    hook_env: dict = {}  # what every `jig hook` of the class runs with; UNATTENDED for the strict Stop hook

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = os.path.realpath(self._tmp.name)
        self.g("init", "-q", "-b", "main")
        self.g("config", "user.email", "t@t")
        self.g("config", "user.name", "t")
        self.g("config", "commit.gpgsign", "false")
        self.write("mod.py", BUG_SRC)
        self.write("docs/specs/x.md", "---\nstatus: DRAFT\n---\nAC 1: a\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "init")
        self.root = self.sha()
        self.g("checkout", "-qb", "fix")

    def g(self, *args):
        r = run(["git", *args], self.dir)
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def sha(self, ref="HEAD"):
        return self.g("rev-parse", ref)

    def tree(self):
        return self.g("rev-parse", "HEAD^{tree}")

    def write(self, rel, text):
        p = Path(self.dir, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def legacy_name(self):
        """main and `fix` gain a file whose name is latin-1. In the index only: macOS cannot hold such a name on disk."""
        name = "old/caf\udce9.txt"
        self.g("update-index", "--add", "--cacheinfo", f"100644,{self.sha('HEAD:mod.py')},{name}")
        self.g("update-index", "--skip-worktree", name)
        self.g("commit", "-qm", "legacy")
        self.g("branch", "-f", "main")

    def commit_fix(self, msg="fix: add"):
        self.write("mod.py", FIXED_SRC)
        self.write("test_mod.py", TESTS)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def trailer_args(self, teeth=REAL, review="pass", covers="B1", bug="B1", tree=None, base=None):
        import shlex
        t = []
        if bug:
            t.append(f"Jig-Bug: {bug}")
        if teeth:
            t.append(f"Jig-Teeth: base:{(base or self.root)[:12]} cmd:{shlex.join(teeth)}")
        if review:
            t.append(f"Jig-Review: {review} tree:{tree or self.tree()} opus covers:{covers}")
        return t

    def amend_trailers(self, lines):
        msg = self.g("log", "-1", "--format=%B") + "\n\n" + "\n".join(lines) + "\n"
        self.g("commit", "-q", "--amend", "-m", msg)

    def good_fix(self, **kw):
        self.commit_fix()
        self.amend_trailers(self.trailer_args(**kw))

    def fresh_clone(self):
        """What CI sees of branch `fix`. --no-local: a plain path clone also copies unreachable objects."""
        ci = self.dir + "-ci"
        self.addCleanup(shutil.rmtree, ci, ignore_errors=True)
        shutil.rmtree(ci, ignore_errors=True)
        self.g("clone", "-q", "--no-local", "-b", "fix", self.dir, ci)
        self.g("-C", ci, "remote", "set-head", "origin", "main")  # it follows the branch checked out here, `fix`
        return ci

    def jig(self, *args, env=None, **kw):
        if args[0] == "hook":
            env = {**self.hook_env, **(env or {})}
        return jig(self.dir, *args, env=env, **kw)

    def pinned(self):
        """This worktree's base pin as `jig base` shows it, or None."""
        w = self.jig("base").stdout.split()
        return None if w[2:3] == ["none"] else w[2]

    def assertBlocked(self, r, code):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"BLOCK {code}", r.stderr)


def payload(**kw):
    return json.dumps(kw)
