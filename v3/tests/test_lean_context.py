"""Spec 160-01: the session-start text of jig-lean. Each class or test names the criterion it covers."""
import json
import re
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

from support import V3, Repo, run

LEAN = V3 / "lean"
LIMIT = 9000


def start(cwd, plugin=LEAN, stdin=None, source="startup"):
    text = json.dumps({"cwd": str(cwd), "source": source, "hook_event_name": "SessionStart"}) if stdin is None else stdin
    return run([sys.executable, str(plugin / "hooks" / "session_start.py")], str(cwd), stdin=text)


class LeanRepo(Repo):
    def setUp(self):
        super().setUp()
        self.g("rm", "-rq", "docs/specs")

    def adr(self, number, status="accepted", title="The log is append-only", folder="docs", slug="x"):
        head = f"---\nstatus: {status}\n---\n\n" if status else ""
        self.write(f"{folder}/decisions/adr-{number}-{slug}.md", f"{head}# ADR-{number}: {title}\n")

    def slice(self, sid, status="ready", title="Totals", folder="docs", slug="x"):
        spec, _, part = sid.partition("-")
        rel = f"{folder}/specs/{spec}-{slug}/slice-{part}-{slug}.md"
        self.write(rel, f"---\nstatus: {status}\n---\n\n# {sid}: {title}\n")
        return rel

    def text(self, cwd=None, **kw):
        r = start(cwd or self.dir, **kw)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout else ""

    def lines(self, cwd=None, **kw):
        return self.text(cwd, **kw).splitlines()


class Decisions(LeanRepo):
    def test_ac1_rules_then_one_line_for_each_accepted_decision_and_the_folder_once(self):
        self.adr("0014", "Accepted")
        self.adr("0015", "ACCEPTED", "Amounts are in cents")
        text = self.text()
        self.assertTrue(text.startswith((LEAN / "RULES.md").read_text().strip()))
        self.assertIn("\n0014 The log is append-only\n0015 Amounts are in cents\n", text)
        listed = text.partition("## Decisions in force")[2].partition("\n## ")[0]
        self.assertEqual(listed.count("docs/decisions/"), 1)

    def test_ac1_either_folder_is_enough(self):
        self.slice("001-01")
        self.assertIn("# How work is done here", self.text())
        shutil.rmtree(Path(self.dir, "docs"))
        self.adr("0001")
        self.assertIn("# How work is done here", self.text())

    def test_ac1_title_forms(self):
        for n, head in enumerate(("ADR-0001: Use X", "ADR-0002 — Use X", "0003. Use X", "ADR 4 - Use X", "Use X", "6 retries at most"), 1):
            self.write(f"docs/decisions/adr-{n:04}-x.md", f"---\nstatus: accepted\n# a comment\n---\n# {head}\n")
        self.write("docs/decisions/0007-no-title.md", "---\nstatus: accepted\n---\ntext\n")
        self.write("docs/decisions/use-utc.md", "---\nstatus: accepted\n---\n# Use UTC\n")
        self.write("docs/decisions/README.md", "# Decisions\n")
        got = [ln for ln in self.lines() if re.match(r"\d{4} |use-utc|README", ln)]
        self.assertEqual(got, [f"000{n} Use X" for n in range(1, 6)] + ["0006 6 retries at most", "0007 no title", "use-utc Use UTC"])

    def test_ac2_other_statuses_are_not_listed_and_proposed_ones_share_a_line(self):
        self.adr("0001", "Proposed")
        self.adr("0002", "proposed")
        self.adr("0003", "superseded", "Old way")
        self.adr("0004", "rejected", "Bad way")
        text = self.text()
        self.assertIn("\n2 proposed, not in force: 0001, 0002\n", text)
        for gone in ("append-only", "Old way", "Bad way", "0003", "0004", "not readable"):
            self.assertNotIn(gone, text)

    def test_ac3_a_status_that_cannot_be_read_is_named(self):
        self.adr("0003", None)
        self.adr("0005", "accepted")
        self.adr("0007", "acepted")
        self.write("docs/decisions/adr-0008-x.md", "---\nstatus:\n---\n# ADR-0008: Empty\n")
        self.write("docs/decisions/adr-0009-x.md", "---\nstatus: accepted\n# ADR-0009: Never closed\n")
        self.assertIn("status not readable: 0003, 0007, 0008, 0009", self.lines())

    def test_ac1_other_common_file_names(self):
        for name in ("ADR-0001-use-postgres", "0002_use_utc", "adr-0003", "Adr_0004 cents"):
            self.write(f"docs/decisions/{name}.md", f"# {name}\n\n## Status\n\nAccepted\n")
        self.write("docs/decisions/ADR-0005-empty.md", "---\nstatus:\n---\n\n# Empty\n")
        text = self.text()
        for number in ("0001", "0002", "0003", "0004"):
            self.assertRegex(text, rf"(?m)^{number} \S")
        self.assertIn("status not readable: 0005", text)

    def test_ac1_accepted_is_in_force_though_its_text_speaks_of_superseding(self):
        for number, words in (("0001", "Accepted. The rounding rule is superseded by ADR-0009."),
                              ("0002", "Accepted (2026-01-02)\n\n**Superseded by** ADR-0010"), ("0003", "Superseded by ADR-0009.")):
            self.write(f"docs/decisions/adr-{number}-x.md", f"# ADR-{number}: Rounding {number}\n\n## Status\n\n{words}\n")
        text = self.text()
        self.assertIn("\n0001 Rounding 0001\n", text)
        self.assertNotIn("Rounding 0002", text)
        self.assertNotIn("Rounding 0003", text)

    def test_a_byte_order_mark_hides_no_slice(self):
        rel = self.slice("001-01")
        Path(self.dir, rel).write_text("\ufeff" + Path(self.dir, rel).read_text(), encoding="utf-8")
        self.assertIn("001-01 Totals", self.text())

    def test_ac3_an_older_file_has_its_status_in_the_text(self):
        self.write("docs/decisions/adr-0001-x.md", "# ADR-0001: One\n\n## Status\n\nAccepted (2026-05-12)\n\n## Context\n\nSuperseded by nothing.\n")
        self.write("docs/decisions/adr-0002-x.md", "# ADR-0002: Two\n\n## Status\n\nAccepted (2026-05-12)\nSuperseded by [ADR-0001](x.md)\n")
        self.write("docs/decisions/adr-0003-x.md", "# ADR-0003: Three\n\n- **Status:** Accepted (2026-07-13)\n\nThe old way is superseded by this.\n")
        self.write("docs/decisions/adr-0004-x.md", "---\nstatus: superseded\n---\n# ADR-0004: Four\n\n## Status\n\nAccepted\n")
        lines = self.lines()
        self.assertIn("0001 One", lines)
        self.assertIn("0003 Three", lines)
        self.assertNotRegex("\n".join(lines), "0002|0004|not readable")


