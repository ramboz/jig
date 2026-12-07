"""Adopter launch repair: a launch-owned, immutable runtime overlay. No model call, no credential, no network."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adopter_launch as al  # noqa: E402
import c3_driver as d  # noqa: E402
import isolation  # noqa: E402

A_SNAP = Path(os.environ.get("V3POC_A_SNAPSHOT", "")) if os.environ.get("V3POC_A_SNAPSHOT") else None
SANDBOX = Path("/usr/bin/sandbox-exec")
PY = al.selected_python()


def tiny_snapshot(root: Path) -> Path:
    snap = root / "snap"
    (snap / ".plugin").mkdir(parents=True)
    (snap / ".plugin" / "plugin.json").write_text('{"name": "jig", "version": "9.9.9"}')
    (snap / ".github" / "skills" / "spec-workflow").mkdir(parents=True)
    (snap / ".github" / "skills" / "spec-workflow" / "workflow.py").write_text("print('wf-ok')\n")
    (snap / ".github" / "scripts").mkdir(parents=True)
    return snap


class Layout(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="v3p-al-", dir="/tmp")).resolve()
        self.addCleanup(shutil.rmtree, self.t, True)
        self.snap = tiny_snapshot(self.t)
        self.chome = self.t / "copilot-home"
        self.repo = self.t / "ws" / "repo"
        self.chome.mkdir()
        self.repo.mkdir(parents=True)

    def plan(self):
        return al.plan_overlay(copilot_home=self.chome, repo=self.repo, snapshot=self.snap)


class TestOverlayPlan(Layout):
    def test_plan_enumerates_exactly_two_symlinks(self):
        entries = self.plan()
        self.assertEqual([(e["path"], e["target"]) for e in entries], [
            (self.chome / "installed-plugins" / "_direct" / "jig", self.snap),
            (self.repo / "skills", self.snap / ".github" / "skills")])

    def test_apply_creates_symlinks_and_leaves_snapshot_bytes(self):
        before = d._tree_hash(self.snap)
        al.apply_overlay(self.plan())
        self.assertEqual(os.readlink(self.repo / "skills"), str(self.snap / ".github" / "skills"))
        self.assertTrue((self.chome / "installed-plugins" / "_direct" / "jig" / ".plugin" / "plugin.json").is_file())
        self.assertEqual(d._tree_hash(self.snap), before)

    def test_apply_refuses_a_target_collision_and_writes_nothing(self):
        (self.repo / "skills").mkdir()
        with self.assertRaises(al.OverlayRefusal):
            al.apply_overlay(self.plan())
        self.assertFalse((self.chome / "installed-plugins").exists())

    def test_apply_refuses_a_plugin_collision(self):
        (self.chome / "installed-plugins" / "_direct" / "jig").mkdir(parents=True)
        with self.assertRaises(al.OverlayRefusal):
            al.apply_overlay(self.plan())
        self.assertFalse((self.repo / "skills").exists())

    def test_plan_refuses_a_missing_snapshot_skills_dir(self):
        shutil.rmtree(self.snap / ".github" / "skills")
        with self.assertRaises(al.OverlayRefusal):
            self.plan()

    def test_rules_deny_write_on_every_overlay_path(self):
        rules = "\n".join(al.overlay_rules(self.plan(), repo=self.repo, copilot_home=self.chome))
        self.assertIn(f'(deny file-write* (literal "{self.repo / "skills"}"))', rules)
        self.assertIn(f'(deny file-write* (subpath "{self.chome / "installed-plugins"}"))', rules)
        self.assertIn(f'(deny file-write-unlink (literal "{self.repo}"))', rules)


class TestDriverExtensions(unittest.TestCase):
    def test_build_launch_default_path_is_unchanged_and_extra_path_is_first(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-al-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        for n in ("home", "copilot-home", "logs", "out", "ws"):
            (t / n).mkdir()
        kw = dict(cli=Path("/x/copilot"), base=t, ws=t / "ws", snapshot=Path("/snap"), ca_pem=Path("/ca.pem"), proxy_port=1,
                  prompt="p", model="m", max_ai_credits="1", max_continues="1", reasoning_effort=None, dummy_token="x")
        plain = d.build_launch(**kw)["env"]["PATH"]
        extra = d.build_launch(**kw, extra_path="/py/bin")["env"]["PATH"]
        self.assertFalse("/py/bin" in plain)
        self.assertEqual(extra, "/py/bin:" + plain)


class TestNoLegacyHelperPort(unittest.TestCase):
    """The adopter has no H02 fixture, so its launch must not grant or advertise the legacy helper port. Historical defaults stay."""

    def kw(self, t):
        return dict(cli=Path("/x/copilot"), base=t, ws=t / "ws", snapshot=Path("/snap"), ca_dir_public=t, proxy_port=4321)

    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="v3p-al-", dir="/tmp")).resolve()
        self.addCleanup(shutil.rmtree, self.t, True)
        for n in ("home", "copilot-home", "logs", "out", "ws"):
            (self.t / n).mkdir()

    def test_default_profile_still_grants_the_helper_port(self):
        prof = d.worker_profile_for(**self.kw(self.t))
        self.assertIn(f'localhost:{d.common.HELPER_PORT}"', prof)

    def test_adopter_profile_grants_only_the_proxy_port(self):
        prof = d.worker_profile_for(**self.kw(self.t), helper_port=False)
        self.assertNotIn(f'localhost:{d.common.HELPER_PORT}"', prof)
        self.assertIn('(allow network-outbound (remote ip "localhost:4321"))', prof)
        self.assertEqual(prof.count("network-outbound (remote ip"), 1)
        self.assertNotIn("(local ip", prof)

    def test_adopter_env_omits_helper_port(self):
        kw = dict(cli=Path("/x/copilot"), base=self.t, ws=self.t / "ws", snapshot=Path("/snap"), ca_pem=Path("/ca.pem"), proxy_port=1,
                  prompt="p", model="m", max_ai_credits="1", max_continues="1", reasoning_effort=None, dummy_token="x")
        self.assertIn("HELPER_PORT", d.build_launch(**kw)["env"])
        self.assertNotIn("HELPER_PORT", d.build_launch(**kw, helper_port=False)["env"])


@unittest.skipUnless(SANDBOX.exists(), "needs macOS sandbox-exec")
class TestSandboxedBoundary(Layout):
    """Real Seatbelt: the overlay works for the candidate, the candidate cannot move it, and target edits stay possible."""

    def setUp(self):
        super().setUp()
        loc = (A_SNAP / ".github" / "scripts" / "jig_root.py") if A_SNAP else None
        if loc and loc.is_file():
            shutil.copy(loc, self.snap / ".github" / "scripts" / "jig_root.py")
        self.has_locator = (self.snap / ".github" / "scripts" / "jig_root.py").is_file()
        al.apply_overlay(self.plan())
        self.ws = self.repo.parent
        self.profile = self.t / "p.sb"
        self.profile.write_text(al.test_profile(workspace=self.ws, snapshot=self.snap, copilot_home=self.chome, repo=self.repo,
                                                plan=self.plan_entries()))

    def plan_entries(self):
        return [{"path": self.chome / "installed-plugins" / "_direct" / "jig", "target": self.snap},
                {"path": self.repo / "skills", "target": self.snap / ".github" / "skills"}]

    def sh(self, code: str, cwd=None):
        env = {"PATH": f"{al.python_bin_dir()}:/usr/bin:/bin", "HOME": str(self.t / "nohome"), "COPILOT_HOME": str(self.chome)}
        return subprocess.run([str(SANDBOX), "-f", str(self.profile), "python3", "-c", code], cwd=str(cwd or self.repo), env=env,
                              capture_output=True, text=True, timeout=60)

    def test_literal_relative_route_runs_inside_the_sandbox(self):
        r = subprocess.run([str(SANDBOX), "-f", str(self.profile), "python3", "skills/spec-workflow/workflow.py"], cwd=str(self.repo),
                           env={"PATH": f"{al.python_bin_dir()}:/usr/bin:/bin", "HOME": str(self.t)}, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "wf-ok"), r.stderr)

    @unittest.skipUnless(A_SNAP, "set V3POC_A_SNAPSHOT to the frozen A snapshot to run the real locator")
    def test_locator_resolves_inside_the_sandbox(self):
        self.assertTrue(self.has_locator)
        r = self.sh(f"import subprocess,sys;sys.exit(subprocess.call(['python3','{self.snap}/.github/scripts/jig_root.py']))")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.strip().endswith("/jig/.github"), r.stdout)

    def test_candidate_cannot_remove_repoint_or_move_the_overlay(self):
        cases = {
            "unlink skills": f"import os;os.unlink('{self.repo / 'skills'}')",
            "repoint skills": f"import os;os.unlink('{self.repo / 'skills'}');os.symlink('/tmp','{self.repo / 'skills'}')",
            "replace skills by rename": f"import os;open('{self.repo / 'x'}','w').close();os.rename('{self.repo / 'x'}','{self.repo / 'skills'}')",
            "rename repo away": f"import os;os.rename('{self.repo}','{self.ws / 'moved'}')",
            "unlink plugin link": f"import os;os.unlink('{self.chome / 'installed-plugins' / '_direct' / 'jig'}')",
            "move installed-plugins": f"import os;os.rename('{self.chome / 'installed-plugins'}','{self.chome / 'ip2'}')",
            "add rival plugin": f"import os;os.makedirs('{self.chome / 'installed-plugins' / 'evil' / 'jig' / '.plugin'}')",
            "write snapshot via link": f"open('{self.chome / 'installed-plugins' / '_direct' / 'jig' / 'x'}','w')",
            "write snapshot via skills": f"open('{self.repo / 'skills' / 'spec-workflow' / 'workflow.py'}','w')",
            "write outside": "open('/tmp/v3p-al-outside','w')",
        }
        for name, code in cases.items():
            with self.subTest(name):
                r = self.sh(code)
                self.assertNotEqual(r.returncode, 0, f"{name} unexpectedly succeeded")
                self.assertIn("Operation not permitted", r.stderr)
        self.assertEqual(os.readlink(self.repo / "skills"), str(self.snap / ".github" / "skills"))
        self.assertTrue((self.chome / "installed-plugins" / "_direct" / "jig").is_symlink())
        self.assertFalse(Path("/tmp/v3p-al-outside").exists())

    def test_target_edits_and_copilot_home_writes_stay_possible(self):
        r = self.sh(f"open('{self.repo / 'new.txt'}','w').write('ok');open('{self.chome / 'state.json'}','w').write('{{}}')")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.repo / "new.txt").read_text(), "ok")

    def test_operator_home_is_unreadable(self):
        secret = Path.home() / ".copilot"
        r = self.sh(f"import os;os.listdir('{secret}')")
        self.assertNotEqual(r.returncode, 0)


class TestNativeTools(Layout):
    """Only git and mkfifo are added for the adopter's native tests, inside the existing workspace authority."""

    def setUp(self):
        super().setUp()
        al.apply_overlay(self.plan())
        self.ws = self.repo.parent
        entries = [{"path": self.chome / "installed-plugins" / "_direct" / "jig", "target": self.snap},
                   {"path": self.repo / "skills", "target": self.snap / ".github" / "skills"}]
        self.profile = self.t / "p.sb"
        self.profile.write_text(al.test_profile(workspace=self.ws, snapshot=self.snap, copilot_home=self.chome, repo=self.repo,
                                                plan=entries, native_tools=True))

    def run_sb(self, argv, cwd=None, extra_env=None):
        env = {"PATH": f"{al.native_tool_path()}:{al.python_bin_dir()}:/usr/bin:/bin", "HOME": str(self.t / "nohome"),
               **al.native_tool_env(), **(extra_env or {})}
        return subprocess.run([str(SANDBOX), "-f", str(self.profile), *argv], cwd=str(cwd or self.repo), env=env,
                              capture_output=True, text=True, timeout=60)

    def test_selected_git_is_a_real_binary_not_a_shim(self):
        g = al.selected_git()
        self.assertTrue(g.is_file())
        self.assertFalse(str(g).startswith("/usr/bin"))
        self.assertNotEqual(g.read_bytes()[:2], b"#!")

    def test_git_can_init_commit_and_push_to_a_local_bare_remote_in_the_workspace(self):
        r = self.run_sb(["sh", "-c", "git init -q -b main . && git -c user.name=t -c user.email=t@t commit -q --allow-empty -m x "
                         "&& git init -q --bare ../remote.git && git push -q ../remote.git HEAD:refs/heads/dist && git rev-parse HEAD"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.ws / "remote.git").is_dir())

    def test_mkfifo_works_in_the_workspace(self):
        r = self.run_sb(["/usr/bin/mkfifo", str(self.repo / "f.fifo")])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_git_does_not_widen_authority(self):
        secret = Path.home() / ".copilot"
        for name, argv in {"read operator home": ["git", "ls-files", "--others", "--directory", str(secret)],
                           "write outside": ["sh", "-c", "git init -q /tmp/v3p-al-gitout"],
                           "http remote": ["git", "ls-remote", "https://github.com/ramboz/airlockjs.git"]}.items():
            with self.subTest(name):
                r = self.run_sb(argv)
                self.assertNotEqual(r.returncode, 0, name)
        self.assertFalse(Path("/tmp/v3p-al-gitout").exists())

    def test_git_still_cannot_move_the_overlay(self):
        r = self.run_sb(["sh", "-c", f"rm {self.repo / 'skills'}"])
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue((self.repo / "skills").is_symlink())


if __name__ == "__main__":
    unittest.main()
