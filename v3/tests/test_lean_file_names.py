"""Spec 162-01: the list of decisions says what the files are called. Each test names the criterion it covers."""
import shutil
import unittest
from pathlib import Path

from test_lean_context import LIMIT, LeanRepo


class FileNames(LeanRepo):
    def decisions(self, *names, status="accepted", folder="docs"):
        for name in names:
            self.write(f"{folder}/decisions/{name}", f"---\nstatus: {status}\n---\n\n# Totals\n")

    def line(self, cwd=None):
        found, = [ln for ln in self.lines(cwd) if ln.startswith("The files are in ")]
        return found

    def test_ac1_the_newest_is_the_example_as_the_file_has_it(self):
        for names, example in ((("adr-0002-a.md", "adr-0014-b.md"), "adr-0014-*.md"), (("ADR-0014_x-y.md",), "ADR-0014_*.md"), (("7.x.md",), "7.*.md"),
                               (("0007.md",), "0007.md"), (("adr-0007.md",), "adr-0007.md")):
            with self.subTest(names=names):
                self.decisions(*names)
                self.assertEqual(self.line(), f"The files are in `docs/decisions/`, named like `{example}`.")
                self.assertTrue(list(Path(self.dir, "docs/decisions").glob(example)))
                shutil.rmtree(Path(self.dir, "docs"))

    def test_ac2_one_example_of_each_form(self):
        self.decisions("0003-a.md", "0007-b.md", "adr-0014-c.md", "adr-15-d.md")
        self.assertEqual(self.line(), "The files are in `docs/decisions/`, named like `0007-*.md` and `adr-15-*.md`.")
        self.decisions("0009_e.md")
        self.assertEqual(self.line(), "The files are in `docs/decisions/`, named like `0007-*.md`, `0009_*.md` and `adr-15-*.md`.")

    def test_ac2_the_same_number_goes_by_letters(self):
        self.decisions("adr-0003-a.md", "0003-b.md")
        self.assertEqual(self.line(), "The files are in `docs/decisions/`, named like `0003-*.md` and `adr-0003-*.md`.")

    def test_ac3_only_those_in_force(self):
        self.decisions("0009-a.md", status="superseded")
        self.decisions("0010_b.md", status="proposed")
        self.decisions("0011-c.md", status="acepted")
        self.assertEqual(self.line(), "The files are in `docs/decisions/`.")
        self.decisions("use-utc.md")
        self.assertEqual(self.line(), "The files are in `docs/decisions/`.")
        self.decisions("adr-0002-d.md")
        self.assertEqual(self.line(), "The files are in `docs/decisions/`, named like `adr-0002-*.md`.")

    def test_ac3_and_5_those_left_out_for_length_count(self):
        self.decisions("0001_a.md")
        for i in range(2, 301):
            self.adr(f"{i:04}", title="t" * 60)
        text = self.text()
        self.assertNotIn("\n0001 ", text)
        self.assertIn("named like `0001_*.md` and `adr-0300-*.md`.\n", text)
        self.assertLessEqual(len(text), LIMIT)

    def test_ac4_only_the_projects_in_view(self):
        self.write(".jig/projects", "one tracks/one\ntwo tracks/two\n")
        self.decisions("adr-0003-a.md", folder="tracks/one")
        self.decisions("0014-b.md", folder="tracks/two")
        self.assertEqual(self.line(), "The files are in `tracks/one/decisions/`, `tracks/two/decisions/`, named like `adr-0003-*.md` and `0014-*.md`.")
        self.assertEqual(self.line(Path(self.dir, "tracks/one")), "The files are in `tracks/one/decisions/`, named like `adr-0003-*.md`.")


if __name__ == "__main__":
    unittest.main()
