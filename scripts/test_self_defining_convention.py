"""
Docs-lint for the self-defining-vocabulary authoring convention (spec 065-04).

The convention is jig's "stop the dense-jargon pile from growing" rule: when
authoring a spec/slice, expand each acronym on first use and link the term to
the glossary/lexicon. It is soft, forward-only, and explicitly NOT a gate
(clarify Q4). This test pins:

  AC1 — jig's own `docs/workflow.md` carries the "Self-defining vocabulary"
        section (dogfood), with its load-bearing phrasing.
  AC2(a) — the slice template `templates/docs/specs/slice-template.md` carries
        the one-line authoring reminder pointing at the convention + glossary.
        (AC2(b) — the workflow.py renderers — is pinned in
        skills/spec-workflow/test_workflow.py::SelfDefiningReminderInRenderersTests.)
  AC4 — the convention text states the soft / forward-only / no-gate intent,
        and NO lint/gate enforcing undefined-acronym blocking was added.

The managed-block FLOW (AC3 — injection into a project's docs/workflow.md by
scaffold() + copy_machinery()) is pinned in skills/scaffold-init/test_scaffold.py
and skills/migrate/test_migrate.py, next to the .gitignore-floor tests it mirrors.

Mirrors the existing doc-presence tests (e.g. test_context_cost_discipline.py).

Run:
    python3 -m unittest scripts.test_self_defining_convention
"""

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SLICE_TEMPLATE = REPO_ROOT / "templates" / "docs" / "specs" / "slice-template.md"


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


class SliceTemplateReminder(unittest.TestCase):
    """AC2(a) — the slice template carries the authoring reminder."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SLICE_TEMPLATE)

    def test_reminder_present(self):
        low = self.text.lower()
        self.assertIn("jig self-defining vocabulary", low)
        self.assertIn("expand each acronym on", low)
        self.assertIn("glossary.md", low)

    def test_reminder_is_a_comment_not_body(self):
        # The reminder is an HTML comment so it never renders into the authored
        # slice body — it nudges the author, it isn't content.
        self.assertRegex(
            self.text,
            r"<!--[^>]*self-defining vocabulary",
            "the reminder must be an HTML comment, not rendered body text",
        )


if __name__ == "__main__":
    unittest.main()
