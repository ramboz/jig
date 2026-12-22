"""Slice 157-03: a workspace repo whose slices are in listed projects: `jig check` in a code repo, landed.py and cost.py."""
import json
import os
import time
import unittest
from pathlib import Path

import test_cost
import test_cross_repo
import test_landed
from support import V3
from test_cost_records import problems

LIST = "one tracks/one\ntwo tracks/two\n"


def own_tests(cls):
    """Use a test class for its fixtures: its own tests run in their own file."""
    for name in dir(cls):
        if name.startswith("test_") and name not in vars(cls):
            setattr(cls, name, None)
    return cls


@own_tests
class Lookup(test_cross_repo.Workspace):
    def setUp(self):
        super().setUp()
        self.track("one", "001-01", "repos: [acme/app]")
        self.track("two", "001-01", "repos: [acme/lib]")
        self.track("two", "001-02", "repos: [acme/app]")
        self.list(LIST)

    def list(self, text):
        Path(self.ws, ".jig").mkdir(exist_ok=True)
        Path(self.ws, ".jig/projects").write_text(text)
        self.w("add", "-A")
        self.w("commit", "-qm", "chore: list")

    def track(self, name, sid, line):
        n, m = sid.split("-")
        p = Path(self.ws, f"tracks/{name}/specs/{n}-demo/slice-{m}-x.md")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(test_cross_repo.WS_SLICE.format(line=f"{line}\n", sid=sid))

    def test_a_slice_in_a_track_that_names_this_repo(self):  # AC 1
        for sid in ("one/001-01", "two/001-02", "one/001-01,two/001-02"):
            self.name(sid)
            for mode in ("--turn", "--pr"):
                with self.subTest(sid=sid, mode=mode):
                    r = self.check(mode)
                    self.assertEqual((r.returncode, r.stdout), (0, "jig check: ok\n"), r.stderr)

    def test_a_slice_in_a_track_for_another_repo(self):  # AC 1
        self.name("two/001-01")
        r = self.check()
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn("two/001-01 names repos acme/lib", r.stderr)

    def test_a_bare_id_is_refused_with_the_full_ones(self):  # AC 2
        for sid, words in (("001-01", "write one/001-01 or two/001-01"), ("001-02", "write two/001-02"), ("three/001-02", "write two/001-02")):
            with self.subTest(sid=sid):
                self.name(sid)
                r = self.check()
                self.assertBlocked(r, "NO_SUBJECT")
                self.assertIn(words, r.stderr)

    def test_only_listed_projects_count(self):  # AC 1
        self.name("147-02")  # in the workspace's docs/specs
        self.assertBlocked(self.check(), "NO_SUBJECT")
        self.list(LIST + "main docs\n")
        self.name("main/147-02")
        self.assertEqual(self.check().returncode, 0)

    def test_the_list_is_read_on_the_workspaces_default_branch(self):  # AC 1
        self.w("update-ref", "refs/remotes/origin/HEAD", "HEAD")
        self.list("one tracks/one\n")
        self.name("one/001-01")
        self.assertEqual(self.check().returncode, 0)
        self.w("update-ref", "refs/remotes/origin/HEAD", "HEAD")
        r = self.check()
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn("write 001-01", r.stderr)

    def test_a_list_that_cannot_be_read(self):
        self.list("one tracks/one\ntwo\n")
        self.name("one/001-01")
        for mode in ("--turn", "--pr"):
            r = self.check(mode)
            self.assertBlocked(r, "PROJECTS_INVALID")
            self.assertIn(self.ws, r.stderr)


