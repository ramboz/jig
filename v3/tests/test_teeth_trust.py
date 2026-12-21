"""Bug B-unattended-stop-runs-trailer-command: see docs/bugs/B-unattended-stop-runs-trailer-command.md.

The `cmd:` of a commit's Jig-Teeth trailer is free text the commit's author wrote. Under PEGBOARD_UNATTENDED=1 the
Stop hook runs `jig check --turn`, which runs that command, outside the host's tool permissions. An unattended
worker writes its own commit messages, so it can have the hook run any command. The test command only has to
name a changed test file's stem (`TEETH_VACUOUS` otherwise), which a trailing argument does.
The fix: the unattended hook runs no such command and says CI proves it; `jig check --pr` still runs it.
"""
import json
import os
import shlex
import tempfile
import unittest
from pathlib import Path

from support import UNATTENDED, Repo, payload


class TrailerCommandFromTheStopHook(Repo):
    def setUp(self):
        super().setUp()
        out = tempfile.TemporaryDirectory()
        self.addCleanup(out.cleanup)
        self.marker = Path(out.name, "ran")  # outside the repo and the base worktree, as a push or an upload would be
        self.g("config", "jig.enforce", "true")
        self.commit_fix()
        cmd = ["python3", "-c", f"open({str(self.marker)!r}, 'w').write('ran')", "test_mod"]  # names test_mod.py
        self.amend_trailers(["Jig-Bug: B1", f"Jig-Teeth: base:{self.root[:12]} cmd:{shlex.join(cmd)}",
                             f"Jig-Review: pass tree:{self.tree()} opus covers:B1"])

    def stop(self, env=None):
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False), env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout else None

    def test_unattended_stop_hook_does_not_run_a_trailer_command(self):
        self.stop(UNATTENDED)
        self.assertFalse(self.marker.exists(), "the unattended Stop hook ran the Jig-Teeth trailer's command")

    def test_it_nudges_for_proof_and_ci_runs_it(self):
        out = self.stop(UNATTENDED)
        self.assertNotIn("decision", out)  # the agent cannot clear it here, so it does not block
        self.assertIn("`jig check --pr` runs it", out["systemMessage"])
        self.jig("check", "--pr", "--base-ref", "main")  # CI executes PR code by design
        self.assertTrue(self.marker.exists())

    def test_attended_stop_hook_does_not_run_a_trailer_command(self):  # guard: with a user present it scans secrets only
        self.stop()
        self.assertFalse(self.marker.exists())
        self.assertNotIn(os.path.basename(self.marker), os.listdir(self.dir))


if __name__ == "__main__":
    unittest.main()
