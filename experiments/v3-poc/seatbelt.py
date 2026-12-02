"""Seatbelt profile building blocks shared by the worker profile (isolation.py).

Deny-by-default (owner decision A, spec 125-01a): the profile starts from lib/seatbelt_base.sb
(`(deny default)` + system runtime read-only) and every further permit is an explicit, narrow rule.
lib/cdp.mjs builds the Chrome/grader profile from the same two fragment files.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

LIB = HERE / "lib"


def q(p) -> str:
    return json.dumps(str(p))


def rx(s: str) -> str:
    return re.sub(r"([.+()\[\]^$|?*{}\\])", r"\\\1", s)


def base_fragment() -> str:
    return (LIB / "seatbelt_base.sb").read_text()


def user_tmp() -> tuple[str, str] | None:
    """(real per-user temp dir, its non-/private alias) or None if confstr is unavailable."""
    r = common.run(["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], timeout=10)
    if r["exit"] != 0 or not r["stdout"].strip():
        return None
    raw = r["stdout"].strip().rstrip("/")
    real = os.path.realpath(raw)
    alias = real[len("/private"):] if real.startswith("/private/") else real
    return real, alias


def chrome_app(chrome_bin: str) -> str:
    p = Path(chrome_bin)
    for parent in [p, *p.parents]:
        if parent.name.endswith(".app"):
            return str(parent)
    return str(p.parent)


def chrome_fragment(chrome_bin: str) -> str:
    text = (LIB / "seatbelt_chrome.sb").read_text()
    app = chrome_app(chrome_bin)
    tmp = user_tmp()
    real, alias = tmp if tmp else ("/nonexistent-v3poc", "/nonexistent-v3poc")
    for k, v in {"@CHROME_APP_RX@": rx(app), "@CHROME_APP@": app, "@USER_TMP_RX@": rx(real),
                 "@USER_TMP_ALIAS_RX@": rx(alias)}.items():
        text = text.replace(k, v)
    meta = ancestor_metadata([app, real])
    return text + meta


def ancestor_metadata(paths) -> str:
    """Metadata-only (stat) visibility of the ancestor directories of allowed paths: realpath/lstat walks
    need it; it reveals existence/attributes of those directories, not their contents."""
    seen: list[str] = []
    for p in paths:
        cur = Path(os.path.realpath(str(p)))
        chain = [cur, *cur.parents]
        for a in chain:
            s = str(a)
            if s != "/" and s not in seen:
                seen.append(s)
        # symlink aliases that the caller may spell (/var, /tmp, /etc)
        for alias in ("/var", "/tmp", "/etc"):
            if str(cur).startswith("/private" + alias) and alias not in seen:
                seen.append(alias)
    return "(allow file-read-metadata " + " ".join(f"(literal {q(s)})" for s in seen) + ")\n"
