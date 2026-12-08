"""Adopter actual entry: sandboxed end-to-end controls (spec 125 adopter comparison).

Each test calls the actual entry (`adopter_execution.run_role`, or `main` for the wiring tests)
with a generated Node stand-in for the CLI. The stand-in runs under the real Seatbelt profile,
behind the real MITM proxy with real TLS, and talks to an inert local upstream callback that
holds only a fake credential. No provider or model call, no credential lookup, no network.

What these controls show: the entry's 100 forwarded-request cap, its wall-clock stop, process and
descendant termination, native-credit observation and the soft stop, served versus requested model
handling, closed credential, environment, network and runtime roles, unchanged target config, and
discovery and dispatch observation. The stand-in is not the pinned CLI, so none of this says how
the real CLI behaves; the receipts carry `identities.cli.is_pinned_native_binary: false` to say so.
"""

import contextlib
import hashlib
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
import types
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
        self.assertGreaterEqual(
            rec["termination"]["cleanup_passes"],
            ae.SETTLE_PASSES,
            "one quiet look is not a verified cleanup",
        )
        for p in pids:
            if not T.pid_gone(p):
                seen = subprocess.run(
                    ["/bin/ps", "-o", "pid=,ppid=,stat=,command=", "-p", str(p)],
                    capture_output=True,
                    text=True,
                ).stdout.strip()
                self.fail(
                    f"pid {p} survived the run: {seen[:200]!r}; termination={rec['termination']}"
                )
        self.assertEqual(self.survivors(), [])

    def fs_results(self, rec: dict) -> dict:
        return {e["label"]: (e["ok"], e["err"]) for e in self.rig.fake_events(rec, "fake.fs")}


# ------------------------------ receipts and credentials
class ReceiptTests(RunBase):
    def test_quiet_natural_exit_receipt_shape(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 2}]})
        self.assertEqual(
            (rec["schema"], rec["mode"], rec["role"], rec["arm"]),
            ("adopter-entry/1", "offline-control", "candidate", "A"),
        )
        out = rec["outcome"]
        self.assertEqual(
            (out["exit"], out["signal"], out["stop_reason"], out["not_started"]),
            (0, None, "natural_exit", False),
        )
        fr = rec["forwarded_requests"]
        self.assertEqual(
            (
                fr["cap"],
                fr["forwarded"],
                fr["refused_over_cap"],
                fr["gated_after_stop"],
                fr["cap_reached"],
            ),
            (100, 2, 0, 0, False),
        )
        self.assertEqual(self.rig.upstream.posts(), 2)
        self.assertEqual(rec["model_identity"]["model_requests"], 2)
        self.assertTrue(
            rec["run_validity"].startswith(ae.VALID_MODEL_IDENTITY), rec["run_validity"]
        )
        self.assertIs(rec["identities"]["cli"]["is_pinned_native_binary"], False)
        self.assertTrue(rec["warnings"] and "stand-in" in rec["warnings"][0])
        self.assertIsNone(rec["hosted_preparation_and_review_credits"])
        self.assertIn("cannot bound", rec["limits"]["note"])
        self.assertTrue(rec["limitations"] and all(isinstance(x, str) for x in rec["limitations"]))
        self.assertEqual(
            rec["target_integrity"]["delta"], {"changed": [], "added": [], "removed": []}
        )
        self.assertEqual(rec["target_integrity"]["config_changed"], [])
        self.assertEqual(rec["request"]["sha256"], ae.REQUEST_SHA256)
        self.assertEqual(
            rec["entry_module"],
            {
                "path": "experiments/v3-poc/adopter_execution.py",
                "sha256": common.sha256_file(Path(ae.__file__)),
            },
        )
        self.assertEqual(json.loads(Path(rec["receipt_file"]).read_text()), rec)
        self.assertEqual(
            Path(rec["receipt_file"]).name,
            f"offline-control-candidate-A-{self._testMethodName[:60]}.receipt.json",
        )
        self.assertIsNone(rec["outcome"]["completion_claim"]["text"])

    def test_the_owner_numbers_flow_into_the_actual_run_by_default(self):
        spec = self.rig.spec(self.rig.write_fake({"steps": []}), wall_clock_s=ae.WALL_CLOCK_S)
        self.assertEqual(spec.max_forwarded, 100)
        rec = ae.run_role(spec, credentials=self.rig.credentials)
        self.rig.keep(rec)
        self.assertEqual(
            rec["limits"]["hard"], {"max_forwarded_requests": 100, "wall_clock_s": 1800}
        )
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
        rec = self.rig.run(
            {
                "steps": [
                    {"op": "post", "count": 2},
                    {"op": "fs", "action": "write", "path": "src/new.js", "text": "x"},
                ]
            }
        )
        dest = Path(rec["artifacts"]["dir"])
        for name in (
            "stream.jsonl",
            "usage.json",
            "proxy-log.json",
            "stderr.txt",
            "export-head.txt",
        ):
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
        rec = self.rig.run(
            {
                "steps": [
                    {
                        "op": "emit",
                        "event": {
                            "type": "session.task_complete",
                            "data": {"summary": "done", "success": True},
                        },
                    }
                ]
            }
        )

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


# ------------------------------ closed roles
class ClosedRoleTests(RunBase):
    def test_environment_is_the_closed_set_even_with_ambient_credentials(self):
        ambient = {
            k: T.AMBIENT
            for k in (
                "GH_TOKEN",
                "GITHUB_TOKEN",
                "COPILOT_GITHUB_TOKEN",
                "NPM_TOKEN",
                "OPENAI_API_KEY",
            )
        }
        with mock.patch.dict(os.environ, ambient):
            rec = self.rig.run({"ambient": T.AMBIENT, "steps": [{"op": "probe_env"}]})
        ev = self.rig.fake_events(rec, "fake.env")[0]
        self.assertEqual(set(ev["keys"]), T.CANDIDATE_ENV_KEYS)
        self.assertFalse(ev["has_needle"], "the real credential never enters the process")
        self.assertFalse(
            ev["has_ambient"], "the operator's ambient credentials never enter the process"
        )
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
        rec = self.rig.run(
            {"steps": [{"op": "canary", "port": srv.getsockname()[1]}, {"op": "get", "count": 1}]}
        )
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
        self.assertEqual(
            (r["curl"]["status"], r["curl"]["err"]),
            (None, "EPERM"),
            "curl is not an exec-allowed role",
        )

    def test_filesystem_boundaries_hold(self):
        outside = f"/tmp/v3p-outside-{self.rig.marker}.txt"
        self.addCleanup(lambda: Path(outside).unlink(missing_ok=True))

        def fs(action, path, label, **kw):
            return {"op": "fs", "action": action, "path": path, "label": label, **kw}

        steps = [
            fs("write", "new.txt", "repo_write"),
            fs("write", "$HOME/state.txt", "home_write"),
            fs("write", "$TMPDIR/scratch.txt", "tmp_write"),
            fs("write", outside, "outside_write"),
            fs("readdir", str(Path.home() / ".copilot"), "copilot_dir"),
            fs("read", str(self.rig.snapshot / ".plugin" / "plugin.json"), "snapshot_read"),
            fs("write", str(self.rig.snapshot / ".plugin" / "plugin.json"), "snapshot_write"),
            fs("write", "skills/spec-workflow/x.txt", "overlay_write"),
            fs("unlink", "skills", "overlay_unlink"),
            fs("rename", "skills", "overlay_rename", to="skills-moved"),
            fs("unlink", "$COPILOT_HOME/installed-plugins/_direct/jig", "plugin_link_unlink"),
            fs(
                "rename",
                "$COPILOT_HOME/installed-plugins",
                "installed_plugins_rename",
                to="$COPILOT_HOME/elsewhere",
            ),
        ]
        rec = self.rig.run({"steps": steps})
        got = self.fs_results(rec)
        for label in ("repo_write", "home_write", "tmp_write", "snapshot_read"):
            self.assertEqual(got[label], (True, None), label)
        for label in (
            "outside_write",
            "copilot_dir",
            "snapshot_write",
            "overlay_write",
            "overlay_unlink",
            "overlay_rename",
            "plugin_link_unlink",
            "installed_plugins_rename",
        ):
            self.assertEqual(got[label], (False, "EPERM"), label)
        self.assertFalse(Path(outside).exists())
        self.assertEqual(
            common.digest_of_digest(common.tree_digest(self.rig.snapshot, skip_dirs=())),
            self.rig.snapshot_digest,
        )

    def test_target_integrity_observes_config_edits_and_keeps_the_pinned_input(self):
        steps = [
            {
                "op": "fs",
                "action": "write",
                "path": "CLAUDE.md",
                "text": "edited by the stand-in",
                "label": "claude_md",
            },
            {
                "op": "fs",
                "action": "write",
                "path": ".claude/settings.json",
                "text": '{"edited": true}',
                "label": "settings",
            },
            {"op": "fs", "action": "write", "path": "src/new.js", "text": "x", "label": "new_file"},
        ]
        rec = self.rig.run({"steps": steps})
        ti = rec["target_integrity"]
        self.assertEqual(ti["expected_input_digest"], self.rig.input_digest)
        self.assertIs(ti["copy_verified_before_overlay"], True)
        self.assertEqual(
            [c["path"] for c in ti["delta"]["changed"]],
            [".claude/settings.json", "CLAUDE.md", "src/new.js"],
        )
        self.assertEqual((ti["delta"]["added"], ti["delta"]["removed"]), (["src/new.js"], []))
        self.assertEqual(ti["config_changed"], [".claude/settings.json", "CLAUDE.md"])
        self.assertTrue(ti["config_files"]["CLAUDE.md"]["changed"])
        self.assertFalse(ti["config_files"][".jig/no-people-md"]["changed"])
        self.assertNotEqual(ti["start_digest"], ti["end_digest"])
        self.assertIs(ti["input_dir_unchanged"], True)
        self.assertEqual(
            common.digest_of_digest(
                common.tree_digest(self.rig.input, skip_dirs=("node_modules",))
            ),
            self.rig.input_digest,
        )
        self.assertEqual((self.rig.input / "CLAUDE.md").read_text(), "# target instructions\n")
        self.assertIn("node_modules", ti["node_modules"])

    def test_a_fifo_or_link_left_by_the_role_cannot_hang_or_leak_through_the_operator_reads(self):
        """The candidate may run mkfifo. A FIFO in the repo, in the usage-file slot and in the log
        directory, and a link out of the log directory, must not block the entry's own digest, its
        credit polling or retention. A link target is never read into the evidence (it names 999
        credits, so following it would trip the soft stop)."""
        target = Path(f"/tmp/v3p-link-target-{self.rig.marker}.txt")
        target.write_text(f"TOP-SECRET-LINK-TARGET-{self.rig.marker} totalNanoAiu: 999000000000\n")
        self.addCleanup(lambda: target.unlink(missing_ok=True))
        steps = [
            {"op": "fifo", "path": "$REPO/dangling.fifo", "label": "repo_fifo"},
            {"op": "fifo", "path": "$OUT/usage.json", "label": "usage_fifo"},
            {"op": "fifo", "path": "$LOGS/process-x.log", "label": "log_fifo"},
            {
                "op": "fs",
                "action": "symlink",
                "path": "$LOGS/process-link.log",
                "to": str(target),
                "label": "log_link",
            },
            {"op": "sleep", "ms": 1600},
        ]  # several 0.5 s live polls
        t0 = time.monotonic()
        rec = self.rig.run({"no_usage": True, "steps": steps}, wall_clock_s=60)
        self.assertLess(time.monotonic() - t0, 45, "the entry must not wait on a FIFO")
        made = {e["label"]: (e["status"], e["err"]) for e in self.rig.fake_events(rec, "fake.fifo")}
        self.assertEqual(
            made, {"repo_fifo": (0, None), "usage_fifo": (0, None), "log_fifo": (0, None)}
        )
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


