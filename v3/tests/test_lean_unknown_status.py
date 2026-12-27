"""Slice 161-02: slices with a status that jig doesn't know are named. Each test names the criterion it covers."""
import json
import sys
import unittest
from pathlib import Path

from support import run
from test_lean_context import LEAN, LIMIT, LeanRepo

LONG = "y" * 41


def line(count, named):
    what = "1 slice has" if count == 1 else f"{count} slices have"
    return f"{what} a status that jig doesn't know: {named}. `jig lint` says more."


class UnknownStatus(LeanRepo):
    def spec(self, folder="docs", name="001-x"):
        self.write(f"{folder}/specs/{name}/spec.md", "---\nstatus: ready\n---\n\n# Spec\n")

    def status(self, *args, cwd=None):
        r = run([sys.executable, str(LEAN / "bin" / "jig"), "status", *args], str(cwd or self.dir))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return r.stdout.splitlines()

    def test_ac1_last_below_the_ready_ones_in_number_order(self):
        self.slice("002-01", "IN_PROGRESS")
        self.slice("001-01", "Blocked")
        path = self.slice("003-01")
        self.assertEqual(self.lines()[-2:], [f"003-01 Totals ({path})", line(2, "001-01 blocked, 002-01 in_progress")])

    def test_ac1_none_stays_and_it_follows_the_line_about_more(self):
        self.slice("002-01", "deferred")
        self.assertEqual(self.lines()[-2:], ["None.", line(1, "002-01 deferred")])
        for part in range(1, 13):
            self.slice(f"001-{part:02}")
        for number in range(1, 201):
            self.adr(f"{number:04}", title="t" * 60)
        self.assertEqual(self.lines()[-2:], ["2 more are ready: `jig status` lists them.", line(1, "002-01 deferred")])

    def test_ac2_no_readable_status(self):
        self.spec()
        self.write("docs/specs/001-x/slice-01-x.md", "---\nrepos: a\n---\n# No line\n")
        self.write("docs/specs/001-x/slice-02-x.md", "---\nstatus:\n---\n# Nothing behind it\n")
        self.write("docs/specs/001-x/slice-03-x.md", "# No block\n")
        self.write("docs/specs/001-x/slice-04-x.md", "---\nstatus: ready\n# Never closed\n")
        want = line(4, ", ".join(f"001-0{n} (none)" for n in range(1, 5)))
        self.assertEqual((self.lines()[-1], self.status()[-1]), (want, want))

    def test_ac3_known_ones_in_any_case(self):
        self.spec()
        for part, status in enumerate(("DRAFT", "Ready", "DONE"), 1):
            self.slice(f"001-0{part}", status)
        self.assertNotIn("doesn't know", "\n".join([self.text(), *self.status(), *self.status("--all")]))

    def test_ac4_ten_are_named(self):
        self.spec()
        named = ", ".join(f"001-{part:02} deferred" for part in range(1, 11))
        for count, more in ((10, ""), (11, ", and 1 more"), (15, ", and 5 more")):
            for part in range(1, count + 1):
                self.slice(f"001-{part:02}", "deferred")
            want = line(count, named + more)
            self.assertEqual((self.lines()[-1], self.status()[-1]), (want, want))

    def test_ac4_a_long_status_is_cut(self):
        self.spec()
        for status, shown in (("y" * 40, "y" * 40), (LONG, "y" * 40 + "…")):
            self.slice("001-01", status)
            want = line(1, f"001-01 {shown}")
            self.assertEqual((self.lines()[-1], self.status()[-1]), (want, want))

    def test_ac4_older_decisions_make_room(self):
        for part in range(1, 16):
            self.slice(f"001-{part:02}", LONG)
        for number in range(1, 201):
            self.adr(f"{number:04}", title="t" * 60)
        text = self.text()
        self.assertLessEqual(len(text), LIMIT)
        self.assertIn("older decisions are left out here", text)
        self.assertTrue(text.endswith(", and 5 more. `jig lint` says more."))

    def test_ac5_status_ends_with_it_and_json_stays(self):
        self.spec()
        self.slice("001-01", "IN_PROGRESS")
        self.slice("001-02", "done")
        want = line(1, "001-01 in_progress")
        self.assertEqual(self.status()[-2:], ["1 done slice hidden; jig status --all", want])
        self.assertEqual(self.status("--all")[-2:], ["  001-02  done", want])
        data = json.loads("\n".join(self.status("--json")))
        self.assertEqual(sorted(data), ["specs", "version"])

    def test_ac6_projects_and_those_in_view(self):
        self.write(".jig/projects", "one tracks/one\ntwo tracks/two\n")
        for folder, status in (("tracks/one", "in_progress"), ("tracks/two", "deferred")):
            self.spec(folder, "007-x")
            self.slice("007-02", status, folder=folder)
        want = line(2, "one/007-02 in_progress, two/007-02 deferred")
        self.assertEqual((self.lines()[-1], self.status()[-1]), (want, want))
        inside = Path(self.dir, "tracks", "one")
        want = line(1, "one/007-02 in_progress")
        self.assertEqual((self.lines(cwd=inside)[-1], self.status(cwd=inside)[-1]), (want, want))

    def test_ac7_a_name_without_an_id(self):
        self.spec()
        self.write("docs/specs/001-x/slice-final.md", "# The last one\n")
        want = line(1, "slice-final.md (none)")
        self.assertEqual((self.lines()[-1], self.status()[-1]), (want, want))


if __name__ == "__main__":
    unittest.main()
