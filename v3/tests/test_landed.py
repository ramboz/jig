"""Spec 147-04: v3/tools/landed.py, the workspace flip lands last."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from support import V3, not_on_macos, run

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

    # Spec 150-01: landing judged by content through PR head refs (ADR-0084)

    def pr(self, d, n, files, msg="feat: a\n\nJig-Spec: 147-01, 147-02", base="main"):
        """A PR branch off `base` whose head is kept as refs/pull/<n>/head; the branch itself is deleted."""
        self.g(d, "checkout", "-qb", f"pr{n}", base)
        for name, body in files.items():
            if body is None:
                os.remove(os.path.join(d, name))
            else:
                Path(d, name).parent.mkdir(parents=True, exist_ok=True)
                Path(d, name).write_text(body)
        self.commit(d, msg)
        self.g(d, "update-ref", f"refs/pull/{n}/head", f"pr{n}")
        self.g(d, "checkout", "-q", base)
        self.g(d, "branch", "-qD", f"pr{n}")

    def squash(self, d, n, msg="feat: a (#{n})"):
        self.g(d, "merge", "-q", "--squash", f"refs/pull/{n}/head")
        self.commit(d, msg.format(n=n))

    def test_a_squash_without_trailers_is_landed(self):  # 150-01 AC 2, 5
        self.pr(self.app, 1, {"a.txt": "a\n", "src/é.py": "x = 1\n"})
        self.squash(self.app, 1)
        self.pr(self.lib, 1, {"b.txt": "b\n"}, msg="feat: b\n\nJig-Spec: 147-01")
        self.squash(self.lib, 1, msg="feat: b (#{n})\n\n* wip\n\n---------\n\nCo-authored-by: x <x@x>")
        r = self.landed()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertEqual(r.stdout, "147-01: landed in acme/app, gitlab.example.com/acme/lib\n147-02: landed in acme/app\n")

    def test_merge_and_rebase_merges_land_by_rule_1(self):  # 150-01 AC 1, 5
        self.pr(self.app, 1, {"a.txt": "a\n"})
        self.g(self.app, "merge", "-q", "--no-ff", "-m", "Merge pull request #1", "refs/pull/1/head")
        self.pr(self.lib, 2, {"b.txt": "b\n"}, msg="feat: b\n\nJig-Spec: 147-01")
        self.g(self.lib, "cherry-pick", "refs/pull/2/head")  # what a rebase merge leaves
        self.g(self.lib, "update-ref", "-d", "refs/pull/2/head")
        self.assertEqual(self.landed().returncode, 0)

    def test_a_pr_merged_only_in_part(self):  # 150-01 AC 3, 5
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        files = {f"f{i}.txt": f"{i}\n" for i in range(8)}
        self.pr(self.app, 3, files)
        self.g(self.app, "checkout", "-q", "refs/pull/3/head", "--", "f0.txt")
        self.commit(self.app, "feat: part (#3)")
        Path(self.app, "f1.txt").write_text("other\n")  # same path, another version
        self.commit(self.app, "feat: other")
        r = self.landed()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "147-01: acme/app: refs/pull/3/head is not on its default branch: "
                                   "f1.txt, f2.txt, f3.txt, f4.txt, f5.txt and 2 more\n"
                                   "147-02: acme/app: refs/pull/3/head is not on its default branch: "
                                   "f1.txt, f2.txt, f3.txt, f4.txt, f5.txt and 2 more\n")

    def test_an_unmerged_pr_is_not_landed(self):  # 150-01 AC 3, 5
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.pr(self.app, 4, {"a.txt": "a\n"})
        r = self.landed()
        self.assertEqual(r.returncode, 1)
        self.assertIn("147-01: acme/app: refs/pull/4/head is not on its default branch: a.txt\n", r.stdout)

    def test_a_later_change_does_not_undo_it(self):  # 150-01 AC 2, 5
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.pr(self.app, 5, {"a.txt": "a\n"})
        self.squash(self.app, 5)
        Path(self.app, "a.txt").write_text("changed later\n")
        self.commit(self.app, "fix: a")
        self.assertEqual(self.landed().returncode, 0)

    def test_deletions(self):  # 150-01 AC 2, 3: a deleted file counts when the tip lacks it
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        Path(self.app, "old.txt").write_text("old\n")
        self.commit(self.app, "chore: old")
        self.pr(self.app, 6, {"old.txt": None})
        r = self.landed()
        self.assertEqual(r.returncode, 1)
        self.assertIn("refs/pull/6/head is not on its default branch: old.txt (deleted)", r.stdout)
        self.squash(self.app, 6)
        self.assertEqual(self.landed().returncode, 0)

    def test_a_pr_that_changes_nothing_lands_nothing(self):  # 150-01 AC 3
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.pr(self.app, 7, {})
        self.assertEqual(self.landed().returncode, 1)

    def test_remote_branches_count_and_prose_does_not(self):  # 150-01 AC 2
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.pr(self.app, 8, {"a.txt": "a\n"}, msg="feat: a\n\nJig-Spec: 147-01, 147-02 next\n\nprose")
        self.squash(self.app, 8)
        self.assertEqual(self.landed().returncode, 1)  # no closing trailer names it
        self.g(self.app, "update-ref", "-d", "refs/pull/8/head")
        self.pr(self.app, 9, {"b.txt": "b\n"})
        self.g(self.app, "update-ref", "refs/remotes/origin/feature", "refs/pull/9/head")
        self.g(self.app, "update-ref", "-d", "refs/pull/9/head")
        self.squash_ref(self.app, "refs/remotes/origin/feature")
        self.assertEqual(self.landed().returncode, 0)

    def squash_ref(self, d, ref):
        self.g(d, "merge", "-q", "--squash", ref)
        self.commit(d, "feat: squashed")

    def test_never_fetches_a_missing_blob(self):  # 150-01 AC 4: a blobless clone reads trees only
        self.pr(self.app, 10, {"a.txt": "a\n"})
        self.squash(self.app, 10)
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.g(self.app, "config", "uploadpack.allowFilter", "true")
        c3 = os.path.join(self.top, "c3")
        clone = os.path.join(c3, "acme/app")
        run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", f"file://{self.app}", clone], "/")
        self.g(clone, "fetch", "-q", "--filter=blob:none", "origin", "+refs/pull/*/head:refs/pull/*/head")
        self.g(clone, "remote", "set-url", "origin", os.path.join(self.top, "gone"))  # any lazy fetch fails
        os.symlink(self.lib, os.path.join(c3, "acme/lib"))
        r = self.landed(clones=c3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        missing = self.g(clone, "rev-list", "--objects", "--missing=print", "--all")
        self.assertIn("?", missing)  # still blobless: nothing was fetched

    @not_on_macos
    def test_a_deleted_file_with_a_non_utf8_name(self):  # 150-01 AC 3: never counted as gone when it is not
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        name = os.fsencode(self.app) + b"/caf\xe9.txt"
        with open(name, "wb") as f:
            f.write(b"old\n")
        self.commit(self.app, "chore: old")
        self.g(self.app, "checkout", "-qb", "pr11")
        os.remove(name)
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01, 147-02")
        self.g(self.app, "update-ref", "refs/pull/11/head", "pr11")
        self.g(self.app, "checkout", "-q", "main")
        r = self.landed()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("(deleted)", r.stdout)

    def test_a_blob_only_a_merge_result_has(self):  # 150-01 AC 2: a conflict resolved in the merge commit
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.pr(self.app, 12, {"a.txt": "theirs\n"}, msg="feat: x")
        Path(self.app, "a.txt").write_text("ours\n")
        self.commit(self.app, "feat: ours")
        self.pr(self.app, 13, {"a.txt": "resolved\n"})  # 13 ships the file as the merge below resolves it
        self.g(self.app, "merge", "-q", "-s", "ours", "--no-commit", "refs/pull/12/head")
        Path(self.app, "a.txt").write_text("resolved\n")
        self.commit(self.app, "Merge pull request #12")
        self.assertEqual(self.landed().returncode, 0)

    def test_a_ref_naming_another_slice_is_never_diffed(self):  # 150-01 AC 2: cost stays with the flipped slices
        import importlib.util
        spec = importlib.util.spec_from_file_location("landed_under_test", LANDED)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.pr(self.app, 14, {"z.txt": "z\n"}, msg="feat: z\n\nJig-Spec: 999-01")  # unmerged, names another slice
        self.pr(self.app, 15, {"a.txt": "a\n"})  # unmerged, names 147-01 and 147-02
        calls, real = [], mod.git
        mod.git = lambda cwd, *args: calls.append(args) or real(cwd, *args)
        ids, refs = mod.named(self.app, {"147-01"})
        diffed = [a[-1] for a in calls if a[0] == "diff"]
        self.assertEqual(diffed, ["refs/pull/15/head"])  # refs/pull/14 is listed but never diffed
        self.assertEqual(set(refs), {"147-01"})  # 147-02 is named too, but not asked for
        self.assertEqual(refs["147-01"], [("refs/pull/15/head", ["a.txt"])])

    def test_only_the_first_parent_line_names_a_slice(self):  # 150-01 AC 2: a trailer merged in from elsewhere does not count
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.g(self.app, "checkout", "-qb", "other")
        Path(self.app, "other.txt").write_text("o\n")
        self.commit(self.app, "feat: other\n\nJig-Spec: 147-01, 147-02")
        self.g(self.app, "checkout", "-q", "main")
        self.g(self.app, "checkout", "-qb", "pr16")
        Path(self.app, "a.txt").write_text("a\n")
        self.commit(self.app, "feat: unrelated")
        self.g(self.app, "merge", "-q", "--no-ff", "-m", "Merge branch other", "other")
        self.g(self.app, "update-ref", "refs/pull/16/head", "pr16")
        self.g(self.app, "checkout", "-q", "main")
        self.g(self.app, "branch", "-qD", "pr16", "other")
        self.squash(self.app, 16)  # every file of the ref lands, but its own line never names the slice
        r = self.landed()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("147-01: acme/app has no commit naming it", r.stdout)

    def test_an_unrelated_ref_and_a_merge_request_head(self):  # 150-01 AC 2, 3
        self.commit(self.lib, "feat: b\n\nJig-Spec: 147-01")
        self.g(self.app, "checkout", "-q", "--orphan", "other")
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-01, 147-02")
        self.g(self.app, "update-ref", "refs/pull/15/head", "other")  # no fork: never landed
        self.g(self.app, "checkout", "-qf", "main")
        self.assertEqual(self.landed().returncode, 1)
        self.g(self.app, "update-ref", "-d", "refs/pull/15/head")
        self.pr(self.app, 16, {"a.txt": "a\n"})
        self.g(self.app, "update-ref", "refs/merge-requests/16/head", "refs/pull/16/head")
        self.g(self.app, "update-ref", "-d", "refs/pull/16/head")
        self.assertIn("refs/merge-requests/16/head is not on its default branch: a.txt", self.landed().stdout)
        self.squash_ref(self.app, "refs/merge-requests/16/head")
        self.assertEqual(self.landed().returncode, 0)

    def test_outside_the_plugin(self):  # AC 5
        self.assertNotIn("plugin", LANDED.resolve().relative_to(V3).parts)
        src = LANDED.read_text()
        self.assertNotIn("import jig", src)
        self.assertNotIn("from jig", src)

    def test_ci_example(self):  # AC 4
        ci = (V3 / "ci" / "jig-landed.yml").read_text()
        for s in ("status --json", "landed.py", "--clones", "persist-credentials: false",
                  "+refs/pull/*/head:refs/pull/*/head"):
            self.assertIn(s, ci)
        self.assertIn("Whether to make this a required check is the owner's call", ci)
