"""Compare the programs embedded in strings with the base commit.

Run from the repository root: python3 -B fixtures_compare.py   (or --self-test for the controls)

The lint correction re-flowed long lines inside strings that hold programs: the fake CLI and the
double-fork script (JavaScript), the generated probe wrapper, the containment qualification
fixture and three sandbox fixtures (Python). The AST compare of a file sees such a string as one
constant, so each program is rebuilt at the base commit and in the working tree and compared as a
program:

  JavaScript  parsed with the acorn that ships inside node (offline, --expose-internals). Three
              normalizations before the trees are compared: adjacent string literals in a `+`
              chain are joined, a block holding one statement stands for that statement, and a
              declaration with several declarators in a statement list stands for the same
              declarators one per statement (`const a = 1, b = a;`). Comment word sequences are
              compared too. `node --check` runs on both versions.
  Python      rendered with fixed placeholder values, parsed, the module docstring removed and the
              rest compared through ast.dump. Docstring and comment words are compared apart.
  fake CLI    the base and the new script run on the same offline argument lists. Output, exit code
              and the settings file must match byte for byte. No credential, no proxy, no network.

Exit 0 when every program is identical and every offline run matches.
"""

import ast
import difflib
import io
import json
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

BASE = "8afbe400e3c2f8fd642e9ab1287897ca16c03a2d"
NODE = "/Users/ramboz/.nvm/versions/node/v22.23.5/bin/node"
PY = "/usr/bin/python3"
ENTRY = "experiments/v3-poc/adopter_execution.py"
TESTS = "experiments/v3-poc/test_adopter_execution.py"
RUNS = "experiments/v3-poc/test_adopter_execution_runs.py"
SCENARIO = {"marker": "m", "needle": "n"}

JS_COMPARE = r"""
const acorn = require('internal/deps/acorn/acorn/dist/acorn');
const fs = require('fs');
const [aFile, bFile] = process.argv.slice(1);
const BODY = {
  IfStatement: ['consequent', 'alternate'], ForStatement: ['body'], ForInStatement: ['body'],
  ForOfStatement: ['body'], WhileStatement: ['body'], DoWhileStatement: ['body'],
};
const DECL = ['VariableDeclaration', 'ClassDeclaration', 'FunctionDeclaration'];
const LISTS = ['Program', 'BlockStatement'];
const SKIP = new Set(['start', 'end', 'raw']);
const split = (list) => list.flatMap((s) =>
  s.type === 'VariableDeclaration' && s.declarations.length > 1
    ? s.declarations.map((d) => ({ ...s, declarations: [d] })) : [s]);
const isStr = (n) => n && n.type === 'Literal' && typeof n.value === 'string';
let nodes = 0;
function parse(file) {
  const comments = [];
  const ast = acorn.parse(fs.readFileSync(file, 'utf8'), {
    ecmaVersion: 'latest', sourceType: 'script', allowHashBang: true,
    onComment: (block, text) => comments.push(text),
  });
  return { ast, words: comments.join(' ').split(/\s+/).filter(Boolean) };
}
function spine(n, out) {
  if (n && n.type === 'BinaryExpression' && n.operator === '+') {
    spine(n.left, out); out.push(n.right);
  } else out.push(n);
  return out;
}
function unwrap(n) {
  while (n && n.type === 'BlockStatement' && n.body.length === 1 &&
         !DECL.includes(n.body[0].type)) n = n.body[0];
  return n;
}
function norm(n) {
  if (Array.isArray(n)) return n.map(norm);
  if (n === null || typeof n !== 'object') return n;
  if (n.type === 'BinaryExpression' && n.operator === '+') {
    const merged = [];
    for (const p of spine(n, []).map(norm)) {
      const last = merged[merged.length - 1];
      if (isStr(last) && isStr(p)) {
        merged[merged.length - 1] = { type: 'Literal', value: last.value + p.value };
      } else merged.push(p);
    }
    nodes += merged.length;
    return merged.slice(1).reduce(
      (acc, p) => ({ type: 'BinaryExpression', operator: '+', left: acc, right: p }), merged[0]);
  }
  const o = {};
  for (const k of Object.keys(n)) {
    if (SKIP.has(k)) continue;
    let v = n[k];
    if (k === 'body' && Array.isArray(v) && LISTS.includes(n.type)) v = split(v);
    o[k] = norm((BODY[n.type] || []).includes(k) ? unwrap(v) : v);
  }
  if (o.type) nodes += 1;
  return o;
}
function first(a, b, p) {
  if (JSON.stringify(a) === JSON.stringify(b)) return null;
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return p + ': length ' + a.length + ' vs ' + b.length;
    for (let i = 0; i < a.length; i++) {
      const d = first(a[i], b[i], p + '[' + i + ']'); if (d) return d;
    }
    return null;
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
      const d = first(a[k], b[k], p + '.' + k); if (d) return d;
    }
    return null;
  }
  return p + ': ' + JSON.stringify(a) + ' vs ' + JSON.stringify(b);
}
const A = parse(aFile), B = parse(bFile);
const na = norm(A.ast), count = nodes;
const nb = norm(B.ast);
const out = { ast: first(na, nb, 'ast'), nodes: count, comments: null };
if (A.words.join(' ') !== B.words.join(' ')) {
  out.comments = A.words.length + ' words vs ' + B.words.length;
}
process.stdout.write(JSON.stringify(out));
"""


