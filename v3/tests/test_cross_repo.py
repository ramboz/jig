"""Spec 147: work whose slice is in a workspace repo and whose code is in other repos."""
import json
import os
import unittest
from pathlib import Path

from support import V3, Repo, run
from test_feature import SLICE, FeatureRepo


def with_repos(status, sid, line):
    return SLICE.format(status=status, sid=sid, name="x").replace(f"status: {status}\n", f"status: {status}\n{line}\n")


class ReposField(FeatureRepo):  # 147-01
    def lint(self):
        return self.jig("lint", "docs/specs")

    def slices(self):
        r = self.jig("status", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["specs"][0]["slices"]

    def test_good_shapes_lint_clean_and_read_in_file_order(self):  # AC 1, 3
        for line, want in (("repos: [acme/app, gitlab.example.com/acme/lib]", ["acme/app", "gitlab.example.com/acme/lib"]),
                           ("repos: Acme/App", ["acme/app"]),
                           ("repos: [ z_z/.github ,a-b/c.d ]", ["z_z/.github", "a-b/c.d"])):
            with self.subTest(line=line):
                self.set_slice(1, "ready", body=with_repos("ready", "001-01", line))
                r = self.lint()
                self.assertEqual((r.returncode, r.stdout), (0, "\n"))
                self.assertEqual(self.slices()[0]["repos"], want)

    def test_bad_shapes(self):  # AC 2
        for line in ("repos: []", "repos:", "repos: [acme]", "repos: [a/b/c/d]", "repos: [acme/app, acme/app]",
                     "repos: [acme/app,]", "repos: [../app]", "repos: [acme/a b]", "repos: [acme/app:1]", "repos: [./x]"):
            with self.subTest(line=line):
                self.set_slice(1, "ready", body=with_repos("ready", "001-01", line))
                r = self.lint()
                self.assertEqual(r.returncode, 1)
                self.assertIn("slice-01-a.md: LINT_REPOS", r.stdout)

    def test_no_repos_line(self):  # AC 2, 3
        self.assertEqual(self.lint().returncode, 0)
        self.assertEqual([x["repos"] for x in self.slices()], [None, None])

    def test_text_output_is_unchanged(self):  # AC 4
        before = (self.jig("status").stdout, self.jig("status", "--all").stdout)
        self.set_slice(1, "ready", body=with_repos("ready", "001-01", "repos: [acme/app]"))
        self.assertEqual((self.jig("status").stdout, self.jig("status", "--all").stdout), before)

    def test_documented(self):  # AC 3
        readme = (V3 / "README.md").read_text()
        self.assertIn("`repos`", readme)
        self.assertIn("LINT_REPOS", readme)
