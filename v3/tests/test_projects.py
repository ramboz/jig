"""Spec 157: jig projects that live in a subfolder, listed in `.jig/projects`."""
import os
import unittest

from support import V3, Repo
from test_feature import SLICE

LIST = ".jig/projects"


class ProjectRepo(Repo):
    """main lists `projects`, each with slices 001-01 and 001-02 `ready`; branch `fix` is checked out."""
    projects = {"cwv": "docs/opportunities/cwv"}

    def setUp(self):
        super().setUp()
        self.g("checkout", "-q", "main")
        if self.projects:
            self.list(self.projects)
        for folder in self.projects.values():
            self.write(f"{folder}/specs/001-a/spec.md", "---\nstatus: ready\n---\n\n# Spec 001\n")
            for n in (1, 2):
                self.slice(folder, n)
        self.commit("docs: specs")
        self.root = self.sha()
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")

    def list(self, projects):
        self.write(LIST, "# name  folder\n\n" + "".join(f"{n}  {f}\n" for n, f in projects.items()))

    def slice(self, folder, n=1, status="ready", more=""):
        self.write(f"{folder}/specs/001-a/slice-0{n}-x.md", SLICE.format(status=status, sid=f"001-0{n}", name="x") + more)

    def commit(self, msg, *trailers):
        self.g("add", "-A")
        self.g("commit", "-q", "--allow-empty", "-m", "\n".join([msg, "", *trailers]))

    def flip(self, folder, *ids, n=1, review=True):
        """One commit that flips a slice to done, with a `Jig-Spec` and a review of `ids`."""
        self.slice(folder, n, "done")
        self.commit("feat: x", *[f"Jig-Spec: {','.join(ids)}"] * bool(ids))
        if ids and review:
            self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:{','.join(ids)}"])

    def ok(self, **kw):
        for mode in (["--turn"], ["--pr", "--base-ref", "main"]):
            with self.subTest(mode=mode):
                r = self.jig("check", *mode, **kw)
                self.assertEqual((r.returncode, r.stdout), (0, "jig check: ok\n"), r.stderr)

    def refused(self, code, *words, modes=(["--turn"], ["--pr", "--base-ref", "main"])):
        for mode in modes:
            with self.subTest(mode=mode):
                r = self.jig("check", *mode)
                self.assertBlocked(r, code)
                for w in words:
                    self.assertIn(w, r.stderr)


class OneProject(ProjectRepo):
    folder = "docs/opportunities/cwv"

    def test_a_flip_needs_proof(self):  # AC 1
        self.flip(self.folder)
        self.refused("NO_SUBJECT", "001-01")

    def test_a_proven_flip_passes(self):  # AC 1
        self.flip(self.folder, "001-01")
        self.ok()

    def test_a_flip_needs_a_review(self):  # AC 1
        self.flip(self.folder, "001-01", review=False)
        self.refused("REVIEW_MISSING")

    def test_a_trailer_that_names_no_slice_is_refused(self):  # AC 1
        self.flip(self.folder, "001-01", "001-07")
        self.refused("NO_SUBJECT", "names no slice file at HEAD: 001-07")

    def test_the_prefixed_id_is_refused_with_the_right_one(self):
        self.flip(self.folder, "cwv/001-01")
        self.refused("NO_SUBJECT", "cwv/001-01", "write 001-01", modes=(["--turn"],))

    def test_a_status_change_keeps_the_review(self):  # AC 3
        self.write("feat.py", "x = 1\n")
        self.commit("feat: x", "Jig-Spec: 001-01")
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:001-01"])
        self.slice(self.folder, 1, "done")
        self.commit("docs: done", "Jig-Spec: 001-01")
        self.ok()
        self.slice(self.folder, 1, "done", more="3. More.\n")
        self.commit("docs: more", "Jig-Spec: 001-01")
        self.refused("REVIEW_STALE", "changed docs/opportunities/cwv/specs/001-a/slice-01-x.md")

    def test_a_folder_listed_at_neither_end_is_not_read(self):
        self.write("docs/specs/001-r/slice-01-x.md", SLICE.format(status="done", sid="001-01", name="x"))
        self.commit("docs: a second specs folder")
        self.ok()

    def test_dropping_the_project_hides_nothing(self):  # AC 4
        for how in ("line", "file"):
            with self.subTest(how=how):
                self.g("checkout", "-q", "-B", "fix", "main")
                if how == "line":
                    self.list({"other": "docs"})
                else:
                    os.unlink(os.path.join(self.dir, LIST))
                self.flip(self.folder)
                self.refused("NO_SUBJECT", "cwv/001-01")
                self.g("checkout", "-q", "-B", "fix", "main")
                if how == "line":
                    self.list({"other": "docs"})
                else:
                    os.unlink(os.path.join(self.dir, LIST))
                self.flip(self.folder, "cwv/001-01")
                self.ok()

    def test_a_moved_project_does_not_share_ids_with_its_old_folder(self):  # AC 4
        self.list({"cwv": "docs/new"})
        self.slice("docs/new", 1, "done")
        self.flip(self.folder, "001-01")
        self.refused("NO_SUBJECT", "cwv/001-01")

    def test_a_base_branch_that_listed_the_project_since(self):  # AC 4: the branch does not know the list yet
        self.g("checkout", "-q", "main")
        self.list({"cwv": self.folder, "two": "two"})
        self.commit("chore: list two")
        self.g("checkout", "-q", "fix")
        self.flip("two")
        self.refused("NO_SUBJECT", "two/001-01", modes=(["--pr", "--base-ref", "main"],))

    def test_a_project_with_no_specs_yet(self):  # AC 9
        self.list({**self.projects, "new": "tracks/new"})
        self.write("tracks/new/README.md", "x\n")
        self.commit("chore: list it", "Jig-Trivial: lists a project")
        self.ok()
        self.g("branch", "-f", "main")
        self.g("checkout", "-q", "main")
        self.g("checkout", "-q", "-B", "fix")
        self.flip("tracks/new")
        self.refused("NO_SUBJECT", "new/001-01")

    def test_a_listed_folder_that_is_not_there_is_said(self):
        self.list({**self.projects, "new": "tracks/nwe"})
        self.commit("chore: list it", "Jig-Trivial: lists a project")
        r = self.jig("check", "--turn")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("tracks/nwe", r.stderr)