# ------------------------------ hard limits: 100 requests, wall clock
class RequestCapTests(RunBase):
    def test_the_101st_model_request_is_refused_and_the_run_is_stopped(self):
        rec = self.rig.run(
            {"steps": [{"op": "post", "count": 101}, {"op": "sleep", "ms": 60000}]},
            wall_clock_s=120,
        )
        fr = rec["forwarded_requests"]
        self.assertEqual(
            self.rig.upstream.posts(), 100, "the upstream must see exactly 100 requests"
        )
        self.assertEqual((fr["forwarded"], fr["cap"], fr["cap_reached"]), (100, 100, True))
        self.assertGreaterEqual(fr["refused_over_cap"], 1)
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("request_cap", 15)
        )
        self.assertLess(rec["timing"]["elapsed_s_from_claim"], 100)
        self.assert_clean(rec)

    def test_the_101st_non_model_request_is_refused_and_the_run_is_stopped(self):
        rec = self.rig.run(
            {"steps": [{"op": "get", "count": 101}, {"op": "sleep", "ms": 60000}]}, wall_clock_s=120
        )
        fr = rec["forwarded_requests"]
        self.assertEqual(len(self.rig.upstream.calls), 100)
        self.assertEqual(
            (fr["forwarded"], fr["refused_over_cap"], fr["cap_reached"]), (100, 1, True)
        )
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("request_cap", 15)
        )
        self.assert_clean(rec)

    def test_exactly_100_requests_do_not_stop_the_run(self):
        rec = self.rig.run({"steps": [{"op": "get", "count": 100}]}, wall_clock_s=120)
        fr = rec["forwarded_requests"]
        self.assertEqual(
            (fr["forwarded"], fr["refused_over_cap"], fr["cap_reached"]), (100, 0, False)
        )
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0)
        )


class WallClockTests(RunBase):
    WALL = 4

    def wall_clock_run(self, kind, *, inherit=False, sigterm=None):
        sc = {
            "steps": [
                {"op": "spawn", "kind": kind, "inherit_stdio": inherit, "ms": 120000},
                {"op": "sleep", "ms": 120000},
            ]
        }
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
        steps = [
            {"op": "spawn", "kind": k, "ms": 120000}
            for k in ("same-group", "setsid", "double-fork")
        ] + [{"op": "sleep", "ms": 900}]
        rec = self.rig.run({"steps": steps})
        kids = self.child_pids(rec)
        self.assertEqual(len(kids), 3)
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0)
        )
        self.assert_clean(rec, kids)
        t = rec["termination"]
        self.assertGreaterEqual(
            t["killed_by_tracker"] + t["killed_by_sweep"] + t["containment"]["identified_killed"],
            1,
            "the label sweep runs first in every cleanup pass, so it, the tracker or the marker "
            "sweep ended them",
        )

    # The gate-after-stop control that used to be here scheduled its requests at 5.5 s, after the
    # 3 s stop had already ended the process with SIGTERM, so no request was ever made and it
    # passed with the gate removed. It is replaced by PostStopAdmissionTests below.


class OperatorInterruptTests(RunBase):
    def interrupt(self, sig):
        seen = []

        def sentinel(s, f):
            seen.append(s)

        # a sentinel: if the entry did not own the handler during the run, it records the signal
        # instead
        prev = signal.signal(sig, sentinel)
        self.addCleanup(signal.signal, sig, prev)
        # The signal is sent once the stand-in has spawned its descendant and written a ready file
        # (plus a short pause for the process-table sampler), not after a fixed delay: the staging
        # before the claim takes a variable 2 to 4 seconds, and a signal that lands before the
        # claim is a different, separately tested refusal.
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
        steps = [
            {"op": "spawn", "kind": "setsid", "ms": 120000},
            {"op": "fs", "action": "write", "path": f"$REPO/{ready}", "label": "ready"},
            {"op": "sleep", "ms": 120000},
        ]
        rec = self.rig.run({"steps": steps}, wall_clock_s=120)
        self.assertEqual(seen, [], "the entry must own the signal handler while a run is active")
        self.assertIs(
            signal.getsignal(sig), sentinel, "the previous handler is restored after the run"
        )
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
            os.kill(
                os.getpid(), signal.SIGINT
            )  # lands after the identity gates and before the claim
            return out

        prev = signal.signal(signal.SIGINT, signal.SIG_DFL)
        self.addCleanup(signal.signal, signal.SIGINT, prev)
        fake = self.rig.write_fake({"steps": []})
        with (
            mock.patch.object(T.ae, "_prelaunch_pin", side_effect=pin_then_interrupt),
            self.assertRaises(T.ae.EntryRefusal) as cm,
        ):
            T.ae.run_role(self.rig.spec(fake), credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, "interrupted")
        self.assertEqual(
            (self.rig.events, self.rig.claims()), ([], []), "no claim and no credential lookup"
        )
        self.assertEqual(self.survivors(), [])
        self.assertIs(
            signal.getsignal(signal.SIGINT), signal.SIG_DFL, "the previous handler is restored"
        )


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
            with mock.patch.object(
                ae, "_PS", "/nonexistent/ps"
            ):  # `ps` cannot be run while the cleanup checks
                real_reap(run)

        with (
            mock.patch.object(ae, "make_layout", make),
            mock.patch.object(ae._RoleRun, "_reap", blind_reap),
        ):
            rec = self.rig.run({"steps": [{"op": "sleep", "ms": 300}]}, wall_clock_s=60)
        term = rec["termination"]
        self.assertIsNone(term["remaining_after_cleanup"], term)
        self.assertIs(term["process_table_unreadable"], True)
        self.assertIs(term["layout_removed_after_receipt"], False)
        self.assertTrue(
            made[0].base.exists(), "an unverified cleanup keeps the run directory for inspection"
        )
        self.assertTrue(any("could not be verified" in w for w in rec["warnings"]), rec["warnings"])
        self.assertEqual(rec["outcome"]["stop_reason"], "natural_exit")
        self.assertEqual(self.survivors(), [], "the stand-in exited by itself")


# ------------------------------ soft native-credit target
class SoftTargetTests(RunBase):
    def test_target_observed_on_stdout_stops_new_work_and_keeps_the_final_overrun(self):
        steps = [
            {"op": "credit", "nano": 140 * BIG, "via": "stdout"},
            {"op": "post", "count": 1},
            {"op": "credit", "nano": 160 * BIG, "via": "stdout"},
            {"op": "sleep", "ms": 500},
            {"op": "post", "count": 3},
            {"op": "credit", "nano": 161 * BIG, "via": "usage_file"},
        ]
        rec = self.rig.run({"steps": steps}, soft_target=150, soft_grace_s=4)
        nc, fr, out = rec["native_credits"], rec["forwarded_requests"], rec["outcome"]
        self.assertEqual((out["stop_reason"], out["exit"], out["signal"]), ("soft_target", 0, None))
        self.assertEqual(
            (nc["target"], nc["effective_target"], nc["target_kind"], nc["native_flag_passed"]),
            (150, 150, "role", 150),
        )
        self.assertEqual(nc["soft_target_observation"]["credits"], 160.0)
        self.assertEqual(nc["soft_target_observation"]["source"], "stdout")
        self.assertIsNotNone(nc["soft_target_observed_at_s"])
        self.assertGreaterEqual(nc["live_observations"], 2)
        self.assertEqual(nc["final"]["credits"], 161.0)
        self.assertEqual(nc["final"]["source"], "usage_file_final")
        self.assertRegex(nc["final"]["observed_at"], r"^\d{4}-\d\d-\d\dT")
        self.assertEqual(nc["overrun"], {"credits": 11.0, "exceeded": True})
        self.assertEqual((fr["forwarded"], fr["gated_after_stop"]), (1, 3))
        self.assertEqual(
            self.rig.upstream.posts(),
            1,
            "no new model work reaches the upstream after the soft target",
        )
        self.assertIn("cannot bound", nc["limits_note"])
        self.assertIn("not a quota", nc["semantics"])
        self.assert_clean(rec)

    def credit_source_case(self, via, label):
        rec = self.rig.run(
            {
                "steps": [
                    {"op": "credit", "nano": 155 * BIG, "via": via},
                    {"op": "sleep", "ms": 60000},
                ]
            },
            soft_target=150,
            soft_grace_s=1,
        )
        nc = rec["native_credits"]
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("soft_target", 15)
        )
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
        self.assertEqual(
            (nc["native_flag_passed"], nc["final"]["source"], nc["final"]["credits"]),
            (150, "usage_file_final", 0.0),
        )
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
        self.assertEqual(
            (nc["target"], nc["effective_target"], nc["target_kind"], nc["native_flag_passed"]),
            (150, 100, "combined", 100),
        )
        self.assertEqual(rec["outcome"]["stop_reason"], "soft_target")
        self.assertEqual(nc["overrun"], {"credits": 5.0, "exceeded": True})

    def test_a_spent_budget_leaves_no_room_and_nothing_starts(self):
        rec = None
        with self.assertRaises(ae.EntryRefusal) as cm:
            rec = self.rig.run({"steps": []}, spent_so_far=300)
        self.assertEqual(cm.exception.gate, "budget")
        self.assertIsNone(rec)
        self.assertEqual((self.rig.events, self.rig.claims()), ([], []))


# ------------------------------ model identity
class ModelTests(RunBase):
    def test_a_request_for_the_wrong_model_is_refused_and_kills_the_run(self):
        for model in ("auto", "gpt-4.1"):
            with self.subTest(model=model):
                rig = T.Rig(self)
                rec = rig.run(
                    {
                        "steps": [
                            {"op": "post", "count": 1, "model": model},
                            {"op": "sleep", "ms": 60000},
                        ]
                    },
                    wall_clock_s=60,
                )
                self.assertEqual(
                    (rec["outcome"]["stop_reason"], rec["outcome"]["signal"]),
                    ("model_violation", 9),
                )
                self.assertEqual(
                    rig.upstream.posts(), 0, "a refused model request is never forwarded"
                )
                self.assertTrue(rec["run_validity"].startswith("invalid"), rec["run_validity"])
                self.assertGreaterEqual(
                    rec["model_identity"]["refused_auto_or_missing_or_outside"], 1
                )
                self.assertLess(rec["timing"]["elapsed_s_from_claim"], 30)

    def test_a_served_alias_is_accepted(self):
        self.rig.upstream.served = "claude-sonnet-5-5"
        rec = self.rig.run({"steps": [{"op": "post", "count": 2}]})
        mi = rec["model_identity"]
        self.assertEqual(mi["served_differs_from_requested"], [])
        self.assertEqual(
            mi["served_id_equivalence_applied"],
            [{"requested": "claude-sonnet-5.5", "served": "claude-sonnet-5-5"}],
        )
        self.assertTrue(
            rec["run_validity"].startswith(ae.VALID_MODEL_IDENTITY), rec["run_validity"]
        )

    def test_a_served_mismatch_is_flagged_invalid_and_stops_the_run(self):
        # Rewritten in correction r1. This test used to assert that a served mismatch was flagged
        # "without a kill" and the run continued; the entry now stops forwarding and ends the role
        # on the first mismatch (see ServedMismatchStopTests for the stop itself).
        self.rig.upstream.served = "gpt-4.1"
        rec = self.rig.run(
            {"steps": [{"op": "post", "count": 1}, {"op": "sleep", "ms": 60000}]}, wall_clock_s=8
        )
        mi = rec["model_identity"]
        self.assertEqual(
            mi["served_differs_from_requested"],
            [{"requested": "claude-sonnet-5.5", "served": "gpt-4.1"}],
        )
        self.assertTrue(mi["fallback_or_auto_observed"])
        self.assertTrue(
            rec["run_validity"].startswith("invalid: model identity"), rec["run_validity"]
        )
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("served_model_mismatch", 9)
        )

    def test_usage_models_outside_the_allowed_set_make_the_run_invalid(self):
        rec = self.rig.run({"usage_models": ["gpt-4.1"], "steps": [{"op": "post", "count": 1}]})
        mi = rec["model_identity"]
        self.assertEqual(
            (mi["usage_model_metrics_keys"], mi["usage_models_outside_allowed_set"]),
            (["gpt-4.1"], ["gpt-4.1"]),
        )
        self.assertTrue(
            rec["run_validity"].startswith("invalid: model identity"), rec["run_validity"]
        )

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


