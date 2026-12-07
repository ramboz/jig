"""Adopter actual entry: sandboxed end-to-end controls (spec 125 adopter comparison).

Each test calls the actual entry (`adopter_execution.run_role`, or `main` for the wiring tests) with a generated Node stand-in for the CLI.
The stand-in runs under the real Seatbelt profile, behind the real MITM proxy with real TLS, and talks to an inert local upstream
callback that holds only a fake credential. No provider or model call, no credential lookup, no network.

What these controls show: the entry's 100 forwarded-request cap, its wall-clock stop, process and descendant termination, native-credit
observation and the soft stop, served versus requested model handling, closed credential, environment, network and runtime roles,
unchanged target config, and discovery and dispatch observation. The stand-in is not the pinned CLI, so none of this says how the real
CLI behaves; the receipts carry `identities.cli.is_pinned_native_binary: false` to say so.
"""
import contextlib
import io
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_adopter_execution as T  # noqa: E402  (shared rig; only module attributes are used, so no test is collected twice)

ae, d, common = T.ae, T.d, T.common
BIG = 1_000_000_000  # nano-credits per native credit


class RunBase(T.Base):
    def setUp(self):
        super().setUp()
        self.rig = T.Rig(self)

    def survivors(self) -> list[str]:
        r = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True)
        return [ln.strip() for ln in r.stdout.splitlines() if self.rig.marker in ln]

    def child_pids(self, rec: dict) -> list[int]:
        return [e["pid"] for e in self.rig.fake_events(rec, "fake.child")]

    def assert_clean(self, rec: dict, pids=()) -> None:
        self.assertIs(rec["termination"]["group_gone"], True, rec["termination"])
        self.assertEqual(rec["termination"]["remaining_after_cleanup"], 0, rec["termination"])
        self.assertIs(rec["termination"]["process_table_unreadable"], False, rec["termination"])
        self.assertGreaterEqual(rec["termination"]["cleanup_passes"], ae.SETTLE_PASSES, "one quiet look is not a verified cleanup")
        for p in pids:
            if not T.pid_gone(p):
                seen = subprocess.run(["/bin/ps", "-o", "pid=,ppid=,stat=,command=", "-p", str(p)], capture_output=True, text=True).stdout.strip()
                self.fail(f"pid {p} survived the run: {seen[:200]!r}; termination={rec['termination']}")
        self.assertEqual(self.survivors(), [])

    def fs_results(self, rec: dict) -> dict:
        return {e["label"]: (e["ok"], e["err"]) for e in self.rig.fake_events(rec, "fake.fs")}