class Slices(LeanRepo):
    def test_ac4_only_ready_slices_with_id_title_and_path(self):
        path = self.slice("003-01")
        self.slice("003-02", "draft", "Later")
        self.slice("003-03", "done", "Finished")
        text = self.text()
        self.assertIn(f"\n003-01 Totals ({path})", text)
        self.assertNotRegex(text, "Later|Finished|003-02|003-03")

    def test_ac4_title_forms(self):
        for n, head in enumerate(("# 003-01: Totals", "# Slice 003-02 — Totals", "## Slice 003-03 — Totals", "# Totals"), 1):
            self.write(f"docs/specs/003-x/slice-0{n}-x.md", f"---\nstatus: ready\n---\n\n{head}\n\n## Goal\n")
        self.write("docs/specs/003-x/slice-05-its-name.md", "---\nstatus: ready\n---\n\n## Goal\n")
        got = [ln.partition(" (")[0] for ln in self.lines() if ln.startswith("003-")]
        self.assertEqual(got, [f"003-0{n} Totals" for n in range(1, 5)] + ["003-05 its name"])

    def test_ac5_the_slice_of_the_branch_comes_first_whatever_its_status(self):
        self.slice("003-01", title="Exports")
        self.adr("0014")
        for status in ("draft", "ready", "done"):
            path = self.slice("003-02", status)
            for branch in ("hopper/003-02", "build/003-02", "003-02"):
                with self.subTest(status=status, branch=branch):
                    self.g("checkout", "-qB", branch)
                    text = self.text()
                    self.assertIn(f"\n## Current slice\n\n003-02 Totals ({path}), status: {status}\n", text)
                    self.assertLess(text.index("003-02"), text.index("0014 The log"))
                    self.assertLess(text.index("003-02"), text.index("003-01"))

    def test_ac5_no_such_line_on_main_or_for_a_name_without_a_slice(self):
        self.slice("003-01")
        for branch in ("main", "hopper/999-01", "hopper/003-01-totals", "hopper/1003-01"):
            with self.subTest(branch=branch):
                self.g("checkout", "-qB", branch)
                self.assertNotIn("Current slice", self.text())
        self.g("checkout", "-q", "--detach")
        self.assertNotIn("urrent", self.text())

    def test_ac5_says_so_when_git_cannot_tell_the_branch(self):
        self.slice("003-01")
        Path(self.dir, ".git", "HEAD").write_text("broken\n")
        self.assertIn("The branch could not be read, so the current slice is not known.", self.lines())

    def test_ac6_the_same_after_startup_resume_clear_and_compact(self):
        self.adr("0014")
        self.slice("003-01")
        self.g("checkout", "-qb", "hopper/003-01")
        texts = {self.text(source=s) for s in ("startup", "resume", "clear", "compact")}
        self.assertEqual(len(texts), 1)
        self.assertIn("0014", texts.pop())
        (entry,) = json.loads((LEAN / "hooks" / "hooks.json").read_text())["hooks"]["SessionStart"]
        self.assertNotIn("matcher", entry)  # one would leave some of them out


