"""Slice 133-10: the adopt skill, and a corpus laid out the way it describes lints clean."""
import unittest
from pathlib import Path

from support import V3, Repo, jig

SKILL = V3 / "plugin" / "skills" / "adopt" / "SKILL.md"
ACS = "\n## Acceptance Criteria\n\n1. It works.\n"


class Adopt(Repo):
    def test_adopted_corpus_lints_clean(self):
        self.g("checkout", "-q", "main")
        self.g("rm", "-q", "docs/specs/x.md")
        d = "docs/specs/001-demo"
        self.write(f"{d}/spec.md", "---\nstatus: ready\n---\n# demo\n")
        self.write(f"{d}/slice-01-a.md", "---\nstatus: draft\n---\n## Slice 1" + ACS)  # was DEFERRED
        self.write(f"{d}/reviews/slice-01-compliance.md", "# verdict: pass\n")  # no frontmatter
        self.write("docs/specs/002-old/spec.md", "---\nstatus: done\n---\n# old\n")
        self.write("docs/specs/002-old/slice-01-old.md", "---\nstatus: done\n---\n## Slice 1" + ACS)
        r = self.jig("lint", "docs/specs")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_lint_from_inside_a_spec_folder_still_sees_slices(self):
        d = "docs/specs/001-demo"
        self.write(f"{d}/spec.md", "---\nstatus: ready\n---\n")
        self.write(f"{d}/slice-01-a.md", "---\nstatus: DEFERRED\n---\n" + ACS)
        r = jig(Path(self.dir, d), "lint", ".")
        self.assertIn("LINT_STATUS", r.stdout + r.stderr)

    def test_misnamed_slice_does_not_hide_a_missing_slice(self):
        self.write("docs/specs/001-demo/spec.md", "---\nstatus: ready\n---\n")
        self.write("docs/specs/001-demo/slice-a.md", "---\nstatus: ready\n---\n" + ACS)
        r = self.jig("lint", "docs/specs")
        self.assertIn("LINT_NO_SLICES", r.stdout + r.stderr)

    def test_unmapped_corpus_is_still_flagged(self):
        self.write("docs/specs/001-demo/spec.md", "---\nstatus: ready\n---\n")
        self.write("docs/specs/001-demo/slice-01-a.md", "---\nstatus: DEFERRED\n---\n" + ACS)
        r = self.jig("lint", "docs/specs/001-demo")
        self.assertEqual(r.returncode, 1)
        self.assertIn("LINT_STATUS", r.stdout + r.stderr)

    def test_skill_is_shipped_and_indexed(self):
        text = SKILL.read_text()
        self.assertLessEqual(len(text.splitlines()), 150)
        self.assertIn("name: adopt", text.split("---")[1])
        self.assertIn("description:", text.split("---")[1])
        self.assertIn("`adopt` skill", (V3 / "plugin" / "index.md").read_text())
        for needle in ("jig-check.yml", "CODEOWNERS", "up to date", "override"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