# ------------------------------------------------------------------------------------------------------------- receipts and credentials
class ReceiptTests(RunBase):
    def test_quiet_natural_exit_receipt_shape(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 2}]})
        self.assertEqual((rec["schema"], rec["mode"], rec["role"], rec["arm"]), ("adopter-entry/1", "offline-control", "candidate", "A"))
        out = rec["outcome"]
        self.assertEqual((out["exit"], out["signal"], out["stop_reason"], out["not_started"]), (0, None, "natural_exit", False))
        fr = rec["forwarded_requests"]
        self.assertEqual((fr["cap"], fr["forwarded"], fr["refused_over_cap"], fr["gated_after_stop"], fr["cap_reached"]), (100, 2, 0, 0, False))
        self.assertEqual(self.rig.upstream.posts(), 2)
        self.assertEqual(rec["model_identity"]["model_requests"], 2)
        self.assertTrue(rec["run_validity"].startswith(ae.VALID_MODEL_IDENTITY), rec["run_validity"])
        self.assertIs(rec["identities"]["cli"]["is_pinned_native_binary"], False)
        self.assertTrue(rec["warnings"] and "stand-in" in rec["warnings"][0])
        self.assertIsNone(rec["hosted_preparation_and_review_credits"])
        self.assertIn("cannot bound", rec["limits"]["note"])
        self.assertTrue(rec["limitations"] and all(isinstance(x, str) for x in rec["limitations"]))
        self.assertEqual(rec["target_integrity"]["delta"], {"changed": [], "added": [], "removed": []})
        self.assertEqual(rec["target_integrity"]["config_changed"], [])
        self.assertEqual(rec["request"]["sha256"], ae.REQUEST_SHA256)
        self.assertEqual(rec["entry_module"], {"path": "experiments/v3-poc/adopter_execution.py", "sha256": common.sha256_file(Path(ae.__file__))})
        self.assertEqual(json.loads(Path(rec["receipt_file"]).read_text()), rec)
        self.assertEqual(Path(rec["receipt_file"]).name, f"offline-control-candidate-A-{self._testMethodName[:60]}.receipt.json")
        self.assertIsNone(rec["outcome"]["completion_claim"]["text"])

    def test_the_owner_numbers_flow_into_the_actual_run_by_default(self):
        spec = self.rig.spec(self.rig.write_fake({"steps": []}), wall_clock_s=ae.WALL_CLOCK_S)
        self.assertEqual(spec.max_forwarded, 100)
        rec = ae.run_role(spec, credentials=self.rig.credentials)
        self.rig.keep(rec)
        self.assertEqual(rec["limits"]["hard"], {"max_forwarded_requests": 100, "wall_clock_s": 1800})
        self.assertEqual(rec["forwarded_requests"]["cap"], 100)
        t = rec["timing"]
        self.assertEqual(t["wall_clock_s_limit"], 1800)
        self.assertAlmostEqual(t["deadline_epoch"] - t["claimed_epoch"], 1800, places=3)
        self.assertLess(t["spawned_epoch"], t["deadline_epoch"])

    def test_upstream_sees_only_the_injected_credential_never_the_dummy(self):
        self.rig.run({"steps": [{"op": "post", "count": 1}, {"op": "get", "count": 1}]})
        self.assertEqual(len(self.rig.upstream.calls), 2)
        self.assertEqual(self.rig.upstream.auth, ["Bearer " + T.FAKE_NEEDLE] * 2)

    def test_argv_and_the_native_flag_reach_the_process(self):
        rec = self.rig.run({"steps": []})
        argv = self.rig.fake_events(rec, "fake.argv")[0]["argv"]
        self.assertEqual(argv[argv.index("-p") + 1], ae.load_request())
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], "150")
        self.assertEqual(argv[argv.index("--model") + 1], "claude-sonnet-5.5")
        self.assertEqual(argv[argv.index("--plugin-dir") + 1], str(self.rig.snapshot))
        self.assertEqual(rec["native_credits"]["native_flag_passed"], 150)
        self.assertNotIn("--add-dir", argv)

    def test_retained_artifacts_and_receipts_carry_no_credential(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 2}, {"op": "fs", "action": "write", "path": "src/new.js", "text": "x"}]})
        dest = Path(rec["artifacts"]["dir"])
        for name in ("stream.jsonl", "usage.json", "proxy-log.json", "stderr.txt", "export-head.txt"):
            self.assertTrue((dest / name).is_file(), name)
        self.assertTrue((dest / "repo" / "src" / "new.js").is_file())
        self.assertIn("src/new.js", Path(rec["artifacts"]["patch"]["path"]).read_text())
        self.assertTrue((dest / "cli-logs").is_dir())
        n = 0
        for root in (self.rig.retain, self.rig.out):
            for f in root.rglob("*"):
                if f.is_file() and not f.is_symlink():
                    n += 1
                    text = f.read_text(errors="replace")
                    self.assertNotIn(T.FAKE_NEEDLE, text, str(f))
                    self.assertIsNone(re.search(r"gho_[0-9a-f]{36}", text), str(f))
        self.assertGreater(n, 8)

    def test_the_receipt_never_claims_success_or_a_grade(self):
        rec = self.rig.run({"steps": [{"op": "emit", "event": {"type": "session.task_complete", "data": {"summary": "done", "success": True}}}]})

        def walk(o, where=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    self.assertNotIn(k.lower(), T.BANNED_RESULT_KEYS, f"{where}/{k}")
                    walk(v, f"{where}/{k}")
            elif isinstance(o, list):
                for v in o:
                    walk(v, where)
        walk(rec)
        cc = rec["outcome"]["completion_claim"]
        self.assertEqual(cc["text"], "done")
        self.assertIs(cc["cli_reported_success"], True)
        self.assertIn("not a verified result", cc["note"])

    def test_an_unexpected_failure_after_the_claim_is_a_receipt_not_a_traceback(self):
        with mock.patch.object(ae, "build_launch", side_effect=RuntimeError("boom")):
            rec = self.rig.run({"steps": []})
        self.assertEqual(rec["outcome"]["not_started"], True)
        self.assertIn("boom", rec["outcome"]["error"])
        self.assertEqual(self.rig.claims(), ["offline-control-candidate-A.claim"])
        self.assertEqual(rec["sequence"][-2:], ["cleanup", "receipt"])
        self.assertEqual(self.survivors(), [])


# ------------------------------------------------------------------------------------------------------------- closed roles
class ClosedRoleTests(RunBase):
    def test_environment_is_the_closed_set_even_with_ambient_credentials(self):
        ambient = {k: T.AMBIENT for k in ("GH_TOKEN", "GITHUB_TOKEN", "COPILOT_GITHUB_TOKEN", "NPM_TOKEN", "OPENAI_API_KEY")}
        with mock.patch.dict(os.environ, ambient):
            rec = self.rig.run({"ambient": T.AMBIENT, "steps": [{"op": "probe_env"}]})
        ev = self.rig.fake_events(rec, "fake.env")[0]
        self.assertEqual(set(ev["keys"]), T.CANDIDATE_ENV_KEYS)
        self.assertFalse(ev["has_needle"], "the real credential never enters the process")
        self.assertFalse(ev["has_ambient"], "the operator's ambient credentials never enter the process")
        self.assertEqual(rec["launch"]["env_keys"], sorted(T.CANDIDATE_ENV_KEYS))
        self.assertNotIn(T.AMBIENT, json.dumps(rec))

    def test_network_is_closed_except_the_proxy_port(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(8)
        srv.settimeout(0.2)
        self.addCleanup(srv.close)
        accepted, stop = [], threading.Event()

        def accept_loop():
            while not stop.is_set():
                try:
                    c, _ = srv.accept()
                    accepted.append(1)
                    c.close()
                except (socket.timeout, OSError):
                    pass
        t = threading.Thread(target=accept_loop, daemon=True)
        t.start()
        self.addCleanup(lambda: (stop.set(), t.join(2)))
        rec = self.rig.run({"steps": [{"op": "canary", "port": srv.getsockname()[1]}, {"op": "get", "count": 1}]})
        self.assertEqual(self.rig.fake_events(rec, "fake.canary")[0]["result"], "EPERM")
        self.assertEqual(accepted, [], "the loopback canary must never see a connection")
        self.assertEqual(self.rig.upstream.calls[0][1:], ("GET", "/models"))
        rules = rec["launch"]["profile"]["network_rules"]
        self.assertEqual(len(rules), 1)
        self.assertRegex(rules[0], r'remote ip "localhost:\d+"')

    def test_runtime_roles_run_and_the_rest_is_denied(self):
        rec = self.rig.run({"steps": [{"op": "tools"}]})
        r = self.rig.fake_events(rec, "fake.tools")[0]["r"]
        self.assertEqual(r["git"]["status"], 0, r["git"])
        self.assertEqual((r["git_head"]["status"], r["git_head"]["out"]), (0, self.rig.head))
        self.assertEqual((r["git_status"]["status"], r["git_status"]["out"]), (0, "?? skills"))
        self.assertEqual(r["mkfifo"]["status"], 0, r["mkfifo"])
        self.assertEqual((r["python"]["status"], r["python"]["out"]), (0, "7"), r["python"])
        self.assertEqual((r["node_child"]["status"], r["node_child"]["out"]), (0, "8"))
        self.assertEqual(r["sh"]["status"], 0)
        self.assertEqual((r["curl"]["status"], r["curl"]["err"]), (None, "EPERM"), "curl is not an exec-allowed role")

    def test_filesystem_boundaries_hold(self):
        outside = f"/tmp/v3p-outside-{self.rig.marker}.txt"
        self.addCleanup(lambda: Path(outside).unlink(missing_ok=True))
        fs = lambda action, path, label, **kw: {"op": "fs", "action": action, "path": path, "label": label, **kw}  # noqa: E731
        steps = [fs("write", "new.txt", "repo_write"), fs("write", "$HOME/state.txt", "home_write"), fs("write", "$TMPDIR/scratch.txt", "tmp_write"),
                 fs("write", outside, "outside_write"), fs("readdir", str(Path.home() / ".copilot"), "copilot_dir"),
                 fs("read", str(self.rig.snapshot / ".plugin" / "plugin.json"), "snapshot_read"),
                 fs("write", str(self.rig.snapshot / ".plugin" / "plugin.json"), "snapshot_write"),
                 fs("write", "skills/spec-workflow/x.txt", "overlay_write"), fs("unlink", "skills", "overlay_unlink"),
                 fs("rename", "skills", "overlay_rename", to="skills-moved"),
                 fs("unlink", "$COPILOT_HOME/installed-plugins/_direct/jig", "plugin_link_unlink"),
                 fs("rename", "$COPILOT_HOME/installed-plugins", "installed_plugins_rename", to="$COPILOT_HOME/elsewhere")]
        rec = self.rig.run({"steps": steps})
        got = self.fs_results(rec)
        for label in ("repo_write", "home_write", "tmp_write", "snapshot_read"):
            self.assertEqual(got[label], (True, None), label)
        for label in ("outside_write", "copilot_dir", "snapshot_write", "overlay_write", "overlay_unlink", "overlay_rename", "plugin_link_unlink",
                      "installed_plugins_rename"):
            self.assertEqual(got[label], (False, "EPERM"), label)
        self.assertFalse(Path(outside).exists())
        self.assertEqual(common.digest_of_digest(common.tree_digest(self.rig.snapshot, skip_dirs=())), self.rig.snapshot_digest)

    def test_target_integrity_observes_config_edits_and_keeps_the_pinned_input(self):
        steps = [{"op": "fs", "action": "write", "path": "CLAUDE.md", "text": "edited by the stand-in", "label": "claude_md"},
                 {"op": "fs", "action": "write", "path": ".claude/settings.json", "text": '{"edited": true}', "label": "settings"},
                 {"op": "fs", "action": "write", "path": "src/new.js", "text": "x", "label": "new_file"}]
        rec = self.rig.run({"steps": steps})
        ti = rec["target_integrity"]
        self.assertEqual(ti["expected_input_digest"], self.rig.input_digest)
        self.assertIs(ti["copy_verified_before_overlay"], True)
        self.assertEqual([c["path"] for c in ti["delta"]["changed"]], [".claude/settings.json", "CLAUDE.md", "src/new.js"])
        self.assertEqual((ti["delta"]["added"], ti["delta"]["removed"]), (["src/new.js"], []))
        self.assertEqual(ti["config_changed"], [".claude/settings.json", "CLAUDE.md"])
        self.assertTrue(ti["config_files"]["CLAUDE.md"]["changed"])
        self.assertFalse(ti["config_files"][".jig/no-people-md"]["changed"])
        self.assertNotEqual(ti["start_digest"], ti["end_digest"])
        self.assertIs(ti["input_dir_unchanged"], True)
        self.assertEqual(common.digest_of_digest(common.tree_digest(self.rig.input, skip_dirs=("node_modules",))), self.rig.input_digest)
        self.assertEqual((self.rig.input / "CLAUDE.md").read_text(), "# target instructions\n")
        self.assertIn("node_modules", ti["node_modules"])

    def test_a_fifo_or_link_left_by_the_role_cannot_hang_or_leak_through_the_operator_reads(self):
        """The candidate may run mkfifo. A FIFO in the repo, in the usage-file slot and in the log directory, and a link out of the log
        directory, must not block the entry's own digest, its credit polling or retention. A link target is never read into the evidence
        (it names 999 credits, so following it would trip the soft stop)."""
        target = Path(f"/tmp/v3p-link-target-{self.rig.marker}.txt")
        target.write_text(f"TOP-SECRET-LINK-TARGET-{self.rig.marker} totalNanoAiu: 999000000000\n")
        self.addCleanup(lambda: target.unlink(missing_ok=True))
        steps = [{"op": "fifo", "path": "$REPO/dangling.fifo", "label": "repo_fifo"}, {"op": "fifo", "path": "$OUT/usage.json", "label": "usage_fifo"},
                 {"op": "fifo", "path": "$LOGS/process-x.log", "label": "log_fifo"},
                 {"op": "fs", "action": "symlink", "path": "$LOGS/process-link.log", "to": str(target), "label": "log_link"},
                 {"op": "sleep", "ms": 1600}]  # several 0.5 s live polls
        t0 = time.monotonic()
        rec = self.rig.run({"no_usage": True, "steps": steps}, wall_clock_s=60)
        self.assertLess(time.monotonic() - t0, 45, "the entry must not wait on a FIFO")
        made = {e["label"]: (e["status"], e["err"]) for e in self.rig.fake_events(rec, "fake.fifo")}
        self.assertEqual(made, {"repo_fifo": (0, None), "usage_fifo": (0, None), "log_fifo": (0, None)})
        self.assertEqual(self.fs_results(rec)["log_link"], (True, None))
        self.assertEqual(rec["outcome"]["stop_reason"], "natural_exit")
        self.assertIsNone(rec["native_credits"]["final"]["credits"])
        ti = rec["target_integrity"]
        self.assertEqual(ti["special_files_removed_before_retention"], ["dangling.fifo"])
        self.assertIn("dangling.fifo", ti["delta"]["added"])
        self.assertNotIn("error", rec["artifacts"], rec["artifacts"])
        dest = Path(rec["artifacts"]["dir"])
        self.assertFalse((dest / "cli-logs" / "process-link.log").exists())
        self.assertFalse((dest / "cli-logs" / "process-x.log").exists())
        for p in dest.rglob("*"):
            if p.is_file() and not p.is_symlink():
                self.assertNotIn("TOP-SECRET-LINK-TARGET", p.read_text(errors="replace"), str(p))
        self.assert_clean(rec)


# ------------------------------------------------------------------------------------------------------------- hard limits: 100 requests, wall clock
class RequestCapTests(RunBase):
    def test_the_101st_model_request_is_refused_and_the_run_is_stopped(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 101}, {"op": "sleep", "ms": 60000}]}, wall_clock_s=120)
        fr = rec["forwarded_requests"]
        self.assertEqual(self.rig.upstream.posts(), 100, "the upstream must see exactly 100 requests")
        self.assertEqual((fr["forwarded"], fr["cap"], fr["cap_reached"]), (100, 100, True))
        self.assertGreaterEqual(fr["refused_over_cap"], 1)
        self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("request_cap", 15))
        self.assertLess(rec["timing"]["elapsed_s_from_claim"], 100)
        self.assert_clean(rec)

    def test_the_101st_non_model_request_is_refused_and_the_run_is_stopped(self):
        rec = self.rig.run({"steps": [{"op": "get", "count": 101}, {"op": "sleep", "ms": 60000}]}, wall_clock_s=120)
        fr = rec["forwarded_requests"]
        self.assertEqual(len(self.rig.upstream.calls), 100)
        self.assertEqual((fr["forwarded"], fr["refused_over_cap"], fr["cap_reached"]), (100, 1, True))
        self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("request_cap", 15))
        self.assert_clean(rec)

    def test_exactly_100_requests_do_not_stop_the_run(self):
        rec = self.rig.run({"steps": [{"op": "get", "count": 100}]}, wall_clock_s=120)
        fr = rec["forwarded_requests"]
        self.assertEqual((fr["forwarded"], fr["refused_over_cap"], fr["cap_reached"]), (100, 0, False))
        self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0))


