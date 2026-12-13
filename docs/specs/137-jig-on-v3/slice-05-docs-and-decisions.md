---
status: DRAFT
---

## Slice 137-05 — Docs and decisions describe v3

**Goal:** after the removal, the live docs and the decision log say what is true.

**Acceptance Criteria:**

1. The status changes ADR-0076 §6 lists are made, each linking to ADR-0076:
   - superseded: ADR-0048, 0015, 0053, 0040, 0069, 0020, 0014, 0037, 0044, 0045, 0058,
     0029 and 0018;
   - withdrawn (never accepted): ADR-0023 and 0016;
   - amended: ADR-0061 (the host commitment stays, the generated tree goes).
2. `README.md`, `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `docs/workflow.md`,
   `docs/architecture.md` and `docs/roadmap.md` describe v3. A search of the live docs
   finds v2's helpers (`workflow.py`, `bug.py`, `review.py`, `adr.py`, `land.py`,
   `memory.py`) only in closed records: specs, ADRs, research notes and the changelog.
3. `CLAUDE.md`'s hot cache indexes v3's terms. A v2-only term moves to the glossary or is
   dropped.
4. `docs/conventions.md` changes only with the owner's explicit approval, quoted in the
   PR.
5. Each open entry in `docs/refinement-todo.md` and `docs/inbox.md` that applies only to
   v2 is closed with a pointer to this spec.
6. `jig lint` still reports nothing.

**Check:** `jig lint`, and a search of the live docs for v2's helper names.
