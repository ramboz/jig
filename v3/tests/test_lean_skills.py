"""160-02, criterion 8: the four skills stay short. What they say is for a reviewer to read; no test pins it."""
from __future__ import annotations

import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "lean" / "skills"
NAMES = ["build", "decide", "fix", "spec"]
EACH, TOGETHER = 60, 200


class LeanSkills(unittest.TestCase):
    def test_four_short_skills(self):
        lines = {p.parent.name: len(p.read_text(encoding="utf-8").splitlines()) for p in SKILLS.glob("*/SKILL.md")}
        self.assertEqual(sorted(lines), NAMES)
        self.assertEqual({name: n for name, n in lines.items() if n > EACH}, {})
        self.assertLessEqual(sum(lines.values()), TOGETHER, lines)


if __name__ == "__main__":
    unittest.main()
