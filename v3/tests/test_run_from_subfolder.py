"""B-run-from-subfolder: from a subfolder, `jig status` and `jig lint` looked for `docs/specs` there and found nothing (so lint
passed a broken spec), and `jig teeth`, `jig check` and the Stop hook looked for the changed test files there, so good work was refused."""
import hashlib
import json
import os
import shlex
import shutil
import sys
import tempfile
import unittest

from support import JIG, REAL, UNATTENDED, Repo, jig, payload, run
from test_hooks import TOKEN_LINE

SLICE = "---\nstatus: {}\n---\n## Acceptance Criteria\n1. x\n"


class RunFromASubfolder(Repo):
    def setUp(self):
        super().setUp()
        self.write("sub/deep/n.md", "x\n")
        self.write("docs/specs/001-a/spec.md", "---\nstatus: ready\n---\n")
        self.write("docs/specs/001-a/slice-01-x.md", SLICE.format("ready"))
        self.commit("docs: a spec")
        self.root = self.sha()
        self.env = {"JIG_BASE": self.root}

    def commit(self, msg):
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def at(self, folder, *args, **kw):
        return jig(os.path.join(self.dir, folder), *args, env={**self.env, **kw.pop("env", {})}, **kw)

    def same_everywhere(self, *args):
        """The command's result from the root, once it is the same from every subfolder."""
        want = self.at("", *args)
        for folder in ("sub", "sub/deep", "docs", "docs/specs/001-a"):
            with self.subTest(args=args, folder=folder):
                got = self.at(folder, *args)
                self.assertEqual((got.returncode, got.stdout), (want.returncode, want.stdout), got.stderr)
        return want

    def test_status_lists_the_slices(self):
        self.assertIn("001-01", self.same_everywhere("status").stdout)
        self.assertIn("001-01", self.same_everywhere("status", "--json").stdout)

    def test_lint_finds_a_broken_spec(self):
        self.write("docs/specs/001-a/slice-01-x.md", SLICE.format("bogus"))
        r = self.same_everywhere("lint")
        self.assertEqual(r.returncode, 1)
        self.assertIn("docs/specs/001-a/slice-01-x.md: LINT_STATUS", r.stdout)

    def test_a_path_given_to_lint_is_still_read_from_the_current_folder(self):
        self.write("docs/specs/001-a/slice-01-x.md", SLICE.format("bogus"))
        self.assertIn("001-a/slice-01-x.md: LINT_STATUS", self.at("docs/specs", "lint", "001-a").stdout)

    def test_a_proven_fix_is_proven_from_anywhere(self):
        self.good_fix()
        self.assertIn("Jig-Teeth: base:", self.same_everywhere("teeth", "--", *REAL).stdout)
        for args in (("check", "--turn"), ("check", "--pr", "--base-ref", "main")):
            self.assertEqual(self.same_everywhere(*args).stdout, "jig check: ok\n")

    def test_teeth_says_where_the_test_runs(self):
        self.good_fix()
        self.assertIn(f"from the repo root {self.dir}", self.at("sub", "teeth", "--", *REAL).stderr)
        self.assertNotIn("from the repo root", self.at("", "teeth", "--", *REAL).stderr)

    def test_the_unattended_stop_hook_accepts_a_proven_fix(self):
        self.g("config", "jig.enforce", "true")
        self.good_fix()
        for folder in ("", "sub"):
            r = self.at(folder, "hook", "stop", env=UNATTENDED, stdin=payload(cwd=os.path.join(self.dir, folder), session_id=folder))
            self.assertNotIn('"decision"', r.stdout, folder)
            os.unlink(os.path.join(self.dir, ".git", "jig-stop-state.json"))

    def test_a_subfolder_with_its_own_docs_is_read_there(self):
        """The nearest folder that holds specs is the one `status` and `lint` read."""
        self.write("part/docs/specs/002-b/spec.md", "---\nstatus: draft\n---\n")
        for folder in ("part", "part/docs"):
            self.assertIn("002-b", self.at(folder, "status").stdout)
            self.assertIn("LINT_NO_SLICES", self.at(folder, "lint").stdout)

    def test_a_subfolder_with_decisions_only_does_not_hide_the_specs(self):
        self.write("part/docs/decisions/adr-0001-x.md", "x\n")
        self.assertIn("001-01", self.at("part", "status").stdout)

    def test_a_relative_approval_file_is_named_from_the_current_folder(self):
        self.write("creds.txt", TOKEN_LINE + "\n")
        self.commit("chore: creds\n\nJig-Trivial: a fixture")
        self.assertBlocked(self.at("sub/deep", "check", "--turn"), "SECRET_COMMITTED")
        self.write("sub/deep/allow", f"creds.txt | secret-named assignment | {hashlib.sha256(TOKEN_LINE.encode()).hexdigest()} | a fixture\n")
        r = self.at("sub/deep", "check", "--turn", env={"JIG_SECRET_ALLOW_FILE": "allow"})
        self.assertNotIn("SECRET_COMMITTED", r.stderr)

    def test_a_current_folder_that_is_gone_does_not_crash(self):
        """A removed worktree: the commands that need no repo still work there."""
        for args in (["where"], ["tag", "task=docs"], ["lint", os.path.join(self.dir, "docs/specs")], ["status"]):
            with self.subTest(args=args):
                gone = tempfile.mkdtemp()
                cmd = shlex.join([sys.executable, str(JIG), *args])
                r = run(["sh", "-c", f'cd "{gone}" && rmdir "{gone}" && exec {cmd}'], self.dir,
                        env={"PYTHONPATH": ""})  # Python itself cannot start there with a relative one, as jig teeth's command may set
                self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)

    def test_outside_a_repo_the_current_folder_is_read(self):
        out = os.path.join(self.dir, "..", os.path.basename(self.dir) + "-plain")
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        os.makedirs(os.path.join(out, "docs/specs/003-c"))
        with open(os.path.join(out, "docs/specs/003-c/spec.md"), "w") as fh:
            fh.write("---\nstatus: draft\n---\n")
        self.assertIn("003-c", jig(out, "status").stdout)
        self.assertEqual(json.loads(jig(out, "status", "--json").stdout)["specs"][0]["id"], "003-c")


if __name__ == "__main__":
    unittest.main()
