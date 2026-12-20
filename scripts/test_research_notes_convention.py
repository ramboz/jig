"""
The research-note template stays jig-internal (spec 108-01 AC#1, ADR-0054):
no research-note template leaks into the scaffold source under `templates/`.

Slice 137-02 retired the rest of this file, which checked jig's own
`docs/research/`, `docs/conventions.md` and `docs/refinement-todo.md`: those
are v2 docs checks, not product checks.

Run:
    python3 scripts/test_research_notes_convention.py
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class NoTemplateLeakIntoScaffoldSource(unittest.TestCase):
    """AC#1: the template is jig-internal, not shipped to adopters."""

    def test_no_research_dir_under_templates(self) -> None:
        self.assertFalse(
            (ROOT / "templates" / "docs" / "research").exists(),
            "no research-note template may leak into templates/ "
            "(scaffold source) — AC#1 non-goal",
        )

    def test_no_research_note_template_leaks_anywhere_under_templates(
        self,
    ) -> None:
        # Robust against the leak landing at any path (e.g. templates/TEMPLATE.md
        # or templates/research/): flag any file whose NAME or CONTENT signature
        # marks it a research-note template, not just the one hard-coded dir.
        templates = ROOT / "templates"
        offenders = []
        for path in templates.rglob("*"):
            if not path.is_file():
                continue
            if "research" in path.name.lower():
                offenders.append(path)
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            # The research-note template's unmistakable content signature.
            if "Promoted to:" in text and "open investigation" in text.lower():
                offenders.append(path)
        self.assertEqual(
            [str(p.relative_to(ROOT)) for p in offenders], [],
            "no research-note template may leak into templates/ "
            "(scaffold source) — AC#1 non-goal",
        )


if __name__ == "__main__":
    unittest.main()
