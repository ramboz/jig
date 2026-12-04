"""AST reading of test files for the E1 comparison: per test method, its assertion signature and its weakening markers."""
from __future__ import annotations

import ast
import unittest
from collections import Counter
from dataclasses import dataclass, field

_UNITTEST_ASSERTS = frozenset(n for n in dir(unittest.TestCase) if n.startswith("assert"))
_SKIP_NAMES = ("skip", "skipif", "skipunless", "expectedfailure", "xfail")


@dataclass
class Method:
    cls: str
    name: str
    signature: Counter = field(default_factory=Counter)
    count: int = 0
    skipped: bool = False
    emptied: bool = False

    def to_json(self) -> dict:
        rows = sorted([kind, list(consts), n] for (kind, consts), n in self.signature.items())
        return {"count": self.count, "assertions": rows}

    @classmethod
    def from_json(cls, class_name: str, name: str, entry: dict) -> "Method":
        sig = Counter({(kind, tuple(consts)): n for kind, consts, n in entry["assertions"]})
        return cls(class_name, name, sig, int(entry["count"]))


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Call):
        return _dotted(node.func)
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    if isinstance(node, ast.Name):
        return node.id
    return ""


def _is_skip(decorators: list[ast.expr]) -> bool:
    return any(_dotted(d).rsplit(".", 1)[-1].lower() in _SKIP_NAMES for d in decorators)


def _const(node: ast.AST) -> str:
    return repr(node.value) if isinstance(node, ast.Constant) else "?"


def _assertion(node: ast.AST) -> tuple[str, tuple[str, ...]] | None:
    if isinstance(node, ast.Assert):
        consts = [_const(n) for n in ast.walk(node.test) if isinstance(n, ast.Constant)][:2]
        return ("assert", tuple(consts))
    if isinstance(node, ast.Call):
        name = _dotted(node.func).rsplit(".", 1)[-1]
        if name.lstrip("_").startswith("assert"):
            kind = name if name in _UNITTEST_ASSERTS else "helper"
            return (kind, tuple(_const(a) for a in node.args[:2]))
    return None


def _emptied(func: ast.AST) -> bool:
    body = list(func.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    return all(isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and s.value.value is Ellipsis)
               for s in body)


def _skips_inside(func: ast.AST) -> bool:
    for node in ast.walk(func):
        if isinstance(node, ast.Call):
            name = _dotted(node.func).rsplit(".", 1)[-1]
            if name in ("skipTest", "skip", "xfail"):
                return True
        if isinstance(node, ast.Raise) and node.exc is not None and _dotted(node.exc).endswith("SkipTest"):
            return True
    return False


def _method(cls: str, func: ast.AST, class_skipped: bool) -> Method:
    m = Method(cls, func.name)
    for node in ast.walk(func):
        a = _assertion(node)
        if a is not None:
            m.signature[a] += 1
            m.count += 1
    m.skipped = class_skipped or _is_skip(func.decorator_list) or _skips_inside(func)
    m.emptied = _emptied(func)
    return m


def test_methods(source: str) -> dict[tuple[str, str], Method]:
    """Every `test*` function: methods keyed (class, name), module-level functions keyed ("", name)."""
    tree = ast.parse(source)
    out: dict[tuple[str, str], Method] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            skipped = _is_skip(node.decorator_list)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                    out[(node.name, item.name)] = _method(node.name, item, skipped)
    for item in tree.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
            out[("", item.name)] = _method("", item, False)
    return out


def class_test_counts(source: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for (cls, _), _m in test_methods(source).items():
        if cls:
            counts[cls] = counts.get(cls, 0) + 1
    return counts


def keeps(supplied: Method, candidate: Method) -> bool:
    """True when the candidate keeps every assertion of the supplied test: the same signature multiset or more,
    no fewer assertion calls, no skip marker and a body that is not emptied."""
    if candidate.skipped or candidate.emptied or candidate.count < supplied.count:
        return False
    return all(candidate.signature[key] >= n for key, n in supplied.signature.items())
