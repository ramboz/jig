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
        self.assertFalse(r["report"]["checks"]["check4"]["detail"]["handshake"])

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


if __name__ == "__main__":
    unittest.main()