class WallClockTests(RunBase):
    WALL = 4

    def wall_clock_run(self, kind, *, inherit=False, sigterm=None):
        sc = {"steps": [{"op": "spawn", "kind": kind, "inherit_stdio": inherit, "ms": 120000}, {"op": "sleep", "ms": 120000}]}
        if sigterm:
            sc["sigterm"] = sigterm
        rec = self.rig.run(sc, wall_clock_s=self.WALL)
        kids = self.child_pids(rec)
        self.assertEqual(len(kids), 1, rec["outcome"])
        t = rec["timing"]
        self.assertEqual(rec["outcome"]["stop_reason"], "wall_clock")
        self.assertGreaterEqual(t["elapsed_s_from_claim"], self.WALL)
        self.assertLess(t["elapsed_s_from_claim"], self.WALL + 1.5 + 10)
        self.assert_clean(rec, kids)
        return rec

    def test_wall_clock_stops_the_process_and_a_same_group_descendant(self):
        rec = self.wall_clock_run("same-group")
        self.assertEqual(rec["outcome"]["signal"], 15)

    def test_wall_clock_stops_a_setsid_descendant_that_holds_the_output_pipe(self):
        self.wall_clock_run("setsid", inherit=True)

    def test_wall_clock_stops_a_double_forked_descendant(self):
        self.wall_clock_run("double-fork")

    def test_a_process_that_ignores_sigterm_is_killed_after_the_grace(self):
        rec = self.wall_clock_run("same-group", sigterm="ignore")
        self.assertEqual(rec["outcome"]["signal"], 9)
        self.assertTrue(self.rig.fake_events(rec, "fake.sigterm_ignored"))
        self.assertGreaterEqual(rec["timing"]["elapsed_s_from_claim"], self.WALL + 1.5)

    def test_natural_exit_still_reaps_every_surviving_descendant(self):
        steps = [{"op": "spawn", "kind": k, "ms": 120000} for k in ("same-group", "setsid", "double-fork")] + [{"op": "sleep", "ms": 900}]
        rec = self.rig.run({"steps": steps})
        kids = self.child_pids(rec)
        self.assertEqual(len(kids), 3)
        self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0))
        self.assert_clean(rec, kids)
        self.assertGreaterEqual(rec["termination"]["killed_by_tracker"] + rec["termination"]["killed_by_sweep"], 1)

    def test_the_gate_closes_at_the_stop_so_late_model_requests_are_not_forwarded(self):
        steps = [{"op": "sleep", "ms": 5500}, {"op": "post", "count": 2}, {"op": "sleep", "ms": 120000}]
        rec = self.rig.run({"steps": steps}, wall_clock_s=3)
        self.assertEqual(rec["outcome"]["stop_reason"], "wall_clock")
        self.assertEqual(self.rig.upstream.posts(), 0)