class Limit(LeanRepo):
    """AC 7."""

    def fill(self, slices, decisions, size):
        """A project whose whole text is `size` characters, made exact with the title of the newest decision."""
        for i in range(1, slices + 1):
            self.slice(f"003-{i:02}")
        for i in range(1, decisions + 1):
            self.adr(f"{i:04}", title="t" * 45)  # room for a long path to the plugin and a long version
        self.g("checkout", "-qB", "hopper/003-02")
        self.pad(decisions, 1)
        self.pad(decisions, 1 + size - len(self.text()))

    def pad(self, number, length):
        self.assertGreater(length, 0)
        self.adr(f"{number:04}", title="t" * length)

    def shown(self, text):
        return re.findall(r"^(\d{4}) t+$", text, re.M), re.findall(r"^(003-\d\d) Totals \([^)]*\)$", text, re.M)

    def test_ac7_at_9000_it_is_complete(self):
        self.fill(12, 100, LIMIT)
        text = self.text()
        self.assertEqual(len(text), LIMIT)
        decisions, ready = self.shown(text)
        self.assertEqual((len(decisions), len(ready)), (100, 12))

    def test_ac7_at_9001_only_the_first_ten_ready_slices(self):
        self.fill(12, 100, LIMIT)
        self.adr("0100", title="t" * (self.newest() + 1))
        text = self.text()
        self.assertLess(len(text), LIMIT)
        decisions, ready = self.shown(text)
        self.assertEqual((len(decisions), ready), (100, [f"003-{i:02}" for i in range(1, 11)]))
        self.assertIn("2 more are ready: `jig status` lists them.", text)
        self.assertNotIn("older decisions", text)

    def newest(self):
        return len(re.search(r"^0100 (t+)$", self.text(), re.M).group(1))

    def test_ac7_then_the_oldest_decisions_and_a_line_says_how_many_and_where(self):
        for slices, in_list in ((3, 3), (15, 10)):
            with self.subTest(slices=slices):
                shutil.rmtree(Path(self.dir, "docs"), ignore_errors=True)
                for i in range(1, slices + 1):
                    self.slice(f"003-{i:02}")
                for i in range(1, 301):
                    self.adr(f"{i:04}", title="t" * 60)
                self.g("checkout", "-qB", "hopper/003-02")
                text = self.text()
                self.assertLessEqual(len(text), LIMIT)
                self.assertGreater(len(text), LIMIT - 66)  # no more left out than needed: one more line would not fit
                decisions, ready = self.shown(text)
                self.assertEqual(len(ready), in_list)
                left = 300 - len(decisions)
                self.assertEqual(decisions, [f"{i:04}" for i in range(left + 1, 301)])
                self.assertIn(f"\n{left} older decisions are left out here: read them in `docs/decisions/`.\n", text)
                self.assertTrue(text.startswith((LEAN / "RULES.md").read_text().strip()))
                self.assertIn("## Current slice\n\n003-02 Totals", text)

    def test_ac7_holds_whatever_else_is_long(self):
        self.slice("003-02")
        for i in range(1, 1601):
            self.adr(f"{i:04}", "proposed")
        self.g("checkout", "-qB", "hopper/003-02")
        text = self.text()
        self.assertLessEqual(len(text), LIMIT)
        self.assertIn("## Current slice\n\n003-02 Totals", text)
        self.assertIn("\n1600 proposed, not in force: 0001, 0002", text)
        self.assertTrue(text.endswith("[cut here: too long]"))

    def test_ac8_300_decisions_and_300_slices_in_under_2_seconds(self):
        for i in range(1, 301):
            self.adr(f"{i:04}", title="t" * 60)
            self.slice(f"{i:03}-01")
        self.g("checkout", "-qb", "hopper/300-01")
        began = time.monotonic()
        text = self.text()
        self.assertLess(time.monotonic() - began, 2)
        self.assertIn("## Current slice\n\n300-01", text)


