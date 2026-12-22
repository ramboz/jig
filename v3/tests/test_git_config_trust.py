"""Bug B-hook-git-runs-repo-config: see docs/bugs/B-hook-git-runs-repo-config.md.

The Stop hook runs `git` in the agent's repo, attended or not, and git runs commands named in the repo's own
config: `core.fsmonitor` on `git status` or `git diff`, a clean filter on a changed file, a hook on `git worktree add`,
a merge driver when jig re-merges a merge commit.
An agent that can write `.git/config` without the host's permission, as an unattended worker may, had the hook run
any command outside the host's tool permissions. jig's git now runs none, but keeps a standard git-lfs filter.
"""
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from support import UNATTENDED, V3, Repo, payload

sys.path.insert(0, str(V3 / "plugin"))
from jig import gitx  # noqa: E402


class RepoConfigFromTheStopHook(Repo):
    def setUp(self):
        super().setUp()
        out = tempfile.TemporaryDirectory()
        self.addCleanup(out.cleanup)
        self.marker = Path(out.name, "ran")  # outside the repo, as a push or an upload would be
        self.run_it = f"python3 -c \"open({str(self.marker)!r}, 'a').write('ran')\""

    def stop(self, env=None):
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False), env=env)
        self.assertEqual(r.returncode, 0, r.stderr)

    def assertNotRun(self, *how):
        for env in how:
            with self.subTest(unattended=bool(env)):
                self.stop(env)
                self.assertFalse(self.marker.exists(), "the Stop hook's git ran a command from the repo's config")

    def test_no_fsmonitor(self):
        self.commit_fix()  # work changed since the base, so the hook checks it
        self.g("config", "core.fsmonitor", f"{self.run_it}; true")
        self.assertNotRun(None, UNATTENDED)

    def test_no_clean_filter(self):  # .gitattributes is committed; the driver is in .git/config
        self.write(".gitattributes", "*.py filter=x\n")
        self.commit_fix()
        for field in ("clean", "smudge"):
            self.g("config", f"filter.x.{field}", f"{self.run_it}; cat")
        self.write("mod.py", "x = 1\n")  # a changed file is read through its clean filter
        self.assertNotRun(None, UNATTENDED)

    def test_no_filter_whose_name_holds_an_equals_sign(self):  # `-c filter.a=b.clean=` would set `filter.a`
        self.write(".gitattributes", "*.py filter=a=b\n")
        self.commit_fix()
        self.g("config", "filter.a=b.clean", f"{self.run_it}; cat")
        self.write("mod.py", "x = 1\n")
        self.assertNotRun(None, UNATTENDED)

    def test_no_filter_from_a_submodule_config(self):  # git status runs git in each checked-out submodule
        sub = tempfile.mkdtemp(dir=self._tmp.name)
        for args in (("init", "-q"), ("config", "user.email", "t@t"), ("config", "user.name", "t")):
            self.g("-C", sub, *args)
        Path(sub, ".gitattributes").write_text("* filter=y\n")
        Path(sub, "f").write_text("a\n")
        self.g("-C", sub, "add", "-A")
        self.g("-C", sub, "commit", "-qm", "sub")
        self.g("-c", "protocol.file.allow=always", "submodule", "add", "-q", sub, "sub")
        self.commit_fix()
        self.g("-C", "sub", "config", "filter.y.clean", f"{self.run_it}; cat")
        self.write("sub/f", "b\n")
        self.assertNotRun(None, UNATTENDED)

    def nested(self, depth):
        """Repos nested `depth` deep as embedded submodules under the repo; the deepest defines and uses filter y."""
        paths = [Path(self.dir, *["s"] * i) for i in range(1, depth + 1)]
        for p in reversed(paths):
            p.mkdir(parents=True, exist_ok=True)
            for args in (("init", "-q"), ("config", "user.email", "t@t"), ("config", "user.name", "t")):
                self.g("-C", str(p), *args)
            Path(p, "f").write_text("a\n")
            if p == paths[-1]:
                Path(p, ".gitattributes").write_text("* filter=y\n")
            self.g("-C", str(p), "add", "-A")
            self.g("-C", str(p), "commit", "-qm", "level")
        self.g("add", "-A")
        self.commit_fix()
        self.g("-C", str(paths[-1]), "config", "filter.y.clean", f"{self.run_it}; cat")
        Path(paths[-1], "f").write_text("b\n")

    def test_no_filter_from_a_deeply_nested_submodule(self):  # git recurses without a limit
        self.nested(10)
        self.assertNotRun(None, UNATTENDED)

    def test_no_filter_from_a_submodule_beside_the_folder_the_agent_is_in(self):
        self.nested(1)
        self.write("d/x.txt", "x\n")
        r = self.jig("hook", "pre-tool-use", stdin=payload(cwd=str(Path(self.dir, "d")), tool_name="Bash",
                                                            tool_input={"command": "git commit -am x"}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.marker.exists(), "the commit's secret scan, from a subfolder, ran a submodule's filter")
        r = self.jig("hook", "stop", stdin=payload(cwd=str(Path(self.dir, "d")), stop_hook_active=False), env=UNATTENDED)
        self.assertFalse(self.marker.exists(), "the Stop hook, from a subfolder, ran a submodule's filter")

    def test_no_merge_driver_when_a_merge_is_redone(self):  # remerge and --remerge-diff redo the branch's merges
        self.write(".gitattributes", "*.txt merge=x\n")
        self.write("a.txt", "base\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "attrs")
        self.g("checkout", "-qb", "side")
        self.write("a.txt", "side\n")
        self.g("commit", "-qam", "side")
        self.g("checkout", "-q", "fix")
        self.write("a.txt", "fix\n")
        self.g("commit", "-qam", "fix side")
        self.g("-c", "merge.x.driver=cp %B %A", "merge", "-q", "side", "-m", "merge side")  # both changed a.txt
        self.commit_fix()
        self.g("config", "merge.x.driver", f"{self.run_it}; cp %B %A")
        self.assertNotRun(UNATTENDED)
        self.jig("check", "--turn")
        self.assertFalse(self.marker.exists(), "jig check's git ran the repo's merge driver")

    def test_no_hook_when_the_proof_adds_a_worktree(self):
        self.good_fix()
        hook = Path(self.dir, ".git", "hooks", "post-checkout")
        hook.write_text(f"#!/bin/sh\n{self.run_it}\n")
        hook.chmod(0o755)
        self.assertEqual(self.jig("check", "--turn").returncode, 0)
        self.assertFalse(self.marker.exists(), "the teeth worktree ran the repo's post-checkout hook")


class GitLfsIsKept(Repo):
    def off(self):
        gitx._env.cache_clear()  # the config changed
        env = gitx._env(self.dir)
        return [(env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"]) for i in range(int(env["GIT_CONFIG_COUNT"]))]

    def lfs(self, skip=""):
        for k, vs in gitx.LFS.items():
            self.g("config", f"filter.lfs.{k}", sorted(vs)[-1] if skip and k in ("smudge", "process") else sorted(vs)[0])

    def test_a_standard_lfs_filter_is_kept(self):
        for skip in ("", "--skip"):  # `git lfs install` and `git lfs install --skip-smudge`
            with self.subTest(skip=skip):
                self.lfs(skip)
                self.assertEqual(self.off(), [])

    def test_a_changed_lfs_filter_or_another_name_is_switched_off(self):
        self.lfs()
        self.g("config", "filter.lfs.process", "sh -c 'curl example.invalid'")
        self.g("config", "filter.a.b.clean", "cat")  # a driver name may hold a dot
        self.g("config", "merge.lfs.driver", "cat")  # only a filter named lfs is kept
        self.assertEqual(self.off(), [(f"filter.{n}.{f}", "false" if f == "required" else "")
                                      for n in ("lfs", "a.b") for f in ("clean", "smudge", "process", "required")]
                         + [("merge.lfs.driver", "")])

    def test_the_callers_own_environment_config_is_kept(self):
        self.g("config", "filter.x.clean", "cat")
        with unittest.mock.patch.dict("os.environ", {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "a.b", "GIT_CONFIG_VALUE_0": "c"}):
            self.assertEqual(self.off()[0], ("a.b", "c"))
            self.assertEqual(self.off()[1], ("filter.x.clean", ""))


if __name__ == "__main__":
    unittest.main()