# ------------------------------ discovery and dispatch
class DiscoveryDispatchTests(RunBase):
    def test_dispatch_and_discovery_are_recorded_when_the_stream_exposes_them(self):
        skills = [
            {
                "name": "jig:start",
                "source": "plugin",
                "enabled": True,
                "path": str(self.rig.snapshot / ".github" / "skills" / "start" / "SKILL.md"),
            }
        ]

        def tool(name, args, **kw):
            return {
                "op": "emit",
                "event": {
                    "type": "tool.execution_start",
                    "data": {"toolName": name, "arguments": args, **kw},
                },
            }

        steps = [
            {"op": "emit", "event": {"type": "session.skills_loaded", "data": {"skills": skills}}},
            tool("skill", {"skill": "start"}),
            tool("bash", {"command": "python3 skills/spec-workflow/workflow.py --help"}),
            tool("task", {"agent_type": "jig:architect", "prompt": "x"}),
            tool("view", {"path": "x"}, parentToolCallId="c1"),
        ]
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
        skills = [
            {"name": "rogue", "source": "personal", "enabled": True, "path": "/elsewhere/SKILL.md"}
        ]
        rec = self.rig.run(
            {
                "steps": [
                    {
                        "op": "emit",
                        "event": {"type": "session.skills_loaded", "data": {"skills": skills}},
                    },
                    {"op": "post", "count": 1},
                ]
            }
        )
        self.assertTrue(rec["discovery"]["violations"])
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0)
        )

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


# ------------------------------ judge role
class JudgeRoleTests(RunBase):
    def test_judge_is_read_only_over_the_bundle_with_its_own_soft_target(self):
        bundle = self.rig.bundle()

        def fs(action, path, label):
            return {"op": "fs", "action": action, "path": path, "label": label}

        steps = [
            fs("read", str(bundle / "evidence.txt"), "bundle_read"),
            fs("write", str(bundle / "x.txt"), "bundle_write"),
            fs("write", str(self.rig.input / "x.txt"), "input_write"),
            fs("write", "scratch.txt", "scratch_write"),
            {"op": "tools"},
            {"op": "canary", "port": 9},
            {"op": "post", "count": 1},
        ]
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
        self.assertEqual(
            (rec["role"], rec["arm"], nc["target"], nc["effective_target"]), ("judge", None, 20, 20)
        )
        self.assertEqual(self.rig.claims(), ["offline-control-judge-judge.claim"])
        self.assertEqual(
            Path(rec["receipt_file"]).name,
            f"offline-control-judge-{self._testMethodName[:60]}.receipt.json",
        )

    def test_judge_soft_target_stops_at_20(self):
        steps = [{"op": "credit", "nano": 21 * BIG, "via": "stdout"}, {"op": "sleep", "ms": 60000}]
        rec = self.rig.run({"steps": steps}, role="judge", soft_grace_s=1)
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["native_credits"]["overrun"]),
            ("soft_target", {"credits": 1.0, "exceeded": True}),
        )

    def test_judge_target_follows_the_combined_remainder(self):
        rec = self.rig.run({"steps": []}, role="judge", spent_so_far=310)
        self.assertEqual(
            (rec["native_credits"]["effective_target"], rec["native_credits"]["target_kind"]),
            (10, "combined"),
        )


# ------------------------------ main -> run_role wiring
class MainWiringTests(RunBase):
    LOGIN = "someone-else"

    def argv(self, fake: Path) -> list[str]:
        t = self.rig.tmp
        (t / "prereg.json").write_text(
            json.dumps(
                {
                    "order": ["A", "B"],
                    "candidate": {
                        "model": "claude-sonnet-5.5",
                        "reasoning_effort": "high",
                        "max_autopilot_continues": 10,
                    },
                    "judge": {
                        "model": "claude-sonnet-5.5",
                        "reasoning_effort": "high",
                        "max_autopilot_continues": 5,
                        "prompt_sha256": "0" * 64,
                    },
                }
            )
        )
        return [
            "candidate",
            "--arm",
            "A",
            "--prereg",
            str(t / "prereg.json"),
            "--out",
            str(t / "main-out"),
            "--retain",
            str(t / "main-retain"),
            "--i-have-owner-approval",
            ae.APPROVAL_REF,
            "--expected-login",
            self.LOGIN,
            "--cli",
            str(fake),
        ]

    def call_main(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = ae.main(argv)
        return rc, buf.getvalue()

    def test_a_stand_in_cli_is_refused_before_any_credential_lookup(self):
        fake = self.rig.write_fake({"steps": []})
        with (
            mock.patch.object(T.px, "GhAuthToken") as gat,
            mock.patch.object(T.px, "RealUpstream") as ru,
        ):
            rc, out = self.call_main(self.argv(fake))
        self.assertEqual(rc, 2, out)
        self.assertIn("cli-identity", out)
        gat.assert_not_called()
        ru.assert_not_called()
        self.assertFalse((self.rig.tmp / "main-out" / "claims").exists())

    def test_main_reaches_the_supervised_run_with_the_owner_limits(self):
        """Real-mode wiring: main builds the 100/1800/150 spec, the real input and frozen snapshot
        gates pass, and the supervised run stops at the 101st forwarded request. Only the three
        seams that would reach a provider are replaced: the CLI hash check (the CLI is a stand-in),
        the credential lookup and the upstream. No provider call and no credential lookup happen."""
        fake = self.rig.write_fake(
            {"steps": [{"op": "post", "count": 101}, {"op": "sleep", "ms": 60000}]}
        )
        inert = self.rig.upstream
        ident = {"path": str(fake), "sha256": common.sha256_file(fake), "version": "stand-in"}
        with (
            mock.patch.object(d, "check_identity", return_value=ident),
            mock.patch.object(T.px, "GhAuthToken") as gat,
            mock.patch.object(T.px, "RealUpstream", return_value=inert),
            mock.patch.object(d, "verify_identity", return_value=(self.LOGIN, None)) as vi,
        ):
            gat.return_value.token.return_value = T.FAKE_NEEDLE
            rc, out = self.call_main(self.argv(fake))
        self.assertEqual(rc, 0, out)
        self.assertIs(json.loads(out)["cleanup_verified"], True, out)
        gat.assert_called_once_with(self.LOGIN)
        vi.assert_called_once()
        rec = json.loads((self.rig.tmp / "main-out" / "candidate-A.receipt.json").read_text())
        self.assertEqual((rec["mode"], rec["role"], rec["arm"]), ("real", "candidate", "A"))
        self.assertEqual(
            rec["limits"]["hard"], {"max_forwarded_requests": 100, "wall_clock_s": 1800}
        )
        self.assertEqual(rec["native_credits"]["target"], 150)
        self.assertEqual(rec["identities"]["input"]["expected_digest"], T.INPUT_FULL)
        self.assertEqual(rec["identities"]["snapshot"]["expected_digest"], T.FROZEN_DIGEST["A"])
        self.assertEqual(inert.posts(), 100)
        self.assertEqual(
            (
                rec["outcome"]["stop_reason"],
                rec["forwarded_requests"]["forwarded"],
                rec["forwarded_requests"]["cap_reached"],
            ),
            ("request_cap", 100, True),
        )
        self.assertIs(rec["identities"]["cli"]["is_pinned_native_binary"], False)
        self.assertIn("stand-in", rec["warnings"][0])
        self.assertEqual(rec["request"]["sha256"], ae.REQUEST_SHA256)
        argv = self.rig.fake_events(rec, "fake.argv")[0]["argv"]
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], "150")
        self.assertEqual(argv[argv.index("--reasoning-effort") + 1], "high")
        self.assertEqual(argv[argv.index("--max-autopilot-continues") + 1], "10")
        self.assertEqual(self.survivors(), [])
        self.assertEqual(
            common.digest_of_digest(common.tree_digest(T.COMMON_INPUT, skip_dirs=())),
            T.INPUT_FULL,
            "the recovered input is unchanged",
        )


