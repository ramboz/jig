"""B-subfolder-untracked: `git ls-files -o` lists only the current folder down, so work done from a subfolder hid an
untracked file elsewhere in the repo from `jig check --turn`, the Stop hook and the commit hook's secret scan."""
import os
import unittest

from support import UNATTENDED, Repo, jig, payload
from test_hooks import TOKEN_LINE


class FromASubfolder(Repo):
    def setUp(self):
        super().setUp()
        self.write("sub/n.md", "x\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: a subfolder")
        self.sub = os.path.join(self.dir, "sub")
        self.env = {"JIG_BASE": self.sha()}

    def turn(self):
        return jig(self.sub, "check", "--turn", env=self.env)

    def commit_hook(self, command="git add -A && git commit -m wip"):
        body = payload(cwd=self.sub, tool_name="Bash", tool_input={"command": command})
        return jig(self.sub, "hook", "pre-tool-use", env=self.env, stdin=body)

    def test_turn_refuses_untracked_code_anywhere_in_the_repo(self):
        self.assertEqual(self.turn().returncode, 0)
        for path in ("new.py", "other/new.py", "sub/new.py"):
            with self.subTest(path=path):
                self.write(path, "x = 1\n")
                r = self.turn()
                self.assertBlocked(r, "UNCOMMITTED")
                self.assertIn(f"changes: {path}", r.stderr)  # named from the repo root, once
                os.unlink(os.path.join(self.dir, path))

    def test_the_unattended_stop_hook_refuses_it_too(self):
        self.g("config", "jig.enforce", "true")
        self.write("new.py", "x = 1\n")
        r = jig(self.sub, "hook", "stop", env={**self.env, **UNATTENDED}, stdin=payload(cwd=self.sub))
        self.assertIn("UNCOMMITTED", r.stdout)

    def test_the_commit_hook_scans_an_untracked_file_anywhere_in_the_repo(self):
        self.assertEqual(self.commit_hook().returncode, 0)
        for path in ("leak.env", "other/leak.env", "sub/leak.env"):
            with self.subTest(path=path):
                self.write(path, TOKEN_LINE + "\n")
                r = self.commit_hook()
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                os.unlink(os.path.join(self.dir, path))

    def test_the_commit_hook_reads_the_listed_file_not_its_namesake(self):
        self.write("sub/sub/leak.env", "clean\n")  # what `sub/leak.env` names when read from `sub/`
        self.write("sub/leak.env", TOKEN_LINE + "\n")
        self.assertEqual(self.commit_hook().returncode, 2)


if __name__ == "__main__":
    unittest.main()