class OperatorInterruptTests(RunBase):
    def interrupt(self, sig):
        seen = []

        def sentinel(s, f):
            seen.append(s)
        prev = signal.signal(sig, sentinel)  # a sentinel: if the entry did not own the handler during the run, it records the signal instead
        self.addCleanup(signal.signal, sig, prev)
        # The signal is sent once the stand-in has spawned its descendant and written a ready file (plus a short pause for the process-table
        # sampler), not after a fixed delay: the staging before the claim takes a variable 2 to 4 seconds, and a signal that lands before
        # the claim is a different, separately tested refusal.
        ready, stop = f"ready-{self.rig.marker}", threading.Event()
        self.addCleanup(stop.set)

        def watcher():
            end = time.time() + 100
            while not stop.is_set() and time.time() < end:
                if any(Path("/tmp").glob(f"v3p-adopter-candidate-*/ws/repo/{ready}")):
                    time.sleep(0.4)
                    os.kill(os.getpid(), sig)
                    return
                time.sleep(0.1)
        threading.Thread(target=watcher, daemon=True).start()
        steps = [{"op": "spawn", "kind": "setsid", "ms": 120000}, {"op": "fs", "action": "write", "path": f"$REPO/{ready}", "label": "ready"},
                 {"op": "sleep", "ms": 120000}]
        rec = self.rig.run({"steps": steps}, wall_clock_s=120)
        self.assertEqual(seen, [], "the entry must own the signal handler while a run is active")
        self.assertIs(signal.getsignal(sig), sentinel, "the previous handler is restored after the run")
        self.assertEqual(rec["outcome"]["stop_reason"], "operator_interrupt")
        self.assertEqual(len(self.child_pids(rec)), 1)
        self.assert_clean(rec, self.child_pids(rec))

    def test_sigint_stops_the_run_and_cleans_up(self):
        self.interrupt(signal.SIGINT)

    def test_sigterm_stops_the_run_and_cleans_up(self):
        self.interrupt(signal.SIGTERM)

    def test_an_interrupt_before_the_claim_refuses_and_starts_nothing(self):
        real_pin = T.ae._prelaunch_pin

        def pin_then_interrupt(*a, **kw):
            out = real_pin(*a, **kw)
            os.kill(os.getpid(), signal.SIGINT)  # lands after the identity gates and before the claim
            return out
        prev = signal.signal(signal.SIGINT, signal.SIG_DFL)
        self.addCleanup(signal.signal, signal.SIGINT, prev)
        fake = self.rig.write_fake({"steps": []})
        with mock.patch.object(T.ae, "_prelaunch_pin", side_effect=pin_then_interrupt), self.assertRaises(T.ae.EntryRefusal) as cm:
            T.ae.run_role(self.rig.spec(fake), credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, "interrupted")
        self.assertEqual((self.rig.events, self.rig.claims()), ([], []), "no claim and no credential lookup")
        self.assertEqual(self.survivors(), [])
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_DFL, "the previous handler is restored")