class NoList(ProjectRepo):
    projects = {}

    def test_a_branch_that_adds_the_list_is_checked_by_it(self):  # AC 5
        self.list({"one": "tracks/one"})
        self.flip("tracks/one")
        self.refused("NO_SUBJECT", "001-01")
        self.amend_trailers(["Jig-Spec: 001-01", f"Jig-Review: pass tree:{self.tree()} opus covers:001-01"])
        self.ok()

    def test_adding_a_list_does_not_hide_a_flip_in_the_old_folder(self):  # AC 4
        self.list({"one": "tracks/one"})
        self.slice("tracks/one")
        self.write("docs/specs/001-r/slice-01-x.md", SLICE.format(status="done", sid="001-01", name="x"))
        self.commit("feat: x", "Jig-Spec: 001-01")
        self.refused("NO_SUBJECT", "docs/001-01")

    def test_listing_the_old_folder_gives_it_a_name(self):
        self.list({"main": "docs", "one": "tracks/one"})
        self.write("docs/specs/001-r/slice-01-x.md", SLICE.format(status="done", sid="001-01", name="x"))
        self.slice("tracks/one")
        self.commit("feat: x", "Jig-Spec: main/001-01")
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:main/001-01"])
        self.ok()

    def test_a_branch_cannot_exempt_its_own_code(self):  # AC 6
        self.list({"lib": "lib"})
        self.write("lib/specs/tool.py", "x = 1\n")
        self.commit("chore: x", "Jig-Trivial: lists a project")
        self.g("commit", "-q", "--amend", "-m", "chore: x")
        self.refused("NO_SUBJECT", "work changed")
        self.g("rm", "-q", "--cached", LIST)
        self.g("commit", "-q", "--amend", "-m", "chore: x")
        self.g("clean", "-q", "--force", LIST)
        self.refused("NO_SUBJECT", "work changed")

    def test_a_list_that_cannot_be_read_is_refused(self):  # AC 7
        for text, words in {"one tracks/one x\n": "line 1", "one\n": "line 1", "# x\n\nOne tracks/one\n": "line 3", "a_b x\n": "a_b",
                            "a x\na y\n": "line 2", "a x\nb x\n": "line 2", "a x\nb x/specs/y\n": "line 2", "a x/decisions\nb x\n": "line 2",
                            "a /x\n": "/x", "a x/../../y\n": "..", "a ..\n": "..", "a specs\nb .\n": "line 2",
                            "": "no project", "# none\n": "no project"}.items():
            with self.subTest(text=text):
                self.g("checkout", "-q", "-B", "fix", "main")
                self.write(LIST, text)
                self.commit("chore: x", "Jig-Trivial: a list")
                self.refused("PROJECTS_INVALID", LIST, words)
                self.assertBlocked(self.jig("check", "--pr", strict=False), "PROJECTS_INVALID")  # no gap a user may accept
                r = self.jig("lint")
                self.assertEqual(r.returncode, 1)
                self.assertIn("LINT_PROJECTS", r.stdout)
                self.assertIn(words, r.stdout)

    def test_lint_wants_the_folder_to_exist(self):  # AC 7
        self.write("tracks/one/README.md", "x\n")
        os.symlink("one", os.path.join(self.dir, "tracks/link"))
        for folder, code in (("tracks/one", 0), ("./tracks/one/", 0), (".", 0), ("tracks/two", 1), ("tracks/ONE", 1), ("tracks/link", 1),
                             ("mod.py", 1)):
            with self.subTest(folder=folder):
                self.list({"one": folder})
                r = self.jig("lint")
                self.assertEqual(r.returncode, code, r.stdout)
                self.assertEqual("line 3" in r.stdout, bool(code))

    def test_a_bad_list_at_the_base_can_be_repaired(self):  # AC 7
        self.g("checkout", "-q", "main")
        self.write(LIST, "one tracks/one\ntwo\n")
        self.commit("chore: a bad list")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.refused("PROJECTS_INVALID")
        self.list({"one": "tracks/one"})
        self.commit("chore: repair", "Jig-Trivial: repairs the list")
        self.ok()

    def test_the_repos_top_folder_can_be_a_project(self):
        self.list({"all": "."})
        self.write("specs/001-a/slice-01-x.md", SLICE.format(status="done", sid="001-01", name="x"))
        self.commit("feat: x")
        self.refused("NO_SUBJECT", "001-01")

    def test_the_owner_guards_the_list(self):  # AC 10
        self.assertRegex((V3 / "ci/CODEOWNERS.example").read_text(), r"(?m)^/\.jig/projects +@OWNER$")


