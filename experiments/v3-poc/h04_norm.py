"""H04 launch normalizers: the closed list of the tasks.md Normalization contract, plus the machine-path scan.

Pure functions, stdlib only. Seven classes and nothing else:
  G1 the run base directory and every path under it      G5 the dummy token
  G2 the checkout-root prefix of the snapshot path       G6 the request after `-p`
  G3 the CLI, node and Chrome install paths and the      G7 the model identity, the reasoning-effort value, the credit
     Chrome profile fragment                                limit and the autopilot continues (the effort FLAG stays)
  G4 the proxy port
Each class replaces a fixed set of known strings with a fixed placeholder. A capture that still holds a personal or machine-specific
path after G1 to G3 stops the step (`NormalizationError`). The error names a code and a place, never the path. The list is
widened only by a reviewed edit to the contract."""
from __future__ import annotations

import os
import re
from pathlib import Path

import seatbelt

CLASSES = ("G1", "G2", "G3", "G4", "G5", "G6", "G7")
H02_PRESERVATION = ("G1", "G2", "G3", "G4", "G5")  # the unmodified driver against the stored goldens: H02's own request and values stay
H04_COMPARISON = CLASSES  # the H04 launch against the goldens: G6 and G7 hide the request and the (a) values in both
CROSS_ARM = ("G1", "G4", "G5")  # A against B: the request, the effort pair, the limits, the install paths and PATH stay visible

_PATH_TOKENS = ("<RUN_BASE>", "<CHECKOUT>", "<CLI>", "<NODE_BIN>", "<NODE_BIN_DIR>", "<NODE_PREFIX>", "<CHROME_BIN>", "<CHROME_APP>",
                "<USER_TMP>", "<USER_TMP_ALIAS>")
# every placeholder a normalized text can hold; a raw capture that already holds one stops the step (no placeholder can hide a difference)
TOKENS = (*_PATH_TOKENS, *(t[:-1] + "_RX>" for t in _PATH_TOKENS), "<ANC>", "<PROXY_PORT>", "<DUMMY_TOKEN>", "<REQUEST>", "<MODEL>",
          "<EFFORT>", "<CREDITS>", "<CONTINUES>")
G7_FLAGS = {"--model": "<MODEL>", "--reasoning-effort": "<EFFORT>", "--max-ai-credits": "<CREDITS>",
            "--max-autopilot-continues": "<CONTINUES>"}
# Directories that carry nothing machine-specific. Their literals stay in a profile's metadata ancestor list; every other ancestor of a
# G2 or G3 path is machine-specific and becomes one placeholder (a run of them collapses to one, so the chain depth is not recorded).
STABLE_ANCESTORS = frozenset({"/", "/Users", "/Applications", "/private", "/private/tmp", "/private/var", "/private/var/folders",
                              "/var", "/tmp"})


class NormalizationError(Exception):
    """A closed-list violation. Carries a `code`; the message holds a code and a place, never a path."""

    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail


_PATTERNS = (
    ("personal-path", re.compile(r"/Users/[^\s\"'<>)]")),
    ("machine-path", re.compile(r"/var/folders/[^\s\"'<>)]")),
    ("run-dir", re.compile(r"v3p-c3-[A-Za-z0-9_]{4,}")),
)


def _spellings(path) -> list[str]:
    """Raw and realpath spelling of one path, then the regex-escaped spelling of each (as the Seatbelt fragments write them)."""
    out: list[str] = []
    for p in (str(path), os.path.realpath(str(path))):
        for s in (p, seatbelt.rx(p)):
            if s and s not in out:
                out.append(s)
    return out


def _token_for(raw: str, spelling: str, token: str) -> str:
    return token if spelling == raw or spelling == os.path.realpath(raw) else token[:-1] + "_RX>"


def _replacements(ctx: dict, classes: tuple[str, ...]) -> list[tuple[str, str]]:
    table: dict[str, str] = {}

    def add(paths, token):
        for raw in paths:
            if not raw:
                continue
            for s in _spellings(raw):
                table.setdefault(s, _token_for(str(raw), s, token))
    if "G1" in classes:
        add([ctx["run_base"]], "<RUN_BASE>")
    if "G2" in classes:
        add([ctx["checkout_root"]], "<CHECKOUT>")
    if "G3" in classes:
        add([ctx["cli"]], "<CLI>")
        add([ctx["node_bin"]], "<NODE_BIN>")
        add([ctx["node_bin_dir"]], "<NODE_BIN_DIR>")
        add(ctx["node_read_roots"], "<NODE_PREFIX>")
        add([ctx["chrome_bin"]], "<CHROME_BIN>")
        add([ctx["chrome_app"]], "<CHROME_APP>")
        for i, p in enumerate(ctx["user_tmp"]):
            add([p], "<USER_TMP>" if i == 0 else "<USER_TMP_ALIAS>")
    return sorted(table.items(), key=lambda kv: (-len(kv[0]), kv[0]))


def _ancestor_literals(ctx: dict, classes: tuple[str, ...]) -> set[str]:
    roots: list[str] = []
    if "G2" in classes:
        roots.append(ctx["checkout_root"])
    if "G3" in classes:
        roots += [ctx["cli"], ctx["node_bin"], *ctx["node_read_roots"], ctx["chrome_app"], *ctx["user_tmp"]]
    found: set[str] = set()
    for r in filter(None, roots):
        for v in (str(r), os.path.realpath(str(r))):
            found.update(str(p) for p in Path(v).parents)
    return found - STABLE_ANCESTORS


_QUOTED = re.compile(r'"(/[^"]*)"')
_ANC_RUN = re.compile(r'(\(literal "<ANC>"\))(?: \(literal "<ANC>"\))+')