@own_tests
class LandedByTrack(test_landed.Landed):
    def track(self, name, status):
        p = Path(self.ws, f"tracks/{name}/specs/001-a/slice-01-x.md")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(test_landed.SLICE.format(status=status, line="repos: [acme/app]\n", sid="001-01"))

    def list(self, text):
        Path(self.ws, ".jig").mkdir(exist_ok=True)
        Path(self.ws, ".jig/projects").write_text(text)

    def on(self, branch, **status):
        """Commit the given state of the tracks on `main` (both branches start there again) or `flip`."""
        self.g(self.ws, "checkout", "-q", branch)
        for name, s in status.items():
            self.track(name, s)
        self.commit(self.ws, "docs: tracks")
        if branch == "main":
            self.g(self.ws, "checkout", "-q", "-B", "flip")

    def test_a_flip_is_checked_by_its_tracks_id(self):  # AC 3
        self.list("# x\n" + LIST)
        self.on("main", one="ready", two="ready")
        self.on("flip", one="done", two="done")
        self.commit(self.app, "feat: a\n\nJig-Spec: one/001-01")
        r = self.landed()
        self.assertEqual((r.returncode, r.stdout), (1, "two/001-01: acme/app has no commit naming it\n"))
        self.commit(self.app, "feat: b\n\nJig-Spec: 001-01")
        self.assertEqual(self.landed().returncode, 1)
        self.commit(self.app, "feat: b\n\nJig-Spec: two/001-01")
        r = self.landed()
        self.assertEqual((r.returncode, r.stdout), (0, "one/001-01: landed in acme/app\ntwo/001-01: landed in acme/app\n"))

    def test_one_project_keeps_bare_ids(self):  # AC 3
        self.list("one tracks/one\n")
        self.on("main", one="ready")
        self.on("flip", one="done")
        self.assertEqual(self.landed().stdout, "001-01: acme/app has no commit naming it\n")
        self.commit(self.app, "feat: a\n\nJig-Spec: 001-01")
        self.assertEqual(self.landed().returncode, 0)

    def test_ids_are_the_ones_the_code_repos_saw(self):  # AC 3: a second project listed in the flip's own branch renames nothing
        self.list("one tracks/one\n")
        self.on("main", one="ready")
        self.g(self.ws, "checkout", "-q", "flip")
        self.list(LIST)
        self.on("flip", one="done", two="done")
        self.commit(self.app, "feat: a\n\nJig-Spec: 001-01")
        self.assertEqual(self.landed().stdout, "two/001-01: acme/app has no commit naming it\n")

    def test_dropping_the_project_hides_nothing(self):  # AC 3
        self.list(LIST)
        self.on("main", one="ready", two="ready")
        for text in ("two tracks/two\n", None):
            with self.subTest(text=text):
                self.g(self.ws, "checkout", "-q", "-B", "flip", "main")
                if text:
                    self.list(text)
                else:
                    os.unlink(os.path.join(self.ws, ".jig/projects"))
                self.on("flip", one="done")
                self.assertEqual(self.landed().stdout, "one/001-01: acme/app has no commit naming it\n")

    def test_a_list_that_cannot_be_read(self):
        for text in ("one tracks/one\ntwo\n", "one /tracks/one\n", "one tracks/One\n", "one tracks/one/specs\n", "one x/../tracks/one\n"):
            with self.subTest(text=text):
                self.g(self.ws, "checkout", "-q", "main")
                self.list(text)
                self.on("main", one="ready")
                self.on("flip", one="done")
                r = self.landed()
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(".jig/projects", r.stdout)


    def test_a_bad_list_at_the_base_can_be_repaired(self):
        self.list("one .tracks/one\ntwo\n")
        self.on("main", one="ready")
        self.g(self.ws, "checkout", "-q", "flip")
        self.list("one tracks/one\n")
        self.on("flip", one="done")
        r = self.landed()
        self.assertEqual(r.stdout, "001-01: acme/app has no commit naming it\n")
        self.assertIn("cannot read 1 line of .jig/projects at main", r.stderr)

    def test_a_folder_whose_name_starts_with_a_dot(self):
        self.list("one .tracks/one\nall .\n")
        os.makedirs(os.path.join(self.ws, ".tracks/one"))
        Path(self.ws, ".tracks/one/x.md").write_text("x\n")
        self.on("main")
        p = Path(self.ws, "specs/001-a/slice-01-x.md")
        p.parent.mkdir(parents=True)
        p.write_text(test_landed.SLICE.format(status="done", line="repos: [acme/app]\n", sid="001-01"))
        self.on("flip")
        self.assertEqual(self.landed().stdout, "all/001-01: acme/app has no commit naming it\n")