class NothingToSay(LeanRepo):
    def test_ac9_silent_with_neither_folder_and_outside_a_repo(self):
        self.write("docs/readme.md", "x\n")
        with tempfile.TemporaryDirectory() as outside:
            Path(outside, "docs", "decisions").mkdir(parents=True)
            for cwd in (self.dir, outside):
                r = start(cwd)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_ac9_input_it_cannot_read_gives_one_line_and_exit_0(self):
        self.adr("0014")
        for bad in ("", "not json", "[]", '{"cwd": 7}', json.dumps({"cwd": self.dir + "/gone"})):
            with self.subTest(stdin=bad):
                text = self.text(stdin=bad)
                self.assertRegex(text, r"^jig-lean: the decisions could not be loaded: [^\n]+$")

    def test_ac9_a_folder_it_cannot_read_gives_the_line_too(self):
        self.write(".jig/projects/x", "a folder where the list should be\n")
        self.adr("0014")
        self.assertRegex(self.text(), r"^jig-lean: the decisions could not be loaded: [^\n]+$")

    def test_text_that_is_not_utf8_does_not_hide_the_rest(self):
        self.adr("0014")
        Path(self.dir, "docs/decisions/adr-0015-x.md").write_bytes(b"\xef\xbb\xbf---\r\nstatus: accepted\r\n---\r\n# ADR-0015: caf\xe9\r\n")
        self.assertIn("\n0014 The log is append-only\n0015 caf", self.text())


class Projects(LeanRepo):
    """AC 10."""

    def setUp(self):
        super().setUp()
        self.write(".jig/projects", "# name folder\none tracks/one\ntwo tracks/two\n")
        for name in ("one", "two"):
            self.adr("0001", title=f"Rule of {name}", folder=f"tracks/{name}")
            self.slice("007-02", title=f"Work of {name}", folder=f"tracks/{name}")
        self.adr("0009", title="Not of a project")

    def test_ac10_the_project_around_the_folder_with_its_ids(self):
        self.write("tracks/one/src/a.py", "")
        for folder in ("tracks/one", "tracks/one/src", "tracks/one/specs"):
            text = self.text(f"{self.dir}/{folder}")
            self.assertIn("\n0001 Rule of one\n", text)
            self.assertIn("\none/007-02 Work of one (tracks/one/specs/007-x/slice-02-x.md)", text)
            self.assertIn("`tracks/one/decisions/`", text)
            self.assertNotRegex(text, "of two|Not of a project")

    def test_ac10_all_of_them_from_the_top(self):
        text = self.text()
        self.assertIn("\none/0001 Rule of one\ntwo/0001 Rule of two\n", text)
        self.assertIn("\none/007-02 Work of one (", text)
        self.assertIn("\ntwo/007-02 Work of two (", text)

    def test_ac10_the_branch_names_a_slice_of_a_project(self):
        self.g("checkout", "-qb", "hopper/two/007-02")
        for folder in ("", "/tracks/one"):  # its own name says which, wherever the session runs
            self.assertRegex(self.text(self.dir + folder), r"## Current slice\n\ntwo/007-02 Work of two \([^\n]*\n\n")
        self.g("checkout", "-qb", "hopper/007-02")
        self.assertRegex(self.text(self.dir + "/tracks/one"), r"## Current slice\n\none/007-02 Work of one \([^\n]*\n\n")
        self.g("checkout", "-qb", "hopper/one/007-09")
        self.assertNotIn("Current slice", self.text())

    def test_ac10_one_project_keeps_bare_ids(self):
        self.write(".jig/projects", "one tracks/one\n")
        self.assertIn("\n007-02 Work of one (", self.text())

    def test_ac10_a_list_with_mistakes_says_so(self):
        self.write(".jig/projects", "one tracks/one\ntwo\n")
        text = self.text()
        self.assertIn("0001 Rule of one", text)
        self.assertIn("The list has mistakes: line 2 is not `<name> <folder>`.", text)


if __name__ == "__main__":
    unittest.main()