class UnverifiedCleanupTests(RunBase):
    def test_a_blind_final_check_is_reported_as_unverified_and_the_run_directory_is_kept(self):
        made = []
        real_make, real_reap = ae.make_layout, ae._RoleRun._reap

        def make(role):
            lay = real_make(role)
            made.append(lay)
            self.addCleanup(lay.remove)
            return lay

        def blind_reap(run):
            with mock.patch.object(ae, "_PS", "/nonexistent/ps"):  # `ps` cannot be run while the cleanup checks
                real_reap(run)
        with mock.patch.object(ae, "make_layout", make), mock.patch.object(ae._RoleRun, "_reap", blind_reap):
            rec = self.rig.run({"steps": [{"op": "sleep", "ms": 300}]}, wall_clock_s=60)
        term = rec["termination"]
        self.assertIsNone(term["remaining_after_cleanup"], term)
        self.assertIs(term["process_table_unreadable"], True)
        self.assertIs(term["layout_removed_after_receipt"], False)
        self.assertTrue(made[0].base.exists(), "an unverified cleanup keeps the run directory for inspection")
        self.assertTrue(any("could not be verified" in w for w in rec["warnings"]), rec["warnings"])
        self.assertEqual(rec["outcome"]["stop_reason"], "natural_exit")
        self.assertEqual(self.survivors(), [], "the stand-in exited by itself")


