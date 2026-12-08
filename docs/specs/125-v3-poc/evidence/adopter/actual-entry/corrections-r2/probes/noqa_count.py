"""Count the `# noqa` markers in the three adopter files, at the base commit and in the tree.

Run from the repository root: python3 -B noqa_count.py

The lint correction adds no marker. It removes the four `E731` markers that sat on lambda
assignments the formatter had broken across lines (the lambdas became nested functions). The
other markers are untouched: they predate this round.
"""

import collections
import re
import subprocess
import sys
from pathlib import Path

BASE = "8afbe400e3c2f8fd642e9ab1287897ca16c03a2d"
FILES = (
    "experiments/v3-poc/adopter_execution.py",
    "experiments/v3-poc/test_adopter_execution.py",
    "experiments/v3-poc/test_adopter_execution_runs.py",
)
MARKER = re.compile(r"#\s*noqa(?::\s*([A-Z0-9, ]+))?")


def count(text):
    codes = collections.Counter()
    for line in text.splitlines():
        found = MARKER.search(line)
        if found:
            for code in (found.group(1) or "(blanket)").split(","):
                if code.strip():
                    codes[code.strip()] += 1
    return codes


def show(codes):
    return ", ".join(f"{k} {v}" for k, v in sorted(codes.items())) or "none"


def main():
    added = False
    total_old = total_new = 0
    for path in FILES:
        old = subprocess.run(
            ["git", "show", f"{BASE}:{path}"], capture_output=True, text=True, check=True
        ).stdout
        a, b = count(old), count(Path(path).read_text())
        total_old += sum(a.values())
        total_new += sum(b.values())
        added = added or any(b[k] > a[k] for k in b)
        print(f"{path}\n  base: {show(a)}\n  tree: {show(b)}")
    print(f"markers: base {total_old}, tree {total_new}; any code with more markers: {added}")
    return 1 if added else 0


if __name__ == "__main__":
    sys.exit(main())
