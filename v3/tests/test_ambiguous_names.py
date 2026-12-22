"""B-tracked-head-file: git refuses a revision that is also a file name unless `--` follows it, and a git call that
failed read as "nothing changed". A failed diff now refuses (NO_BASE)."""
import os
import shutil
import unittest
from pathlib import Path

from support import FIXED_SRC, UNATTENDED, payload
from test_check import AWS, CheckBase


class TrackedHead(CheckBase):
    def commit(self, msg="work"):
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def setUp(self):
        super().setUp()
        self.write("HEAD", "x\n")
        self.commit("a file named HEAD")
        self.g("branch", "-f", "main")
        self.root = self.sha()

    def env(self):
        return {"JIG_BASE": self.root}

    def test_an_unproven_change_is_refused(self):
        self.write("mod.py", FIXED_SRC)
        self.commit()
        self.blocked("NO_SUBJECT", env=self.env())
        r = self.jig("check", "--turn", env=self.env())
        self.assertIn("REVIEW_MISSING", r.stderr)

    def test_a_proven_fix_passes(self):
        self.good_fix()
        self.ok(env=self.env())

    def test_an_uncommitted_change_is_refused(self):
        self.write("mod.py", FIXED_SRC)
        self.assertBlocked(self.jig("check", "--turn", env=self.env()), "UNCOMMITTED")

    def test_a_committed_secret_is_refused(self):
        self.write("docs/creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.commit()
        self.blocked("SECRET_COMMITTED", env=self.env())

    def test_the_commit_hook_sees_a_secret(self):
        self.write("mod.py", f"AWS_ACCESS_KEY_ID = '{AWS}'\n")
        r = self.jig("hook", "pre-tool-use", stdin=payload(cwd=self.dir, tool_name="Bash", tool_input={"command": "git commit -am x"}))
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_the_stop_hook_sees_a_change_after_a_clean_stop(self):
        self.g("config", "jig.enforce", "true")

        def stop():
            return self.jig("hook", "stop", stdin=payload(cwd=self.dir), env={**self.env(), **UNATTENDED}).stdout
        self.assertEqual(stop(), "")
        self.write("mod.py", FIXED_SRC)
        self.assertIn("UNCOMMITTED", stop())


class NamedByRevision(CheckBase):
    """Names only this branch's author can choose: the base's own id, a range, or `<rev>:<path>`."""

    def test_a_file_named_like_the_base_hides_nothing(self):
        self.write("docs/creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        for name in (self.root, f"{self.root}..HEAD"):
            self.write(name, "x\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "work")
        self.blocked("SECRET_COMMITTED", env={"JIG_BASE": self.root})

    def test_a_file_named_like_a_slice_at_a_revision_does_not_hide_its_flip(self):
        path = "docs/specs/001-a/slice-01-b.md"
        self.write(path, "---\nstatus: done\n---\n1. a\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "flip")
        self.write(f"{self.sha()}:{path}", "x\n")
        self.blocked("NO_SUBJECT", env={"JIG_BASE": self.root})
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertIn("flipped to done without a Jig-Spec", r.stderr)


class FailedGit(CheckBase):
    """Any other failure of the diffs refuses too: a git that fails on one subcommand's call stands in for it."""

    def failing(self, match):
        real = shutil.which("git")
        d = Path(self.dir + "-bin")
        d.mkdir()
        self.addCleanup(shutil.rmtree, d)
        (d / "git").write_text(f'#!/bin/sh\ncase " $* " in {match}) exit 128;; esac\nexec "{real}" "$@"\n')
        (d / "git").chmod(0o755)
        return {"PATH": f"{d}{os.pathsep}{os.environ['PATH']}", "JIG_BASE": self.root}

    def refused(self, match, modes, detail):
        self.commit_fix()
        env = self.failing(match)
        for mode in modes:
            for strict in (True, False):  # not a gap a user may accept: nothing was checked
                with self.subTest(mode=mode, strict=strict):
                    r = self.jig("check", mode, env=env, strict=strict)
                    self.assertBlocked(r, "NO_BASE")
                    self.assertIn(detail, r.stderr)
                    self.assertNotIn("nothing to check", r.stderr)

    def test_the_diff_from_the_base(self):
        self.refused(f'*" --name-only "*"{self.root} HEAD "*', self.modes, "git cannot list what changed")

    def test_the_diff_of_the_working_tree(self):
        self.refused('*" --name-only --no-renames HEAD "*', ["--turn"], "git cannot list what changed")

    def test_the_history_the_secret_scan_reads(self):
        self.refused('*" log -p "*', self.modes, "nothing was scanned for secrets")

    def test_the_net_diff_the_secret_scan_reads(self):
        self.refused('*" diff -U0 "*', self.modes, "nothing was scanned for secrets")


if __name__ == "__main__":
    unittest.main()
