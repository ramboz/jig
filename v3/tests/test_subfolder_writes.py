"""B-subfolder-protected: the write hook compared a path with the protected list and the owner's secret approvals
relative to the hook's cwd, so from a subfolder a protected file could be written and an approval did not match."""
import os
import tempfile
import unittest

from support import Repo, jig, payload
from test_hooks import CLAUDE_WRITE, TOKEN_LINE, digest


def PATCH(cwd, path, line, header="*** Add File: {}"):
    return payload(cwd=cwd, tool_name="apply_patch", tool_input={
        "command": f"*** Begin Patch\n{header.format(path)}\n+{line}\n*** End Patch"})


def MOVE(cwd, path, line):
    return PATCH(cwd, path, line, "*** Update File: a.md\n*** Move to: {}")


class WritesFromASubfolder(Repo):
    def setUp(self):
        super().setUp()
        self.docs = os.path.join(self.dir, "docs")
        self.rules = os.path.join(self.docs, "conventions.md")

    def pre(self, cwd, body, env=None):
        return jig(cwd, "hook", "pre-tool-use", stdin=body, env=env)

    def test_the_protected_file_is_refused_from_any_folder(self):
        specs = os.path.join(self.docs, "specs")
        for cwd, path in ((self.docs, self.rules), (self.docs, "conventions.md"),
                          (specs, self.rules), (specs, "../conventions.md"), (self.dir, "docs/conventions.md")):
            for mk in (CLAUDE_WRITE, PATCH, MOVE):
                with self.subTest(cwd=cwd, path=path, shape=mk.__name__):
                    r = self.pre(cwd, mk(cwd, path, "x"))
                    self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                    self.assertIn("protected rules file", r.stderr)

    def test_a_relative_path_is_still_read_from_the_cwd(self):
        for mk in (CLAUDE_WRITE, PATCH, MOVE):  # this one names docs/docs/conventions.md
            with self.subTest(shape=mk.__name__):
                self.assertEqual(self.pre(self.docs, mk(self.docs, "docs/conventions.md", "x")).returncode, 0)

    def test_an_owner_approval_matches_from_a_subfolder(self):
        owner = self.dir + ".owner-allow"
        self.addCleanup(os.remove, owner)
        with open(owner, "w") as f:
            f.write(f"docs/f.env | secret-named assignment | {digest(TOKEN_LINE)} | inert fixture\n")
        env = {"JIG_SECRET_ALLOW_FILE": owner}
        for mk in (CLAUDE_WRITE, PATCH):
            for path in ("f.env", os.path.join(self.docs, "f.env")):
                with self.subTest(shape=mk.__name__, path=path):
                    r = self.pre(self.docs, mk(self.docs, path, TOKEN_LINE), env)
                    self.assertEqual(r.returncode, 0, r.stderr)
            with self.subTest(shape=mk.__name__, path="another file"):
                self.assertEqual(self.pre(self.docs, mk(self.docs, "docs/f.env", TOKEN_LINE), env).returncode, 2)

    def test_outside_a_git_repo_the_cwd_is_the_root(self):
        with tempfile.TemporaryDirectory() as d:
            for mk in (CLAUDE_WRITE, PATCH):
                with self.subTest(shape=mk.__name__):
                    self.assertEqual(self.pre(d, mk(d, "docs/conventions.md", "x")).returncode, 2)
                    self.assertEqual(self.pre(d, mk(d, "docs/other.md", "x")).returncode, 0)


if __name__ == "__main__":
    unittest.main()