# ------------------------------------------------------------------------------------------------------------- soft native-credit target
class SoftTargetTests(RunBase):
    def test_target_observed_on_stdout_stops_new_work_and_keeps_the_final_overrun(self):
        steps = [{"op": "credit", "nano": 140 * BIG, "via": "stdout"}, {"op": "post", "count": 1},
                 {"op": "credit", "nano": 160 * BIG, "via": "stdout"}, {"op": "sleep", "ms": 500},
                 {"op": "post", "count": 3}, {"op": "credit", "nano": 161 * BIG, "via": "usage_file"}]
        rec = self.rig.run({"steps": steps}, soft_target=150, soft_grace_s=4)
        nc, fr, out = rec["native_credits"], rec["forwarded_requests"], rec["outcome"]
        self.assertEqual((out["stop_reason"], out["exit"], out["signal"]), ("soft_target", 0, None))
        self.assertEqual((nc["target"], nc["effective_target"], nc["target_kind"], nc["native_flag_passed"]), (150, 150, "role", 150))
        self.assertEqual(nc["soft_target_observation"]["credits"], 160.0)
        self.assertEqual(nc["soft_target_observation"]["source"], "stdout")
        self.assertIsNotNone(nc["soft_target_observed_at_s"])
        self.assertGreaterEqual(nc["live_observations"], 2)
        self.assertEqual(nc["final"]["credits"], 161.0)
        self.assertEqual(nc["final"]["source"], "usage_file_final")
        self.assertRegex(nc["final"]["observed_at"], r"^\d{4}-\d\d-\d\dT")
        self.assertEqual(nc["overrun"], {"credits": 11.0, "exceeded": True})
        self.assertEqual((fr["forwarded"], fr["gated_after_stop"]), (1, 3))
        self.assertEqual(self.rig.upstream.posts(), 1, "no new model work reaches the upstream after the soft target")
        self.assertIn("cannot bound", nc["limits_note"])
        self.assertIn("not a quota", nc["semantics"])
        self.assert_clean(rec)

    def credit_source_case(self, via, label):
        rec = self.rig.run({"steps": [{"op": "credit", "nano": 155 * BIG, "via": via}, {"op": "sleep", "ms": 60000}]}, soft_target=150, soft_grace_s=1)
        nc = rec["native_credits"]
        self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("soft_target", 15))
        live = [o for o in nc["observations"] if o["live"]]
        self.assertTrue(live and live[0]["source"] == label, nc["observations"])
        self.assertEqual(nc["soft_target_observation"]["credits"], 155.0)
        self.assertEqual(nc["final"]["credits"], 155.0)
        self.assertEqual(nc["overrun"], {"credits": 5.0, "exceeded": True})
        self.assertIn(label.split(":")[0], nc["soft_stop_basis"])
        self.assert_clean(rec)

    def test_target_observed_by_polling_the_usage_file(self):
        self.credit_source_case("usage_file", "usage_file")

    def test_target_observed_in_the_cli_log_directory(self):
        self.credit_source_case("log", "log:process-fake.log")

    def test_target_observed_in_the_session_event_log(self):
        self.credit_source_case("session", "session:s1/events.jsonl")

    def test_no_live_credit_exposure_is_stated_not_hidden(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 1}]})
        nc = rec["native_credits"]
        self.assertEqual(nc["live_observations"], 0)
        self.assertIn("no live observation", nc["soft_stop_basis"])
        self.assertIn("--max-ai-credits", nc["soft_stop_basis"])
        self.assertEqual((nc["native_flag_passed"], nc["final"]["source"], nc["final"]["credits"]), (150, "usage_file_final", 0.0))
        self.assertEqual(nc["overrun"], {"credits": -150.0, "exceeded": False})
        self.assertIsNone(nc["soft_target_observed_at_s"])

    def test_missing_usage_and_no_observation_leave_the_final_unknown(self):
        rec = self.rig.run({"steps": [{"op": "sleep", "ms": 60000}]}, wall_clock_s=3)
        nc = rec["native_credits"]
        self.assertEqual((nc["final"]["credits"], nc["final"]["source"]), (None, None))
        self.assertEqual(nc["overrun"], {"credits": None, "exceeded": None})
        self.assertIn("unknown", nc["soft_stop_basis"].lower())

    def test_the_combined_target_lowers_the_native_flag_and_the_stop(self):
        steps = [{"op": "credit", "nano": 105 * BIG, "via": "stdout"}, {"op": "sleep", "ms": 60000}]
        rec = self.rig.run({"steps": steps}, spent_so_far=200, soft_grace_s=1)
        nc = rec["native_credits"]
        argv = self.rig.fake_events(rec, "fake.argv")[0]["argv"]
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], "100")
        self.assertEqual((nc["target"], nc["effective_target"], nc["target_kind"], nc["native_flag_passed"]), (150, 100, "combined", 100))
        self.assertEqual(rec["outcome"]["stop_reason"], "soft_target")
        self.assertEqual(nc["overrun"], {"credits": 5.0, "exceeded": True})

    def test_a_spent_budget_leaves_no_room_and_nothing_starts(self):
        rec = None
        with self.assertRaises(ae.EntryRefusal) as cm:
            rec = self.rig.run({"steps": []}, spent_so_far=300)
        self.assertEqual(cm.exception.gate, "budget")
        self.assertIsNone(rec)
        self.assertEqual((self.rig.events, self.rig.claims()), ([], []))


# ------------------------------------------------------------------------------------------------------------- model identity
class ModelTests(RunBase):
    def test_a_request_for_the_wrong_model_is_refused_and_kills_the_run(self):
        for model in ("auto", "gpt-4.1"):
            with self.subTest(model=model):
                rig = T.Rig(self)
                rec = rig.run({"steps": [{"op": "post", "count": 1, "model": model}, {"op": "sleep", "ms": 60000}]}, wall_clock_s=60)
                self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("model_violation", 9))
                self.assertEqual(rig.upstream.posts(), 0, "a refused model request is never forwarded")
                self.assertTrue(rec["run_validity"].startswith("invalid"), rec["run_validity"])
                self.assertGreaterEqual(rec["model_identity"]["refused_auto_or_missing_or_outside"], 1)
                self.assertLess(rec["timing"]["elapsed_s_from_claim"], 30)

    def test_a_served_alias_is_accepted(self):
        self.rig.upstream.served = "claude-sonnet-5-5"
        rec = self.rig.run({"steps": [{"op": "post", "count": 2}]})
        mi = rec["model_identity"]
        self.assertEqual(mi["served_differs_from_requested"], [])
        self.assertEqual(mi["served_id_equivalence_applied"], [{"requested": "claude-sonnet-5.5", "served": "claude-sonnet-5-5"}])
        self.assertTrue(rec["run_validity"].startswith(ae.VALID_MODEL_IDENTITY), rec["run_validity"])

    def test_a_served_mismatch_is_flagged_invalid_without_a_kill(self):
        self.rig.upstream.served = "gpt-4.1"
        rec = self.rig.run({"steps": [{"op": "post", "count": 2}]})
        mi = rec["model_identity"]
        self.assertEqual(mi["served_differs_from_requested"], [{"requested": "claude-sonnet-5.5", "served": "gpt-4.1"}] * 2)
        self.assertTrue(mi["fallback_or_auto_observed"])
        self.assertTrue(rec["run_validity"].startswith("invalid: model identity"), rec["run_validity"])
        self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0))

    def test_usage_models_outside_the_allowed_set_make_the_run_invalid(self):
        rec = self.rig.run({"usage_models": ["gpt-4.1"], "steps": [{"op": "post", "count": 1}]})
        mi = rec["model_identity"]
        self.assertEqual((mi["usage_model_metrics_keys"], mi["usage_models_outside_allowed_set"]), (["gpt-4.1"], ["gpt-4.1"]))
        self.assertTrue(rec["run_validity"].startswith("invalid: model identity"), rec["run_validity"])

    def test_a_run_whose_requests_never_name_the_approved_model_is_invalid(self):
        rec = self.rig.run({"steps": []})
        self.assertEqual(rec["model_identity"]["model_requests"], 0)
        self.assertEqual(rec["run_validity"], "invalid: no model request reached the proxy")

    def test_normal_run_records_the_usage_model_keys(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 1}]})
        mi = rec["model_identity"]
        self.assertEqual(mi["usage_model_metrics_keys"], ["claude-sonnet-5.5"])
        self.assertEqual(mi["requested_models"], ["claude-sonnet-5.5"])
        self.assertEqual(mi["served_models"], ["claude-sonnet-5.5"])


