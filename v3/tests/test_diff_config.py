"""B-diff-relative-config: a git setting of the user's that leaves changes out of a diff or a log made jig pass them unseen.
`diff.relative` did it in a subfolder; `diff.ignoreSubmodules`, `log.diffMerges` and `log.showRoot` did it anywhere."""
import os
import tempfile
import unittest
from pathlib import Path

import support
from support import FIXED_SRC, payload
from test_check import AWS, CheckBase


class HiddenByConfig(CheckBase):
    def setUp(self):
        super().setUp()
        self.write("sub/n.md", "n\n")
        self.commit("a subfolder")
        self.rebase_here()

    def rebase_here(self):
        self.g("branch", "-f", "main")
        self.root = self.sha()

    def commit(self, msg="work"):
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def leak_and_remove(self):
        """A secret only the history holds: the net diff no longer shows it. The first commit may be a merge being made."""
        self.write("docs/creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.commit("leak")
        Path(self.dir, "docs/creds.txt").unlink()
        self.commit("remove")

    def refused(self, code, *modes, folder="."):
        for mode in modes or self.modes:
            with self.subTest(mode=mode):
                self.assertBlocked(support.jig(os.path.join(self.dir, folder), "check", mode, env={"JIG_BASE": self.root}), code)

    # diff.relative, from a subfolder

    def test_relative_an_unproven_change_elsewhere(self):
        self.g("config", "diff.relative", "true")
        self.write("mod.py", FIXED_SRC)
        self.commit()
        self.refused("NO_SUBJECT", folder="sub")
        self.refused("REVIEW_MISSING", "--turn", folder="sub")

    def test_relative_an_uncommitted_change_elsewhere(self):
        self.g("config", "diff.relative", "true")
        self.write("mod.py", FIXED_SRC)
        self.refused("UNCOMMITTED", "--turn", folder="sub")

    def test_relative_a_secret_elsewhere(self):
        self.g("config", "diff.relative", "true")
        self.write("mod.py", f"AWS_ACCESS_KEY_ID = '{AWS}'\n")
        cwd = os.path.join(self.dir, "sub")
        r = support.jig(cwd, "hook", "pre-tool-use", stdin=payload(cwd=cwd, tool_name="Bash", tool_input={"command": "git commit -am x"}))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.commit()
        self.refused("SECRET_COMMITTED", folder="sub")  # the log half of the scan saw it before the fix too

    # the others, from anywhere

    def test_ignore_submodules_an_uncommitted_move(self):
        tmp = tempfile.TemporaryDirectory()  # outside the repo, where it would be an untracked change itself
        self.addCleanup(tmp.cleanup)
        lib = tmp.name
        self.g("init", "-q", lib)
        for msg in ("one", "two"):
            self.g("-C", lib, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", msg)
        self.g("-c", "protocol.file.allow=always", "submodule", "add", "-q", lib, "lib")
        self.g("commit", "-qm", "add lib")
        self.rebase_here()
        self.g("-C", "lib", "checkout", "-q", "HEAD^")
        self.g("config", "diff.ignoreSubmodules", "all")
        self.refused("UNCOMMITTED", "--turn")

    def test_diff_merges_a_secret_a_merge_added(self):
        self.g("checkout", "-qb", "other")
        self.write("docs/o.md", "o\n")
        self.commit()
        self.g("checkout", "-q", "fix")
        self.write("docs/p.md", "p\n")
        self.commit()
        self.g("merge", "-q", "--no-commit", "--no-ff", "other")
        self.leak_and_remove()
        self.g("config", "log.diffMerges", "off")
        self.refused("SECRET_COMMITTED")

    def test_show_root_a_secret_in_a_first_commit(self):
        self.g("checkout", "-q", "--orphan", "other")
        self.g("rm", "-rqf", ".")
        self.leak_and_remove()
        self.g("commit", "-q", "--allow-empty", "-m", "tip")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--allow-unrelated-histories", "other")
        self.g("config", "log.showRoot", "false")
        self.refused("SECRET_COMMITTED")

    def test_a_proven_fix_passes_with_all_of_them(self):
        self.good_fix()
        for key, value in (("diff.relative", "true"), ("diff.ignoreSubmodules", "all"), ("log.diffMerges", "off"), ("log.showRoot", "false")):
            self.g("config", key, value)
        self.ok(env={"JIG_BASE": self.root})


if __name__ == "__main__":
    unittest.main()
