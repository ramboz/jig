"""B-renamed-secret: with rename detection on, a moved file's old lines are not in the patch, so a real key in a
`*.example` file, which the secret scan skips, passed once the file was renamed (or copied) to a scanned name."""
import unittest

from support import Repo, payload
from test_hooks import TOKEN_LINE

FILLER = "".join(f"L{i}=v{i}\n" for i in range(20))


class RenamedSecret(Repo):
    def setUp(self):
        super().setUp()
        self.write("a.example", FILLER + TOKEN_LINE + "\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: an example")
        self.env = {"JIG_BASE": self.sha()}

    def refused(self, command="git commit -m wip"):
        """The commit hook refuses the staged change, and `jig check` refuses it once committed."""
        body = payload(cwd=self.dir, tool_name="Bash", tool_input={"command": command})
        r = self.jig("hook", "pre-tool-use", env=self.env, stdin=body)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.g("commit", "-qm", "chore: move")
        r = self.jig("check", "--turn", env=self.env)
        self.assertBlocked(r, "SECRET_COMMITTED")
        self.assertIn("a.env", r.stderr)

    def test_a_rename_to_a_scanned_name_is_refused(self):
        self.g("mv", "a.example", "a.env")
        self.refused()

    def test_a_rename_is_refused_by_a_hook_that_scans_against_head(self):
        self.g("mv", "a.example", "a.env")
        self.refused("git commit -am wip")

    def test_a_copy_is_refused_when_git_detects_copies(self):
        self.g("config", "diff.renames", "copies")
        self.write("a.env", FILLER + TOKEN_LINE + "\n")
        self.write("a.example", FILLER + TOKEN_LINE + "\nmore=1\n")  # git sees a copy only of a file that changed too
        self.g("add", "-A")
        self.refused()

    def test_a_rename_undone_in_a_later_commit_is_still_refused(self):
        self.g("mv", "a.example", "a.env")
        self.g("commit", "-qm", "chore: move")
        self.g("mv", "a.env", "a.example")
        self.g("commit", "-qm", "chore: move back")
        self.assertBlocked(self.jig("check", "--turn", env=self.env), "SECRET_COMMITTED")

    def test_a_rename_with_no_secret_passes_the_scan(self):
        self.g("mv", "mod.py", "moved.py")
        self.g("commit", "-qm", "chore: move\n\nJig-Trivial: a move")
        r = self.jig("check", "--turn", env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
