"""jig scan: high-confidence secret patterns (ported from jig-secret-scan.sh)."""
from __future__ import annotations

import re

PLACEHOLDER_SUFFIXES = (".example", ".sample", ".template", ".dist")
PLACEHOLDER_WORDS = (
    "example", "placeholder", "changeme", "change-me", "your-", "dummy", "replace",
    "todo", "fixme", "redacted", "xxxx", "sample", "test-", "fake",
)
SECRET_PREFIXES = (
    "sk-", "sk_", "pk_", "rk_", "ghp_", "gho_", "ghu_", "ghs_", "github_pat_", "xox",
    "glpat-", "AIza", "ya29.", "eyJ", "hf_", "shpat_", "npm_", "dop_v1_",
)
CODE_LITERALS = frozenset(
    "none null nil true false undefined nan int str float bool bytes list dict set "
    "tuple object any number string boolean char".split()
)
NUMBER_RE = r"[-+]?(?:0[xXbBoO][0-9A-Fa-f_]+|[0-9][0-9_]*(?:\.[0-9_]*)?(?:[eE][-+]?[0-9]+)?)"
KEY_RE = re.compile(
    r"(?im)^[ \t]*(?:export[ \t]+)?([A-Za-z0-9_.\-]*(?:secret|token|password|passwd|"
    r"api[_-]?key|access[_-]?key|private[_-]?key|client[_-]?secret)[A-Za-z0-9_.\-]*)"
    r"[ \t]*(?:=|:[ \t])[ \t]*(.+?)[ \t]*$"
)


def _placeholder(value: str) -> bool:
    v = value.strip().strip("'\"").strip()
    if not v or v[0] in "<$" or v.endswith(">") or re.fullmatch(r"[x*]{3,}", v, re.I):
        return True
    return any(w in v.lower() for w in PLACEHOLDER_WORDS)


def _secret_value(value: str) -> bool:
    v = value.strip()
    if len(v) >= 2 and v[0] in "'\"" and v[-1] == v[0]:
        v = v[1:-1].strip()
    if not v or re.search(r"\s", v) or v.lower() in CODE_LITERALS or re.fullmatch(NUMBER_RE, v):
        return False
    if v.startswith(SECRET_PREFIXES):
        return True
    if re.search(r"[\[\](){}<>,;]", v) or "=" in v.rstrip("=") or len(v) < 12:
        return False
    if not re.fullmatch(r"[A-Za-z0-9]{20,}", v):
        return False
    classes = sum(bool(re.search(p, v)) for p in ("[a-z]", "[A-Z]", "[0-9]"))
    return classes >= 2


def scan_text(text: str, path: str = "") -> str | None:
    """Return the matched rule name, or None when the text is clean."""
    if path.lower().endswith(PLACEHOLDER_SUFFIXES) or not text.strip():
        return None
    for m in re.finditer(r"(?:AKIA|ASIA)[0-9A-Z]{16}", text):
        if not _placeholder(m.group(0)):
            return "AWS access key id"
    if re.search(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |)?PRIVATE KEY-----", text):
        return "PEM private key block"
    for m in KEY_RE.finditer(text):
        if not _placeholder(m.group(2)) and _secret_value(m.group(2)):
            return "secret-named assignment"
    return None