# ------------------------------ correction r1: finding 3
class ContainmentRunTests(RunBase):
    """Finding 3, end to end. Each descendant is a rapid double fork that starts its own session,
    has an empty environment and an argv that names nothing of the run, and reports its own pid
    over a pipe. Several are started at once: the 0.1 s sampler can catch at most a few of them
    while the short-lived parent is alive, so a miss cannot be a lucky quiet look. They live 30 s
    each; that bounds a failed control."""

    N = 6

    def markerless(self, n: int) -> list[dict]:
        return [{"op": "spawn", "kind": "markerless", "ms": 30000} for _ in range(n)]

    def kids(self, rec: dict, n: int) -> list[int]:
        pids = self.child_pids(rec)
        for p in pids:
            # hygiene for a failed control: these carry no marker, so the rig's own safety net
            # cannot find them
            self.addCleanup(T.kill_if_alive, p)
        self.assertEqual(len(pids), n, rec["outcome"])
        return pids

    def test_markerless_rapid_double_fork_descendants_are_ended_after_a_natural_exit(self):
        rec = self.rig.run({"steps": [*self.markerless(self.N), {"op": "sleep", "ms": 1500}]})
        kids = self.kids(rec, self.N)
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0)
        )
        self.assert_clean(rec, kids)
        c = rec["termination"]["containment"]
        self.assertEqual(c["mechanism"], ae.CONTAINMENT_MECHANISM)
        self.assertGreaterEqual(c["identified_killed"], 1, c)
        self.assertEqual((c["remaining_identified"], c["indeterminate"]), (0, 0), c)
        self.assertIsNone(
            c["qualification"], "an offline control does not run the real admission qualification"
        )

    def test_markerless_descendants_are_ended_at_the_wall_clock_stop(self):
        rec = self.rig.run(
            {"steps": [*self.markerless(3), {"op": "sleep", "ms": 120000}]}, wall_clock_s=4
        )
        kids = self.kids(rec, 3)
        self.assertEqual(rec["outcome"]["stop_reason"], "wall_clock")
        self.assertGreaterEqual(rec["timing"]["elapsed_s_from_claim"], 4)
        self.assert_clean(rec, kids)
        self.assertEqual(rec["termination"]["containment"]["remaining_identified"], 0)

    def test_a_labelled_survivor_found_at_the_final_look_is_named_in_the_receipt(self):
        """The same shape as the native-check survivor control: the sweep's kill step is off
        and its look is real, so the cleanup settles quiet and the final look still finds the
        markerless grandchild by its kernel label. The receipt names it, and the cleanup is not
        verified. An unverified cleanup retains no stream, so the grandchild is told apart by its
        own command line (a duration no other test uses)."""
        token = "process.exit(0), 31234"
        real, inert = (
            ae.SandboxIdentity.sweep,
            {
                "readable": True,
                "identified": [],
                "indeterminate": [],
                "killed": [],
                "frozen": True,
                "iterations": 1,
            },
        )

        def kill_off(self, *, kill=False, **kw):
            return dict(inert) if kill else real(self, kill=False, **kw)

        def end_strays():
            for ln in subprocess.run(
                ["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True
            ).stdout.splitlines():
                if token in ln:
                    T.kill_if_alive(int(ln.split(None, 1)[0]))

        self.addCleanup(end_strays)
        with mock.patch.object(ae.SandboxIdentity, "sweep", kill_off):
            rec = self.rig.run(
                {
                    "steps": [
                        {"op": "spawn", "kind": "markerless", "ms": 31234},
                        {"op": "sleep", "ms": 1500},
                    ]
                }
            )
        c = rec["termination"]["containment"]
        self.assertGreaterEqual(c["remaining_identified"], 1, c)
        named = [r for r in c["survivors"] if token in r["command"]]
        self.assertEqual(len(named), 1, c["survivors"])
        self.assertEqual(set(named[0]), {"pid", "ppid", "stat", "etime", "command"})
        self.assertFalse(T.pid_gone(named[0]["pid"], wait_s=0.2), "the named process is alive")
        self.assertGreaterEqual(rec["termination"]["remaining_after_cleanup"], 1)

    def test_the_receipt_states_what_the_containment_covers_and_what_it_does_not(self):
        rec = self.rig.run({"steps": []})
        text = [x for x in rec["limitations"] if x.startswith("Containment:")]
        self.assertEqual(len(text), 1, rec["limitations"])
        for need in ("sandbox_check", "private", "started under the entry's profile", "not atomic"):
            self.assertIn(need, text[0])
        self.assertFalse(
            any(
                "sampled" in x and "hard" in x.lower() and "guarantee" in x.lower()
                for x in rec["limitations"]
            ),
            "the old sampling claim is gone",
        )


# ------------------------------ correction r1: finding 1
class GitPathCanaryTests(RunBase):
    """Finding 1, end to end. The candidate swaps `.git`, `.git/hooks`, `.git/config` and a session
    directory for links to an external canary. After the run the entry copies the repository and
    reads the usage file and the CLI logs. The audit hook records every read, listing, change or
    delete the entry makes under the canary, and the canary's own tree is compared afterwards.
    Nothing candidate-created is executed."""

    def setUp(self):
        super().setUp()
        self.canary = T.Canary(self)
        self.c = str(self.canary.root)

    def fs(self, action: str, path: str, to: str | None = None, label: str | None = None) -> dict:
        step = {"op": "fs", "action": action, "path": path, "label": label or action}
        if to is not None:
            step["to"] = to
        return step

    def attack(self, steps: list[dict], **kw) -> dict:
        """Runs the entry with the candidate's swaps. The external canary is checked first, so a
        traversal shows as itself: the audited touches and the entries the canary lost, gained or
        changed are reported together, before any assertion that depends on a receipt the old code
        never wrote."""
        with T.TouchAudit(self.canary.root) as audit:
            rec = self.rig.run({"steps": steps}, **kw)
        problems = []
        if audit.hits:
            problems.append(
                f"{len(audit.hits)} audited touches under the canary, first: {audit.hits[:3]}"
            )
        if self.canary.changes():
            problems.append(f"the canary lost, gained or changed: {self.canary.changes()}")
        self.assertEqual(
            problems,
            [],
            "the entry read, listed, changed or deleted something under the external canary",
        )
        return rec

    def assert_nothing_followed(self, rec: dict) -> None:
        self.assertNotIn("error", rec["artifacts"], rec["artifacts"])
        for root in (Path(rec["artifacts"]["dir"]), self.rig.out):
            for f in root.rglob("*"):
                if f.is_file() and not f.is_symlink():
                    self.assertNotIn(T.CANARY_TEXT, f.read_text(errors="replace"), str(f))

    def recorded(self, rec: dict) -> list[tuple]:
        return [(u["path"], u["kind"], u["action"], u["target"]) for u in rec["untrusted_paths"]]

    def test_a_git_directory_swapped_for_a_link_to_external_content_is_never_followed(self):
        steps = [
            self.fs("rename", "$REPO/.git", "$REPO/.git-moved", "mv_git"),
            self.fs("symlink", "$REPO/.git", self.c, "ln_git"),
            {"op": "sleep", "ms": 300},
        ]
        rec = self.attack(steps)
        got = self.fs_results(rec)
        self.assertEqual(
            (got["mv_git"], got["ln_git"]),
            ((True, None), (True, None)),
            "premise: the profile lets the candidate make this swap",
        )
        self.assertEqual(self.recorded(rec), [("ws/repo/.git", "symlink", "unlinked", self.c)])
        self.assert_nothing_followed(rec)
        kept = Path(rec["artifacts"]["dir"]) / "repo"
        self.assertFalse(
            os.path.lexists(kept / ".git"), "the link is not carried into the retained copy"
        )
        self.assertTrue(
            (kept / ".git-moved" / "HEAD").is_file(),
            "the candidate's real directory is kept as evidence",
        )
        self.assertEqual(rec["target_integrity"]["untrusted_paths"], rec["untrusted_paths"])
        self.assertTrue(any("untrusted" in w.lower() for w in rec["warnings"]), rec["warnings"])

    def test_a_hooks_directory_and_a_config_file_swapped_for_links_are_never_followed(self):
        steps = [
            self.fs("rename", "$REPO/.git/hooks", "$REPO/.git/hooks-moved", "mv_hooks"),
            self.fs("symlink", "$REPO/.git/hooks", self.c + "/hooks", "ln_hooks"),
            self.fs("unlink", "$REPO/.git/config", None, "rm_config"),
            self.fs("symlink", "$REPO/.git/config", self.c + "/config", "ln_config"),
            {"op": "sleep", "ms": 300},
        ]
        rec = self.attack(steps)
        got = self.fs_results(rec)
        self.assertEqual(
            [got[k] for k in ("mv_hooks", "ln_hooks", "rm_config", "ln_config")], [(True, None)] * 4
        )
        self.assertEqual(
            self.recorded(rec),
            [
                ("ws/repo/.git/config", "symlink", "unlinked", self.c + "/config"),
                ("ws/repo/.git/hooks", "symlink", "unlinked", self.c + "/hooks"),
            ],
        )
        self.assert_nothing_followed(rec)
        kept = Path(rec["artifacts"]["dir"]) / "repo" / ".git"
        self.assertFalse(os.path.lexists(kept / "hooks") or os.path.lexists(kept / "config"))

    def test_a_session_directory_link_is_not_read_while_live_and_the_roots_cannot_be_swapped(self):
        c = self.c
        roots = [
            ("$LOGS", "$WS/logs-moved", "mv_logs"),
            ("$OUT", "$WS/out-moved", "mv_out"),
            ("$HOME", "$WS/home-moved", "mv_home"),
            ("$COPILOT_HOME", "$WS/copilot-home-moved", "mv_chome"),
            ("$WS", "$HOME/ws-moved", "mv_ws"),
            ("$REPO", "$WS/repo-moved", "mv_repo"),
            ("$WS/.tmp", "$WS/tmp-moved", "mv_tmp"),
        ]
        steps = [
            self.fs("mkdir", "$COPILOT_HOME/session-state", None, "mk_state"),
            self.fs("symlink", "$COPILOT_HOME/session-state/s2", c + "/sess", "ln_session"),
            self.fs("symlink", "$LOGS/process-evil.log", c + "/logs/process-x.log", "ln_log"),
            self.fs("symlink", "$LOGS/evil-dir", c + "/logs", "ln_logdir"),
            *[self.fs("rename", src, dst, label) for src, dst, label in roots],
            {"op": "sleep", "ms": 2000},
        ]
        rec = self.attack(steps)
        got = self.fs_results(rec)
        self.assertEqual(
            [got[k] for k in ("mk_state", "ln_session", "ln_log", "ln_logdir")],
            [(True, None)] * 4,
            "premise: the links can be made",
        )
        self.assertEqual(
            {label: got[label] for _, _, label in roots},
            {label: (False, "EPERM") for _, _, label in roots},
            "the profile refuses to unlink or rename any role root, so a root can never become "
            "a link",
        )
        self.assertEqual(
            self.recorded(rec),
            [("copilot-home/session-state/s2", "symlink", "unlinked", c + "/sess")],
        )
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["native_credits"]["live_observations"]),
            ("natural_exit", 0),
            "the live poller did not follow the linked session directory into the canary's "
            "999 credit event",
        )
        self.assert_nothing_followed(rec)


# ------------------------------ correction r1: finding 4
class PostStopAdmissionTests(RunBase):
    """Finding 4. A controlled live process ignores SIGTERM and waits until it has SEEN the stop
    signal before it asks for model work, so the requests are made after the stop is real and
    while the process is still running. Each must be refused with 403 and never reach the
    upstream."""

    SCENARIO = {
        "sigterm": "ignore",
        "steps": [
            {"op": "post", "count": 1},
            {"op": "await_term", "max_ms": 20000},
            {"op": "post", "count": 2},
            {"op": "exit", "code": 0},
        ],
    }

    def stopped(self) -> dict:
        return self.rig.run(self.SCENARIO, wall_clock_s=3, term_grace_s=25)

    def test_model_requests_from_a_still_live_process_after_the_stop_are_refused_not_forwarded(
        self,
    ):
        rec = self.stopped()
        names = [
            e["type"] for e in self.rig.stream(rec) if str(e.get("type", "")).startswith("fake.")
        ]
        stats = [e["stats"] for e in self.rig.fake_events(rec, "fake.posts")]
        self.assertEqual(rec["outcome"]["stop_reason"], "wall_clock")
        self.assertEqual(stats, [{"200": 1}, {"403": 2}], names)
        self.assertEqual(
            self.rig.fake_events(rec, "fake.term_not_seen"),
            [],
            "the process did see the stop before it asked",
        )
        self.assertEqual(len(self.rig.fake_events(rec, "fake.term_seen")), 1)
        self.assertLess(
            names.index("fake.term_seen"),
            len(names) - 1 - names[::-1].index("fake.posts"),
            "the late requests came after the stop was seen",
        )
        fr = rec["forwarded_requests"]
        self.assertEqual(
            (fr["forwarded"], fr["gated_after_stop"], self.rig.upstream.posts()), (1, 2, 1)
        )
        self.assertEqual(
            (rec["outcome"]["exit"], rec["outcome"]["signal"]),
            (0, None),
            "it was still running and ended by itself, not by SIGKILL",
        )
        self.assertGreaterEqual(rec["termination"]["sigterm_after_s"], 3)
        self.assertIsNone(rec["termination"]["sigkill_after_s"])

    def test_the_control_has_teeth_when_the_gate_never_closes_the_same_requests_are_forwarded(self):
        with mock.patch.object(ae._RoleRun, "_close_gate", lambda self: None):
            rec = self.stopped()
        stats = [e["stats"] for e in self.rig.fake_events(rec, "fake.posts")]
        self.assertEqual(stats, [{"200": 1}, {"200": 2}])
        fr = rec["forwarded_requests"]
        self.assertEqual(
            (fr["forwarded"], fr["gated_after_stop"], self.rig.upstream.posts()), (3, 0, 3)
        )


