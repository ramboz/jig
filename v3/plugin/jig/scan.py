"""jig scan: high-confidence secret patterns (ported from jig-secret-scan.sh)."""
from __future__ import annotations

import hashlib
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
PEM_RE, END_RE = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |)?PRIVATE KEY-----"), re.compile(r"-----END [A-Z0-9 ]+-----")
BODY_RE = re.compile(r"""['"`]?[A-Za-z0-9+/=]{16,}(?:\\n)?['"`]?[ +,;]*""")  # a key body line, maybe quoted in code
ALLOW_FILE = ".jig/secret-allow"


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
    return bool(re.fullmatch(r"[A-Za-z0-9]{20,}", v)) and sum(bool(re.search(p, v)) for p in ("[a-z]", "[A-Z]", "[0-9]")) >= 2


def digest(text: str) -> str:
    """Full SHA-256 of the exact text a scan examined for one path (trailing newlines ignored)."""
    return hashlib.sha256(text.rstrip("\n").encode("utf-8", "replace")).hexdigest()


def parse_allow(text: str | None) -> frozenset:
    """`path | rule | sha256 | reason` per line. An entry needs a 64-hex digest and a reason, else it is ignored."""
    out = set()
    for raw in (text or "").splitlines():
        parts = [x.strip() for x in raw.split(" | ", 3)]
        if (not raw.lstrip().startswith("#") and len(parts) == 4 and all(parts)
                and re.fullmatch(r"[0-9a-f]{64}", parts[2])):
            out.add(tuple(parts[:3]))
    return frozenset(out)


def _pem_blocks(text: str):
    """Each PEM key: header line to its END line, else the header line plus the key body lines after it.
    Each stray key-body line outside every key (a body rotated in another commit of the range) is one more."""
    lines, used, seen = [x.strip() for x in text.split("\n")], set(), set()  # seen: lines in any PEM block, e.g. a certificate
    for i in (i for i, x in enumerate(lines) if "-----BEGIN " in x):
        k = next((j for j in range(i, min(i + 200, len(lines))) if END_RE.search(lines[j]) or "-----BEGIN " in (lines[j + 1] if j + 1 < len(lines) else "")), i)
        if not END_RE.search(lines[k]):  # unterminated: the header line plus the base64 body lines after it
            k = next((j for j in range(i + 1, len(lines)) if not BODY_RE.fullmatch(lines[j])), len(lines)) - 1
        seen.update(range(i, k + 1))
        if PEM_RE.search(lines[i]):
            used.add(i)
            yield "\n".join(lines[i:k + 1])
    yield from (x for j, x in enumerate(lines) if used and j not in seen and BODY_RE.fullmatch(x)
                and re.search(r"[A-Za-z0-9+/]{40,}", x) and all(re.search(c, x) for c in ("[a-z]", "[A-Z]", "[0-9]")))


def scan_hit(text: str, path: str = "", allow: frozenset = frozenset()) -> tuple[str, str] | None:
    """First (rule, snippet digest) not approved for this path, or None. A snippet is the key id, the
    assignment line or the PEM key, so approvals survive other edits; a whole-text digest still counts."""
    if path.lower().endswith(PLACEHOLDER_SUFFIXES) or not text.strip():
        return None
    found = ([("AWS access key id", m.group(0)) for m in re.finditer(r"(?:AKIA|ASIA)[0-9A-Z]{16}", text)
              if not _placeholder(m.group(0))] + [("PEM private key block", x) for x in _pem_blocks(text)]
             + [("secret-named assignment", m.group(0).strip()) for m in KEY_RE.finditer(text)
                if not _placeholder(m.group(2)) and _secret_value(m.group(2))])
    for rule, d in ((r, digest(x)) for r, x in found):
        if not {(path, rule, d), (path, rule, digest(text))} & allow:
            return rule, d
    return None


def scan_text(text: str, path: str = "", allow: frozenset = frozenset()) -> str | None:
    """Return the matched rule name, or None when the text is clean."""
    return (scan_hit(text, path, allow) or (None,))[0]