class CostByTrack(test_cost.Base):  # AC 4
    def setUp(self):
        super().setUp()
        self.ws = os.path.join(os.path.realpath(self.home), "ws")
        os.makedirs(os.path.join(self.ws, ".jig"))
        self.list(LIST)

    def list(self, text):
        Path(self.ws, ".jig/projects").write_text(text)

    def by(self, dim, *args):
        return {k.split(" @ ")[0]: v for k, v in super().by(dim, *args).items()}

    def session(self, sid, *tools, ask="go", cwd=None):
        s = self.log(sid, cwd=cwd or self.ws)
        s.ask(ask)
        s.call(1, *tools)
        s.end()

    @staticmethod
    def edit(path):
        return "edit", {"path": path, "new_str": "x"}

    def test_files_in_two_tracks(self):
        rel = "tracks/{}/specs/001-a/slice-01-x.md"
        self.session("s1", self.edit(os.path.join(self.ws, rel.format("one"))))
        self.session("s2", self.edit(rel.format("two")))
        self.session("s3", self.edit(rel.format("two")), cwd=self.ws + "/.claude/worktrees/gone")
        self.session("s4", ("bash", {"command": "cat specs/001-a/slice-01-x.md"}), cwd=self.ws + "/tracks/one")
        self.session("s5", self.edit(rel.format("three")))
        self.assertEqual(self.by("ticket"), {"one/001-01": 2, "two/001-01": 2, "(none)": 1})
        self.assertEqual(self.by("spec"), {"spec one/001": 2, "spec two/001": 2, "(none)": 1})
        self.list("one tracks/one\n")  # read at report time, also with a cache
        self.assertEqual(self.by("ticket"), {"001-01": 2, "(none)": 3})

    def test_a_path_inside_a_longer_text(self):
        """What a prompt or a written file puts right before the path does not hide it, listed or not."""
        for before in ("\n", "\t", "@", "**", "[", "[x](", "#", "!", "see ", '"', "`", "./"):
            with self.subTest(before=before):
                self.home = os.path.join(self.ws, str(ord(before[0])) + str(len(before)))
                os.mkdir(self.home)
                for i, path in enumerate(("docs/specs/001-a/slice-01-x.md", "tracks/one/specs/001-a/slice-01-x.md", "tracks/two/specs/001-a/slice-01-x.md")):
                    self.session(f"s{i}", ("task", {"prompt": f"Review:{before}{path}\nReport."}))
                self.assertEqual(self.by("ticket"), {"001-01": 1, "one/001-01": 1, "two/001-01": 1})

    def test_a_long_session_is_not_slow(self):
        s = self.log("s1", cwd=self.ws)
        s.ask("go")
        for _ in range(3000):
            s.call(1, ("view", {"path": "tracks/one/specs/001-a/slice-01-x.md"}))
        s.end()
        at = time.monotonic()
        self.assertEqual(self.by("ticket"), {"one/001-01": 3000})
        self.assertLess(time.monotonic() - at, 8)  # about 1 s; 17 s when each call worked out each file's project again

    def test_a_cached_log_reads_the_list_again(self):
        self.session("s1", self.edit("tracks/one/specs/001-a/slice-01-x.md"))
        cache = os.path.join(self.home, "cache")
        self.assertEqual(self.by("ticket", "--cache", cache), {"one/001-01": 1})
        self.list("one tracks/one\n")
        self.assertEqual(self.by("ticket", "--cache", cache), {"001-01": 1})

    def test_tags_and_trailers(self):
        self.session("s1", ("bash", {"command": "jig tag task=build item=one/001-01"}))
        self.session("s2", ("bash", {"command": 'git commit -m "feat: x\n\nJig-Spec: two/001-01"'}), cwd="/w/app")  # a code repo has no list
        self.assertEqual(self.by("ticket"), {"one/001-01": 1, "two/001-01": 1})

    def test_requests_name_a_project_only_when_it_is_listed(self):
        self.session("s1", ask="build one/001-01")
        self.session("s2", ask="look at branch hopper/001-01")
        self.session("s3", ("bash", {"command": 'git commit -m "feat(two/001-01): 001-01"'}))
        self.session("s4", ask="build one/001-01", cwd="/w/shop")
        self.assertEqual(self.by("ticket"), {"one/001-01": 1, "001-01": 2, "two/001-01": 1})

    def test_no_list_reads_docs_only(self):  # AC 5
        os.unlink(os.path.join(self.ws, ".jig/projects"))
        self.session("s1", self.edit("docs/specs/001-a/slice-01-x.md"))
        self.session("s2", self.edit("tracks/one/specs/001-a/slice-01-x.md"))
        self.session("s3", self.edit("docs/bugs/007-x.md"))
        self.assertEqual(self.by("ticket"), {"001-01": 1, "(none)": 1, "bug 007": 1})

    def test_records_stay_valid(self):
        self.session("s1", self.edit("tracks/one/specs/001-a/slice-01-x.md"))
        self.session("s2", self.edit("docs/specs/002-a/slice-01-x.md"))
        r = self.cost("--records")
        recs = [json.loads(x) for x in r.stdout.splitlines()]
        self.assertEqual([p for x in recs for p in problems(x)], [])
        self.assertEqual({(x["jig_project"], x["spec"], x["slice"], x["ticket"]) for x in recs},
                         {("one", "001", "001-01", "one/001-01"), (None, "002", "002-01", "002-01")})
        self.assertIn("`jig_project`", (V3 / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
