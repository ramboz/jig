"""Spec 154-01: a review is stale when this branch's own commits changed something after it."""
import os
import shutil
import sys
import unittest
from pathlib import Path

from support import V3, run
from test_feature import SLICE, FeatureRepo

sys.path.insert(0, str(V3 / "plugin"))
from jig.gitx import own_commits, remerge  # noqa: E402

PR = ("check", "--pr", "--base-ref", "main")
LIB = "def a():\n    return 1\n" + "\n" * 20 + "def z():\n    return 1\n"


class Stale(FeatureRepo):
    def setUp(self):
        super().setUp()
        self.g("checkout", "-q", "main")
        self.commit("lib", lib__py=LIB)
        self.g("checkout", "-q", "-B", "fix")
        self.root = self.sha()
        self.write("lib.py", LIB.replace("def a():\n    return 1", "def a():\n    return 2"))
        self.build(1, done=False)
        self.review("001-01")

    def commit(self, msg, **files):
        for name, text in files.items():
            head, _, ext = name.rpartition("__")
            self.write(head.replace("__", "/") + "." + ext, text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def on(self, branch, msg, **files):
        self.g("checkout", "-q", branch)
        self.commit(msg, **files)
        self.g("checkout", "-q", "fix")

    def merge(self):
        return run(["git", "merge", "-q", "--no-edit", "main"], self.dir).returncode

    def flip(self):
        self.set_slice(1, "done")
        self.commit("docs: done\n\nJig-Spec: 001-01")

    def results(self):
        """The codes of --pr against main, and of --turn from the base at the start of the work."""
        out = []
        for args, env in ((PR, None), (("check", "--turn"), {"JIG_BASE": self.root})):
            r = self.jig(*args, env=env)
            out.append("ok" if r.returncode == 0 else r.stderr.split("BLOCK ", 1)[1].split()[0])
        return out

    def test_merging_the_base_keeps_the_review(self):  # AC 1, 3: there is no remote here
        self.on("main", "theirs", other__py="x = 1\n", lib__py=LIB.replace("def z():\n    return 1", "def z():\n    return 3"))
        self.g("merge", "-q", "--no-edit", "main")
        self.assertIn("return 2", self.g("show", "HEAD:lib.py"))
        self.assertIn("return 3", self.g("show", "HEAD:lib.py"))  # a reviewed file, changed by the merge
        self.assertEqual(self.results(), ["ok", "ok"])
        self.flip()
        self.assertEqual(self.results(), ["ok", "ok"])
        self.commit("feat: more\n\nJig-Spec: 001-01", feat1__py="def f1():\n    return 9\n")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_the_default_branch_on_origin(self):  # AC 3
        origin = self.dir + "/.git/origin.git"
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.on("main", "theirs", other__py="x = 1\n")
        self.g("push", "-q", "origin", "main")
        self.g("merge", "-q", "--no-edit", "origin/main")
        self.assertEqual(self.results(), ["ok", "ok"])
        self.on("main", "only here, not pushed", more__py="x = 1\n")
        self.g("merge", "-q", "--no-edit", "main")
        self.assertEqual(self.results()[1], "REVIEW_STALE")  # with a remote, the local main is not the base branch

    def test_code_edited_in_the_merge(self):  # AC 2
        self.on("main", "theirs", lib__py=LIB.replace("def a():\n    return 1", "def a():\n    return 5"))
        run(["git", "merge", "-q", "main"], self.dir)  # a conflict
        self.commit("merge", lib__py=LIB.replace("def a():\n    return 1", "def a():\n    return 7"))
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_code_slipped_into_a_clean_merge(self):  # AC 2
        self.on("main", "theirs", other__py="x = 1\n")
        self.g("merge", "-q", "--no-commit", "--no-ff", "main")
        self.commit("merge", sneaky__py="x = 1\n")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_a_branch_that_has_not_landed(self):  # AC 2
        self.g("branch", "theirs", "main")
        self.on("theirs", "theirs", other__py="x = 1\n")
        self.g("merge", "-q", "--no-edit", "theirs")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_work_on_main_itself(self):  # AC 2: main holds the branch's own commits, so it is no base to leave out
        self.g("checkout", "-q", "-B", "main", "fix")
        self.assertEqual(self.results()[1], "ok")
        self.commit("feat: more\n\nJig-Spec: 001-01", more__py="x = 1\n")
        self.assertEqual(self.results()[1], "REVIEW_STALE")

    def test_a_file_name_git_quotes(self):  # AC 2
        for name in ("caf\u00e9 \"x\".py", "evil.py "):
            with self.subTest(name=name):
                self.write(name, "x = 1\n")
                self.commit("feat: more\n\nJig-Spec: 001-01")
                self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)
                self.g("reset", "-q", "--keep", "HEAD^")

    def test_a_file_the_merge_moves(self):  # AC 2: the base renamed its folder
        self.g("config", "merge.directoryRenames", "true")
        self.on("main", "folder", x__a__py="a = 1\n")
        self.assertEqual(self.merge(), 0)
        self.review("001-01")
        self.commit("feat: more\n\nJig-Spec: 001-01", x__new__py="x = 1\n")
        self.g("checkout", "-q", "main")
        self.g("mv", "x", "y")
        self.commit("move")
        self.g("checkout", "-q", "fix")
        self.assertEqual(self.merge(), 0)
        self.assertTrue(Path(self.dir, "y/new.py").exists())
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def move_on_main(self, old, new):
        self.g("checkout", "-q", "main")
        Path(self.dir, new).parent.mkdir(parents=True, exist_ok=True)
        self.g("mv", old, new)
        self.commit(f"move {old}")
        self.g("checkout", "-q", "fix")
        self.assertEqual(self.merge(), 0)

    def test_any_other_change_also_a_document(self):  # AC 2
        for name in ("README__md", "docs__run__py", "docs__specs__note__md", "CHANGELOG__md"):
            with self.subTest(name=name):
                self.commit("docs: a line", **{name: "a\n"})
                self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)
                self.g("reset", "-q", "--keep", "HEAD^")

    def test_a_conflict_in_a_document(self):  # AC 2
        self.commit("docs: ours\n\nJig-Spec: 001-01", notes__md="ours\n")
        self.review("001-01")
        self.on("main", "theirs", notes__md="theirs\n")
        self.assertNotEqual(self.merge(), 0)
        self.g("checkout", "-q", "--ours", "notes.md")
        self.commit("merge")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_a_side_branch_edits_a_document_that_is_code_here(self):  # AC 2
        self.on("main", "docs", docs__run__py="a = 1\n" * 9)
        self.merge()
        self.g("branch", "side")
        self.move_on_main("docs/run.py", "src/run.py")
        self.review("001-01")
        self.on("side", "docs: one line", docs__run__py="a = 1\n" * 9 + "evil = 1\n")
        self.g("merge", "-q", "--no-edit", "side")
        self.assertIn("evil", Path(self.dir, "src/run.py").read_text())
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_the_base_moves_a_spec_after_its_status_changed(self):  # AC 1, 6
        self.on("main", "docs", docs__specs__n__md="---\nstatus: ready\n---\n" + "n\n" * 9)
        self.merge()
        self.review("001-01")
        self.commit("docs: done", docs__specs__n__md="---\nstatus: done\n---\n" + "n\n" * 9)
        self.move_on_main("docs/specs/n.md", "docs/specs/m.md")
        self.assertEqual(self.results(), ["ok", "ok"])

    def test_after_the_branch_landed_by_a_merge_commit(self):  # AC 1
        origin = self.dir + "/.git/origin.git"
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.on("main", "theirs", other__py="x = 1\n")
        self.merge()
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--no-ff", "--no-edit", "fix")
        self.g("push", "-q", "origin", "main")
        self.g("checkout", "-q", "fix")
        self.assertEqual(self.results()[1], "ok")
        self.flip()
        self.assertEqual(self.results()[1], "ok")
        self.commit("feat: more\n\nJig-Spec: 001-01", more__py="x = 1\n")
        self.assertEqual(self.results()[1], "REVIEW_STALE")

    def test_dropping_what_the_base_brought_in_before_the_landing(self):  # AC 2
        origin = self.dir + "/.git/origin.git"
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.on("main", "theirs", other__py="x = 1\n")
        self.merge()
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--no-ff", "--no-edit", "fix")
        self.g("push", "-q", "origin", "main")
        self.g("checkout", "-q", "fix")
        self.g("rm", "-q", "other.py")
        self.commit("chore: drop")
        self.assertEqual(self.g("rev-parse", "HEAD^{tree}"), self.g("rev-parse", "HEAD~2^{tree}"))  # the reviewed tree again
        self.assertEqual(self.results()[1], "REVIEW_STALE")

    def test_a_conflict_git_names_no_file_for(self):  # AC 2: the base splits a folder the branch adds to
        self.on("main", "folder", **{f"x__{n}__py": "x = 1\n" for n in "abcd"})
        self.merge()
        self.commit("feat: more\n\nJig-Spec: 001-01", x__new__py="x = 1\n")
        self.review("001-01")
        self.g("checkout", "-q", "main")
        for n, to in zip("abcd", "yyzz"):
            Path(self.dir, to).mkdir(exist_ok=True)
            self.g("mv", f"x/{n}.py", f"{to}/{n}.py")
        self.commit("split")
        self.g("checkout", "-q", "fix")
        self.assertNotEqual(self.merge(), 0)
        self.commit("merge")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_a_status_set_in_the_merge(self):  # AC 1, 6
        self.on("main", "theirs", other__py="x = 1\n")
        self.g("merge", "-q", "--no-commit", "--no-ff", "main")
        self.flip()
        self.assertEqual(len(self.g("log", "-1", "--format=%P").split()), 2)
        self.assertEqual(self.results(), ["ok", "ok"])

    def test_the_pr_base_is_the_one_given(self):  # AC 3
        self.g("branch", "rel", "main")
        self.on("main", "theirs", other__py="x = 1\n")
        self.merge()
        self.assertEqual(self.jig(*PR).returncode, 0)
        self.assertBlocked(self.jig("check", "--pr", "--base-ref", "rel"), "REVIEW_STALE")

    def test_only_the_default_branch_on_origin(self):  # AC 3
        origin = self.dir + "/.git/origin.git"
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.g("branch", "develop", "main")
        self.on("main", "not on develop", other__py="x = 1\n")
        self.g("push", "-q", "origin", "main", "develop")
        self.g("remote", "set-head", "origin", "develop")
        self.g("merge", "-q", "--no-edit", "origin/main")
        self.assertEqual(self.results()[1], "REVIEW_STALE")

    def without(self, word):
        """--pr with a git that fails when `word` is among its arguments."""
        old = Path(self.dir, ".git", "old-git")
        old.mkdir(exist_ok=True)
        (old / "git").write_text(f'#!/bin/sh\ncase " $* " in *" {word} "*) exit 129;; esac\nexec {shutil.which("git")} "$@"\n')
        (old / "git").chmod(0o755)
        return self.jig(*PR, env={"PATH": f"{old}:{os.environ['PATH']}"})

    def test_a_git_that_cannot_redo_a_merge(self):  # AC 5
        self.on("main", "theirs", other__py="x = 1\n")
        self.merge()
        r = self.without("merge-tree")
        self.assertBlocked(r, "REVIEW_STALE")
        self.assertIn("git cannot show", r.stderr)

    def test_a_git_that_cannot_list_the_commits(self):  # AC 5
        self.assertEqual(self.without("no-such-word").returncode, 0)
        r = self.without("--topo-order")
        self.assertBlocked(r, "REVIEW_STALE")
        self.assertIn("git cannot list", r.stderr)

    def reviewed_documents(self):
        row = "| [001](001-x/spec.md) | x | ready | a note |\n"
        self.commit("docs: more\n\nJig-Spec: 001-01", docs__specs__README__md=row, docs__specs__n__md="---\nstatus: ready\nkind: a\n---\nAC 1\n",
                    docs__specs__crlf__md="")
        Path(self.dir, "docs/specs/crlf.md").write_bytes(b"---\r\nstatus: ready\r\n---\r\nAC 1\r\n")
        self.commit("docs: line ends\n\nJig-Spec: 001-01")
        self.review("001-01")
        return row

    def test_a_status_and_nothing_else(self):  # AC 6
        row = self.reviewed_documents()
        self.commit("docs: done", docs__specs__README__md=row.replace("ready", "**DONE**"),
                    docs__specs__n__md="---\nstatus: IN_PROGRESS\nkind: a\n---\nAC 1\n")
        Path(self.dir, "docs/specs/crlf.md").write_bytes(b"---\r\nstatus: done\r\n---\r\nAC 1\r\n")
        self.commit("docs: done too")
        self.assertEqual(self.results(), ["ok", "ok"])

    def test_more_than_a_status(self):  # AC 2, 6
        row = self.reviewed_documents()
        note, board = Path(self.dir, "docs/specs/n.md"), Path(self.dir, "docs/specs/README.md")
        text = note.read_text()

        def link(p):
            p.unlink()
            p.symlink_to("crlf.md")

        def link_to_the_same_text(p):
            p.unlink()
            os.symlink(text.replace("ready", "done"), p)
        edits = {
            "executable": lambda: note.chmod(0o755),
            "executable board": lambda: board.chmod(0o755),
            "a link": lambda: link(note),
            "a link for a board": lambda: link(board),
            "a link whose target is the text": lambda: link_to_the_same_text(note),
            "line ends": lambda: note.write_bytes(text.replace("\n", "\r\n").encode()),
            "line ends of the board": lambda: board.write_bytes(row.replace("\n", "\r\n").encode()),
            "no last line end": lambda: note.write_text(text[:-1]),
            "a blank last line": lambda: note.write_text(text + "\n"),
            "no last line end on the board": lambda: board.write_text(row[:-1]),
            "words after the status": lambda: note.write_text(text.replace("ready", "ready. AC 1 no longer applies")),
            "a second status": lambda: note.write_text(text.replace("kind", "status: done\nkind")),
            "an empty status": lambda: note.write_text(text.replace("status: ready", "status: ")),
            "an empty status and a blank line": lambda: note.write_text(text.replace("status: ready", "status: \n")),
            "no status": lambda: note.write_text(text.replace("status: ready\n", "")),
            "another key": lambda: note.write_text(text.replace("kind: a", "kind: b")),
            "a note on the board": lambda: board.write_text(row.replace("a note", "another")),
        }
        for name, edit in edits.items():
            with self.subTest(name):
                edit()
                self.commit("docs: edit")
                got = self.jig(*PR)
                self.g("reset", "-q", "--keep", "HEAD^")  # first, so one failure does not reach the next case
                self.assertBlocked(got, "REVIEW_STALE")

    def test_a_link_changed_after_the_review(self):  # AC 6: what it points to reads like a status
        link = Path(self.dir, "docs/specs/link.md")
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to("---\nstatus: ready\n---")
        self.commit("docs: link\n\nJig-Spec: 001-01")
        self.review("001-01")
        link.unlink()
        link.symlink_to("---\nstatus: done\n---")
        self.commit("docs: edit")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_deleting_what_the_base_added(self):  # AC 2
        self.on("main", "theirs", t__py="x = 1\n")
        self.merge()
        self.g("rm", "-q", "t.py")
        self.commit("chore: drop\n\nJig-Spec: 001-01")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)
        self.assertIn(f"commit {self.sha()[:12]} changed t.py", self.jig(*PR).stderr)

    def test_any_conflict_in_code(self):  # AC 2, whichever side is kept, also one with no conflict markers
        start = self.sha()
        for keep in ("ours", "theirs"):
            with self.subTest(keep=keep):
                self.g("reset", "-q", "--keep", start)
                self.g("checkout", "-q", "-B", "main", self.root)
                self.commit("theirs", lib__py=LIB.replace("def a():\n    return 1", "def a():\n    return 5"))
                self.g("checkout", "-q", "fix")
                self.assertNotEqual(self.merge(), 0)
                self.g("checkout", "-q", f"--{keep}", "lib.py")
                self.commit("merge")
                self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)
        self.g("reset", "-q", "--keep", start)
        self.g("rm", "-q", "lib.py")
        self.commit("feat: drop\n\nJig-Spec: 001-01")
        self.review("001-01")
        self.assertNotEqual(self.merge(), 0)  # main edited what the branch deleted
        self.commit("merge")
        self.assertTrue(Path(self.dir, "lib.py").exists())
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_a_merge_that_drops_the_bases_work(self):  # AC 2
        self.on("main", "theirs", other__py="x = 1\n")
        self.g("merge", "-q", "--no-edit", "-s", "ours", "main")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_the_base_changed_the_slice_and_the_board(self):  # AC 1, 6
        row = "| [00{0}](00{0}-x/spec.md) | x | {1} | |\n"
        self.on("main", "board", docs__specs__README__md=row.format(1, "ready"))
        self.merge()
        self.review("001-01")
        self.on("main", "more", docs__specs__README__md=row.format(1, "ready") + row.format(2, "ready"),
                **{self.slice_path(1).replace("/", "__").replace(".", "__"): SLICE.format(status="ready", sid="001-01", name="a") + "\nA note.\n"})
        self.assertEqual(self.merge(), 0)
        p = Path(self.dir, self.slice_path(1))
        p.write_text(p.read_text().replace("status: ready", "status: done"))
        self.commit("docs: done\n\nJig-Spec: 001-01", docs__specs__README__md=row.format(1, "DONE") + row.format(2, "ready"))
        self.assertEqual(self.results(), ["ok", "ok"])

    def test_a_submodule_git_is_told_to_ignore(self):  # AC 2
        self.write(".gitmodules", '[submodule "s"]\n\tpath = s\n\turl = ./s\n\tignore = all\n')
        self.g("add", "-A")
        self.g("update-index", "--add", "--cacheinfo", f"160000,{self.root},s")
        self.g("commit", "-qm", "feat: sub\n\nJig-Spec: 001-01")
        self.review("001-01")
        self.assertEqual(self.jig(*PR).returncode, 0)
        self.g("update-index", "--cacheinfo", f"160000,{self.sha()},s")
        self.g("commit", "-qm", "feat: bump\n\nJig-Spec: 001-01")
        self.assertBlocked(self.jig(*PR), "REVIEW_STALE")

    def test_the_base_in_force(self):  # AC 3
        self.g("branch", "rel", "main")
        self.on("rel", "theirs", other__py="x = 1\n")
        self.g("merge", "-q", "--no-edit", "rel")
        self.assertEqual(self.results()[1], "REVIEW_STALE")
        self.jig("base", "rel")
        self.assertEqual(self.jig("check", "--turn").returncode, 0)

    def test_code_put_back_as_reviewed(self):  # AC 2: the tree is the reviewed one again
        self.commit("feat: more\n\nJig-Spec: 001-01", more__py="x = 1\n")
        self.g("revert", "--no-edit", "HEAD")
        self.assertEqual(self.results(), ["ok", "ok"])

    def test_nothing_can_be_left_out_by_a_setting_or_a_heading(self):  # AC 4
        self.g("config", "jig.reviewIgnorePath", "*")
        self.commit("feat: more\n\nJig-Spec: 001-01", more__py="x = 1\n")
        r = self.jig(*PR, env={"JIG_REVIEW_IGNORE_PATHS": "*"})
        self.assertBlocked(r, "REVIEW_STALE")
        self.g("reset", "-q", "--keep", "HEAD^")
        self.write(self.slice_path(1), SLICE.format(status="ready", sid="001-01", name="a") + "\n## Deviation log\n- note 1\n")
        self.commit("docs: note")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_no_text_names_what_is_gone(self):  # AC 4
        for p in [*V3.glob("plugin/**/*.md"), *V3.glob("plugin/jig/*.py"), *filter(Path.is_file, V3.glob("ci/**/*")), V3 / "README.md"]:
            for word in ("reviewIgnorePath", "JIG_REVIEW_IGNORE", "deviation"):
                self.assertNotIn(word, p.read_text(), p)

    def test_when_git_cannot_tell(self):  # AC 5
        self.assertIsNone(own_commits(self.dir, "0" * 40, self.root, None))
        self.assertEqual(own_commits(self.dir, "HEAD", self.root, None), [])
        self.assertIsNone(remerge(self.dir, "HEAD", "0" * 40))


if __name__ == "__main__":
    unittest.main()