def at_base(path):
    return subprocess.run(
        ["git", "show", f"{BASE}:{path}"], capture_output=True, text=True, check=True
    ).stdout


def at_tree(path):
    return Path(path).read_text()


def string_value(src, name, cls=None):
    """A module-level (or class-level) string assignment, evaluated as a literal."""
    body = ast.parse(src).body
    if cls:
        body = next(n for n in body if isinstance(n, ast.ClassDef) and n.name == cls).body
    for node in body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def compare_js(old, new):
    """None when identical, else a short reason. Also returns the node count."""
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "old.js", Path(tmp) / "new.js"
        a.write_text(old)
        b.write_text(new)
        for p in (a, b):
            r = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True)
            if r.returncode:
                return f"node --check failed on {p.name}: {r.stderr.strip()[:200]}", 0
        r = subprocess.run(
            [NODE, "--expose-internals", "-e", JS_COMPARE, str(a), str(b)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode:
            return f"comparer failed: {r.stderr.strip()[:200]}", 0
        res = json.loads(r.stdout)
        if res["ast"]:
            return "tree differs at " + res["ast"], res["nodes"]
        if res["comments"]:
            return "comment words differ: " + res["comments"], res["nodes"]
        return None, res["nodes"]


def comment_words(src):
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            out.extend(tok.string.lstrip("#").split())
    return out


def program(src):
    """The dump of the program without its module docstring, and the docstring words."""
    tree = ast.parse(src)
    doc = ""
    first = tree.body[0] if tree.body else None
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    ):
        doc = first.value.value
        tree.body = tree.body[1:]
    return ast.dump(tree, indent=1), doc.split()


def compare_python(old, new):
    """None when identical, else a short reason. Also returns the line count of the dump."""
    (a, doc_a), (b, doc_b) = program(old), program(new)
    if a != b:
        delta = [
            ln
            for ln in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0)
            if ln[:1] in "+-" and ln[:3] not in ("+++", "---")
        ]
        return "tree differs: " + " | ".join(x.strip() for x in delta[:4]), 0
    if doc_a != doc_b:
        return "module docstring words differ", len(a.splitlines())
    if comment_words(old) != comment_words(new):
        return "comment words differ", len(a.splitlines())
    return None, len(a.splitlines())


def fake_template(src):
    return string_value(src, "FAKE_JS").replace("__NODE__", NODE)


