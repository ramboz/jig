"""What the tests share: a small git repo in a folder of its own."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

V3 = Path(__file__).resolve().parent.parent

# No git setting of the computer reaches a test repo: no hook, no ignore file, no identity. An inherited GIT_DIR would even point git at a real repo.
for _k in [k for k in os.environ if k.startswith("GIT_")]:
    del os.environ[_k]
# git reads ~/.config/git/ignore and attributes whatever the other two say
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", XDG_CONFIG_HOME=os.devnull)


def run(args, cwd, env=None, stdin=None):
    return subprocess.run(args, cwd=cwd, env={**os.environ, **(env or {})}, input=stdin, capture_output=True, text=True)


class Repo(unittest.TestCase):
    """A repo with one commit on main; the branch `fix` is checked out."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = os.path.realpath(self._tmp.name)
        self.g("init", "-q", "-b", "main")
        self.g("config", "user.email", "t@t")
        self.g("config", "user.name", "t")
        self.g("config", "commit.gpgsign", "false")
        self.write("mod.py", "def add(a, b):\n    return a + b\n")
        self.write("docs/specs/x.md", "---\nstatus: DRAFT\n---\nAC 1: a\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "init")
        self.g("checkout", "-qb", "fix")

    def g(self, *args):
        r = run(["git", *args], self.dir)
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def tree(self):
        return self.g("rev-parse", "HEAD^{tree}")

    def write(self, rel, text):
        p = Path(self.dir, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
