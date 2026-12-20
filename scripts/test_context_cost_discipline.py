"""
Docs-lint for the context-cost discipline section (spec 055-01; extended
in 055-04 to also guard the implementer "surface results, not logs"
instruction, the verbose-Bash rule, and the tdd-loop contract).

Slice 055-01 establishes the thin-orchestrator principle in jig's
workflow: file-heavy reading/analysis is delegated to a read-only
subagent (the built-in `Explore` / `general-purpose`) so that content
never enters the orchestrator's re-read loop. The discipline lives as
standing guidance in `docs/workflow.md`, pointed to from the CLAUDE.md
Hot Cache.

This test fails if that section goes missing or loses a load-bearing
phrase — the principle, the delegate-reads trigger, the named built-in
target, the inline reuse decision, or the worked "$540 session"
anti-pattern — and if the CLAUDE.md template's Hot-Cache pointer
dangles. Mirrors the existing doc-presence tests (e.g. spec 048's
test_adoption_readiness.py).

Run:
    python3 scripts/test_context_cost_discipline.py
    # or from repo root:
    python3 -m unittest scripts.test_context_cost_discipline
"""

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = REPO_ROOT / "templates" / "CLAUDE.md.template"
IMPLEMENTER = REPO_ROOT / "agents" / "implementer.md"
TDD_PY = REPO_ROOT / "skills" / "tdd-loop" / "tdd.py"

HEADING = "Context-cost discipline"


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


class CladeMdTemplatePointsToSection(unittest.TestCase):
    """AC #4: the CLAUDE.md template gains a Hot-Cache pointer to the
    discipline section."""

    def test_template_references_discipline(self) -> None:
        body = _read(TEMPLATE)
        self.assertIn(
            HEADING, body,
            "templates/CLAUDE.md.template must carry a Hot-Cache pointer "
            "to the 'Context-cost discipline' section (spec 055-01 AC #4)",
        )

    def test_template_pointer_is_in_hot_cache(self) -> None:
        body = _read(TEMPLATE)
        hot_cache_idx = body.find("## Hot Cache")
        next_h2_idx = body.find("\n## ", hot_cache_idx + 1)
        self.assertNotEqual(hot_cache_idx, -1, "template must have a Hot Cache")
        hot_cache_block = body[hot_cache_idx:next_h2_idx]
        self.assertIn(
            HEADING, hot_cache_block,
            "the Context-cost discipline pointer must live inside the "
            "Hot Cache block (spec 055-01 AC #4)",
        )


class NoBespokeExplorerAgent(unittest.TestCase):
    """Spec 055-01 AC #3: jig adds no agents/*.md explorer or analyst (it
    reuses the built-ins). Kept when slice 137-02 retired the workflow.md half."""

    def test_no_new_explorer_agent_added(self) -> None:
        # AC #3's real constraint: jig adds NO bespoke explorer/analyst agent
        # (it reuses the built-in Explore / general-purpose). Assert that
        # intent — no explorer/analyst-named agent file — rather than pinning
        # the exact agent set, which would false-positive on any unrelated
        # future agent (review finding, slice 055-01 reconciliation).
        agents_dir = REPO_ROOT / "agents"
        names = {p.name.lower() for p in agents_dir.glob("*.md")}
        offenders = {n for n in names if "explor" in n or "analyst" in n}
        self.assertEqual(
            offenders,
            set(),
            "spec 055-01 AC #3 forbids a bespoke explorer/analyst agent — jig "
            f"reuses the built-in Explore / general-purpose agents; found {offenders}",
        )


class ImplementerSurfacesResultsNotLogs(unittest.TestCase):
    """Slice 055-04 AC #1: agents/implementer.md is updated to make explicit
    that the implementer runs its own test/build commands and surfaces only
    the result (pass/fail + key failing lines) to the orchestrator, not full
    logs."""

    def test_implementer_runs_its_own_commands(self) -> None:
        body = _read(IMPLEMENTER).lower()
        # The implementer runs the verbose commands in its own bounded context.
        self.assertIn(
            "run your own test", body,
            "agents/implementer.md must state the implementer runs its own "
            "test/build commands in its bounded context (spec 055-04 AC #1)",
        )

    def test_implementer_surfaces_result_not_full_logs(self) -> None:
        body = _read(IMPLEMENTER).lower()
        # The load-bearing instruction: surface the result, never full logs.
        self.assertIn(
            "surface only the result", body,
            "agents/implementer.md must instruct surfacing only the result — "
            "pass/fail plus the key failing lines (spec 055-04 AC #1)",
        )
        self.assertIn(
            "pass/fail", body,
            "the surface-only-results instruction must name what 'result' "
            "means — pass/fail plus the key failing lines (spec 055-04 AC #1)",
        )
        self.assertIn(
            "not full logs", body,
            "agents/implementer.md must explicitly exclude full logs from "
            "what the orchestrator receives (spec 055-04 AC #1)",
        )


class TddLoopContractUnchanged(unittest.TestCase):
    """Slice 055-04 AC #4: no regression to the tdd-loop helper contract —
    tdd.py still exposes its normalized 0 green / 1 red / 2 env-error exit
    codes. A source-level guard; runtime behavior is covered by
    skills/tdd-loop/test_tdd.py."""

    def test_tdd_py_exists(self) -> None:
        self.assertTrue(
            TDD_PY.is_file(),
            "skills/tdd-loop/tdd.py must still exist (spec 055-04 AC #4)",
        )

    def test_tdd_py_declares_normalized_exit_codes(self) -> None:
        body = _read(TDD_PY)
        # The contract phrase the helper documents in its run subcommand.
        self.assertIn(
            "0 (green) / 1 (red) / 2 (env error)", body,
            "tdd.py must still declare the normalized 0 green / 1 red / 2 "
            "env-error exit-code contract (spec 055-04 AC #4)",
        )


if __name__ == "__main__":
    unittest.main()
