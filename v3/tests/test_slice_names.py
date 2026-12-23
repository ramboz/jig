"""B-slice-names: a letter after a slice's number is part of its id; a slice file whose name gives no id is never proven silently."""
import json
import re
import unittest
from pathlib import Path

import test_cost
import test_landed
from test_cost_records import problems
from test_feature import SLICE
from test_projects import ProjectRepo

ODD = ("001-a/slice-03.md", "001-a/slice-notes.md", "001-a/slice-03ab-x.md", "001-a/slice-03A-x.md", "001-a/slice-03.5-x.md",
       "001-a/Slice-03-x.md", "001-a/slice_03-x.md", "001-a/slice03-x.md", "001-a/slice 03-x.md", "001-a/slice.md", "001-a/slice.03-x.md", "001-a/slice(3).md",
       "001-a/slice\u201303-x.md", "other/slice-03-x.md")


class Names(ProjectRepo):
    projects = {"docs": "docs"}

    def put(self, rel, status):
        self.write(f"docs/specs/{rel}", SLICE.format(status=status, sid="x", name="x"))

    def start(self, *rels, status="ready"):
        """Commit the files on main, and start `fix` there again."""
        self.g("checkout", "-q", "main")
        for rel in rels:
            self.put(rel, status)
            if rel.startswith("other/"):
                self.write("docs/specs/other/spec.md", "---\nstatus: ready\n---\n")
        self.commit("docs: slices")
        self.g("checkout", "-q", "-B", "fix")

    def done(self, rel, *trailers):
        self.put(rel, "done")
        self.commit("feat: x", *trailers)

    def review(self, trailer, covers):
        self.amend_trailers([trailer, f"Jig-Review: pass tree:{self.tree()} opus covers:{covers}"])

    def test_a_lettered_slice_is_proven_by_its_own_id(self):
        self.start("001-a/slice-01a-x.md", "001-a/slice-01b-x.md")
        self.done("001-a/slice-01a-x.md")
        self.refused("NO_SUBJECT", "001-01a")
        self.review("Jig-Spec: 001-01a", "001-01")
        self.refused("REVIEW_COVERS", "001-01a")
        self.g("checkout", "-q", "-B", "fix", "main")
        self.done("001-a/slice-01a-x.md")
        self.review("Jig-Spec: 001-01", "001-01")  # the slice it was split from proves nothing about it
        self.refused("NO_SUBJECT", "001-01a", modes=(["--turn"], ["--pr", "--strict", "--base-ref", "main"]))
        self.g("checkout", "-q", "-B", "fix", "main")
        self.done("001-a/slice-01a-x.md")
        self.review("Jig-Spec: 001-01a", "001-01a")
        self.ok()

    def test_status_shows_letters_in_order(self):
        self.start("001-a/slice-01b-x.md", "001-a/slice-01a-x.md")
        out = self.jig("status", "--all").stdout
        self.assertEqual(re.findall(r"^  (\S+)", out, re.M), ["001-01", "001-01a", "001-01b", "001-02"])

    def test_a_lettered_slice_is_linted(self):
        self.write("docs/specs/002-b/spec.md", "---\nstatus: ready\n---\n")
        self.write("docs/specs/002-b/slice-01a-x.md", "---\nstatus: nope\n---\n")
        out = self.jig("lint").stdout
        self.assertIn("slice-01a-x.md: LINT_STATUS", out)
        self.assertNotIn("LINT_NO_SLICES", out)

    def test_a_name_with_no_id_cannot_become_done(self):
        for rel in ODD:
            with self.subTest(rel=rel):
                self.start(rel)
                for trailers in ((), ("Jig-Trivial: small",), ("Jig-Spec: 001-01",), (f"Jig-Spec: docs/specs/{rel}",)):
                    self.g("checkout", "-q", "-B", "fix", "main")
                    self.done(rel, *trailers)
                    if "Jig-Spec" in str(trailers):
                        self.review(trailers[0], trailers[0].split()[1])
                    self.refused("NO_SUBJECT", rel, modes=(["--turn"], ["--pr", "--strict", "--base-ref", "main"]))
                self.assertIn("slice-NN-name.md", self.jig("check", "--turn").stderr)

    def test_renaming_it_as_told_clears_the_refusal(self):  # in a later commit, on a branch that is pushed already
        self.start("001-a/slice-03.md")
        self.done("001-a/slice-03.md", "Jig-Spec: 001-03")
        self.refused("NO_SUBJECT", "slice-03.md")
        self.g("mv", "docs/specs/001-a/slice-03.md", "docs/specs/001-a/slice-03-x.md")
        self.commit("docs: rename")
        self.refused("REVIEW_MISSING")  # the new name is a flip like any other
        self.review("Jig-Spec: 001-03", "001-03")
        self.ok()

    def test_setting_it_back_clears_the_refusal(self):
        self.start("001-a/slice-03.md")
        self.done("001-a/slice-03.md")
        self.put("001-a/slice-03.md", "ready")
        self.commit("docs: undo")
        self.ok()
        self.done("001-a/slice-03.md")
        self.refused("NO_SUBJECT", "slice-03.md")

    def main_renames(self, old, new):
        self.g("checkout", "-q", "main")
        self.g("mv", f"docs/specs/{old}", f"docs/specs/{new}")
        self.commit("docs: rename")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-edit", "main")

    def test_a_rename_merged_in_is_no_way_out(self):  # git carries the unproven flip over to the new name
        for new, sid in (("001-a/slice-03-x.md", "001-03"), ("001-a/slice-03b.md", "001-a/slice-03b.md")):
            with self.subTest(new=new):
                self.start("001-a/slice-03.md")
                self.done("001-a/slice-03.md")
                self.main_renames("001-a/slice-03.md", new)
                self.refused("NO_SUBJECT", sid, modes=(["--turn"], ["--pr", "--strict", "--base-ref", "main"]))
                if sid == "001-03":  # and it can be proven under that name
                    self.write("docs/n.md", "n\n")
                    self.commit("docs: n")
                    self.review("Jig-Spec: 001-03", "001-03")
                    self.ok()

    def test_a_merge_can_flip_too(self):
        self.start("001-a/slice-03-x.md")
        self.write("docs/n.md", "n\n")
        self.commit("docs: n")
        self.g("checkout", "-q", "main")
        self.write("docs/m.md", "m\n")
        self.commit("docs: m")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-commit", "main")
        self.done("001-a/slice-03-x.md")
        self.refused("NO_SUBJECT", "001-03")

    def test_work_done_on_main_is_not_asked_for_again(self):
        self.start("001-a/slice-03-x.md")
        self.write("docs/n.md", "n\n")
        self.commit("docs: n")
        self.g("checkout", "-q", "main")
        self.done("001-a/slice-03-x.md")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-edit", "main")
        self.ok()
        self.ok(env={"JIG_BASE": self.g("rev-parse", "main^")})  # an older pin: the merge brought it, not this branch

    def test_a_name_with_an_id_stays_flipped_when_renamed(self):
        self.start("001-a/slice-03-x.md")
        self.done("001-a/slice-03-x.md")
        self.g("mv", "docs/specs/001-a/slice-03-x.md", "docs/specs/001-a/slice-04-x.md")
        self.commit("docs: rename", "Jig-Spec: 001-04")
        self.refused("NO_SUBJECT", "001-03")

    def test_lint_and_status_live_with_odd_files(self):
        self.start("001-a/slice-03-x.md")
        d = Path(self.dir, "docs/specs/001-a")
        (d / "slice.md").mkdir()
        (d / "slice-gone.md").symlink_to("nowhere.md")
        (d / "slice-notes.md").write_bytes(b"---\nstatus: ready\n---\n\xff\n")
        self.write("docs/specs/_template/slice-template.md", "---\nstatus: ready\n---\n")
        r = self.jig("lint")
        self.assertEqual((r.stdout.count("\n"), r.stderr), (1, ""), r.stdout)
        self.assertIn("docs/specs/001-a/slice-notes.md: LINT_SLICE_NAME", r.stdout)
        self.assertIn("  slice-notes.md  ready", self.jig("status").stdout)

    def test_lint_reports_a_name_with_no_id(self):
        for rel in ODD:
            with self.subTest(rel=rel):
                self.start(rel)
                r = self.jig("lint")
                self.assertEqual(r.returncode, 1)
                self.assertIn(f"docs/specs/{rel}: LINT_SLICE_NAME", r.stdout)
                self.g("rm", "-q", f"docs/specs/{rel}")

    def test_lint_needs_no_spec_file_to_report_it(self):
        self.put("002-b/slice-notes.md", "ready")
        self.assertIn("docs/specs/002-b/slice-notes.md: LINT_SLICE_NAME", self.jig("lint").stdout)

    def test_old_done_work_is_left_alone(self):  # renaming it would count as a new flip, so lint does not ask for that
        self.start("001-a/slice-03.md", status="done")
        self.assertNotIn("LINT_SLICE_NAME", self.jig("lint").stdout)
        self.write("docs/specs/001-a/slice-03.md", SLICE.format(status="done", sid="x", name="x") + "\nmore\n")
        self.commit("docs: a word")
        self.ok()

    def test_other_files_are_no_slices(self):
        for rel in ("001-a/reviews/slice-03.md", "001-a/slices.md", "001-a/slices-03-x.md", "001-a/notes.md", "slice-03.md"):
            with self.subTest(rel=rel):
                self.start(rel)
                self.assertNotIn("LINT_SLICE_NAME", self.jig("lint").stdout)
                self.done(rel)
                self.ok()

    def test_status_names_the_file(self):
        self.start("001-a/slice-notes.md")
        self.assertIn("  slice-notes.md  ready", self.jig("status").stdout)
        self.write("docs/specs/001-a/Slice_9.md", "---\nstatus: ready\n---\n")
        self.assertIn("  Slice_9.md  ready", self.jig("status").stdout)
        Path(self.dir, "docs/specs/001-a/Slice_9.md").unlink()
        rows = json.loads(self.jig("status", "--json").stdout)["specs"][0]["slices"]
        self.assertEqual([x["id"] for x in rows], ["001-01", "001-02", None])