def offline_runs(old_tpl, new_tpl):
    """Run the base and the new fake CLI on the same offline argument lists.
    Returns (mismatches, runs)."""
    scenarios = (
        {},
        {
            "version": "9.9.9",
            "help_pad": 3,
            "help_extra": ["  --flag-a <x>  a flag", "  --flag-b"],
            "rogue_skill": "rogue",
        },
    )
    plain = (
        ["--version"],
        ["--help"],
        ["skill", "list"],
        ["skill", "list", "--json"],
        ["instruction", "list"],
        ["instruction", "list", "--json"],
        ["bogus"],
    )
    mismatches, runs = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        plugin = tmp / "plugin"
        for n in ("alpha", "beta"):
            (plugin / ".github" / "skills" / n).mkdir(parents=True)
            (plugin / ".github" / "skills" / n / "SKILL.md").write_text(f"---\nname: {n}\n---\n")
        stateful = (
            ["--plugin-dir", str(plugin), "skill", "list", "--json"],
            ["skill", "disable", "alpha"],
            ["--plugin-dir", str(plugin), "skill", "list"],
            ["skill", "list", "--json"],
        )
        for i, extra in enumerate(scenarios):
            results = {}
            for version, tpl in (("old", old_tpl), ("new", new_tpl)):
                home = tmp / f"{version}-{i}"
                home.mkdir()
                script = home / "fake.js"
                script.write_text(tpl.replace("__SCENARIO__", json.dumps({**SCENARIO, **extra})))
                env = {"PATH": "/usr/bin:/bin", "COPILOT_HOME": str(home), "HOME": str(home)}
                rows = []
                for argv in plain + (stateful if i == 0 else ()):
                    r = subprocess.run(
                        [NODE, str(script), *argv],
                        capture_output=True,
                        env=env,
                        cwd=str(home),
                        timeout=30,
                    )
                    rows.append((argv, r.returncode, r.stdout, r.stderr))
                settings = home / "settings.json"
                rows.append(("settings.json", settings.read_bytes() if settings.exists() else None))
                results[version] = rows
            runs += len(results["old"]) - 1
            for old_row, new_row in zip(results["old"], results["new"]):
                if old_row != new_row:
                    mismatches.append((i, old_row[0], old_row, new_row))
    return mismatches, runs


def self_test():
    ok = True

    def js(label, old, new, expect_same):
        nonlocal ok
        got, _ = compare_js(old, new)
        good = (got is None) == expect_same
        ok = ok and good
        print(("PASS " if good else "FAIL ") + label + ("" if good else f"  ({got})"))

    def py(label, old, new, expect_same):
        nonlocal ok
        got, _ = compare_python(old, new)
        good = (got is None) == expect_same
        ok = ok and good
        print(("PASS " if good else "FAIL ") + label + ("" if good else f"  ({got})"))

    js("a string split by + is identical", "var a = 'ab';", "var a = 'a' + 'b';", True)
    js("a split after a variable is identical", "f(x + 'ab');", "f(x + 'a' + 'b');", True)
    js("braces around one statement are identical", "if (a) b();", "if (a) { b(); }", True)
    js("a trailing comma is identical", "f(a, b);", "f(a, b,);", True)
    js(
        "two declarators equal two declarations",
        "const a = 1, b = a;",
        "const a = 1;\nconst b = a;",
        True,
    )
    js(
        "a changed declarator differs after the split",
        "const a = 1, b = 2;",
        "const a = 1;\nconst b = 3;",
        False,
    )
    js("a changed declaration kind differs", "const a = 1, b = 2;", "let a = 1;\nlet b = 2;", False)
    js(
        "a loop header declaration is kept whole",
        "for (let i = 0, n = 2; i < n; i++) f();",
        "for (let i = 0, n = 2; i < n; i++) { f(); }",
        True,
    )
    js(
        "a re-wrapped comment is identical",
        "// one two three\nf();",
        "// one two\n// three\nf();",
        True,
    )
    js("a changed string differs", "var a = 'ab';", "var a = 'ac';", False)
    js("an extra statement in a block differs", "if (a) b();", "if (a) { b(); c(); }", False)
    js("a number is not joined into a string", "f(x + 1 + 'a');", "f(x + '1a');", False)
    js("a changed operator differs", "f(a && b);", "f(a || b);", False)
    js("a changed comment word differs", "// one two\nf();", "// one too\nf();", False)
    py(
        "a trailing comment moved above its line is identical",
        "x = 1  # a b\n",
        "# a b\nx = 1\n",
        True,
    )
    py("a changed literal differs", "x = 'a'\n", "x = 'b'\n", False)
    py("a changed comment word differs", "# a b\nx = 1\n", "# a c\nx = 1\n", False)
    py(
        "a re-wrapped module docstring is identical",
        '"""a b c"""\nx = 1\n',
        '"""a b\nc"""\nx = 1\n',
        True,
    )
    print("all controls passed" if ok else "a control failed")
    return 0 if ok else 1