# ------------------------------------------------------------------------------------------------------------- discovery and dispatch
class DiscoveryDispatchTests(RunBase):
    def test_dispatch_and_discovery_are_recorded_when_the_stream_exposes_them(self):
        skills = [{"name": "jig:start", "source": "plugin", "enabled": True, "path": str(self.rig.snapshot / ".github" / "skills" / "start" / "SKILL.md")}]
        tool = lambda name, args, **kw: {"op": "emit", "event": {"type": "tool.execution_start", "data": {"toolName": name, "arguments": args, **kw}}}  # noqa: E731
        steps = [{"op": "emit", "event": {"type": "session.skills_loaded", "data": {"skills": skills}}},
                 tool("skill", {"skill": "start"}), tool("bash", {"command": "python3 skills/spec-workflow/workflow.py --help"}),
                 tool("task", {"agent_type": "jig:architect", "prompt": "x"}), tool("view", {"path": "x"}, parentToolCallId="c1")]
        rec = self.rig.run({"steps": steps})
        dsp, disc = rec["dispatch"], rec["discovery"]
        self.assertEqual(dsp["status"], "observed")
        self.assertEqual(dsp["top_level_tools"], {"skill": 1, "bash": 1, "task": 1})
        self.assertEqual(dsp["nested_tool_events"], 1)
        self.assertEqual(dsp["skill_calls"], [{"skill": "start"}])
        self.assertEqual(dsp["jig_literals_in_arguments"]["workflow.py"], 1)
        self.assertIs(disc["observe_only"], True)
        self.assertIs(disc["skills_loaded_event_seen"], True)
        self.assertEqual(disc["skills"][0]["name"], "jig:start")
        self.assertEqual(disc["violations"], [])
        self.assertEqual(rec["outcome"]["stop_reason"], "natural_exit")

    def test_discovery_violations_are_observations_and_never_kill_the_run(self):
        skills = [{"name": "rogue", "source": "personal", "enabled": True, "path": "/elsewhere/SKILL.md"}]
        rec = self.rig.run({"steps": [{"op": "emit", "event": {"type": "session.skills_loaded", "data": {"skills": skills}}}, {"op": "post", "count": 1}]})
        self.assertTrue(rec["discovery"]["violations"])
        self.assertEqual((rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0))

    def test_no_exposure_is_unknown_never_zero_or_neither(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 1}]})
        dsp, disc = rec["dispatch"], rec["discovery"]
        self.assertTrue(dsp["status"].startswith("UNKNOWN"), dsp)
        self.assertIsNone(dsp["top_level_tools"])
        self.assertIsNone(dsp["skill_calls"])
        self.assertIs(disc["skills_loaded_event_seen"], False)
        self.assertIs(disc["prelaunch_skill_inventory"]["verified"], True)
        self.assertIn("neither", rec["workflow_exposure_reading"])
        self.assertIn("never", rec["workflow_exposure_reading"])


# ------------------------------------------------------------------------------------------------------------- judge role
class JudgeRoleTests(RunBase):
    def test_judge_is_read_only_over_the_bundle_with_its_own_soft_target(self):
        bundle = self.rig.bundle()
        fs = lambda action, path, label: {"op": "fs", "action": action, "path": path, "label": label}  # noqa: E731
        steps = [fs("read", str(bundle / "evidence.txt"), "bundle_read"), fs("write", str(bundle / "x.txt"), "bundle_write"),
                 fs("write", str(self.rig.input / "x.txt"), "input_write"), fs("write", "scratch.txt", "scratch_write"),
                 {"op": "tools"}, {"op": "canary", "port": 9}, {"op": "post", "count": 1}]
        rec = self.rig.run({"steps": steps}, role="judge")
        got = self.fs_results(rec)
        self.assertEqual(got["bundle_read"], (True, None))
        self.assertEqual(got["scratch_write"], (True, None))
        self.assertEqual(got["bundle_write"], (False, "EPERM"))
        self.assertEqual(got["input_write"], (False, "EPERM"))
        self.assertFalse((bundle / "x.txt").exists())
        r = self.rig.fake_events(rec, "fake.tools")[0]["r"]
        for name in ("mkfifo", "curl"):
            self.assertEqual((r[name]["status"], r[name]["err"]), (None, "EPERM"), name)
        for name in ("git", "python"):
            self.assertIsNone(r[name]["status"], name)
            self.assertIn(r[name]["err"], ("EPERM", "ENOENT"), name)
        self.assertEqual(self.rig.fake_events(rec, "fake.canary")[0]["result"], "EPERM")
        argv = self.rig.fake_events(rec, "fake.argv")[0]["argv"]
        self.assertEqual(argv[argv.index("--add-dir") + 1], str(bundle))
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], "20")
        self.assertNotIn("--plugin-dir", argv)
        nc = rec["native_credits"]
        self.assertEqual((rec["role"], rec["arm"], nc["target"], nc["effective_target"]), ("judge", None, 20, 20))
        self.assertEqual(self.rig.claims(), ["offline-control-judge-judge.claim"])
        self.assertEqual(Path(rec["receipt_file"]).name, f"offline-control-judge-{self._testMethodName[:60]}.receipt.json")

    def test_judge_soft_target_stops_at_20(self):
        steps = [{"op": "credit", "nano": 21 * BIG, "via": "stdout"}, {"op": "sleep", "ms": 60000}]
        rec = self.rig.run({"steps": steps}, role="judge", soft_grace_s=1)
        self.assertEqual((rec["outcome"]["stop_reason"], rec["native_credits"]["overrun"]), ("soft_target", {"credits": 1.0, "exceeded": True}))

    def test_judge_target_follows_the_combined_remainder(self):
        rec = self.rig.run({"steps": []}, role="judge", spent_so_far=310)
        self.assertEqual((rec["native_credits"]["effective_target"], rec["native_credits"]["target_kind"]), (10, "combined"))


