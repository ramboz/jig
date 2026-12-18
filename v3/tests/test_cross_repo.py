"""Spec 147: work whose slice is in a workspace repo and whose code is in other repos."""
import json
import os
import re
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
                     "repos: [acme/app,]", "repos: [../app]", "repos: [acme/a b]", "repos: [acme/app:1]", "repos: [./x]", "repos: [acme/app", "repos: acme/app]"):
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


WS_SLICE = "---\nstatus: ready\n{line}---\n\n## Slice {sid} — x\n\n**Acceptance Criteria:**\n\n1. It works.\n"


class Workspace(Repo):  # 147-02: self.dir is the code repo; self.ws its workspace
    def setUp(self):
        super().setUp()
        self.g("remote", "add", "origin", "https://github.com/Acme/App.git")
        self.ws = os.path.join(os.path.dirname(self.dir), os.path.basename(self.dir) + "-ws")
        os.mkdir(self.ws)
        self.addCleanup(lambda: run(["rm", "-rf", self.ws], "/"))
        self.w("init", "-q", "-b", "main")
        for k, v in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
            self.w("config", k, v)
        self.ws_slice("147-02", "repos: [acme/app, acme/lib]")
        self.ws_slice("147-03", "repos: [acme/lib]")
        self.ws_slice("147-04", None)
        self.write("mod.py", "def add(a, b):\n    return a + b\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: add\n\nJig-Spec: 147-02")
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:147-02"])

    def w(self, *args):
        r = run(["git", "-C", self.ws, *args], "/")
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def ws_slice(self, sid, line, repo=None):
        repo = repo or self.ws
        n, m = sid.split("-")
        p = Path(repo, f"docs/specs/{n}-demo/slice-{m}-x.md")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(WS_SLICE.format(line=f"{line}\n" if line else "", sid=sid))
        run(["git", "-C", repo, "add", "-A"], "/")
        run(["git", "-C", repo, "commit", "-qm", f"docs: {sid}"], "/")

    def name(self, sid):
        self.g("commit", "-q", "--amend", "-m", f"feat: add\n\nJig-Spec: {sid}")
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:{sid}"])

    def check(self, mode="--turn", ws="ws", **env):
        if ws:
            env["JIG_WORKSPACE"] = self.ws if ws == "ws" else ws
        args = ("check", "--pr", "--base-ref", "main") if mode == "--pr" else ("check", "--turn")
        return self.jig(*args, env=env)

    def test_a_workspace_slice_naming_this_repo_passes(self):  # AC 1, 4
        for mode in ("--turn", "--pr"):
            r = self.check(mode)
            self.assertEqual((r.returncode, r.stdout), (0, "jig check: ok\n"), r.stderr)

    def test_git_config_names_the_workspace(self):  # AC 1
        self.g("config", "jig.workspace", self.ws)
        self.assertEqual(self.check(ws=None).returncode, 0)
        self.g("config", "jig.workspace", os.path.relpath(self.ws, self.dir))  # relative to the repo's top
        self.assertEqual(self.check(ws=None).returncode, 0)

    def test_no_workspace_behaves_as_today(self):  # AC 2
        r = self.check(ws=None)
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn("Jig-Spec names no slice file at HEAD: 147-02", r.stderr)
        self.assertNotIn("workspace", r.stderr)

    def test_a_local_slice_needs_no_workspace(self):  # AC 3
        self.write("docs/specs/147-demo/slice-02-x.md", WS_SLICE.format(line="", sid="147-02"))
        self.g("add", "-A")
        self.name("147-02")
        for ws in (None, "ws", "/nonexistent/ws"):
            with self.subTest(ws=ws):
                self.assertEqual(self.check("--pr", ws=ws).returncode, 0)

    def test_a_slice_for_other_repos_is_refused(self):  # AC 4
        for sid, names in (("147-03", "acme/lib"), ("147-04", "the workspace only")):
            with self.subTest(sid=sid):
                self.name(sid)
                r = self.check()
                self.assertBlocked(r, "NO_SUBJECT")
                self.assertIn(sid, r.stderr)
                self.assertIn(names, r.stderr)
                self.assertIn("github.com/acme/app", r.stderr)

    def test_which_repo_this_is(self):  # AC 5
        self.ws_slice("147-05", "repos: [ghe.example.com/acme/app]")
        self.name("147-05")
        self.assertBlocked(self.check(), "NO_SUBJECT")
        self.assertEqual(self.check(GITHUB_REPOSITORY="Acme/App", GITHUB_SERVER_URL="https://GHE.example.com").returncode, 0)
        self.assertEqual(self.check(GITHUB_REPOSITORY="Acme/App", GITHUB_SERVER_URL="https://ghe.example.com/").returncode, 0)
        self.assertBlocked(self.check(GITHUB_REPOSITORY="acme/app"), "NO_SUBJECT")  # github.com when no server URL
        self.g("remote", "set-url", "origin", "ssh://git@ghe.example.com:2222/acme/app.git/")
        self.assertEqual(self.check().returncode, 0)
        self.name("147-02")
        for url, ok in (("git@github.com:Acme/App.git", True), ("github.com:acme/app", True), ("git@github.com:123/app.git", False),
                        ("https://tok:s3cret@github.com/acme/app", True),
                        ("https://github.com/notacme/app.git", False), ("https://github.com/acme/app-x", False)):
            with self.subTest(url=url):
                self.g("remote", "set-url", "origin", url)
                r = self.check()
                self.assertEqual(r.returncode, 0 if ok else 1, r.stderr)
                self.assertNotIn("s3cret", r.stderr)

    def test_an_scp_owner_of_digits_is_no_port(self):  # AC 5
        self.ws_slice("147-08", "repos: [123/app]")
        self.name("147-08")
        self.g("remote", "set-url", "origin", "git@github.com:123/app.git")
        self.assertEqual(self.check().returncode, 0)
        self.g("remote", "set-url", "origin", "ssh://git@github.com:123/app.git")  # after a scheme it is a port
        self.assertBlocked(self.check(), "NO_SUBJECT")

    def test_read_before_any_teeth_command(self):  # AC 1
        marker = Path(self.ws + "-teeth-ran")
        self.addCleanup(lambda: marker.unlink(missing_ok=True))
        cmd = f"python3 -c \"open('{marker}', 'w')\""
        self.g("commit", "-q", "--amend", "-m", f"fix: add\n\nJig-Spec: 147-03\nJig-Bug: B1\nJig-Teeth: base:{self.root[:12]} cmd:{cmd}")
        for mode in ("--turn", "--pr"):
            self.assertBlocked(self.check(mode), "NO_SUBJECT")  # 147-03 is for acme/lib
            self.assertFalse(marker.exists())
        self.assertBlocked(self.check("--pr", ws="/nonexistent/ws"), "WORKSPACE_MISSING")
        self.assertFalse(marker.exists())

    def test_a_workspace_slice_with_a_non_ascii_name(self):  # AC 4: git would quote the name without -z
        p = Path(self.ws, "docs/specs/147-demo/slice-09-é.md")
        p.write_text(WS_SLICE.format(line="repos: [acme/app]\n", sid="147-09"))
        self.w("add", "-A")
        self.w("commit", "-qm", "docs: 147-09")
        self.name("147-09")
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_bad_entry_names_no_repo(self):  # AC 4, 5: a suffix match needs the lint shape
        self.ws_slice("147-07", "repos: [app]")
        self.name("147-07")
        self.assertBlocked(self.check(), "NO_SUBJECT")

    def test_no_origin_names_no_repo(self):  # AC 5
        self.g("remote", "remove", "origin")
        r = self.check()
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn("acme/app", r.stderr)

    def test_read_at_the_workspace_default_branch(self):  # AC 1, 6
        clone = self.ws + "-clone"
        self.addCleanup(lambda: run(["rm", "-rf", clone], "/"))
        run(["git", "clone", "-q", self.ws, clone], "/")
        for k, v in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")):
            run(["git", "-C", clone, "config", k, v], "/")
        self.ws_slice("147-06", "repos: [acme/app]", repo=clone)  # on the clone's HEAD, not on origin/HEAD
        self.name("147-06")
        r = self.check(ws=clone)
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn("147-06", r.stderr)
        self.assertIn("fetch", r.stderr)
        self.assertEqual(self.check(ws=self.ws).returncode, 1)  # not in the workspace at all either
        self.ws_slice("147-06", "repos: [acme/app]")  # on the workspace's own HEAD (no origin there)
        self.assertEqual(self.check(ws=self.ws).returncode, 0)
        self.assertEqual(self.check(ws=clone).returncode, 1)  # jig never fetches
        run(["git", "-C", clone, "fetch", "-q"], "/")
        self.assertEqual(self.check(ws=clone).returncode, 0)

    def test_nothing_in_the_workspace_runs(self):  # AC 1
        marker = Path(self.ws + "-ran")
        self.addCleanup(lambda: marker.unlink(missing_ok=True))
        self.w("config", "core.fsmonitor", f"touch {marker}; false")
        self.assertEqual(self.check().returncode, 0)
        self.assertFalse(marker.exists())

    def test_missing_workspace(self):  # AC 7
        os.mkdir(Path(self.dir, "empty"))  # inside the code repo: git would find the code repo itself
        for ws in ("/nonexistent/ws", os.path.join(self.dir, "empty")):
            with self.subTest(ws=ws):
                r = self.check("--pr", ws=ws)
                self.assertBlocked(r, "WORKSPACE_MISSING")
                self.assertIn("overhead", r.stderr)
                r = self.check("--turn", ws=ws)
                self.assertEqual((r.returncode, r.stdout), (0, "jig check: ok\n"), r.stderr)
                self.assertIn("workspace", r.stderr)
                self.assertIn("147-02", r.stderr)

    def test_ci_example_and_readme(self):  # AC 8, 9
        ci = (V3 / "ci" / "jig-check.yml").read_text()
        landed = (V3 / "ci" / "jig-landed.yml").read_text()
        self.assertIsNone(re.search(r"^\s+(?:run: )?python3 (?!-I )", landed, re.M))  # never the checkout's folder on the import path
        for step in landed.split("- name: ")[1:]:
            self.assertFalse("TOKEN:" in step and "status --json" in step, step)
        for s in ("# - uses: actions/checkout@v4", "path: .jig-workspace", "persist-credentials: false",
                  ".jig-workspace >> .git/info/exclude", "JIG_WORKSPACE", "only read"):
            self.assertIn(s, ci)
        readme = (V3 / "README.md").read_text()
        for s in ("JIG_WORKSPACE", "jig.workspace", "WORKSPACE_MISSING", "origin/HEAD"):
            self.assertIn(s, readme)
