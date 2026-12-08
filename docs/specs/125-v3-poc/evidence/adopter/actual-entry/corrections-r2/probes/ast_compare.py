"""Compare the three adopter files with the base commit through ast.dump.

Run from the repository root: python3 -B ast_compare.py   (or --self-test for nine controls)

Each file is parsed at the base commit (git show) and in the working tree. Docstring
whitespace is collapsed first, so a re-wrapped docstring counts as identical. Exit 0
when every file is identical, 1 when any differs. For a file that differs, the output
lists each function, class header or module-level statement whose tree changed. A last
line per file compares the comment word sequences, which the AST does not carry.
"""

import ast
import copy
import difflib
import io
import re
import subprocess
import sys
import tokenize

BASE = "8afbe400e3c2f8fd642e9ab1287897ca16c03a2d"
FILES = (
    "experiments/v3-poc/adopter_execution.py",
    "experiments/v3-poc/test_adopter_execution.py",
    "experiments/v3-poc/test_adopter_execution_runs.py",
)
SCOPES = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def docstring_node(node):
    """The string constant node holding the docstring of a scope, or None."""
    if not isinstance(node, SCOPES) or not node.body:
        return None
    first = node.body[0]
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    ):
        return first.value
    return None


def collapse_docstrings(tree):
    for node in ast.walk(tree):
        doc = docstring_node(node)
        if doc is not None:
            doc.value = " ".join(doc.value.split())
    return tree


def docstring_whitespace_changes(old, new):
    """Count scopes whose raw docstring text differs. Only valid for trees that match
    once docstrings are collapsed, because the two walks are then aligned node by node."""
    count = 0
    for a, b in zip(ast.walk(old), ast.walk(new)):
        doc_a, doc_b = docstring_node(a), docstring_node(b)
        if doc_a is not None and doc_a.value != doc_b.value:
            count += 1
    return count


def units(tree):
    """Map a readable key to the dump of each function, class header and other statement."""
    out = {}

    def put(key, node):
        stem, n = key, 2
        while key in out:
            key = f"{stem}#{n}"
            n += 1
        out[key] = ast.dump(node)

    def visit(body, prefix):
        for index, node in enumerate(body):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                put(prefix + node.name, node)
            elif isinstance(node, ast.ClassDef):
                header = copy.copy(node)
                header.body = []
                put(prefix + node.name + " (class header)", header)
                visit(node.body, prefix + node.name + ".")
            else:
                put(f"{prefix}<statement {index}: {type(node).__name__}>", node)

    visit(tree.body, "")
    return out


def comment_words(src):
    """Words of every comment in file order, leading # dropped, runs of - or = squeezed.

    A re-wrapped comment, or a trailing comment moved to its own line, keeps this sequence.
    """
    words = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            text = re.sub(r"([-=])\1{2,}", r"\1\1\1", tok.string.lstrip("#"))
            words.extend(text.split())
    return words


def comment_report(old_src, new_src):
    """One summary line for the comment word sequences, plus up to six differing spans."""
    old, new = comment_words(old_src), comment_words(new_src)
    if old == new:
        return [f"  comments: identical word sequence ({len(old)} words)"]
    spans = [
        op
        for op in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
        if op[0] != "equal"
    ]
    lines = [f"  comments: DIFFER ({len(old)} -> {len(new)} words, {len(spans)} spans)"]
    for tag, i1, i2, j1, j2 in spans[:6]:
        lines.append(
            f"    {tag}: - {' '.join(old[i1:i2])[:100]!r} + {' '.join(new[j1:j2])[:100]!r}"
        )
    return lines


def base_source(path):
    result = subprocess.run(
        ["git", "show", f"{BASE}:{path}"], check=True, capture_output=True, text=True
    )
    return result.stdout


def self_test():
    """Nine controls on synthetic sources, so an IDENTICAL result has teeth."""

    def same(a, b):
        left = ast.dump(collapse_docstrings(ast.parse(a)))
        return left == ast.dump(collapse_docstrings(ast.parse(b)))

    def rewrapped(a, b):
        return docstring_whitespace_changes(ast.parse(a), ast.parse(b))

    wrap_a = 'def f():\n    """one two\n    three"""\n'
    wrap_b = 'def f():\n    """one\n    two three"""\n'
    checks = {
        "a string split by implicit concatenation is identical": same(
            'x = "abcdef"\n', 'x = ("abc"\n     "def")\n'
        ),
        "a re-wrapped docstring is identical": same(wrap_a, wrap_b),
        "a changed string value differs": not same('x = "abcdef"\n', 'x = "abcdeg"\n'),
        "a changed docstring word differs": not same(
            'def f():\n    """one two"""\n', 'def f():\n    """one too"""\n'
        ),
        "the whitespace counter sees a re-wrapped docstring": rewrapped(wrap_a, wrap_b) == 1,
        "the whitespace counter sees nothing in identical text": rewrapped(wrap_a, wrap_a) == 0,
        "a re-wrapped comment keeps its words": (
            comment_words("# one two three\nx = 1\n")
            == comment_words("# one two\n# three\nx = 1\n")
        ),
        "a trailing comment moved above its line keeps its words": (
            comment_words("x = 1  # one two\n") == comment_words("# one two\nx = 1\n")
        ),
        "a changed comment word differs": (
            comment_words("# one two\n") != comment_words("# one too\n")
        ),
    }
    for name, ok in checks.items():
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(checks.values()) else 1


def main():
    if "--self-test" in sys.argv:
        return self_test()
    differs = 0
    for path in FILES:
        old_src = base_source(path)
        with open(path, encoding="utf-8") as fh:
            new_src = fh.read()
        old_raw, new_raw = ast.parse(old_src), ast.parse(new_src)
        old = collapse_docstrings(copy.deepcopy(old_raw))
        new = collapse_docstrings(copy.deepcopy(new_raw))
        sizes = f"{len(old_src.splitlines())} -> {len(new_src.splitlines())} lines"
        if ast.dump(old) == ast.dump(new):
            rewrapped = docstring_whitespace_changes(old_raw, new_raw)
            print(f"IDENTICAL {path} ({sizes}; {rewrapped} docstrings differ only in whitespace)")
            print("\n".join(comment_report(old_src, new_src)))
            continue
        differs += 1
        before, after = units(old), units(new)
        changed = [k for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]
        print(f"DIFFERS {path} ({sizes}): {len(changed)} units")
        for key in changed:
            tag = "added" if key not in before else "removed" if key not in after else "changed"
            print(f"  {tag}: {key}")
        print("\n".join(comment_report(old_src, new_src)))
    return 1 if differs else 0


if __name__ == "__main__":
    sys.exit(main())