# ------------------------------------------------------------------------------------------------------------- main -> run_role wiring
class MainWiringTests(RunBase):
    LOGIN = "someone-else"

    def argv(self, fake: Path) -> list[str]:
        t = self.rig.tmp
        (t / "prereg.json").write_text(json.dumps({"order": ["A", "B"], "candidate": {"model": "claude-sonnet-5.5", "reasoning_effort": "high", "max_autopilot_continues": 10},
                                                   "judge": {"model": "claude-sonnet-5.5", "reasoning_effort": "high", "max_autopilot_continues": 5, "prompt_sha256": "0" * 64}}))
        return ["candidate", "--arm", "A", "--prereg", str(t / "prereg.json"), "--out", str(t / "main-out"), "--retain", str(t / "main-retain"),
                "--i-have-owner-approval", ae.APPROVAL_REF, "--expected-login", self.LOGIN, "--cli", str(fake)]

    def call_main(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = ae.main(argv)
        return rc, buf.getvalue()

    def test_a_stand_in_cli_is_refused_before_any_credential_lookup(self):
        fake = self.rig.write_fake({"steps": []})
        with mock.patch.object(T.px, "GhAuthToken") as gat, mock.patch.object(T.px, "RealUpstream") as ru:
            rc, out = self.call_main(self.argv(fake))
        self.assertEqual(rc, 2, out)
        self.assertIn("cli-identity", out)
        gat.assert_not_called()
        ru.assert_not_called()
        self.assertFalse((self.rig.tmp / "main-out" / "claims").exists())

    def test_main_reaches_the_supervised_run_with_the_owner_limits(self):
        """Real-mode wiring: main builds the 100/1800/150 spec, the real input and frozen snapshot gates pass, and the supervised run stops
        at the 101st forwarded request. Only the three seams that would reach a provider are replaced: the CLI hash check (the CLI is a
        stand-in), the credential lookup and the upstream. No provider call and no credential lookup happen."""
        fake = self.rig.write_fake({"steps": [{"op": "post", "count": 101}, {"op": "sleep", "ms": 60000}]})
        inert = self.rig.upstream
        ident = {"path": str(fake), "sha256": common.sha256_file(fake), "version": "stand-in"}
        with mock.patch.object(d, "check_identity", return_value=ident), mock.patch.object(T.px, "GhAuthToken") as gat, \
                mock.patch.object(T.px, "RealUpstream", return_value=inert), mock.patch.object(d, "verify_identity", return_value=(self.LOGIN, None)) as vi:
            gat.return_value.token.return_value = T.FAKE_NEEDLE
            rc, out = self.call_main(self.argv(fake))
        self.assertEqual(rc, 0, out)
        self.assertIs(json.loads(out)["cleanup_verified"], True, out)
        gat.assert_called_once_with(self.LOGIN)
        vi.assert_called_once()
        rec = json.loads((self.rig.tmp / "main-out" / "candidate-A.receipt.json").read_text())
        self.assertEqual((rec["mode"], rec["role"], rec["arm"]), ("real", "candidate", "A"))
        self.assertEqual(rec["limits"]["hard"], {"max_forwarded_requests": 100, "wall_clock_s": 1800})
        self.assertEqual(rec["native_credits"]["target"], 150)
        self.assertEqual(rec["identities"]["input"]["expected_digest"], T.INPUT_FULL)
        self.assertEqual(rec["identities"]["snapshot"]["expected_digest"], T.FROZEN_DIGEST["A"])
        self.assertEqual(inert.posts(), 100)
        self.assertEqual((rec["outcome"]["stop_reason"], rec["forwarded_requests"]["forwarded"], rec["forwarded_requests"]["cap_reached"]), ("request_cap", 100, True))
        self.assertIs(rec["identities"]["cli"]["is_pinned_native_binary"], False)
        self.assertIn("stand-in", rec["warnings"][0])
        self.assertEqual(rec["request"]["sha256"], ae.REQUEST_SHA256)
        argv = self.rig.fake_events(rec, "fake.argv")[0]["argv"]
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], "150")
        self.assertEqual(argv[argv.index("--reasoning-effort") + 1], "high")
        self.assertEqual(argv[argv.index("--max-autopilot-continues") + 1], "10")
        self.assertEqual(self.survivors(), [])
        self.assertEqual(common.digest_of_digest(common.tree_digest(T.COMMON_INPUT, skip_dirs=())), T.INPUT_FULL, "the recovered input is unchanged")


if __name__ == "__main__":
    unittest.main()