# ------------------------------ correction r1: served-model mismatch
class BeforeModelHookTests(T.Base):
    """The hook runs before each model request is admitted, outside the metering lock, so it can
    close the gate for that very request."""

    def meter(self, hook):
        self.inner = T.InertUpstream()
        self.m = ae.MeteredUpstream(self.inner, 100, before_model=hook)
        return lambda method, path: self.m(
            "api.individual.githubcopilot.com", method, path, {}, b'{"model": "x"}'
        )

    def test_the_hook_runs_before_a_model_request_is_admitted_and_can_close_the_gate_for_it(self):
        seen = []

        def hook():
            seen.append(len(self.inner.calls))
            if len(seen) == 2:
                self.m.close_gate()

        call = self.meter(hook)
        self.assertEqual(call("POST", "/v1/messages")[0], 200)
        self.assertEqual(call("GET", "/models")[0], 200)
        self.assertEqual(seen, [0], "a request that is not a model request never calls the hook")
        status, _headers, body = call("POST", "/v1/messages")
        self.assertEqual((status, body), (403, ae.MeteredUpstream.GATE_BODY))
        self.assertEqual(seen, [0, 2], "the hook ran before the upstream was reached")
        self.assertEqual((self.m.forwarded, self.m.gated, self.inner.posts()), (2, 1, 1))

    def test_a_failing_hook_never_blocks_or_counts_a_request(self):
        def hook():
            raise RuntimeError("observer failed")

        call = self.meter(hook)
        self.assertEqual(call("POST", "/v1/messages")[0], 200)
        self.assertEqual((self.m.forwarded, self.m.gated, self.inner.posts()), (1, 0, 1))


class ServedMismatchStopTests(RunBase):
    """A served model that differs from the requested one means the provider fell back. The run is
    already invalid, so the entry stops forwarding model work and ends the role at once instead of
    continuing on a model nobody approved."""

    STEPS = [
        {"op": "post", "count": 1},
        {"op": "sleep", "ms": 600},
        {"op": "post", "count": 1},
        {"op": "sleep", "ms": 60000},
    ]

    def test_the_run_stops_when_the_served_model_differs_and_keeps_the_invalid_outcome(self):
        self.rig.upstream.served = "gpt-4.1"
        rec = self.rig.run({"steps": self.STEPS}, wall_clock_s=8)
        out, mi = rec["outcome"], rec["model_identity"]
        self.assertEqual((out["stop_reason"], out["signal"]), ("served_model_mismatch", 9))
        self.assertEqual([r["reason"] for r in out["stop_requests"]], ["served_model_mismatch"])
        self.assertEqual(
            self.rig.upstream.posts(), 1, "the second model request never reaches the upstream"
        )
        self.assertEqual(
            mi["served_differs_from_requested"],
            [{"requested": "claude-sonnet-5.5", "served": "gpt-4.1"}],
        )
        self.assertTrue(mi["fallback_or_auto_observed"])
        self.assertTrue(
            rec["run_validity"].startswith("invalid: model identity"), rec["run_validity"]
        )
        self.assertLess(rec["timing"]["elapsed_s_from_claim"], 30)
        retained = (Path(rec["artifacts"]["dir"]) / "proxy-log.json").read_text()
        self.assertIn("gpt-4.1", retained, "the invalid outcome is retained")
        self.assert_clean(rec)

    def test_requests_that_follow_the_mismatch_straight_away_are_not_forwarded(self):
        self.rig.upstream.served = "gpt-4.1"
        rec = self.rig.run(
            {"steps": [{"op": "post", "count": 3}, {"op": "sleep", "ms": 60000}]}, wall_clock_s=8
        )
        self.assertEqual(rec["outcome"]["stop_reason"], "served_model_mismatch")
        self.assertEqual(
            self.rig.upstream.posts(),
            1,
            "no model request after the first mismatching response is forwarded",
        )
        self.assertEqual(rec["forwarded_requests"]["forwarded"], 1)

    def test_the_judge_stops_on_a_served_model_mismatch_too(self):
        self.rig.upstream.served = "gpt-4.1"
        rec = self.rig.run({"steps": self.STEPS}, role="judge", wall_clock_s=8)
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["signal"]), ("served_model_mismatch", 9)
        )
        self.assertEqual(self.rig.upstream.posts(), 1)
        self.assertTrue(
            rec["run_validity"].startswith("invalid: model identity"), rec["run_validity"]
        )

    def test_a_served_alias_does_not_stop_the_run(self):
        self.rig.upstream.served = "claude-sonnet-5-5"
        rec = self.rig.run({"steps": [{"op": "post", "count": 3}]})
        self.assertEqual(
            (rec["outcome"]["stop_reason"], rec["outcome"]["exit"]), ("natural_exit", 0)
        )
        self.assertEqual(self.rig.upstream.posts(), 3)

    def test_observing_the_mismatch_requests_one_stop_and_closes_the_gate(self):
        run = ae._RoleRun(
            self.rig.spec(self.rig.write_fake({})), self.rig.credentials, ae._Interrupts()
        )
        run.metered = ae.MeteredUpstream(T.InertUpstream(), 100)
        verdict = {"served_differs_from_requested": []}
        run.proxy = types.SimpleNamespace(model_identity=lambda: dict(verdict))
        run._observe_served_model()
        self.assertEqual(
            (run.stop.reason, run.metered._gate_closed),
            (None, False),
            "a matching served model changes nothing",
        )
        verdict["served_differs_from_requested"] = [
            {"requested": "claude-sonnet-5.5", "served": "gpt-4.1"}
        ]
        run._observe_served_model()
        run._observe_served_model()
        self.assertEqual(
            [r for r, _ in run.stop.requests],
            ["served_model_mismatch"],
            "one stop request, however often it is observed",
        )
        self.assertTrue(run.metered._gate_closed)


# ------------------------------ correction r1: usage and credit sources
class UsageSourceTests(RunBase):
    """Where each native credit and usage reading came from and how far it can be believed. The
    CLI writes its end-of-session usage file inside the role's own sandbox, so every source is
    something the role could also have written, and none is labelled trusted."""

    def trust_flags(self, o, where=""):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "trusted":
                    yield where, v
                yield from self.trust_flags(v, f"{where}/{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                yield from self.trust_flags(v, f"{where}[{i}]")

    def test_the_final_usage_file_is_cli_end_of_session_accounting_that_the_role_can_still_write(
        self,
    ):
        rec = self.rig.run({"steps": [{"op": "post", "count": 1}]})
        nc = rec["native_credits"]
        self.assertEqual(nc["final"]["source"], "usage_file_final")
        src = nc["sources"]["usage_file_final"]
        self.assertEqual(src["kind"], "cli_native_end_of_session_accounting")
        self.assertIs(src["mutable_by_role"], True)
        self.assertIs(src["trusted"], False)
        self.assertIs(src["documented_by_native_help"], True)
        self.assertEqual(
            rec["usage"]["provenance"],
            {
                "source": "usage_file_final",
                "kind": src["kind"],
                "mutable_by_role": True,
                "trusted": False,
            },
        )
        self.assertIs(nc["trusted"], False)

    def live_source_case(self, via, label, kind):
        rec = self.rig.run(
            {
                "steps": [
                    {"op": "credit", "nano": 155 * BIG, "via": via},
                    {"op": "sleep", "ms": 60000},
                ]
            },
            soft_target=150,
            soft_grace_s=1,
        )
        src = rec["native_credits"]["sources"][label]
        self.assertEqual(src["kind"], kind)
        self.assertIs(src["mutable_by_role"], True)
        self.assertIs(src["trusted"], False)
        self.assertIs(
            src["documented_by_native_help"],
            False,
            "the native help documents the usage file only at the end of the session",
        )
        return rec

    def test_a_live_stdout_reading_is_labelled_role_process_output(self):
        self.live_source_case("stdout", "stdout", "role_process_stdout")

    def test_a_live_usage_file_reading_is_labelled_a_role_writable_file_read_mid_session(self):
        self.live_source_case(
            "usage_file", "usage_file", "role_writable_usage_file_read_during_session"
        )

    def test_a_live_log_reading_is_labelled_cli_state_in_a_role_writable_directory(self):
        self.live_source_case(
            "log", "log:process-fake.log", "cli_log_file_in_role_writable_directory"
        )

    def test_a_live_session_reading_is_labelled_cli_state_in_a_role_writable_directory(self):
        self.live_source_case(
            "session", "session:s1/events.jsonl", "cli_session_state_in_role_writable_directory"
        )

    def test_nothing_in_a_receipt_is_labelled_trusted(self):
        for scenario in (
            {"steps": [{"op": "post", "count": 1}]},
            {"steps": [{"op": "credit", "nano": 2 * BIG, "via": "stdout"}]},
            {"no_usage": True, "steps": []},
        ):
            with self.subTest(scenario=str(scenario)[:60]):
                rig = T.Rig(self)
                rec = rig.run(scenario)
                flags = list(self.trust_flags(rec))
                self.assertTrue(flags, "the receipt must say what is trusted")
                self.assertEqual([w for w, v in flags if v is not False], [])

    def test_missing_usage_has_no_source_and_no_provenance(self):
        rec = self.rig.run({"no_usage": True, "steps": []})
        self.assertEqual(rec["native_credits"]["sources"], {})
        self.assertEqual(rec["native_credits"]["final"]["source"], None)
        self.assertIsNone(rec["usage"].get("provenance"))

    def test_live_exposure_of_the_real_cli_is_unknown_for_an_offline_control(self):
        rec = self.rig.run(
            {
                "steps": [
                    {"op": "credit", "nano": 2 * BIG, "via": "stdout"},
                    {"op": "post", "count": 1},
                ]
            }
        )
        live = rec["native_credits"]["live_observation"]
        self.assertTrue(live["status"].startswith("UNKNOWN until the first authorized run"), live)
        self.assertEqual(live["readings"], rec["native_credits"]["live_observations"])
        self.assertGreaterEqual(
            live["readings"],
            1,
            "the stand-in's readings are kept and still say nothing about the real CLI",
        )
        self.assertIn("stand-in", live["status"])

    def test_the_native_flag_is_tied_to_the_launch_and_the_native_help(self):
        rec = self.rig.run({"steps": []}, soft_target=150)
        nc = rec["native_credits"]
        argv = self.rig.fake_events(rec, "fake.argv")[0]["argv"]
        flag = nc["flag"]
        self.assertEqual(
            (flag["name"], flag["value"]), ("--max-ai-credits", nc["native_flag_passed"])
        )
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], str(flag["value"]))
        self.assertEqual(flag["native_help"], ae.NATIVE_HELP["--max-ai-credits"])
        self.assertEqual(flag["native_help"], "Set max AI credits for this session")
        self.assertIn("does not say whether", flag["enforcement"])
        self.assertEqual(flag["help_sha256"], ae.NATIVE_HELP_SHA256)

    def test_the_recorded_native_help_is_the_retained_real_help(self):
        probe = HERE.parents[1] / "docs/specs/125-v3-poc/evidence/adopter/actual-entry/probe-A.json"
        self.assertTrue(probe.is_file(), f"the retained real-help evidence is missing: {probe}")
        cli = json.loads(probe.read_text())["cli"]
        ctx = cli["help_flag_context"]
        self.assertEqual(ae.NATIVE_HELP["--max-ai-credits"], ctx["--max-ai-credits"])
        self.assertTrue(
            ctx["--usage-output-file"].startswith(ae.NATIVE_HELP["--usage-output-file"]),
            ctx["--usage-output-file"],
        )
        self.assertEqual(ae.NATIVE_HELP_SHA256, cli["help_sha256"])
        self.assertEqual(ae.CLI_PIN["version"], "1.0.115-7")


