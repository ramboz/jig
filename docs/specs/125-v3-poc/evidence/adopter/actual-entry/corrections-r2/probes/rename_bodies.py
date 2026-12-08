"""Check that each shortened test name kept its test body.

Run from the repository root: python3 -B rename_bodies.py   (or --self-test for three controls)

Eight test names were over 91 characters, so their `def` line could not fit in 100 columns.
Each was shortened. For every pair this finds the old method at the base commit and the new
method in the working tree, erases the names, drops the docstring (compared by words instead)
and compares the rest through ast.dump. It also checks that the old name is gone from the tree
and the new name did not exist at the base. Exit 0 when all eight pairs match.
"""

import ast
import subprocess
import sys
from pathlib import Path

BASE = "8afbe400e3c2f8fd642e9ab1287897ca16c03a2d"
TESTS = "experiments/v3-poc/test_adopter_execution.py"
RUNS = "experiments/v3-poc/test_adopter_execution_runs.py"
PAIRS = (
    (
        TESTS,
        "JudgeQualificationTests",
        "test_a_relative_bundle_path_is_refused_because_the_cli_would_"
        "resolve_it_in_its_own_directory",
        "test_a_relative_bundle_path_is_refused_because_the_cli_resolves_it_in_its_own_directory",
    ),
    (
        TESTS,
        "JudgeQualificationTests",
        "test_a_relative_out_directory_is_probed_by_its_real_path_so_a_widened_profile_is_still_"
        "refused",
        "test_a_relative_out_directory_is_probed_by_its_real_path_so_a_widened_profile_is_refused",
    ),
    (
        TESTS,
        "SandboxIdentityTests",
        "test_a_markerless_rapid_double_fork_descendant_is_missed_by_the_marker_sweep_and_found_"
        "by_the_label",
        "test_a_markerless_rapid_double_fork_is_missed_by_the_marker_sweep_and_found_by_the_label",
    ),
    (
        TESTS,
        "SandboxIdentityTests",
        "test_the_marker_and_ancestry_cleanup_alone_reports_quiet_and_leaves_the_markerless_"
        "descendant_running",
        "test_marker_and_ancestry_cleanup_alone_reports_quiet_and_leaves_the_markerless_one_running",
    ),
    (
        TESTS,
        "SandboxIdentityTests",
        "test_qualification_passes_on_this_host_and_fails_closed_when_the_mechanism_is_blind_or_"
        "wrong",
        "test_qualification_passes_here_and_fails_closed_when_the_mechanism_is_blind_or_wrong",
    ),
    (
        TESTS,
        "SweepAndSpendTests",
        "test_settle_cleanup_needs_quiet_passes_in_a_row_and_never_counts_an_unreadable_table_as_"
        "quiet",
        "test_settle_cleanup_needs_quiet_passes_in_a_row_and_an_unreadable_table_is_never_quiet",
    ),
    (
        RUNS,
        "GitPathCanaryTests",
        "test_a_session_directory_link_is_not_read_while_the_run_is_live_and_the_roots_cannot_"
        "be_swapped",
        "test_a_session_directory_link_is_not_read_while_live_and_the_roots_cannot_be_swapped",
    ),
    (
        RUNS,
        "PostStopAdmissionTests",
        "test_model_requests_made_by_a_still_live_process_after_the_stop_are_refused_and_never_"
        "forwarded",
        "test_model_requests_from_a_still_live_process_after_the_stop_are_refused_not_forwarded",
    ),
)


def method(src, cls, name):
    for node in ast.parse(src).body:
        if isinstance(node, ast.ClassDef) and node.name == cls:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == name:
                    return item
    return None


def body(fn):
    """The dump of the method without its names, and its docstring words."""
    fn.name = "_"
    first = fn.body[0] if fn.body else None
    words = []
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    ):
        words = first.value.value.split()
        fn.body = fn.body[1:]
    return ast.dump(fn, indent=1), words


def self_test():
    def fn(src):
        return ast.parse(src).body[0]

    controls = (
        (
            "a renamed method with the same body matches",
            body(fn("def a(self):\n    '''x y'''\n    return 1\n"))
            == body(fn("def b(self):\n    '''x\n    y'''\n    return 1\n")),
        ),
        (
            "a changed constant differs",
            body(fn("def a(self):\n    return 1\n")) != body(fn("def b(self):\n    return 2\n")),
        ),
        (
            "a changed docstring word differs",
            body(fn("def a(self):\n    '''x y'''\n")) != body(fn("def a(self):\n    '''x z'''\n")),
        ),
    )
    for label, passed in controls:
        print(("PASS " if passed else "FAIL ") + label)
    return 0 if all(passed for _, passed in controls) else 1


def main():
    if "--self-test" in sys.argv[1:]:
        return self_test()
    ok = True
    for path, cls, old, new in PAIRS:
        base = subprocess.run(
            ["git", "show", f"{BASE}:{path}"], capture_output=True, text=True, check=True
        ).stdout
        tree = Path(path).read_text()
        before, after = method(base, cls, old), method(tree, cls, new)
        problems = []
        if before is None:
            problems.append("the old name is missing at the base")
        if after is None:
            problems.append("the new name is missing in the tree")
        if method(tree, cls, old) is not None:
            problems.append("the old name is still in the tree")
        if method(base, cls, new) is not None:
            problems.append("the new name already existed at the base")
        if not problems:
            (dump_a, words_a), (dump_b, words_b) = body(before), body(after)
            if dump_a != dump_b:
                problems.append("the bodies differ")
            if words_a != words_b:
                problems.append("the docstring words differ")
        ok = ok and not problems
        print(f"{'SAME BODY' if not problems else 'DIFFERS  '} {cls}.{new}")
        for p in problems:
            print(f"  {p}")
    print("all eight bodies match" if ok else "a body differs")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
