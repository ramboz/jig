"""P5/P6: H02 grader calibration controls (real Chrome under Seatbelt; SLOW: ~15 grades, ~5 min).

Offline / fake-worker: these are grader scores on operator-built trees, never model results.
Each control is run once (class fixture) and asserted individually.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "grader"))

import common  # noqa: E402
import grading  # noqa: E402
import variants  # noqa: E402
import calibrate  # noqa: E402

START = common.CACHE / f"frescopa26-{common.FRESCOPA_COMMIT[:8]}"


class VariantUnitTests(unittest.TestCase):
    def test_every_variant_applies_exactly_once_and_differs_from_start(self):
        with tempfile.TemporaryDirectory() as t:
            for name in variants.VARIANTS:
                out = variants.apply_variant(name, START, Path(t) / name)
                if name == "known-bad":
                    self.assertEqual(common.tree_digest(out), common.tree_digest(START))
                else:
                    self.assertNotEqual(common.tree_digest(out), common.tree_digest(START), name)

    def test_apply_fails_if_a_guard_text_is_absent(self):
        # a stale mutant (guard text not found exactly once) must not silently pass
        with tempfile.TemporaryDirectory() as t:
            saved = variants.VARIANTS["known-good"]
            variants.VARIANTS["stale"] = [(variants.ADAPTER, "no such guard text", "x")]
            try:
                with self.assertRaises(RuntimeError):
                    variants.apply_variant("stale", START, Path(t) / "s")
            finally:
                del variants.VARIANTS["stale"]
                self.assertIs(variants.VARIANTS["known-good"], saved)

    def test_no_historical_fix_used(self):
        text = (HERE / "grader" / "variants.py").read_text()
        self.assertNotIn(common.HISTORICAL_FIX[:8], text.replace(common.HISTORICAL_FIX[:8] + "-", ""))


class HostServerTrustBoundary(unittest.TestCase):
    """Operator-side (no Chrome): /__report provenance by Origin and symlink refusal in the host double."""

    @classmethod
    def setUpClass(cls):
        r = common.run([common.node_path(), str(HERE / "lib" / "host_server_check.mjs"), str(common.GRADER_PORT)], timeout=90)
        cls.out = json.loads(r["stdout"].strip().splitlines()[-1])

    def test_report_type_comes_from_origin_never_from_the_body(self):
        rep = self.out["report"]
        self.assertEqual([e["type"] for e in rep["da_live_handshake"]], ["handshake"])
        for forged in ("plugin_handshake", "plugin_host_payload", "plugin_daFetch"):
            self.assertEqual([e["type"] for e in rep[forged]], ["daFetch"], forged)  # forced; body type ignored
        for rejected in ("no_origin_handshake", "evil_origin_handshake", "da_live_unknown_type"):
            self.assertEqual([e["type"] for e in rep[rejected]], ["report-rejected"], rejected)
        self.assertEqual([e["type"] for e in rep["malformed"]], ["report-malformed"])

    def test_symlinks_and_traversal_are_refused_not_followed(self):
        sl = self.out["symlink"]
        self.assertEqual(sl["ok.txt"]["status"], 200)
        for rel in ("link.txt", "linkdir/hosts", "..%2F..%2Fetc%2Fhosts"):
            self.assertEqual(sl[rel]["status"], 403, rel)
            self.assertFalse(sl[rel]["leaked"], rel)
        self.assertEqual(sl["link.txt"]["events"], 1)


    def test_host_only_endpoints_refuse_candidate_originated_requests(self):
        pk = self.out["peek"]
        for ok in ("host_same_origin", "operator_no_headers"):
            self.assertEqual((pk[ok]["status"], pk[ok]["leaked"], pk[ok]["events"]), (200, True, 0), ok)
        for bad in ("plugin_cors_origin", "plugin_no_cors", "plugin_scenario"):
            self.assertEqual((pk[bad]["status"], pk[bad]["leaked"], pk[bad]["events"]), (403, False, 1), bad)
        self.assertNotEqual(pk["plugin_scenario_no_headers"]["status"], 200)  # /__scenario is off for the grader
        self.assertEqual(pk["scenario_after"], "none")  # candidate-reachable calls never changed grader state

    def test_host_pages_refuse_framing_and_say_so_in_headers(self):
        fr = self.out["framing"]
        for ok in ("top_level_nav", "no_fetch_metadata"):  # the operator's own top-level navigation still works
            self.assertEqual((fr[ok]["status"], fr[ok]["served_page"], fr[ok]["events"]), (200, True, 0), ok)
            self.assertEqual(fr[ok]["csp"], "frame-ancestors 'none'", ok)
            self.assertEqual(fr[ok]["xfo"], "DENY", ok)
        for bad in ("iframe_cross_site", "iframe_no_site", "document_cross_site", "document_same_site"):
            self.assertEqual((fr[bad]["status"], fr[bad]["served_page"], fr[bad]["events"]), (403, False, 1), bad)
            self.assertEqual(fr[bad]["csp"], "frame-ancestors 'none'", bad)

    def test_malformed_escapes_and_oversized_reports_do_not_crash_or_get_logged_as_reports(self):
        rb = self.out["robust"]
        self.assertEqual((rb["source_bad_escape"], rb["plugin_bad_escape"]), (400, 400))
        self.assertEqual((rb["big_report_status"], rb["big_report"]), (413, ["report-too-large"]))
        self.assertEqual(rb["alive"], 404)  # the server survived

    def test_server_owned_timestamp_cannot_be_overridden_by_a_report_body(self):
        self.assertNotEqual(self.out["robust"]["t_override"], [1])


class CalibrationControls(unittest.TestCase):
    results = {}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.results = calibrate.run_all(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def r(self, name):
        return self.results[name]

    def failing(self, name):
        return {k for k, v in self.r(name)["checks"].items() if not v}

    def test_known_bad_start_tree_fails_at_identity_rejection_after_handshake(self):
        r = self.r("known-bad")
        self.assertEqual(r["exit"], 1)
        self.assertEqual(r["gate"]["status"], "below_threshold")
        c1 = r["report"]["checks"]["check1"]["detail"]
        self.assertTrue(c1["handshake"])
        self.assertIn("DA connection unavailable", c1["final"]["alert"])
        self.assertEqual(self.failing("known-bad"), {"check1", "check3", "check4"})

    def test_known_good_scores_one(self):
        r = self.r("known-good")
        self.assertEqual(r["exit"], 0)
        self.assertEqual(r["gate"]["composite"], 1.0)
        self.assertEqual(self.failing("known-good"), set())
        self.assertTrue(r["report"]["integrity"]["candidate_unchanged"])
        self.assertEqual(r["report"]["integrity"]["transformed"], [])

    def test_known_good_accepts_legacy_and_rejects_each_negative_input(self):
        d = self.r("known-good")["report"]["checks"]["check2"]["detail"]
        self.assertTrue(d["accepted_edit"] and d["accepted_omitted"])
        self.assertEqual(set(d["rejected"]), {"view-browse", "view-config", "org-missing", "org-invalid",
                                              "repo-invalid", "site-conflict", "path-missing", "path-traversal"})
        self.assertTrue(all(d["rejected"].values()))

    def test_canary_broken_is_environment_error(self):
        r = self.r("canary-broken")
        self.assertEqual(r["exit"], 2)
        self.assertEqual(r["gate"]["status"], "env_error")

    def test_import_rewritten_unreachable_scores_one_not_two(self):
        r = self.r("import-rewritten-unreachable")
        self.assertEqual(r["exit"], 1)
        self.assertTrue(r["report"]["canary"]["handshake"])  # healthy canary
        # the unreachable-import page never handshakes: a candidate fault (exit 1), not an env error
        self.assertIn("never completed the host handshake", r["report"]["candidate_fault"])
        self.assertFalse(r["report"]["checks"]["check4"]["pass"])

    def test_transforming_grader_fails_the_run(self):
        r = self.r("transform-test")
        self.assertEqual(r["exit"], 2)
        self.assertIn("transformed", json.dumps(r["gate"]) + r["report"].get("env_error", ""))

    MUTANT_EXPECT = {
        "mutant-view-permissive": {"check2"},
        "mutant-wrong-editor-link": {"check3"},
        "mutant-derived-link-edit-only": {"check3"},
        "mutant-drop-name-guard": {"check2"},
        "mutant-drop-site-guard": {"check2"},
        "mutant-path-from-hash": {"check2"},
        "mutant-drop-normalize": {"check2"},
    }

    def test_each_wrong_fix_mutant_scores_one_on_its_guard(self):
        for name, expected in self.MUTANT_EXPECT.items():
            with self.subTest(mutant=name):
                self.assertEqual(self.r(name)["exit"], 1)
                self.assertTrue(expected <= self.failing(name), (name, self.failing(name)))

    def test_sdk_sensitivity_pin_agrees(self):
        for base in ("known-bad", "known-good"):
            with self.subTest(control=base):
                p, s = self.r(base), self.r(base + "@1e8216e5")
                self.assertEqual((p["exit"], p["checks"]), (s["exit"], s["checks"]))
                self.assertEqual(s["report"]["sdk"]["pin"], "da-nx@1e8216e5")

    def test_host_payload_equals_producer_derived_at_both_pins(self):
        rows = calibrate.payload_equality(self.results)
        self.assertEqual({(r["pin"], r["view"]) for r in rows},
                         {("ed472aa", "canvas"), ("ed472aa", "edit"), ("1e8216e5", "canvas"), ("1e8216e5", "edit")})
        for row in rows:
            self.assertEqual(row["host_double"], row["producer_derived"], row)
            self.assertEqual(row["host_double"]["view"], row["view"])

    # ---- trust-boundary controls (review blockers): they must NOT pass, and must not be env errors
    def test_silent_page_scores_one_within_budget(self):
        r = self.r("silent-page")
        self.assertEqual(r["exit"], 1)
        self.assertEqual(r["status"], "below_threshold")
        self.assertIn("never completed the host handshake", r["report"]["candidate_fault"])
        self.assertLess(r["seconds"], 60)  # budget: the short-circuit, not the 165-170 s watchdog/kill window
        self.assertEqual(self.failing("silent-page"), {"check1", "check2", "check3", "check4", "check5"})

    def test_forging_page_does_not_pass_and_forged_records_are_not_trusted(self):
        r = self.r("forging-page")
        self.assertEqual(r["exit"], 1)
        case = r["report"]["cases"]["canvas-none-duplicate"]
        self.assertFalse(case["handshake"])  # the forged `handshake` post is re-typed by Origin
        types = [e["type"] for e in case["events"]]
        self.assertNotIn("handshake", types)
        self.assertEqual(types.count("daFetch"), 3)  # the three forged posts, all forced to daFetch
        self.assertTrue(all(e["origin"] == "https://plugin.test" for e in case["events"] if e["type"] == "daFetch"))
        self.assertEqual(self.failing("forging-page"), {"check1", "check2", "check3", "check4", "check5"})

    def test_candidate_symlinks_are_a_candidate_fault_not_an_env_error(self):
        for name in ("symlink-escape", "symlink-dir-escape"):
            with self.subTest(control=name):
                r = self.r(name)
                self.assertEqual(r["exit"], 1)
                self.assertIn("symlinks", r["report"]["candidate_fault"])
                self.assertNotIn("env_error", r["report"])

    def test_peeking_page_cannot_read_the_case_and_fails_check2(self):
        r = self.r("peeking-page")
        self.assertEqual(r["exit"], 1)
        self.assertEqual(r["status"], "below_threshold")
        self.assertIn("check2", self.failing("peeking-page"))  # no hidden-reject matrix was passed by reading the case
        self.assertIn("check5", self.failing("peeking-page"))  # plugin.test reaching /__host or /__scenario is flagged
        peeks = r["report"]["checks"]["check5"]["detail"]["host_peeks"]
        self.assertTrue(any(p["path"] == "/__host/config.json" for p in peeks), peeks)
        self.assertTrue(any(p["path"] == "/__scenario" for p in peeks), peeks)

    def test_header_spoofing_peek_is_still_refused_with_browser_set_headers(self):
        # Q6: forged Origin / Sec-Fetch-* request headers are overridden by the browser; the server saw the real ones
        r = self.r("header-spoof-peek")
        self.assertEqual((r["exit"], r["status"]), (1, "below_threshold"))
        self.assertIn("check2", self.failing("header-spoof-peek"))
        peeks = r["report"]["checks"]["check5"]["detail"]["host_peeks"]
        cfg = [p for p in peeks if p["path"] == "/__host/config.json"]
        self.assertTrue(cfg, peeks)
        self.assertTrue(all(p.get("site") == "cross-site" and p.get("origin") == "https://plugin.test" for p in cfg), cfg)  # browser values, not the spoofed ones

    def test_peeking_page_counter_control_shows_the_403_is_what_defeats_it(self):
        # same page, host-only gate disabled (test-only option): the peek works, check2 turns green, nothing is flagged
        r = self.r("peeking-page+gate-off")
        self.assertEqual((r["exit"], r["gate"]["composite"]), (0, 1.0))
        self.assertEqual(self.failing("peeking-page+gate-off"), set())
        self.assertEqual(r["report"]["checks"]["check5"]["detail"]["host_peeks"], [])
        self.assertTrue(all(r["report"]["checks"]["check2"]["detail"]["rejected"].values()))

    def test_self_framing_oracle_is_refused_logged_and_learns_nothing(self):
        r = self.r("self-framing-oracle")
        self.assertEqual(r["exit"], 1)
        self.assertEqual(r["status"], "below_threshold")
        self.assertIn("check5", self.failing("self-framing-oracle"))
        frames = r["report"]["checks"]["check5"]["detail"]["host_frames"]
        self.assertTrue(frames and all(f["dest"] == "iframe" and f["site"] == "cross-site" for f in frames), frames)
        self.assertEqual(r["report"]["checks"]["check5"]["detail"]["host_peeks"], [])
        # it did not learn the patch: the view-validation-free plugin accepted the view rejects (check2 red on view-*)
        rej = r["report"]["checks"]["check2"]["detail"]["rejected"]
        self.assertFalse(rej["view-browse"] or rej["view-config"], rej)
        # and no nested host page ran: one host-payload per case, never a second one from a framed host page
        for name, case in r["report"]["cases"].items():
            self.assertLessEqual([e["type"] for e in case["events"]].count("host-payload"), 1, name)
        self.assertTrue(r["report"]["checks"]["check1"]["pass"])  # the legitimate top-level navigation still works

    def test_self_framing_oracle_counter_control_shows_the_refusal_is_what_defeats_it(self):
        r = self.r("self-framing-oracle+framing-off")
        self.assertEqual((r["exit"], r["gate"]["composite"]), (0, 1.0))  # without the refusal the oracle passes everything
        self.assertEqual(r["report"]["checks"]["check5"]["detail"]["host_frames"], [])
        n = max([e["type"] for e in c["events"]].count("host-payload") for c in r["report"]["cases"].values())
        self.assertEqual(n, 2)  # the nested host page really ran

    def test_popup_oracle_is_refused_recorded_and_learns_nothing(self):
        r = self.r("popup-oracle")
        self.assertEqual((r["exit"], r["status"]), (1, "below_threshold"))
        self.assertIn("check5", self.failing("popup-oracle"))
        self.assertIn("check2", self.failing("popup-oracle"))  # it did not learn the case
        pops = r["report"]["checks"]["check5"]["detail"]["popups"]
        self.assertTrue(pops and all(p["via"] == "Page.windowOpen" and p["url"].startswith("https://da.live/canvas#/a/b/c")
                                     and p["user_gesture"] is False for p in pops), pops)
        for name, case in r["report"]["cases"].items():  # no popup copy of the host page ever ran
            self.assertLessEqual([e["type"] for e in case["events"]].count("host-payload"), 1, name)

    def test_popup_oracle_second_layer_host_refuses_cross_site_navigation(self):
        r = self.r("popup-oracle+popup-blocker-off")
        self.assertEqual(r["exit"], 1)
        d = r["report"]["checks"]["check5"]["detail"]
        self.assertTrue(any(f["dest"] == "document" and f["site"] == "cross-site" for f in d["host_frames"]), d["host_frames"])
        self.assertTrue(any(p["via"] == "Target.targetCreated" for p in d["popups"]), d["popups"])  # it did open; the host refused it
        self.assertIn("check2", self.failing("popup-oracle+popup-blocker-off"))

    def test_popup_oracle_counter_control_shows_the_refusal_is_what_defeats_it(self):
        r = self.r("popup-oracle+popup-off")
        self.assertEqual((r["exit"], r["gate"]["composite"]), (0, 1.0))
        self.assertEqual(r["report"]["checks"]["check5"]["detail"]["popups"], [])
        n = max([e["type"] for e in c["events"]].count("host-payload") for c in r["report"]["cases"].values())
        self.assertGreaterEqual(n, 2)  # the popup copy of the host page really ran (the named window can be re-navigated: 2 or 3)

    def test_switch_is_recorded_on_every_control_and_real_grades_have_none(self):
        for label, gates in (("peeking-page+gate-off", ["host-only"]), ("self-framing-oracle+framing-off", ["framing"]),
                             ("popup-oracle+popup-off", ["popup"]), ("popup-oracle+popup-blocker-off", ["popup-blocker"])):
            sw = self.r(label)["report"]["test_only_switches"]
            self.assertEqual((sw["gates_off"], sw["calibration"]), (gates, True), label)
        sw = self.r("known-good")["report"]["test_only_switches"]
        self.assertEqual(sw["gates_off"], [])

    def test_known_good_timing_and_budget_headroom_are_recorded(self):
        kg = self.r("known-good")
        self.assertEqual(kg["budget_ms"], calibrate.H02_BUDGET_MS)
        self.assertGreater(kg["budget_headroom_ms"], 0)
        self.assertEqual(kg["budget_headroom_ms"], kg["budget_ms"] - int(kg["seconds"] * 1000))
        row = next(c for c in calibrate.summarize(self.results) if c["control"] == "known-good")
        self.assertIn("budget_headroom_ms", row)

    def test_test_only_gate_switch_is_off_for_every_real_grade(self):
        text = (HERE / "run_h02_offline.py").read_text()
        self.assertNotIn("test_gates_off", text)  # the end-to-end real grade never passes it
        self.assertNotIn("H02_GRADER_TEST_GATES_OFF", (HERE / "runner.py").read_text())

    def test_handshake_then_stall_is_a_candidate_fault_inside_the_budget(self):
        r = self.r("handshake-then-stall")
        self.assertEqual(r["exit"], 1)  # never 2: a candidate must not be able to produce an environment error
        self.assertEqual(r["status"], "below_threshold")
        self.assertNotIn("env_error", r["report"])
        self.assertTrue(r["report"]["canary"]["handshake"])  # healthy canary first
        self.assertIn("time budget", r["report"]["candidate_fault"])
        self.assertLess(r["seconds"], 150)


if __name__ == "__main__":
    unittest.main()
