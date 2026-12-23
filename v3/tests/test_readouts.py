"""Spec 139: machine-readable status and check, and the release link."""
import json
import os
import sys
import unittest
from pathlib import Path

from support import V3, run
from test_feature import SLICE, FeatureRepo


class StatusJson(FeatureRepo):  # 139-01
    def data(self, *args):
        r = self.jig("status", "--json", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_fields_and_values(self):  # AC 1
        self.build(1)
        self.review("001-01")
        d = self.data()
        self.assertEqual(d["version"], 1)
        (spec,) = d["specs"]
        self.assertEqual(spec, {"project": None, "id": "001-demo", "path": "docs/specs/001-demo/spec.md", "status": "ready",
                                "release": None, "slices": spec["slices"]})
        self.assertEqual(spec["slices"], [
            {"id": "001-01", "path": "docs/specs/001-demo/slice-01-a.md", "status": "done", "repos": None,
             "spec_trailer": True, "review": "pass"},
            {"id": "001-02", "path": "docs/specs/001-demo/slice-02-b.md", "status": "ready", "repos": None,
             "spec_trailer": False, "review": None}])

    def test_a_failed_review_reads_fail(self):  # AC 1
        self.build(1, done=False)
        self.review("001-01", verdict="fail")
        self.assertEqual(self.data()["specs"][0]["slices"][0]["review"], "fail")

    def test_any_other_verdict_reads_fail(self):  # AC 1: review is only "pass", "fail" or null
        self.build(1, done=False)
        for verdict, want in (("needs-changes", "fail"), ("PASS", "fail"), ("pass", "pass")):
            with self.subTest(verdict=verdict):
                self.g("commit", "-q", "--allow-empty", "-m",
                       f"chore: review\n\nJig-Review: {verdict} tree:{self.tree()} opus covers:001-01")
                self.assertEqual(self.data()["specs"][0]["slices"][0]["review"], want)
        self.assertIn("reviewed:pass", self.jig("status").stdout)  # text keeps the verdict as written

    def test_release_and_odd_statuses(self):  # AC 1, 2
        self.write("docs/specs/002-x/spec.md", "---\nstatus: DRAFT\nrelease: jig-v3\n---\n")
        self.write("docs/specs/002-x/slice-01-y.md", "no frontmatter\n")
        spec = self.data()["specs"][1]
        self.assertEqual((spec["id"], spec["status"], spec["release"]), ("002-x", "draft", "jig-v3"))
        self.assertEqual(spec["slices"][0]["status"], "?")

    def test_every_slice_in_number_order_whatever_all_says(self):  # AC 2
        self.write("docs/specs/000-old/spec.md", "---\nstatus: done\n---\n")
        self.write("docs/specs/000-old/slice-01-z.md", "---\nstatus: done\n---\n")
        for args in ((), ("--all",)):
            d = self.data(*args)
            self.assertEqual([s["id"] for s in d["specs"]], ["000-old", "001-demo"])
            self.assertEqual([x["id"] for s in d["specs"] for x in s["slices"]], ["000-01", "001-01", "001-02"])

    def test_no_specs(self):  # AC 3
        self.g("rm", "-rq", "docs/specs/001-demo")
        self.assertEqual(self.data(), {"version": 1, "specs": []})

    def test_text_output_is_unchanged(self):  # AC 5
        self.build(1)
        self.review("001-01")
        self.assertEqual(self.jig("status").stdout,
                         "  001-01  done   spec-trailer reviewed:pass  (001-demo)\n  001-02  ready  (001-demo)\n")
        self.assertEqual(self.jig("status", "--all").stdout,
                         "001-demo: ready\n  001-01  done   spec-trailer reviewed:pass\n  001-02  ready\n")

    def test_fields_are_documented(self):  # AC 4
        readme = (Path(__file__).resolve().parent.parent / "README.md").read_text()
        for field in ("version", "specs", "id", "path", "status", "release", "slices", "spec_trailer", "review"):
            self.assertIn(f"`{field}`", readme)


class CheckJson(FeatureRepo):  # 139-02
    def check(self, mode, *extra):
        r = self.jig("check", mode, "--json", *extra)
        return r, json.loads(r.stdout)

    def test_ok(self):  # AC 1
        self.build(1)
        self.review("001-01")
        for mode in ("--turn", "--pr"):
            with self.subTest(mode=mode):
                r, d = self.check(mode)
                self.assertEqual((r.returncode, d), (0, {"version": 1, "ok": True, "gaps": []}))
                self.assertIn("jig check: base ", r.stderr)  # AC 2: progress still on stderr

    def test_blocked(self):  # AC 1, 2
        self.build(1, trailer=False)
        for mode in ("--turn", "--pr"):
            with self.subTest(mode=mode):
                r, d = self.check(mode)
                self.assertEqual(r.returncode, 1)
                self.assertEqual({k: d[k] for k in ("version", "ok", "code", "kind")},
                                 {"version": 1, "ok": False, "code": "NO_SUBJECT", "kind": "overhead"})
                self.assertIn("Jig-Spec", d["detail"])
                self.assertEqual(r.stderr.strip().splitlines()[-1].split()[:3], ["jig", "check:", "BLOCK"])

    def test_without_json_unchanged(self):  # AC 3
        self.build(1, trailer=False)
        r = self.jig("check", "--turn")
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.g("commit", "-q", "--amend", "-m", "feat: slice 1\n\nJig-Spec: 001-01")
        self.review("001-01")
        self.assertEqual(self.jig("check", "--turn").stdout, "jig check: ok\n")


class ReleaseLink(FeatureRepo):  # 139-03
    def spec(self, release):
        line = "" if release is None else f"release: {release}\n"
        self.write("docs/specs/001-demo/spec.md", f"---\nstatus: ready\n{line}---\n\n# Spec 001\n")

    def lint(self, *paths):
        return self.jig("lint", *(paths or ("docs/specs",)))

    def test_no_release_lints_as_today(self):  # AC 1
        self.spec(None)
        self.assertEqual(self.lint().returncode, 0)

    def test_a_slug_must_name_a_release_plan(self):  # AC 2
        self.spec("jig-v3")
        r = self.lint()
        self.assertEqual(r.returncode, 1)
        self.assertIn("docs/specs/001-demo/spec.md: LINT_RELEASE", r.stdout)
        self.assertIn("docs/releases/jig-v3.md", r.stdout)
        self.write("docs/releases/jig-v3.md", "# plan\n")
        self.assertEqual(self.lint().returncode, 0)
        self.assertEqual(self.lint("docs/specs/001-demo/spec.md").returncode, 0)  # a file path finds the root too
        self.assertEqual(self.jig("lint", os.path.join(self.dir, "docs/specs")).returncode, 0)  # and an absolute one

    def test_bad_slugs(self):  # AC 3
        self.write("docs/releases/x.md", "# plan\n")
        self.write("docs/x.md", "# not a release plan, but ../x would reach it\n")
        self.write("docs/releases/a/b.md", "# nor is a nested file\n")
        for slug in ("", "../x", "a/b", "x.md", "X Y", "-"):
            with self.subTest(slug=slug):
                self.spec(slug)
                self.assertIn("LINT_RELEASE", self.lint().stdout)

    def test_a_slice_release_is_ignored(self):  # AC 4
        self.set_slice(1, "ready", body=SLICE.format(status="ready", sid="001-01", name="a").replace(
            "status: ready\n", "status: ready\nrelease: nowhere\n"))
        self.assertEqual(self.lint().returncode, 0)


class OwnSpecsLink(unittest.TestCase):  # 139-03 AC 5
    def test_v3_specs_name_their_release(self):
        root = Path(__file__).resolve().parents[2]
        specs = [root / "docs/specs" / d for d in ("132-v3-poc", "133-v3-build-out", "134-workflow-additions-and-cost",
                                                   "135-turn-check-progress", "136-board-status-drift", "137-jig-on-v3",
                                                   "138-unattended-stop", "139-factory-readouts")]
        for d in specs:
            self.assertIn("\nrelease: jig-v3\n", (d / "spec.md").read_text(), d.name)
        r = run([sys.executable, str(V3 / "plugin" / "bin" / "jig"), "lint", *map(str, specs)], str(root))
        self.assertEqual((r.stderr, r.returncode in (0, 1)), ("", True))  # it ran; other rules may fire (deviation)
        self.assertNotIn("LINT_RELEASE", r.stdout)