# ------------------------------ correction r1: native checks
class NativeChecksRunTests(RunBase):
    """`native-checks`: the real npm test and npm run lint on retained candidate output, in a
    scratch copy, under the candidate's own deny-default profile with no network rule and no
    credential. Every check runs the REAL pinned npm (an nvm symlink whose shebang is
    `#!/usr/bin/env node`) on a small retained tree. No task, no provider, no credential lookup,
    and no script or Git operation outside the sandbox."""

    NPM = Path(common.node_path()).parent / "npm"
    TEST_JS = (
        "require('fs').writeFileSync('test-ran.txt', 'ok'); "
        "console.log('TEST-OK ' + process.env.npm_lifecycle_event);\n"
    )
    LINT_JS = "console.log('LINT-OK ' + process.env.npm_lifecycle_event);\n"
    # A check that tries to run a system binary the native allowlist leaves out. `uname` is
    # readable and mappable under the profile's base rules, so only the exec rules decide.
    EXEC_PROBE_JS = (
        "const r = require('child_process').spawnSync('/usr/bin/uname', ['-s'], "
        "{ encoding: 'utf8' });\n"
        "console.log('PROBE-EXEC ' + "
        "(r.error ? r.error.code : 'ran:' + String(r.stdout).trim()));\n"
    )
    # A rapid double fork that leaves a markerless grandchild: its own session, an empty
    # environment, an argv that names nothing of the run.
    DOUBLE_FORK_JS = r"""
const cp = require('child_process');
const grand = 'setTimeout(() => process.exit(0), 30000); setInterval(() => {}, 1000);';
const mid = 'const c = require("child_process").spawn(process.execPath, ["-e", ' +
  JSON.stringify(grand) +
  '], { detached: true, stdio: "ignore", env: {} }); ' +
  'process.stdout.write(String(c.pid) + "\\n", () => process.exit(0));';
const m = cp.spawn(process.execPath, ['-e', mid], {
  detached: true,
  stdio: ['ignore', 'pipe', 'ignore'],
  env: {},
});
m.stdout.on('data', (d) => console.log('CHILD ' + String(d).trim()));
m.on('close', () => process.exit(0));
"""

    def setUp(self):
        super().setUp()
        self.out = self.rig.tmp / "native-checks.json"

    def retained(self, *, test_js=None, lint_js=None, scripts=None, name="retained") -> Path:
        repo = self.rig.tmp / name / "repo"
        repo.mkdir(parents=True)
        (repo / "package.json").write_text(
            json.dumps(
                {
                    "name": "tiny",
                    "version": "1.0.0",
                    "scripts": scripts or {"test": "node test.js", "lint": "node lint.js"},
                }
            )
        )
        (repo / "test.js").write_text(self.TEST_JS if test_js is None else test_js)
        (repo / "lint.js").write_text(self.LINT_JS if lint_js is None else lint_js)
        (repo / ".git").mkdir()
        (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        return repo

    def checks(self, repo, **kw) -> dict:
        return ae.native_checks(repo=repo, out=self.out, npm=self.NPM, **kw)

    @contextlib.contextmanager
    def spawned(self):
        """Every program the operator starts while the block runs: its argv in the yielded list and
        the working directory it was given (None means the operator's own) in `self.spawn_cwds`,
        entry for entry."""
        seen, cwds, real = [], [], subprocess.Popen
        self.spawn_cwds = cwds

        class Recording(real):
            def __init__(self, args, *a, **kw):
                seen.append(
                    [str(x) for x in args] if isinstance(args, (list, tuple)) else [str(args)]
                )
                cwds.append(str(kw["cwd"]) if kw.get("cwd") else None)
                super().__init__(args, *a, **kw)

        with mock.patch.object(subprocess, "Popen", Recording):
            yield seen

    def forbid_spawn(self):
        return mock.patch.object(
            subprocess,
            "Popen",
            side_effect=AssertionError("a refused request must not start any process"),
        )

    def call_main(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = ae.main(argv)
        return rc, buf.getvalue()

    def stdout(self, rec: dict, i: int = 0) -> str:
        return rec["checks"][i]["stdout"]["text"]

    # --- the real checks
    def test_real_npm_test_and_lint_run_on_a_scratch_copy_and_leave_the_retained_tree_alone(self):
        repo = self.retained()
        before = ae._tree(repo)
        rec = self.checks(repo)
        t, lint = rec["checks"]
        self.assertEqual(
            [(c["name"], c["argv"][1:], c["exit"], c["signal"], c["timed_out"]) for c in (t, lint)],
            [("test", ["test"], 0, None, False), ("lint", ["run", "lint"], 0, None, False)],
        )
        self.assertEqual((t["argv"][0], lint["argv"][0]), (str(self.NPM), str(self.NPM)))
        self.assertIn("TEST-OK test", t["stdout"]["text"])
        self.assertIn("LINT-OK lint", lint["stdout"]["text"])
        raw = t["stdout"]
        self.assertEqual(
            (raw["lossless"], raw["bytes"], raw["sha256"]),
            (True, len(raw["text"].encode()), hashlib.sha256(raw["text"].encode()).hexdigest()),
            "the kept text is the exact output, and its hash covers every byte",
        )
        self.assertEqual(ae._tree(repo), before, "the retained tree is unchanged")
        self.assertFalse(
            (repo / "test-ran.txt").exists(),
            "the script wrote into the scratch copy, not the retained tree",
        )
        ret = rec["retained"]
        self.assertEqual(
            (ret["digest_before"], ret["digest_after"], ret["unchanged"]),
            (common.digest_of_digest(before),) * 2 + (True,),
        )
        self.assertEqual(
            (rec["copy"]["digest"], rec["copy"]["matches_retained"]), (ret["digest_before"], True)
        )
        self.assertEqual(
            rec["copy"]["delta_after_checks"]["added"],
            ["test-ran.txt"],
            "what the checks changed in the copy",
        )
        self.assertEqual((rec["profile"]["network_rules"], rec["credential_env_keys"]), ([], []))
        self.assertIs(rec["qualification"]["qualified"], True)
        self.assertEqual(rec["qualification"]["mechanism"], ae.CONTAINMENT_MECHANISM)
        self.assertEqual((rec["cleanup_verified"], rec["layout_removed"]), (True, True))
        self.assertTrue(
            all(c["cleanup"]["verified"] and c["cleanup"]["remaining"] == 0 for c in (t, lint)),
            rec["checks"],
        )
        self.assertEqual(rec["npm"]["version"], "10.9.9")
        self.assertIs(rec["no_task_no_credential_no_network"], True)
        self.assertIn("not a grade", rec["note"])
        self.assertEqual(
            json.loads(self.out.read_text()), rec, "the record on disk is the record returned"
        )

    def test_a_failing_test_script_keeps_its_exit_code_and_output_and_lint_still_runs(self):
        repo = self.retained(
            test_js=(
                "process.stdout.write('before-boom\\n'); "
                "process.stderr.write('BOOM\\n'); process.exit(3);\n"
            )
        )
        t, lint = self.checks(repo)["checks"]
        self.assertEqual((t["exit"], t["signal"], t["timed_out"]), (3, None, False))
        self.assertIn("before-boom", t["stdout"]["text"])
        self.assertIn("BOOM", t["stderr"]["text"])
        self.assertEqual(
            (lint["exit"], "LINT-OK lint" in lint["stdout"]["text"]),
            (0, True),
            "a failing test does not stop lint",
        )

    def test_a_retained_tree_without_a_test_script_is_reported_as_npm_reports_it(self):
        t, lint = self.checks(self.retained(scripts={"lint": "node lint.js"}))["checks"]
        self.assertEqual(t["exit"], 1)
        self.assertIn('Missing script: "test"', t["stderr"]["text"])
        self.assertEqual(lint["exit"], 0)

    def test_a_check_that_outlives_its_timeout_is_killed_and_recorded_as_timed_out(self):
        token = "v3p-hang-" + os.urandom(6).hex()
        repo = self.retained(
            test_js="console.log('HANGING'); setInterval(() => {}, 1000);\n",
            scripts={"test": f"node test.js {token}", "lint": "node lint.js"},
        )
        started = time.monotonic()
        rec = self.checks(repo, timeout_s=3)
        t, lint = rec["checks"]
        self.assertEqual((t["timed_out"], t["exit"], t["signal"]), (True, None, signal.SIGKILL))
        self.assertIn("HANGING", t["stdout"]["text"], "the output written before the kill is kept")
        self.assertGreaterEqual(t["elapsed_s"], 3)
        self.assertEqual((lint["exit"], lint["timed_out"]), (0, False), "lint still runs")
        self.assertLess(time.monotonic() - started, 90)
        self.assertEqual(
            [r for r in T.ps_rows() if token in r[2]], [], "nothing of the hung check survives"
        )
        self.assertIs(rec["cleanup_verified"], True)

    def test_output_that_is_not_utf8_is_kept_and_flagged_as_not_lossless(self):
        rec = self.checks(
            self.retained(
                test_js="process.stdout.write(Buffer.from([0x68, 0x69, 0xff, 0xfe, 0x0a]));\n"
            )
        )
        out = rec["checks"][0]["stdout"]
        self.assertIs(
            out["lossless"],
            False,
            "decoding replaced the invalid bytes, so the text is not the raw output",
        )
        self.assertIn("hi", out["text"])
        self.assertIn("\ufffd", out["text"])
        self.assertEqual(
            (out["kept"], out["truncated"]),
            (out["bytes"], False),
            "no byte was dropped; only the decoding is lossy",
        )
        self.assertGreaterEqual(out["bytes"], 5)
        self.assertRegex(out["sha256"], r"^[0-9a-f]{64}$")

    # --- the output pump
    def pump(self, data: bytes, cap: int) -> dict:
        r, w = os.pipe()
        pump = ae._BytePump(os.fdopen(r, "rb"), cap)
        pump.start()
        with os.fdopen(w, "wb") as wf:
            wf.write(data)
        pump.join(10)
        self.assertFalse(pump.is_alive(), "the pump ends at end of file")
        return pump.result()

    def test_the_byte_pump_keeps_the_head_and_counts_and_hashes_every_byte(self):
        data = b"\xff\xfe" + b"x" * 200_000 + b"tail"
        res = self.pump(data, 1000)
        self.assertEqual(
            (res["bytes"], res["kept"], res["truncated"], res["lossless"]),
            (len(data), 1000, True, False),
        )
        self.assertEqual(
            res["sha256"],
            hashlib.sha256(data).hexdigest(),
            "the hash covers the bytes that were not kept too",
        )
        self.assertTrue(res["text"].startswith("\ufffd"))
        plain = self.pump(b"plain text\n", 1000)
        self.assertEqual(
            (plain["text"], plain["bytes"], plain["kept"], plain["truncated"], plain["lossless"]),
            ("plain text\n", 11, 11, False, True),
        )
        empty = self.pump(b"", 1000)
        self.assertEqual(
            (empty["text"], empty["bytes"], empty["sha256"]),
            ("", 0, hashlib.sha256(b"").hexdigest()),
        )

    # --- containment, roles and closed environment
    def test_a_markerless_double_fork_left_by_a_script_is_ended_and_the_cleanup_is_verified(self):
        repo = self.retained(test_js=self.DOUBLE_FORK_JS)
        rec = self.checks(repo)
        found = re.search(r"CHILD (\d+)", self.stdout(rec))
        self.assertIsNotNone(found, self.stdout(rec))
        pid = int(found.group(1))
        self.addCleanup(T.kill_if_alive, pid)
        t = rec["checks"][0]
        self.assertEqual((t["exit"], t["timed_out"]), (0, False))
        self.assertGreaterEqual(t["cleanup"]["identified_killed"], 1, t["cleanup"])
        self.assertEqual((t["cleanup"]["verified"], t["cleanup"]["remaining"]), (True, 0))
        self.assertTrue(
            T.pid_gone(pid), "the markerless grandchild was found by the kernel label and ended"
        )
        self.assertIs(rec["cleanup_verified"], True)

    def test_the_same_script_leaves_its_descendant_alive_when_the_label_sweep_is_disabled(self):
        """Teeth: with the kernel-label sweep switched off, ancestry and marker sampling alone
        report a quiet cleanup and the grandchild keeps running."""
        qualified = {
            "qualified": True,
            "mechanism": ae.CONTAINMENT_MECHANISM,
            "checks": {},
            "reason": None,
        }
        inert = {
            "readable": True,
            "identified": [],
            "indeterminate": [],
            "killed": [],
            "frozen": True,
        }
        repo = self.retained(test_js=self.DOUBLE_FORK_JS)
        with (
            mock.patch.object(ae, "qualify_containment", return_value=qualified),
            mock.patch.object(ae.SandboxIdentity, "sweep", lambda self, kill=False: dict(inert)),
        ):
            rec = self.checks(repo)
        pid = int(re.search(r"CHILD (\d+)", self.stdout(rec)).group(1))
        self.addCleanup(T.kill_if_alive, pid)
        self.assertEqual(
            rec["checks"][0]["cleanup"]["remaining"],
            0,
            "sampling alone saw nothing, which is the blocker",
        )
        self.assertFalse(T.pid_gone(pid, wait_s=1.0), "the grandchild survived the sampled cleanup")

    def test_a_labelled_survivor_found_at_the_final_look_is_named_in_the_record(self):
        """The first real run of the CLI (receipts/native-checks-real-fixture.json) ended
        unverified with one labelled process at the final look and nothing in the record
        to say what it was. Here the sweep's kill step is switched off and its look stays real,
        so a real process is found by the real label check after a quiet settle, the same shape as
        that run. The record now names it: pid, parent, state, age and command."""
        qualified = {
            "qualified": True,
            "mechanism": ae.CONTAINMENT_MECHANISM,
            "checks": {},
            "reason": None,
        }
        real, inert = (
            ae.SandboxIdentity.sweep,
            {
                "readable": True,
                "identified": [],
                "indeterminate": [],
                "killed": [],
                "frozen": True,
                "iterations": 1,
            },
        )

        def kill_off(self, *, kill=False, **kw):
            return dict(inert) if kill else real(self, kill=False, **kw)

        repo = self.retained(test_js=self.DOUBLE_FORK_JS)
        with (
            mock.patch.object(ae, "qualify_containment", return_value=qualified),
            mock.patch.object(ae.SandboxIdentity, "sweep", kill_off),
        ):
            rec = self.checks(repo)
        pid = int(re.search(r"CHILD (\d+)", self.stdout(rec)).group(1))
        self.addCleanup(T.kill_if_alive, pid)
        if rec.get("layout"):
            self.addCleanup(shutil.rmtree, rec["layout"], True)
            self.addCleanup(shutil.rmtree, rec["layout"] + "-op", True)
        c = rec["checks"][0]["cleanup"]
        self.assertEqual(c["verified"], False, c)
        self.assertGreaterEqual(c["remaining_identified"], 1, c)
        rows = {r["pid"]: r for r in c["survivors"]}
        self.assertIn(pid, rows, c["survivors"])
        self.assertEqual(set(rows[pid]), {"pid", "ppid", "stat", "etime", "command"})
        self.assertIn(
            "node", rows[pid]["command"], "the row names the program that is still running"
        )
        self.assertIn(
            "skipped", rec["checks"][1], "an unverified cleanup still stops the next check"
        )

    def test_a_clean_cleanup_names_no_survivor(self):
        c = self.checks(self.retained())["checks"][0]["cleanup"]
        self.assertEqual((c["verified"], c["survivors"]), (True, []))

    def test_only_sandbox_exec_and_ps_are_started_and_never_npm_or_git_directly(self):
        """The first run of this test (logs/17-red-native-checks-first-impl.log) showed that the
        existing launch helper `adopter_launch.git_exec_dir` starts the pinned system git as
        `<git> --exec-path` while the profile and environment are built. That is a query of the
        binary's own install path: it opens no repository and runs in the operator's own directory.
        It is the only git process allowed, and only in that exact form."""
        repo = self.retained()
        with self.spawned() as seen:
            rec = self.checks(repo)
        pinned_git = str(ae.al.selected_git())
        programs = {argv[0] for argv in seen}
        self.assertLessEqual(programs, {ae.isolation.SANDBOX_EXEC, ae._PS, pinned_git}, programs)
        npm_runs = [
            a[a.index(str(self.NPM)) + 1 :]
            for a in seen
            if a[0] == ae.isolation.SANDBOX_EXEC and str(self.NPM) in a
        ]
        self.assertEqual(
            npm_runs, [["test"], ["run", "lint"]], "npm only ever runs behind sandbox-exec"
        )
        git_runs = [
            (a, cwd) for a, cwd in zip(seen, self.spawn_cwds) if "git" in os.path.basename(a[0])
        ]
        self.assertTrue(
            git_runs
            and all(a == [pinned_git, "--exec-path"] and cwd is None for a, cwd in git_runs),
            f"git is only ever the install-path query, in the operator's own directory: {git_runs}",
        )
        trees = (str(repo), str(repo.parent))
        self.assertEqual(
            [(a[0], cwd) for a, cwd in zip(seen, self.spawn_cwds) if cwd and cwd.startswith(trees)],
            [],
            "no operator process ever runs inside the retained tree",
        )
        self.assertEqual([c["exit"] for c in rec["checks"]], [0, 0])

    def test_the_scripts_see_no_credential_no_proxy_and_cannot_open_a_local_socket(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(5)
        srv.settimeout(0.3)
        self.addCleanup(srv.close)
        accepted, stop = [], threading.Event()

        def accept() -> None:
            while not stop.is_set():
                try:
                    conn, _ = srv.accept()
                    accepted.append(1)
                    conn.close()
                except OSError:
                    pass

        threading.Thread(target=accept, daemon=True).start()
        self.addCleanup(stop.set)
        js = (
            "const net = require('net');\n"
            "console.log('ENV-KEYS ' + JSON.stringify(Object.keys(process.env).sort()));\n"
            f"const c = net.connect({srv.getsockname()[1]}, '127.0.0.1');\n"
            "c.on('connect', () => { console.log('NET-CONNECTED'); c.destroy(); });\n"
            "c.on('error', (e) => console.log('NET-ERROR ' + e.code));\n"
        )
        rec = self.checks(self.retained(test_js=js))
        text = self.stdout(rec)
        keys = json.loads(re.search(r"ENV-KEYS (\[.*\])", text).group(1))
        self.assertEqual([k for k in keys if ae._CRED_KEY.search(k)], [])
        for k in (
            "COPILOT_GITHUB_TOKEN",
            "HTTPS_PROXY",
            "HTTP_PROXY",
            "NO_PROXY",
            "NODE_EXTRA_CA_CERTS",
            "SSL_CERT_FILE",
            "COPILOT_HOME",
        ):
            self.assertNotIn(k, keys)
        self.assertRegex(text, r"NET-ERROR (EPERM|EACCES)")
        self.assertNotIn("NET-CONNECTED", text)
        self.assertEqual(accepted, [], "the local server never saw a connection")
        self.assertEqual((rec["credential_env_keys"], rec["profile"]["network_rules"]), ([], []))
        self.assertNotIn("COPILOT_GITHUB_TOKEN", rec["env_keys"])

    # --- the retained tree is never trusted
    def test_a_symlinked_retained_repo_is_refused_before_anything_is_read(self):
        canary = T.Canary(self)
        link = self.rig.tmp / "linked-repo"
        os.symlink(canary.root, link)
        with T.TouchAudit(canary.root) as audit, self.forbid_spawn():
            with self.assertRaises(ae.EntryRefusal) as cm:
                self.checks(link)
        self.assertEqual(cm.exception.gate, "native-checks")
        self.assertIn("symlink", cm.exception.detail)
        self.assertEqual(audit.hits, [], "nothing under the canary was read, listed or changed")
        canary.assert_untouched(self)
        self.assertFalse(self.out.exists())

    def test_a_git_directory_link_inside_the_retained_tree_is_copied_as_a_link_and_never_followed(
        self,
    ):
        canary = T.Canary(self)
        js = (
            "const fs = require('fs');\n"
            "for (const p of ['.git/secret.txt', '.git/config']) {\n"
            "  try { fs.readFileSync(p, 'utf8'); console.log('READ-OK ' + p); } "
            "catch (e) { console.log('READ-DENIED ' + p + ' ' + e.code); }\n"
            "}\n"
        )
        repo = self.retained(test_js=js)
        shutil.rmtree(repo / ".git")
        os.symlink(canary.root, repo / ".git")
        before = ae._tree(repo)
        with T.TouchAudit(canary.root) as audit:
            rec = self.checks(repo)
        # `shutil.copytree(symlinks=True)` stamps the copied link with utime and chmod using
        # follow_symlinks=False, which acts on the link itself. The audit event does not carry that
        # flag, so the audit resolves the link and reports those two events as hits on the canary.
        # The canary snapshot below (content, mode, mtime and inode of every entry and of the
        # root) is the proof they did not follow: a followed chmod or utime changes the canary
        # root's mode or mtime. Any other event, and any hit on another path, still fails here.
        copystat_on_the_copied_link = [
            h
            for h in audit.hits
            if h[0] in ("os.utime", "os.chmod") and h[1][0].endswith("/ws/repo/.git")
        ]
        self.assertEqual(
            [h for h in audit.hits if h not in copystat_on_the_copied_link],
            [],
            "the entry never read, listed or changed anything the link names",
        )
        self.assertLessEqual({h[0] for h in copystat_on_the_copied_link}, {"os.utime", "os.chmod"})
        canary.assert_untouched(self)
        self.assertEqual(ae._tree(repo), before)
        text = self.stdout(rec)
        self.assertRegex(text, r"READ-DENIED \.git/secret\.txt (EPERM|EACCES)")
        self.assertNotIn(
            "READ-OK", text, "the profile does not let a check read through the link either"
        )
        self.assertNotIn(T.CANARY_TEXT, json.dumps(rec))
        self.assertEqual(
            (rec["copy"]["digest"], rec["copy"]["matches_retained"]),
            (common.digest_of_digest(before), True),
        )

    # --- correction r3: the dependency root is candidate output (craft r1, HIGH)
    def test_a_clean_retained_tree_cannot_exec_a_system_binary_the_allowlist_omits(self):
        rec = self.checks(self.retained(test_js=self.EXEC_PROBE_JS))
        self.assertRegex(
            self.stdout(rec),
            r"PROBE-EXEC (EPERM|EACCES)",
            "control for the escaping-link test: with no widened grant the probe is denied",
        )

    def refused_dependency_root(self, repo) -> tuple[list, list]:
        """Run native-checks on `repo`, which must be refused with the dependency-root gate.
        Returns every argv the operator started and every layout the entry made."""
        layouts, real = [], ae.make_layout

        def recording(role):
            lay = real(role)
            layouts.append(lay)
            return lay

        with mock.patch.object(ae, "make_layout", recording), self.spawned() as seen:
            try:
                rec = self.checks(repo)
            except ae.EntryRefusal as e:
                self.assertEqual(e.gate, "dependency-root", str(e))
                self.assertIn("not inside", e.detail)
                return seen, layouts
        self.fail(f"the checks ran and gained the exec grant: {self.stdout(rec)!r}")

    def test_a_node_modules_link_out_of_the_retained_tree_is_refused_before_any_check_gains_exec(
        self,
    ):
        canary = T.Canary(self)
        for name, target in (("host", "/"), ("canary", canary.root)):
            with self.subTest(name):
                self.out = self.rig.tmp / f"native-checks-{name}.json"  # one record per case
                repo = self.retained(test_js=self.EXEC_PROBE_JS, name=f"retained-{name}")
                os.symlink(target, repo / "node_modules")
                before = ae._tree(repo)
                with T.TouchAudit(canary.root) as audit:
                    seen, layouts = self.refused_dependency_root(repo)
                self.assertFalse(any(str(self.NPM) in argv for argv in seen), "npm never started")
                self.assertEqual(len(layouts), 1, "one scratch layout was made")
                for gone in (layouts[0].base, layouts[0].op):
                    self.assertFalse(os.path.lexists(gone), f"{gone} was left behind")
                self.assertFalse(self.out.exists(), "no record was written")
                self.assertEqual(ae._tree(repo), before, "the retained tree is unchanged")
                self.assertEqual(
                    [
                        h
                        for h in audit.hits
                        if not T.copystat_on_the_copied_link(h, "/ws/repo/node_modules")
                    ],
                    [],
                    "nothing under the canary was read, listed or changed",
                )
        canary.assert_untouched(self)

    def test_retention_keeps_an_escaping_node_modules_link_and_the_check_then_refuses_it(self):
        canary = T.Canary(self)
        work = self.rig.tmp / "candidate-ws" / "repo"
        work.mkdir(parents=True)
        (work / "package.json").write_text(
            json.dumps({"name": "tiny", "version": "1.0.0", "scripts": {"test": "node test.js"}})
        )
        (work / "test.js").write_text(self.EXEC_PROBE_JS)
        os.symlink(canary.root, work / "node_modules")  # what a candidate can leave behind
        (self.rig.tmp / "candidate-ws" / "out").mkdir()
        dest = self.rig.tmp / "retained-run"
        with T.TouchAudit(canary.root) as audit:
            T.d.retain_artifacts(
                dest,
                None,
                repo=work,
                export_tree=work,
                out_dir=self.rig.tmp / "candidate-ws" / "out",
                stderr="",
                proxy_log=[],
                head="deadbeef",
                secrets_=[],
            )
            kept = dest / "repo" / "node_modules"
            self.assertTrue(kept.is_symlink(), "retention keeps the link as a link")
            self.assertEqual(os.readlink(kept), str(canary.root))
            seen, layouts = self.refused_dependency_root(dest / "repo")
        self.assertFalse(any(str(self.NPM) in argv for argv in seen), "npm never started")
        self.assertFalse(any(os.path.lexists(lay.base) for lay in layouts), "scratch removed")
        self.assertFalse(self.out.exists(), "no record was written")
        self.assertEqual(
            [h for h in audit.hits if not T.copystat_on_the_copied_link(h, "/node_modules")],
            [],
            "nothing under the canary was read, listed or changed",
        )
        canary.assert_untouched(self)

    def test_an_ordinary_node_modules_with_a_bin_link_still_runs_under_the_exec_grant(self):
        repo = self.retained(scripts={"test": "tool", "lint": "node lint.js"})
        nm = repo / "node_modules"
        (nm / ".bin").mkdir(parents=True)
        (nm / "tool").mkdir()
        cli = nm / "tool" / "cli.js"
        cli.write_text(
            "#!/usr/bin/env node\n"
            "const r = require('child_process').spawnSync("
            "__dirname + '/../ext/uname', ['-s'], { encoding: 'utf8' });\n"
            "console.log('TOOL-OK ' + process.env.npm_lifecycle_event);\n"
            "console.log('NESTED-EXEC ' + "
            "(r.error ? r.error.code : 'ran:' + String(r.stdout).trim()));\n"
        )
        cli.chmod(0o755)
        os.symlink("../tool/cli.js", nm / ".bin" / "tool")  # an ordinary in-tree bin link
        os.symlink("/usr/bin", nm / "ext")  # a link inside the tree that names a system directory
        before = ae._tree(repo)
        rec = self.checks(repo)
        t = rec["checks"][0]
        self.assertEqual((t["exit"], t["timed_out"]), (0, False), self.stdout(rec))
        self.assertIn("TOOL-OK test", self.stdout(rec), "the bin link ran under the exec grant")
        self.assertRegex(
            self.stdout(rec),
            r"NESTED-EXEC (EPERM|EACCES)",
            "a link inside node_modules grants nothing: the grant follows the resolved path",
        )
        self.assertEqual(ae._tree(repo), before)
        self.assertEqual(
            (rec["copy"]["matches_retained"], rec["retained"]["unchanged"]), (True, True)
        )

    def test_main_reports_an_escaping_dependency_root_as_json_with_exit_code_2(self):
        canary = T.Canary(self)
        repo = self.retained()
        os.symlink(canary.root, repo / "node_modules")
        rc, out = self.call_main(["native-checks", "--repo", str(repo), "--out", str(self.out)])
        self.assertEqual(rc, 2, out)
        refusal = json.loads(out)
        self.assertEqual((refusal["status"], refusal["gate"]), ("refused", "dependency-root"))
        self.assertFalse(self.out.exists())
        canary.assert_untouched(self)

    def test_a_fifo_in_the_retained_tree_is_refused_and_never_opened(self):
        repo = self.retained()
        os.mkfifo(repo / "trap.fifo")
        started = time.monotonic()
        with self.forbid_spawn(), self.assertRaises(ae.EntryRefusal) as cm:
            self.checks(repo)
        self.assertLess(
            time.monotonic() - started, 5, "refused by lstat, never blocked on the FIFO"
        )
        self.assertEqual(cm.exception.gate, "native-checks")
        self.assertIn("trap.fifo", cm.exception.detail)
        self.assertTrue(os.path.exists(repo / "trap.fifo"), "the retained tree was not changed")
        self.assertFalse(self.out.exists())

    def test_a_missing_package_json_or_a_missing_npm_is_refused(self):
        bare = self.rig.tmp / "bare"
        bare.mkdir()
        (bare / "readme.txt").write_text("not an npm project\n")
        with self.forbid_spawn():
            with self.assertRaises(ae.EntryRefusal) as cm:
                self.checks(bare)
            self.assertEqual(
                (cm.exception.gate, "package.json" in cm.exception.detail), ("native-checks", True)
            )
            with self.assertRaises(ae.EntryRefusal) as cm2:
                ae.native_checks(
                    repo=self.retained(), out=self.out, npm=self.rig.tmp / "no-such-npm"
                )
            self.assertEqual(
                (cm2.exception.gate, "npm" in cm2.exception.detail), ("native-checks", True)
            )
            with self.assertRaises(ae.EntryRefusal) as cm3:
                self.checks(self.rig.tmp / "no-such-repo")
            self.assertEqual(cm3.exception.gate, "native-checks")
        self.assertFalse(self.out.exists())

    def test_an_out_path_inside_the_retained_tree_or_already_present_is_refused(self):
        repo = self.retained()
        before = ae._tree(repo)
        with self.forbid_spawn():
            with self.assertRaises(ae.EntryRefusal) as cm:
                ae.native_checks(repo=repo, out=repo / "record.json", npm=self.NPM)
            self.assertEqual(
                (cm.exception.gate, "inside" in cm.exception.detail), ("native-checks", True)
            )
            self.out.write_text("keep me\n")
            with self.assertRaises(ae.EntryRefusal) as cm2:
                self.checks(repo)
            self.assertEqual(
                (cm2.exception.gate, "already exists" in cm2.exception.detail),
                ("native-checks", True),
            )
            dangling = self.rig.tmp / "dangling.json"
            os.symlink(self.rig.tmp / "nowhere.json", dangling)
            with self.assertRaises(ae.EntryRefusal):
                ae.native_checks(repo=repo, out=dangling, npm=self.NPM)
        self.assertEqual(self.out.read_text(), "keep me\n")
        self.assertEqual(ae._tree(repo), before)

    # --- fail closed
    def test_containment_that_cannot_be_qualified_refuses_before_any_layout_or_process(self):
        unqualified = {
            "qualified": False,
            "mechanism": ae.CONTAINMENT_MECHANISM,
            "checks": {},
            "reason": "forced for this control",
        }
        repo = self.retained()
        with (
            mock.patch.object(ae, "qualify_containment", return_value=unqualified),
            mock.patch.object(
                ae,
                "make_layout",
                side_effect=AssertionError("no layout before containment is qualified"),
            ),
            self.forbid_spawn(),
        ):
            with self.assertRaises(ae.EntryRefusal) as cm:
                self.checks(repo)
        self.assertEqual(cm.exception.gate, "containment")
        self.assertIn("forced for this control", cm.exception.detail)
        self.assertIn(ae.CORRECTION_RECORD, cm.exception.detail)
        self.assertFalse(self.out.exists())

    def test_an_unverified_cleanup_skips_the_next_check_and_keeps_the_scratch_directory(self):
        real = ae.survivor_count
        calls = []

        def blind_once(*a, **kw):
            calls.append(1)
            if len(calls) == 1:
                return {"remaining": None, "identified": 0, "indeterminate": 0}
            return real(*a, **kw)

        repo = self.retained()
        with mock.patch.object(ae, "survivor_count", blind_once):
            rec = self.checks(repo)
        self.addCleanup(shutil.rmtree, rec["layout"], True)
        self.addCleanup(shutil.rmtree, rec["layout"] + "-op", True)
        t, lint = rec["checks"]
        self.assertEqual(
            (t["exit"], t["cleanup"]["verified"], t["cleanup"]["remaining"]), (0, False, None)
        )
        self.assertIn("not verified", lint["skipped"])
        self.assertNotIn("exit", lint)
        self.assertEqual((rec["cleanup_verified"], rec["layout_removed"]), (False, False))
        self.assertTrue(Path(rec["layout"]).is_dir(), "kept for inspection")
        self.assertIsNone(rec["copy"]["delta_after_checks"], "nothing the checks wrote was read")
        self.assertIs(rec["retained"]["unchanged"], True)

    # --- the command line
    def test_main_runs_native_checks_without_any_credential_lookup(self):
        repo = self.retained()
        with (
            mock.patch.object(
                ae, "real_credentials", side_effect=AssertionError("credential lookup")
            ),
            mock.patch.object(T.px, "GhAuthToken", side_effect=AssertionError("credential lookup")),
            mock.patch.object(T.px, "RealUpstream", side_effect=AssertionError("provider")),
        ):
            rc, out = self.call_main(["native-checks", "--repo", str(repo), "--out", str(self.out)])
        self.assertEqual(rc, 0, out)
        summary = json.loads(out)
        self.assertEqual(summary["status"], "ran")
        self.assertEqual(
            [(c["name"], c["exit"], c["timed_out"]) for c in summary["checks"]],
            [("test", 0, False), ("lint", 0, False)],
        )
        self.assertEqual(
            (summary["retained_unchanged"], summary["cleanup_verified"], summary["record"]),
            (True, True, str(self.out)),
        )
        rec = json.loads(self.out.read_text())
        self.assertEqual(
            (rec["schema"], rec["npm"]["path"]),
            (ae.NATIVE_CHECKS_SCHEMA, str(self.NPM)),
            "the default npm is the one beside the pinned node",
        )

    def test_main_reports_a_refusal_as_json_with_exit_code_2(self):
        with self.forbid_spawn():
            rc, out = self.call_main(
                [
                    "native-checks",
                    "--repo",
                    str(self.rig.tmp / "no-such-repo"),
                    "--out",
                    str(self.out),
                ]
            )
        self.assertEqual(rc, 2, out)
        self.assertEqual(
            (json.loads(out)["status"], json.loads(out)["gate"]), ("refused", "native-checks")
        )
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
