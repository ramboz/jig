"""Spec 138-02: jig's Stop hook beside another Stop hook (servo v1) that keeps the loop going."""
import json
import os
import shutil
from pathlib import Path

from support import UNATTENDED, Repo, payload


class BesideAnotherStopHook(Repo):
    """servo's hook blocks on every stop below threshold, so every stop jig sees has stop_hook_active true."""
    hook_env = UNATTENDED

    def setUp(self):
        super().setUp()
        self.g("config", "jig.enforce", "true")

    def stop(self, active=True):
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=active))
        return json.loads(r.stdout) if r.stdout else {}

    def test_one_block_per_unchanged_reason_over_a_long_loop(self):  # AC 2
        self.commit_fix()  # NO_SUBJECT on every stop
        outs = [self.stop(False)] + [self.stop() for _ in range(20)]
        self.assertEqual([o.get("decision") for o in outs], ["block"] + [None] * 20)
        self.assertEqual(outs[1:], [{}] * 20)  # nothing changed: silent (GH-287)

    def test_changing_reasons_never_block_more_than_three_in_a_row(self):  # AC 3
        self.commit_fix()
        dirty = os.path.join(self.dir, "wip.py")
        decisions = []
        for i in range(12):  # NO_SUBJECT and UNCOMMITTED by turns
            if i % 2:
                with open(dirty, "w") as fh:
                    fh.write("x = 1\n")
            elif os.path.exists(dirty):
                os.remove(dirty)
            decisions.append(self.stop(i > 0).get("decision"))
        self.assertEqual(decisions[:4], ["block", "block", "block", None])  # the 4th: jig lets it stop
        run = longest = 0
        for d in decisions:
            run = run + 1 if d == "block" else 0
            longest = max(longest, run)
        self.assertEqual(longest, 3)


class ServoCoordinatorFinding(Repo):
    """servo v1-poc-plan, 2026-12-10: beta.1 blocked a servo coordinator session with NO_SUBJECT over 61 commits."""
    hook_env = UNATTENDED

    def setUp(self):
        super().setUp()
        origin = self.dir + "-origin"
        self.addCleanup(shutil.rmtree, origin, True)
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.g("push", "-q", "-u", "origin", "main")
        self.g("checkout", "-q", "-b", "v1-poc", "main")
        for i in range(61):  # servo's own work, no Jig- trailers
            self.write(f"servo/m{i}.py", f"x = {i}\n")
            self.g("add", "-A")
            self.g("commit", "-qm", f"feat: step {i}")
        self.g("push", "-q", "-u", "origin", "v1-poc")  # long-lived, pushed under its own name

    def let_stop_until_adopted(self):
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.pinned(), self.root)  # the pin still spans all 61 commits: the pin is not the fix
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False))
        self.assertEqual((r.returncode, r.stdout), (0, ""))  # the adoption gate (46613d7) is
        self.g("config", "jig.enforce", "true")  # once adopted, the same range is unproven work, as designed
        Path(self.dir, ".git", "jig-stop-state.json").unlink()  # as if this turn changed something (GH-287)
        reason = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout)["reason"]
        self.assertIn("NO_SUBJECT", reason)
        return reason

    def test_with_no_pin_at_all_it_is_let_stop(self):  # AC 4: no session start, so no pin
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False))
        self.assertEqual((self.pinned(), r.stdout), (None, ""))

    def test_a_branch_pushed_under_its_own_name_is_let_stop(self):  # AC 4
        self.assertIn("jig base", self.let_stop_until_adopted())  # the block offers to leave the earlier commits out

    def test_an_untracked_long_lived_branch_is_let_stop(self):  # AC 4: the shape beta.1 (c8236b8) blocked
        self.g("branch", "--unset-upstream")
        self.let_stop_until_adopted()


class StopState(Repo):
    """The stop-state file: anything that is not a JSON object with a count reads as no state."""
    hook_env = UNATTENDED

    def test_a_broken_state_file_reads_as_a_fresh_loop(self):
        self.g("config", "jig.enforce", "true")
        self.commit_fix()
        for raw in ("[]", '"x"', "3", "null", "{", '{"count": "x"}', '{"count": null, "reason": 5}'):
            with self.subTest(raw=raw):
                Path(self.dir, ".git", "jig-stop-state.json").write_text(raw)
                out = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=True)).stdout)
                self.assertEqual(out["decision"], "block")  # count 0: the first block
        Path(self.dir, ".git", "jig-stop-state.json").write_text('{"count": "1", "reason": "NO_SUBJECT"}')
        out = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=True)).stdout)
        self.assertIn("systemMessage", out)  # a numeric string still counts, as before
