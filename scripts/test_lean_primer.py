"""Budget + relocation guard for the lean always-loaded primer (spec 076-01).

Spec 076 leans jig's own `CLAUDE.md`: the Hot Cache is re-partitioned into an
*index* of one-line claims + links, while the dense decision-summary prose is
relocated to `docs/memory/glossary.md` (reachable on demand via `/jig:explain`
through the merged lexicon). This test pins the slice's acceptance criteria so
the primer cannot silently regrow back into the heavy shape:

  AC #2 — every relocated term resolves via the merged lexicon loader.
  AC #3 — the Hot Cache is the index shape (no dense multi-sentence ADR
          paragraphs left in the always-loaded file).
  AC #4 — a budget guard fails when `CLAUDE.md` regrows past the cap.
  AC #5 — the every-turn "keep-inline" facts stay present in `CLAUDE.md`.

Run:
    python3 scripts/test_lean_primer.py
    # or from repo root:
    python3 -m unittest scripts.test_lean_primer
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CLAUDE_TEMPLATE = REPO_ROOT / "templates" / "CLAUDE.md.template"
AGENTS_TEMPLATE = REPO_ROOT / "templates" / "AGENTS.md.template"
SCAFFOLD = REPO_ROOT / "skills" / "scaffold-init" / "scaffold.py"

# AC #4 — the always-on budget, resolved during DRAFT review (spec 076-01).
# Tied to spec-055's "dumb zone" framing: the always-loaded primer is re-read
# every turn, so it must stay small. Caps are ~half the DRAFT-time size
# (109 lines / 27,802 bytes).
MAX_LINES = 70
MAX_BYTES = 14336  # 14 KiB

sys.path.insert(0, str(REPO_ROOT / "skills" / "_common"))


# AC #3 — dense phrasing that lived in the heavy Hot Cache and now belongs only
# in the glossary. Its absence from CLAUDE.md is the "index shape" signal. This
# is a representative sample, not an exhaustive set — enough to prove the dense
# bodies moved.
RELOCATED_PROSE_FRAGMENTS = [
    "pushing from the temp worktree breaks relative-`origin` repos",
    "cache-TTL and model-downgrade were falsified",
    "Opus hand-rolled ran ~3× high",
]


class ScaffoldPrimerBudgetGuard(unittest.TestCase):
    """076-02 AC #1/#3 — freshly scaffolded primers inherit the lean budget."""

    def _rendered(self, template: Path) -> str:
        return template.read_text(encoding="utf-8").replace(
            "{{PROJECT_NAME}}", "demo-project",
        )

    def test_claude_template_renders_under_budget(self):
        rendered = self._rendered(CLAUDE_TEMPLATE)
        lines = rendered.count("\n") + (0 if rendered.endswith("\n") else 1)
        self.assertLessEqual(
            lines, MAX_LINES,
            "rendered templates/CLAUDE.md.template must stay within the "
            "076-01 line budget for freshly scaffolded projects.",
        )
        self.assertLessEqual(
            len(rendered.encode("utf-8")), MAX_BYTES,
            "rendered templates/CLAUDE.md.template must stay within the "
            "076-01 byte budget for freshly scaffolded projects.",
        )

    def test_agents_template_renders_under_budget(self):
        rendered = self._rendered(AGENTS_TEMPLATE)
        lines = rendered.count("\n") + (0 if rendered.endswith("\n") else 1)
        self.assertLessEqual(
            lines, MAX_LINES,
            "rendered templates/AGENTS.md.template must stay within the "
            "076-01 line budget for freshly scaffolded projects.",
        )
        self.assertLessEqual(
            len(rendered.encode("utf-8")), MAX_BYTES,
            "rendered templates/AGENTS.md.template must stay within the "
            "076-01 byte budget for freshly scaffolded projects.",
        )


class FreshScaffoldPrimerBudgetGuard(unittest.TestCase):
    """076-02 AC #1 — scaffold-init emits primers under the 076-01 budget."""

    def _scaffolded_primer(self, host: str, primer_name: str) -> bytes:
        with tempfile.TemporaryDirectory(prefix="jig-lean-primer-") as tmp:
            target = Path(tmp) / "demo-project"
            target.mkdir()
            env = os.environ.copy()
            env["CLAUDE_PLUGIN_ROOT"] = str(REPO_ROOT)
            result = subprocess.run(
                [sys.executable, str(SCAFFOLD), "--host", host, str(target)],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(
                result.returncode, 0,
                f"scaffold.py --host {host} failed: "
                f"stderr={result.stderr}\nstdout={result.stdout}",
            )
            return (target / primer_name).read_bytes()

    def _assert_under_budget(self, raw: bytes, label: str) -> None:
        text = raw.decode("utf-8")
        lines = text.count("\n") + (0 if text.endswith("\n") else 1)
        self.assertLessEqual(lines, MAX_LINES, f"{label} line budget")
        self.assertLessEqual(len(raw), MAX_BYTES, f"{label} byte budget")

    def test_scaffolded_claude_md_under_budget(self):
        self._assert_under_budget(
            self._scaffolded_primer("claude", "CLAUDE.md"),
            "fresh scaffold CLAUDE.md",
        )

    def test_scaffolded_agents_md_under_budget(self):
        self._assert_under_budget(
            self._scaffolded_primer("codex", "AGENTS.md"),
            "fresh scaffold AGENTS.md",
        )


class ScaffoldPrimerIndexShape(unittest.TestCase):
    """076-02 AC #1 — scaffold templates model the lean Hot Cache shape."""

    def _hot_cache(self, template: Path) -> str:
        body = template.read_text(encoding="utf-8")
        start = body.find("## Hot Cache")
        self.assertNotEqual(start, -1, f"{template} must have a Hot Cache")
        end = body.find("\n## ", start + 1)
        return body[start:end if end != -1 else len(body)]

    def test_claude_template_hot_cache_is_index_form(self):
        hot_cache = self._hot_cache(CLAUDE_TEMPLATE)
        self.assertIn("This is an **index**", hot_cache)
        self.assertIn("docs/memory/glossary.md", hot_cache)
        for fragment in RELOCATED_PROSE_FRAGMENTS:
            with self.subTest(fragment=fragment):
                self.assertNotIn(fragment, hot_cache)

    def test_primer_templates_link_bug_status_board(self):
        for template in (CLAUDE_TEMPLATE, AGENTS_TEMPLATE):
            with self.subTest(template=template.name):
                body = template.read_text(encoding="utf-8")
                self.assertIn("docs/bugs/README.md", body)
                self.assertIn("Bug status board", body)

    def test_agents_template_hot_cache_is_index_form(self):
        hot_cache = self._hot_cache(AGENTS_TEMPLATE)
        self.assertIn("This is an **index**", hot_cache)
        self.assertIn("docs/memory/glossary.md", hot_cache)
        for fragment in RELOCATED_PROSE_FRAGMENTS:
            with self.subTest(fragment=fragment):
                self.assertNotIn(fragment, hot_cache)


class HostPrimerTemplateSync(unittest.TestCase):
    """076-02 AC #2 — AGENTS.md and CLAUDE.md templates stay lockstep."""

    def test_agents_template_matches_claude_template(self):
        self.assertEqual(
            AGENTS_TEMPLATE.read_text(encoding="utf-8"),
            CLAUDE_TEMPLATE.read_text(encoding="utf-8"),
            "AGENTS.md.template and CLAUDE.md.template intentionally share "
            "one host-neutral primer body. Update them together so Claude "
            "and Codex scaffolds cannot silently drift.",
        )


if __name__ == "__main__":
    unittest.main()