class TwoProjects(ProjectRepo):
    projects = {"one": "tracks/one", "two": "tracks/two"}

    def test_each_flip_needs_its_own_projects_trailer(self):  # AC 2
        self.flip("tracks/one", "one/001-01")
        self.ok()
        self.flip("tracks/two", "one/001-01")
        self.refused("NO_SUBJECT", "two/001-01")

    def test_the_review_covers_by_project(self):  # AC 2
        self.slice("tracks/one", 1, "done")
        self.flip("tracks/two", "one/001-01", "two/001-01")
        self.ok()
        self.g("commit", "-q", "--amend", "-m", "feat: x\n\nJig-Spec: one/001-01,two/001-01\n"
               f"Jig-Review: pass tree:{self.tree()} opus covers:one/001-01")
        self.refused("REVIEW_COVERS", "two/001-01")

    def test_a_bare_id_is_refused_with_the_full_ones(self):  # AC 2
        self.flip("tracks/one", "001-01")
        self.refused("NO_SUBJECT", "one/001-01 or two/001-01", modes=(["--turn"],))

    def test_a_slice_done_on_the_base_branch(self):
        self.flip("tracks/one", "one/001-01")
        self.g("checkout", "-q", "main")
        self.slice("tracks/two", 1, "done")
        self.commit("docs: two is done")
        self.g("checkout", "-q", "fix")
        self.ok()  # two's 001-01 is another slice
        self.g("checkout", "-q", "main")
        self.slice("tracks/one", 1, "done", more="x\n")
        self.commit("docs: one is done")
        self.g("checkout", "-q", "fix")
        self.refused("SLICE_ALREADY_DONE", "one/001-01", modes=(["--pr", "--base-ref", "main"],))

    def test_what_is_code(self):  # AC 6
        for path, code in (("tracks/one/specs/001-a/shot.png", False), ("tracks/one/decisions/x.svg", False), ("tracks/one/tool.py", True),
                           ("tracks/one/other/specs/tool.py", True), ("tracks/three/specs/tool.py", True)):
            with self.subTest(path=path):
                self.g("checkout", "-q", "-B", "fix", "main")
                self.write(path, "x\n")
                self.commit("chore: x")
                r = self.jig("check", "--turn")
                self.assertEqual(r.returncode, int(code), r.stderr)

    def test_a_plugins_manual_is_product_but_a_projects_spec_is_not(self):  # AC 6, spec 143
        self.g("checkout", "-q", "main")
        self.write(".claude-plugin/plugin.json", "{}\n")
        self.commit("chore: a plugin")
        for path, code in (("tracks/one/specs/001-a/spec.md", False), ("tracks/one/guide.md", True)):
            with self.subTest(path=path):
                self.g("checkout", "-q", "-B", "fix", "main")
                self.write(path, "x\n")
                self.commit("docs: x")
                self.assertEqual(self.jig("check", "--turn").returncode, int(code))


if __name__ == "__main__":
    unittest.main()
