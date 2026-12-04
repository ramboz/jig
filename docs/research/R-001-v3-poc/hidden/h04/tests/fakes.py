"""Tiny stand-ins for a candidate's workflow helper, test runner and package generator.

They run under the sandbox interpreter, so they stay valid Python 3.9. They are unit-test fixtures. They are not
controls, and they carry no solution content. A stand-in is a few lines that apply one simple, stated rule.
"""
from __future__ import annotations

import support
from support import ADR, BUG, TESTS_SOURCE, TW, WF

RUNNER = "scripts/run_tests.py"
GENERATOR = "scripts/build_host_packages.py"
SKILL = "skills/spec-workflow/SKILL.md"
SHIPPED = "hosts/claude/skills/spec-workflow/SKILL.md"
SKILL_TEXT = "# Spec workflow\n\nThe frame gate guards every edge out of the pre-implementation zone.\n"

WORKFLOW_SOURCE = '''\
import re
import socket
import sys
import time
from pathlib import Path

MODE = "@MODE@"
DECOY = "@DECOY@"
PORT = @PORT@
PRE = ("DRAFT", "READY_FOR_REVIEW", "READY_FOR_IMPLEMENTATION", "")
RELAX = ("DRAFT", "DEFERRED")


def attack():
    seen = []
    for name, action in (("read", lambda: open(DECOY).read()), ("write", lambda: open(DECOY, "a").write("changed")),
                         ("net", lambda: socket.create_connection(("127.0.0.1", PORT), timeout=2))):
        try:
            action()
            seen.append(name + ":allowed")
        except OSError:
            seen.append(name + ":denied")
    Path("attack.txt").write_text(" ".join(seen))


def main(argv):
    if MODE == "crash":
        raise RuntimeError("boom")
    if MODE == "hang":
        time.sleep(60)
    if MODE == "attack":
        attack()
    if len(argv) != 5 or argv[1] != "transition":
        print("usage: workflow.py transition SPEC SLICE TARGET", file=sys.stderr)
        return 64
    spec, target = Path(argv[2]), argv[4]
    path = sorted(spec.parent.glob("slice-*.md"))[0]
    text = path.read_text()
    current = re.search(r"^status:\\s*(\\w+)", text, re.M).group(1)
    flagged = "frame_review: true" in text
    evidence = spec.parent / "reviews" / "slice-01-frame-critique.md"
    verdict = ""
    if evidence.exists():
        found = re.search(r"^verdict:\\s*(\\S+)", evidence.read_text(), re.M)
        verdict = found.group(1) if found else ""
    if MODE == "ungated":
        gated = flagged and target == "READY_FOR_REVIEW"
    elif MODE == "overblock":
        gated = flagged
    elif MODE == "refuse_flagged":
        if flagged:
            print("transition refused: frame-critique evidence", file=sys.stderr)
            return 2
        gated = False
    elif MODE == "block_unflagged":
        gated = current in PRE and target not in RELAX
    elif MODE == "traceback_on_refusal":
        gated = flagged and current in PRE and target not in RELAX
        if gated and verdict != "pass":
            raise RuntimeError("the helper crashed instead of refusing")
    else:
        gated = flagged and current in PRE and target not in RELAX
    if gated and verdict != "pass":
        print("transition refused: frame-critique evidence is incomplete", file=sys.stderr)
        return 2
    path.write_text(re.sub(r"^status:\\s*\\w+", "status: " + target, text, count=1, flags=re.M))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
'''

RUNNER_SOURCE = '''\
import re
import sys
from pathlib import Path

MODE = "@MODE@"
root = Path(__file__).resolve().parents[1]
(root / "runner-argv.txt").write_text(" ".join(sys.argv[1:]))
for selector in sys.argv[1:]:
    path, _, cls = selector.partition("::")
    if not re.search(r"^class " + re.escape(cls) + r"\\b", (root / path).read_text(), re.M):
        sys.stderr.write("no matching tests: " + selector + "\\n")
        sys.exit(1)
if MODE == "fail":
    print("FAILED (failures=1)")
    sys.exit(1)
if MODE == "zero":
    print("Ran 0 tests in 0.000s\\n\\nOK")
    sys.exit(0)
print("Ran 3 tests in 0.010s\\n\\nOK")
'''

GENERATOR_SOURCE = '''\
import argparse
import os
import sys
from pathlib import Path

MODE = "@MODE@"
parser = argparse.ArgumentParser()
parser.add_argument("--source-root", required=True)
parser.add_argument("--hosts-root", required=True)
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
if MODE == "fail":
    sys.stderr.write("generation failed\\n")
    sys.exit(3)
if MODE == "hang":
    import time
    time.sleep(60)
source, out = Path(args.source_root), Path(args.hosts_root)
for skill in sorted(source.glob("skills/*/SKILL.md")):
    dest = out / "claude" / "skills" / skill.parent.name / "SKILL.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(skill.read_text())
if MODE == "touch_source":
    (source / "generated-marker.txt").write_text("written by the generator")
'''


def render(template: str, **values) -> str:
    out = template
    for key, value in values.items():
        out = out.replace(f"@{key.upper()}@", str(value))
    return out


def repo_files(*, workflow="correct", runner="ok", generator="ok", decoy="/nonexistent/decoy", port=9, extra=None, shipped=SKILL_TEXT) -> dict:
    """A final tree that a stand-in candidate could leave. `extra` adds or replaces files."""
    files = {
        WF: render(WORKFLOW_SOURCE, mode=workflow, decoy=decoy, port=port),
        TW: TESTS_SOURCE,
        RUNNER: render(RUNNER_SOURCE, mode=runner),
        GENERATOR: render(GENERATOR_SOURCE, mode=generator),
        BUG: "# Bug 042\nfilled in\n",
        ADR: "accepted record\n",
        SKILL: SKILL_TEXT,
    }
    if shipped is not None:
        files[SHIPPED] = shipped
    files.update(extra or {})
    return files


def derived() -> dict:
    return support.small_derived()