class Workspace(test_landed.Landed):
    def test_landed_reads_letters(self):
        self.g(self.ws, "checkout", "-q", "main")
        p = Path(self.ws, "docs/specs/147-x/slice-04a-x.md")
        p.write_text(test_landed.SLICE.format(status="ready", line="repos: [acme/app]\n", sid="147-04a"))
        self.commit(self.ws, "docs: 147-04a")
        self.g(self.ws, "checkout", "-q", "-B", "flip")
        p.write_text(p.read_text().replace("status: ready", "status: done"))
        self.commit(self.ws, "docs: flip")
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-04")
        r = self.landed()
        self.assertEqual((r.returncode, r.stdout), (1, "147-04a: acme/app has no commit naming it\n"))
        self.commit(self.app, "feat: a\n\nJig-Spec: 147-04a")
        self.assertEqual(self.landed().returncode, 0)


for name in [n for n in dir(test_landed.Landed) if n.startswith("test_")]:
    setattr(Workspace, name, None)  # they run in their own file


class Cost(test_cost.Base):
    def test_letters_in_the_cost_report(self):
        for i, (ask, tool) in enumerate((
                ("go", ("edit", {"path": "docs/specs/001-a/slice-01a-x.md"})), ("build 001-01b", None),
                ("go", ("bash", {"command": "jig tag task=build item=001-01c"})), ("go", ("edit", {"path": "docs/specs/001-a/slice-01-x.md"})),
                ("see 001-01abc and 001-011", None), ("why does it take 100-20s for 300-40k rows at 640-48p", None),
                ("go", ("edit", {"path": "docs/specs/001-a/slice-01x.md"})))):
            s = self.log(f"s{i}", cwd="/w/none")
            s.ask(ask)
            s.call(1, *([tool] if tool else []))
            s.end()
        self.assertEqual({k.split(" @ ")[0]: v for k, v in self.by("ticket").items()},
                         {"001-01a": 1, "001-01b": 1, "001-01c": 1, "001-01": 2, "(none)": 2})
        self.assertEqual({k.split(" @ ")[0]: v for k, v in self.by("spec").items()}, {"spec 001": 5, "(none)": 2})
        recs = [json.loads(x) for x in self.cost("--records").stdout.splitlines()]
        self.assertEqual([p for x in recs for p in problems(x)], [])
        self.assertEqual({(x["slice"], x["ticket"]) for x in recs if x["slice"]},
                         {("001-01", t) for t in ("001-01", "001-01a", "001-01b", "001-01c")})


if __name__ == "__main__":
    unittest.main()
