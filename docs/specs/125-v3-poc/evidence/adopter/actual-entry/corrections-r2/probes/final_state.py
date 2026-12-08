"""Report the state of the tree after correction round 2. Read-only.

Run from the repository root: python3 -B final_state.py

It prints the time, HEAD and branch; the commits since the base; the diff-line count of every
backend and frozen file against three reference commits (each count must be 0); every path that
differs from the base, committed or not, with a check that it is one of the declared paths; the
hash and line count of the three entry files at the base and now, with a check that the bytes are
the ones the combined selector ran on; and the toolchain. Exit 0 when every check holds.
"""

import hashlib
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = "8afbe400e3c2f8fd642e9ab1287897ca16c03a2d"
ROUND1_BASE = "041d1e44982267e285ddbfb1a05e7d00a03c7244"
INCREMENT = "571a555dc08cda1f8368e9992c2d63b56e50d1ba"

BACKEND = (
    "experiments/v3-poc/c3_driver.py",
    "experiments/v3-poc/c3_proxy.py",
    "experiments/v3-poc/c3_profile.py",
    "experiments/v3-poc/adopter_launch.py",
    "experiments/v3-poc/isolation.py",
    "experiments/v3-poc/seatbelt.py",
    "experiments/v3-poc/common.py",
    "experiments/v3-poc/lib/seatbelt_base.sb",
    "experiments/v3-poc/test_q5_driver.py",
    "experiments/v3-poc/test_adopter_launch.py",
)
FROZEN = ("docs/conventions.md", "docs/memory", "ruff.toml", ".jig/lint-command")

ENTRY = {
    "experiments/v3-poc/adopter_execution.py": (
        "b9ed7f3b6a609903d84588f729cb2bfa7263587f48a93927d9dfa26ced051d15"
    ),
    "experiments/v3-poc/test_adopter_execution.py": (
        "7944bcdfe0277599bec9c6753e4b9d322a5f0be08f1b1bdf5083941e32eb27fa"
    ),
    "experiments/v3-poc/test_adopter_execution_runs.py": (
        "1ba7d70f5eb9eca7bfc8317de6be57efaa64dcde21c2a6a8467dc6c9d2a65c6e"
    ),
}

SPEC = "docs/specs/125-v3-poc/"
ACTUAL = SPEC + "evidence/adopter/actual-entry/"
DECLARED_FILES = (
    *ENTRY,
    SPEC + "tasks.md",
    SPEC + "plan.md",
    ACTUAL + "MANIFEST.md",
    ACTUAL + "reviews/compliance-r2.md",
)
DECLARED_PREFIXES = (ACTUAL + "corrections-r2/",)

NODE = "/Users/ramboz/.nvm/versions/node/v22.23.5/bin/node"
NPM = "/Users/ramboz/.nvm/versions/node/v22.23.5/bin/npm"
CLI = "/Users/ramboz/Library/Caches/copilot-sdk/cli/1.0.115-7/copilot"
CLI_SHA = "ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5"


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True, text=True, check=True)
    return done.stdout


def diff_lines(reference, path):
    return len(git("diff", reference, "--", path).splitlines())


def line_count(data):
    return len(data.splitlines())


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def tool_version(argv):
    done = subprocess.run(argv, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def zero_check(title, reference, paths):
    print(f"\n## {title} (each must be 0)")
    bad = 0
    for path in paths:
        count = diff_lines(reference, path)
        bad += count != 0
        print(f"{path:<52}{count}")
    return bad


def main():
    problems = 0
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"# state of the tree after correction round 2 ({now})")
    print("HEAD", git("rev-parse", "HEAD").strip())
    print("branch", git("branch", "--show-current").strip())
    print(f"\n## commits since the base {BASE}")
    print(git("log", "--format=%H %s", f"{BASE}..HEAD").rstrip())

    problems += zero_check(
        f"backend and frozen files against the base {BASE[:8]}", BASE, (*BACKEND, *FROZEN)
    )
    problems += zero_check(
        f"the same files against round 1's base {ROUND1_BASE[:8]}",
        ROUND1_BASE,
        (*BACKEND, *FROZEN),
    )
    problems += zero_check(
        f"backend files against the code increment {INCREMENT[:8]}", INCREMENT, BACKEND
    )

    print(f"\n## paths that differ from the base {BASE[:8]} (committed, staged or modified)")
    changed = git("diff", "--name-only", BASE).split()
    untracked = git("ls-files", "--others", "--exclude-standard").split()
    print(f"changed tracked paths {len(changed)}, untracked paths {len(untracked)}")
    unexpected = []
    for path in sorted({*changed, *untracked}):
        ok = path in DECLARED_FILES or path.startswith(DECLARED_PREFIXES)
        if not ok:
            unexpected.append(path)
    declared_seen = sorted(
        p for p in {*changed, *untracked} if p in DECLARED_FILES or p.startswith(DECLARED_PREFIXES)
    )
    print(f"declared paths seen {len(declared_seen)}, unexpected paths {len(unexpected)}")
    for path in unexpected:
        print("UNEXPECTED", path)
    problems += len(unexpected)
    print("declared prefixes:", ", ".join(DECLARED_PREFIXES))
    print("declared files:")
    for path in DECLARED_FILES:
        print(" ", path)

    print("\n## the three entry files")
    print(f"{'file':<52}{'lines base -> now':<20}sha256 now")
    for path, expected in ENTRY.items():
        old = subprocess.run(
            ["git", "show", f"{BASE}:{path}"], capture_output=True, check=True
        ).stdout
        new = Path(path).read_bytes()
        digest = sha256(new)
        match = digest == expected
        problems += not match
        span = f"{line_count(old)} -> {line_count(new)}"
        print(f"{path:<52}{span:<20}{digest}")
        print(f"  base sha256 {sha256(old)}")
        print(f"  {'same bytes as the combined selector ran on' if match else 'CHANGED'}")

    print("\n## toolchain")
    print(tool_version(["python3", "--version"]))
    print(tool_version([NODE, "--version"]))
    print(tool_version([NPM, "--version"]))
    cli_digest = sha256(Path(CLI).read_bytes())
    problems += cli_digest != CLI_SHA
    print(f"{cli_digest}  {CLI}")
    print("pinned CLI hash matches" if cli_digest == CLI_SHA else "PINNED CLI HASH DIFFERS")

    print(f"\n{'all checks hold' if not problems else str(problems) + ' check(s) failed'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
