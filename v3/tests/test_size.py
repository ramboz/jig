"""Size guard: v3 must stay inside ADR-0076's appetite. Reads sizes only."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
TOTAL_LIMIT = 3000  # ADR-0081 (2,200 by ADR-0078, 2,100 by ADR-0077, 2,000 by ADR-0076)
SKILL_LIMIT = 150


def count_lines(path: Path) -> int:
    with path.open("rb") as fh:
        return sum(1 for _ in fh)


def plugin_files(root: Path):
    return sorted(
        p for p in root.rglob("*")
        if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts
    )


def size_problems(root: Path, total_limit: int = TOTAL_LIMIT, skill_limit: int = SKILL_LIMIT):
    problems = []
    total = sum(count_lines(p) for p in plugin_files(root))
    if total > total_limit:
        problems.append(f"v3/plugin totals {total} lines, over the {total_limit}-line limit")
    for skill in sorted(root.glob("skills/*/SKILL.md")):
        n = count_lines(skill)
        if n > skill_limit:
            problems.append(f"{skill.relative_to(root)} is {n} lines, over the {skill_limit}-line limit")
    return problems


class SizeGuard(unittest.TestCase):
    def test_plugin_within_appetite(self):
        self.assertTrue(PLUGIN.is_dir(), f"{PLUGIN} is missing")
        self.assertEqual(size_problems(PLUGIN), [])

    def test_failure_names_total_and_skill(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "skills" / "big").mkdir(parents=True)
            (root / ".hidden").mkdir()
            (root / "skills" / "big" / "SKILL.md").write_text("x\n" * 11)
            (root / ".hidden" / "f.json").write_text("y\n" * 5)
            (root / "__pycache__").mkdir()
            (root / "__pycache__" / "c.pyc").write_text("z\n" * 100)
            msgs = size_problems(root, total_limit=15, skill_limit=10)
            self.assertEqual(len(msgs), 2)
            self.assertIn("totals 16 lines", msgs[0])
            self.assertIn("15-line limit", msgs[0])
            self.assertIn("skills/big/SKILL.md is 11 lines", msgs[1])
            self.assertIn("10-line limit", msgs[1])
            self.assertEqual(size_problems(root, total_limit=16, skill_limit=11), [])


if __name__ == "__main__":
    unittest.main()
