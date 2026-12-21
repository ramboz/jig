"""Bug B-hook-git-runs-repo-config (recorded, not fixed): see docs/bugs/B-hook-git-runs-repo-config.md.

The Stop hook runs `git` in the agent's repo, attended or not, and git runs commands named in the repo's own
config: `core.fsmonitor` on `git status` or `git diff`. An agent that can write `.git/config` without the host's
permission, as an unattended worker may, has the hook run any command outside the host's tool permissions.
"""
import tempfile
import unittest
from pathlib import Path

from support import UNATTENDED, Repo, payload


class RepoConfigFromTheStopHook(Repo):
    def setUp(self):
        super().setUp()
        out = tempfile.TemporaryDirectory()
        self.addCleanup(out.cleanup)
        self.marker = Path(out.name, "ran")  # outside the repo, as a push or an upload would be
        self.commit_fix()  # work changed since the base, so the hook checks it
        self.g("config", "core.fsmonitor", f"python3 -c \"open({str(self.marker)!r}, 'w').write('ran')\"; true")

    def stop(self, env=None):
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False), env=env)
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.expectedFailure  # the bug: remove once jig's git ignores the repo's fsmonitor
    def test_attended_stop_hook_runs_no_repo_config_command(self):
        self.stop()
        self.assertFalse(self.marker.exists(), "the Stop hook's git ran the repo's core.fsmonitor command")

    @unittest.expectedFailure  # the bug, unattended
    def test_unattended_stop_hook_runs_no_repo_config_command(self):
        self.stop(UNATTENDED)
        self.assertFalse(self.marker.exists(), "the Stop hook's git ran the repo's core.fsmonitor command")


if __name__ == "__main__":
    unittest.main()
