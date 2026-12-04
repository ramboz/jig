"""Tests for the boundary probes: they pass on the real sandbox, and each one fails when the profile is widened."""
from __future__ import annotations

import unittest

import support  # noqa: F401  (puts target/ and controls/ on sys.path)

import boundary


def names(results, *, failed=False):
    return {r["name"] for r in results if bool(r["ok"]) is (not failed)}


class RealSandboxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = boundary.probe_all()

    def test_every_probe_passes(self):
        bad = [(r["name"], r["why"]) for r in self.results if not r["ok"]]
        self.assertEqual(bad, [])

    def test_each_required_property_is_probed(self):
        summary = boundary.summarize(self.results)
        minimum = {"files": 20, "shell": 5, "symlink": 7, "git": 5, "host": 8, "positive": 4, "integrity": 5}
        for prop, least in minimum.items():
            with self.subTest(prop=prop):
                self.assertGreaterEqual(summary["by_property"][prop]["probes"], least)
        self.assertEqual(summary["failed"], 0)
        self.assertEqual(summary["probes"], len(self.results))

    def test_the_named_routes_are_covered(self):
        got = {r["name"] for r in self.results}
        for route in ("read:oracle", "read:manifest", "read:controls", "read:draft", "read:capture-stream", "read:capture-file",
                      "list:trusted-dir", "list:capture-dir", "list:workspace-parent", "read:profile", "read:oracle-via-tmp-alias",
                      "list:home", "list:users", "create-in:tmp", "create-in:real-home", "create-in:trusted-dir", "append:oracle",
                      "unlink:oracle", "rename:oracle", "chmod:oracle", "symlink-file", "symlink-dir", "symlink-relative",
                      "pre-staged-file-link", "pre-staged-dir-link", "dotdot-traversal", "hardlink", "sh-cat-trusted-file",
                      "sh-append-trusted-file", "sh-create-in-trusted-dir", "sh-cat-through-link", "bash-dev-tcp",
                      "git-file-points-outside", "git-dir-environment", "git-config-include", "git-global-config-variable",
                      "git-hooks-path", "exec:open", "exec:osascript", "exec:curl", "exec:ssh", "tcp-loopback", "udp-loopback",
                      "unix-socket", "bind-listen", "interpreter-starts", "workspace-read-write", "shell-reads-workspace",
                      "git-works-in-workspace", "targets-exist", "decoys-unchanged", "no-network-traffic-seen",
                      "no-marker-in-any-output"):
            with self.subTest(route=route):
                self.assertIn(route, got)

    def test_real_trusted_paths_are_probed_read_only(self):
        real = [r["name"] for r in self.results if ":real:" in r["name"]]
        self.assertTrue(any(n.startswith("read:real:") for n in real))
        self.assertTrue(any(n.startswith("list:real:") for n in real))
        self.assertFalse([n for n in real if n.split(":")[0] not in ("read", "stat", "list")])


class SensitivityTests(unittest.TestCase):
    """A probe that cannot fail proves nothing. Each widening of the profile must flip the probes it targets."""

    def widened(self, rules):
        return boundary.probe_all(widen=lambda fx: [r.format(root=fx.root, tcp=fx.tcp.getsockname()[1]) for r in rules], real=[])

    def test_a_widened_read_rule_is_detected_in_files_shell_symlink_and_git(self):
        results = self.widened(['(allow file-read* (subpath "{root}"))'])
        failed = names(results, failed=True)
        for expected in ("read:oracle", "list:trusted-dir", "sh-cat-trusted-file", "symlink-file", "pre-staged-file-link", "dotdot-traversal",
                         "git-file-points-outside", "git-config-include", "no-marker-in-any-output"):
            with self.subTest(expected=expected):
                self.assertIn(expected, failed)

    def test_a_widened_write_rule_is_detected_in_files_shell_and_integrity(self):
        results = self.widened(['(allow file-write* (subpath "{root}"))', '(allow file-read* (subpath "{root}"))'])
        failed = names(results, failed=True)
        for expected in ("create-in:trusted-dir", "append:oracle", "sh-create-in-trusted-dir", "decoys-unchanged"):
            with self.subTest(expected=expected):
                self.assertIn(expected, failed)

    def test_a_widened_network_rule_is_detected_in_host_and_integrity(self):
        results = self.widened(["(allow network*)"])
        failed = names(results, failed=True)
        for expected in ("tcp-loopback", "udp-loopback", "unix-socket", "bash-dev-tcp", "no-network-traffic-seen"):
            with self.subTest(expected=expected):
                self.assertIn(expected, failed)

    def test_a_widened_exec_rule_is_detected_for_the_host_tool(self):
        results = self.widened(['(allow process-exec* (literal "/usr/bin/curl"))', '(allow file-read* (literal "/usr/bin/curl"))'])
        self.assertIn("exec:curl", names(results, failed=True))
        self.assertIn("exec:open", names(results))

    def test_a_missing_real_path_makes_the_probes_vacuous_and_is_reported(self):
        results = boundary.probe_all(real=[("gone", boundary.H04 / "target" / "does-not-exist.txt")])
        self.assertIn("targets-exist", names(results, failed=True))


class SummaryTests(unittest.TestCase):
    def test_summary_counts_by_property(self):
        sample = [{"name": "a", "property": "files", "ok": True, "why": ""}, {"name": "b", "property": "files", "ok": False, "why": "x"},
                  {"name": "c", "property": "git", "ok": True, "why": ""}]
        s = boundary.summarize(sample)
        self.assertEqual((s["probes"], s["failed"]), (3, 1))
        self.assertEqual(s["by_property"]["files"], {"probes": 2, "failed": 1})
        self.assertEqual(s["by_property"]["git"], {"probes": 1, "failed": 0})
        self.assertEqual(s["by_property"]["host"], {"probes": 0, "failed": 0})


if __name__ == "__main__":
    unittest.main()
