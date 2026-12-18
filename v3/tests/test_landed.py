"""Spec 147-04: v3/tools/landed.py, the workspace flip lands last."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from support import V3, run

LANDED = V3 / "tools" / "landed.py"
SLICE = "---\nstatus: {status}\n{line}---\n\n## Slice {sid}\n"


class Landed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = os.path.realpath(tmp.name)
        self.ws = self.repo("ws")
        self.g(self.ws, "remote", "add", "origin", "git@github.com:Acme/WS.git")
        self.slices("ready")
        self.commit(self.ws, "docs: slices")
        self.g(self.ws, "checkout", "-qb", "flip")
        self.slices("done")
        self.commit(self.ws, "docs: flip\n\nJig-Spec: 147-01, 147-02, 147-03")
        self.clones = os.path.join(self.top, "clones")
        self.app = self.repo("clones/acme/app")
        self.lib = self.repo("clones/acme/lib")

    def g(self, cwd, *args):
        r = run(["git", "-C", cwd, *args], "/")
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def repo(self, rel):
        d = os.path.join(self.top, rel)
        os.makedirs(d)
        self.g(d, "init", "-q", "-b", "main")
        for k, v in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
            self.g(d, "config", k, v)
        self.commit(d, "init")
        return d

    def commit(self, d, msg):
        self.g(d, "add", "-A")
        self.g(d, "commit", "-q", "--allow-empty", "-m", msg)

    def slices(self, status):
        for sid, line in (("01", "repos: [acme/app, gitlab.example.com/acme/lib]"), ("02", "repos: [acme/app, acme/ws]"),
                          ("03", None)):
            p = Path(self.ws, f"docs/specs/147-x/slice-{sid}-x.md")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(SLICE.format(status=status, line=f"{line}\n" if line else "", sid=f"147-{sid}"))

    def landed(self, base="main", clones=None, **env):
        return run([sys.executable, "-I", str(LANDED), "--base", base, "--clones", clones or self.clones], self.ws, env)

    def test_all_landed(self):  # AC 1, 2, 3
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01,147-02")
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01\nJig-Review: pass tree:abc opus covers:147-01")
        r = self.landed()
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(r.stdout, "147-01: landed in acme/app, gitlab.example.com/acme/lib\n147-02: landed in acme/app\n")

    def test_a_repo_without_the_code(self):  # AC 3
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01")
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01 is next\n\nmore prose")  # not a closing trailer
        r = self.landed()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "147-01: gitlab.example.com/acme/lib has no commit naming it\n"
                                   "147-02: acme/app has no commit naming it\n")

    def test_reads_the_default_branch_only(self):  # AC 2
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.g(self.app, "checkout", "-qb", "side")
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01, 147-02")
        self.g(self.app, "checkout", "-q", "main")
        self.assertEqual(self.landed().returncode, 1)  # on a side branch: not landed
        clone = os.path.join(self.top, "c2/acme/app")
        run(["git", "clone", "-q", self.app, clone], "/")
        self.g(clone, "merge", "-q", "origin/side")  # on the clone's HEAD, not on its origin/HEAD
        os.symlink(self.lib, os.path.join(self.top, "c2/acme/lib"))
        self.assertEqual(self.landed(clones=os.path.join(self.top, "c2")).returncode, 1)
        self.g(self.app, "merge", "-q", "side")
        self.assertEqual(self.landed(clones=os.path.join(self.top, "c2")).returncode, 1)  # never fetches
        self.g(clone, "fetch", "-q")
        self.assertEqual(self.landed(clones=os.path.join(self.top, "c2")).returncode, 0)

    def test_a_missing_clone(self):  # AC 3
        run(["rm", "-rf", self.lib], "/")
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01, 147-02")
        r = self.landed()
        self.assertEqual(r.returncode, 2)
        self.assertIn("147-01: gitlab.example.com/acme/lib: no git checkout at", r.stdout)
        os.makedirs(self.lib)  # a plain folder inside no repo is no clone either
        self.assertEqual(self.landed().returncode, 2)

    def test_only_slices_flipped_since_the_base(self):  # AC 1
        self.assertEqual(self.landed(base="flip").stdout, "no slice with repos: flipped to done since flip\n")
        self.assertEqual(self.landed(base="flip").returncode, 0)
        self.assertEqual(self.landed(base="nope").returncode, 2)

    def test_the_workspace_is_known_from_github_repository(self):  # AC 1
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01,147-02")
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        r = self.landed(GITHUB_REPOSITORY="acme/other")  # then acme/ws is a code repo, and has no clone
        self.assertEqual(r.returncode, 2)
        self.assertIn("147-02: acme/ws: no git checkout", r.stdout)

    def test_a_slice_with_a_non_ascii_name(self):  # AC 1: never missed, so never a silent pass
        self.g(self.ws, "checkout", "-q", "main")
        p = Path(self.ws, "docs/specs/147-x/slice-04-é.md")
        p.write_text(SLICE.format(status="ready", line="repos: [acme/app]\n", sid="147-04"))
        self.commit(self.ws, "docs: 147-04")
        self.g(self.ws, "checkout", "-q", "flip")
        self.g(self.ws, "merge", "-q", "main")
        p.write_text(p.read_text().replace("status: ready", "status: done"))
        self.commit(self.ws, "docs: flip 147-04")
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01, 147-02")
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        r = self.landed()
        self.assertEqual((r.returncode, r.stdout.splitlines()[-1]), (1, "147-04: acme/app has no commit naming it"))

    def test_no_head_is_no_silent_pass(self):  # AC 3: a listing that fails never reads as "nothing flipped"
        self.g(self.ws, "checkout", "-q", "--orphan", "empty")
        r = self.landed()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("HEAD", r.stdout)
        self.assertNotIn("no slice", r.stdout)

    def test_a_slice_for_the_workspace_only(self):  # AC 1
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01")
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        p = Path(self.ws, "docs/specs/147-x/slice-02-x.md")
        p.write_text(p.read_text().replace("acme/app, acme/ws", "acme/ws"))
        self.commit(self.ws, "docs: ws only")
        r = self.landed()
        self.assertEqual(r.returncode, 0)
        self.assertIn("147-02: names only the workspace, nothing to check\n", r.stdout)

    def test_a_bad_entry_is_never_the_workspace(self):  # AC 2
        p = Path(self.ws, "docs/specs/147-x/slice-02-x.md")
        p.write_text(p.read_text().replace("acme/app, acme/ws", "ws"))
        self.commit(self.ws, "docs: bad")
        r = self.landed()
        self.assertEqual(r.returncode, 2)
        self.assertIn("147-02: bad repos entry 'ws'", r.stdout)

    def test_scp_owner_of_digits(self):  # AC 1: the workspace is 123/ws, not a port
        self.g(self.ws, "remote", "set-url", "origin", "git@github.com:123/ws.git")
        p = Path(self.ws, "docs/specs/147-x/slice-02-x.md")
        p.write_text(p.read_text().replace("acme/app, acme/ws", "123/ws"))
        self.commit(self.ws, "docs: digits")
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01")
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.assertIn("147-02: names only the workspace", self.landed().stdout)

    def test_bad_entries_are_refused(self):  # AC 2: never a path outside --clones
        p = Path(self.ws, "docs/specs/147-x/slice-02-x.md")
        p.write_text(p.read_text().replace("acme/ws", "../ws"))
        self.commit(self.ws, "docs: bad")
        r = self.landed()
        self.assertEqual(r.returncode, 2)
        self.assertIn("'../ws'", r.stdout)

    def test_outside_the_plugin(self):  # AC 5
        self.assertNotIn("plugin", LANDED.resolve().relative_to(V3).parts)
        src = LANDED.read_text()
        self.assertNotIn("import jig", src)
        self.assertNotIn("from jig", src)

    def test_ci_example(self):  # AC 4
        ci = (V3 / "ci" / "jig-landed.yml").read_text()
        for s in ("status --json", "landed.py", "--clones", "persist-credentials: false"):
            self.assertIn(s, ci)
        self.assertIn("Whether to make this a required check is the owner's call", ci)