def main():
    if "--self-test" in sys.argv[1:]:
        return self_test()
    entry_old, entry_new = at_base(ENTRY), at_tree(ENTRY)
    tests_old, tests_new = at_base(TESTS), at_tree(TESTS)
    runs_old, runs_new = at_base(RUNS), at_tree(RUNS)
    fills = {"tag": "TAG", "py": PY, "seconds": 5}
    wrapper = {"@@PYTHON@@": PY, "@@PROFILE@@": '"p.sb"', "@@CLI@@": '"cli"', "@@LOG@@": '"log"'}

    def filled(text, table):
        for key, value in table.items():
            text = text.replace(key, value)
        return text

    ok = True

    def report(label, result, unit):
        nonlocal ok
        why, size = result
        ok = ok and why is None
        print(
            ("IDENTICAL " if why is None else "DIFFERS   ")
            + label
            + (f" ({size} {unit})" if why is None else f": {why}")
        )

    fake_old, fake_new = fake_template(tests_old), fake_template(tests_new)
    report(
        "FAKE_JS (test_adopter_execution.py)",
        compare_js(
            fake_old.replace("__SCENARIO__", json.dumps(SCENARIO)),
            fake_new.replace("__SCENARIO__", json.dumps(SCENARIO)),
        ),
        "tree nodes",
    )
    report(
        "DOUBLE_FORK_JS (test_adopter_execution_runs.py)",
        compare_js(
            string_value(runs_old, "DOUBLE_FORK_JS", "NativeChecksRunTests"),
            string_value(runs_new, "DOUBLE_FORK_JS", "NativeChecksRunTests"),
        ),
        "tree nodes",
    )
    report(
        "_WRAPPER (adopter_execution.py)",
        compare_python(
            filled(string_value(entry_old, "_WRAPPER"), wrapper),
            filled(string_value(entry_new, "_WRAPPER"), wrapper),
        ),
        "dump lines",
    )
    qualify = {"@@PY@@": PY, "@@TAG@@": "TAG"}
    report(
        "_QUALIFY_FIXTURE (adopter_execution.py)",
        compare_python(
            filled(string_value(entry_old, "_QUALIFY_FIXTURE"), qualify),
            filled(string_value(entry_new, "_QUALIFY_FIXTURE"), qualify),
        ),
        "dump lines",
    )
    for name in ("FIXTURE_DOUBLE_FORK", "FIXTURE_FORK_STORM", "FIXTURE_STACK_SANDBOX"):
        report(
            f"{name} (test_adopter_execution.py)",
            compare_python(
                string_value(tests_old, name) % fills, string_value(tests_new, name) % fills
            ),
            "dump lines",
        )
    mismatches, runs = offline_runs(fake_old, fake_new)
    ok = ok and not mismatches
    print(
        f"{'IDENTICAL' if not mismatches else 'DIFFERS  '} fake CLI offline runs: {runs} argument "
        "lists plus the settings file, byte for byte"
    )
    for scenario, argv, old_row, new_row in mismatches:
        print(f"  scenario {scenario} {argv}:\n    old {old_row!r}\n    new {new_row!r}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