def _text(s: str, ctx: dict, classes: tuple[str, ...], reps, ancestors) -> str:
    for old, new in reps:
        s = s.replace(old, new)
    if ancestors:
        s = _QUOTED.sub(lambda m: '"<ANC>"' if m.group(1) in ancestors else m.group(0), s)
        s = _ANC_RUN.sub(r"\1", s)
    if "G4" in classes:
        s = re.sub(rf"(?<=:){int(ctx['proxy_port'])}(?!\d)", "<PROXY_PORT>", s)
    if "G5" in classes and ctx.get("dummy_token"):
        s = s.replace(ctx["dummy_token"], "<DUMMY_TOKEN>")
    return s


def _check_tokens(items: dict[str, str]) -> None:
    for where, text in items.items():
        for t in TOKENS:
            if t in text:
                raise NormalizationError("token-collision", f"a raw capture already holds a placeholder at {where}")


def scan(normalized: dict, *, home: str | None = None) -> list[tuple[str, str]]:
    """Personal or machine-specific paths left in a normalized capture, as (code, place). Never the matched text."""
    spots: list[tuple[str, str]] = [(f"argv[{i}]", a) for i, a in enumerate(normalized["argv"])]
    spots += [(f"env[{k}]", v) for k, v in normalized["env"].items()]
    spots += [(f"skill_disable[{i}]", s) for i, s in enumerate(normalized.get("skill_disable", []))]
    spots += [(f"profile line {n}", ln) for n, ln in enumerate(normalized["profile"].split("\n"), 1)]
    found: list[tuple[str, str]] = []
    for where, text in spots:
        for code, rx in _PATTERNS:
            if rx.search(text):
                found.append((code, where))
        if home and len(home) > 1 and home in text:
            found.append(("home-dir", where))
    return found


def _hide(argv: list[str], classes: tuple[str, ...]) -> tuple[list[str], set[int]]:
    """The structural classes: G6 hides the value after `-p`, G7 the four values after their flags. The flags stay."""
    argv, hidden = list(argv), set()
    if "G6" in classes and "-p" in argv and argv.index("-p") + 1 < len(argv):
        argv[argv.index("-p") + 1] = "<REQUEST>"
        hidden.add(argv.index("-p") + 1)
    if "G7" in classes:
        for flag, token in G7_FLAGS.items():
            if flag in argv and argv.index(flag) + 1 < len(argv):
                argv[argv.index(flag) + 1] = token
                hidden.add(argv.index(flag) + 1)
    return argv, hidden


def hide(normalized: dict, classes=("G6", "G7")) -> dict:
    """G6 and G7 alone, on a capture that already went through G1 to G5 (a stored golden). It makes the same replacement that
    `normalize` makes on a raw capture, so the golden and the H04 capture are hidden in the same way."""
    classes = tuple(classes)
    other = [c for c in classes if c not in ("G6", "G7")]
    if other:
        raise NormalizationError("unknown-class", f"{other} is not a structural class (G6, G7)")
    argv, _ = _hide(normalized["argv"], classes)
    return {**normalized, "argv": argv}


def normalize(capture: dict, classes) -> dict:
    """The capture after the named classes: {arm, argv, env, profile, skill_disable}. The machine context is never carried over."""
    classes = tuple(classes)
    unknown = [c for c in classes if c not in CLASSES]
    if unknown:
        raise NormalizationError("unknown-class", f"{unknown} is not one of {list(CLASSES)}")
    ctx = capture["context"]
    env, profile = dict(capture["env"]), capture["profile"]
    argv, hidden = _hide(capture["argv"], classes)
    _check_tokens({**{f"argv[{i}]": a for i, a in enumerate(argv) if i not in hidden},
                   **{f"env[{k}]": v for k, v in env.items()}, "the profile": profile})
    reps = _replacements(ctx, classes)
    ancestors = _ancestor_literals(ctx, classes)
    out = {"arm": capture["arm"],
           "argv": [a if i in hidden else _text(a, ctx, classes, reps, ancestors) for i, a in enumerate(argv)],
           "env": {k: _text(v, ctx, classes, reps, ancestors) for k, v in env.items()},
           "profile": _text(profile, ctx, classes, reps, ancestors),
           "skill_disable": list(capture["skill_disable"])}
    if {"G1", "G2", "G3"} <= set(classes):
        left = scan(out, home=ctx.get("home"))
        if left:
            shown = sorted({f"{code} at {where}" for code, where in left})[:6]
            raise NormalizationError("leftover-path", f"{len(left)} place(s) still hold a personal or machine-specific path after G1 to "
                                                      f"G3: {'; '.join(shown)}")
    return out


def diff(a: dict, b: dict) -> list[str]:
    """Where two normalized captures differ, as places only (never content). An empty list means byte-equal."""
    found: list[str] = []
    if len(a["argv"]) != len(b["argv"]):
        found.append(f"argv length {len(a['argv'])} != {len(b['argv'])}")
    found += [f"argv[{i}]" for i, (x, y) in enumerate(zip(a["argv"], b["argv"])) if x != y]
    for k in sorted(set(a["env"]) | set(b["env"])):
        if k not in b["env"]:
            found.append(f"env[{k}] only in the first")
        elif k not in a["env"]:
            found.append(f"env[{k}] only in the second")
        elif a["env"][k] != b["env"][k]:
            found.append(f"env[{k}]")
    la, lb = a["profile"].split("\n"), b["profile"].split("\n")
    if len(la) != len(lb):
        found.append(f"profile line count {len(la)} != {len(lb)}")
    found += [f"profile line {n}" for n, (x, y) in enumerate(zip(la, lb), 1) if x != y]
    if a.get("skill_disable") != b.get("skill_disable"):
        found.append("skill_disable")
    return found
