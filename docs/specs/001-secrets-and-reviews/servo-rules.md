# What a secret is

A part of servo's code, `check/servo_check/leaks.py` in `1.0.0-beta.6`. Left out are JSON Web Tokens, passwords in addresses, and assignments that don't stand at the start of a line.
`lines` are the added lines of one file by their number, and an exception has the sha256 of the text that `_hits` gives, in UTF-8. The code may be written shorter if it finds the same.

```python
KEY = re.compile(r"-----BEGIN (?:[A-Z0-9]{1,20} ){0,3}PRIVATE KEY(?: BLOCK)?-----")
# What makes that a key, and not code that looks for one: nothing else on its line, or the content, there or below.
FOLLOWS = re.compile(r"(?:\\+[nr]|[^\w\\])*(?:(?=[A-Za-z]{0,63}[0-9+/])[A-Za-z0-9+/=]{16,}|(?:Proc-Type|DEK-Info|Version|Comment):)")
# How the content of a private key starts, for one whose first line was there before.
CONTENT = re.compile(r"MII[\w+/]{3}IBA[AD][\w+/]{20}|MHcCAQEE[\w+/]{20}|MIG[HT]AgEA[\w+/]{20}|MC4CAQAwBQ[\w+/]{20}|b3BlbnNzaC1r" "ZXktdjE"
                     r"|MI[\w+/]{6}BgkqhkiG9w0BBQ|MI[\w+/]{5}GCSqGSIb3DQEF")
KEY_LINE = re.compile(r"""['"`]?[A-Za-z0-9+/=]{16,}(?:\\n)?['"`]?[ +,;]*""")
FORMATS = re.compile(  # lengths have an upper end, so that no line can make this slow
    r"(?:gh[opusr]_|github_pat_)\w{30,}|glpat-[\w-]{20,}|xox[a-z]-[\w-]{20,}|xapp-[0-9]-[\w-]{40,}|AIza[\w-]{35}|ya29\.[\w-]{20,}"
    r"|shpat_[0-9a-fA-F]{32}|dop_v1_[0-9a-f]{64}|pypi-[\w-]{50,}|GOCSPX-[\w-]{28}|hooks\.slack\.com/services/T\w+/B\w+/\w{20,}"
    r"|(?<![A-Za-z])(?:hf_[A-Za-z0-9]{30,}|npm_[A-Za-z0-9]{36}|[rs]k_(?:live|test)_[A-Za-z0-9]{20,}|sk-(?:or-v1-)?[0-9a-f]{32,}"
    r"|sk-(?=[\w-]{0,99}[0-9])(?=[\w-]{0,99}[a-z])(?=[\w-]{0,99}[A-Z])[\w-]{20,}|whsec_(?=[\w+/]{0,99}[0-9])[\w+/=]{24,}"
    r"|SG\.[\w-]{22}\.[\w-]{43}|dckr_pat_[\w-]{27}|hvs\.(?=[\w-]{0,99}[0-9])[\w-]{24,}|lin_api_[A-Za-z0-9]{40}|sbp_[0-9a-f]{40}"
    r"|AGE-SECRET-KEY-1[0-9A-Z]{58})|(?<!\w)SK[0-9a-fA-F]{32}(?!\w)|(?:AKIA|ASIA)[0-9A-Z]{16}")
ASSIGNED = re.compile(r"(?:export\s+)?([\w.-]+)\s*(?:=|:\s)\s*(\S.*)")
SECRET = re.compile(r"secret|token|password|passwd|(?:api|access|private)[_-]?key", re.I)
PREFIXED = re.compile(r"(?:sk[-_]|pk_|rk_|gh[opusr]_|github_pat_|xox[a-z]-|xapp-|glpat-|AIza|ya29\.|eyJ|hf_|shpat_|npm_|dop_v1_)"
                      r"(?=\S*[0-9])[\w-]{16,}(?:\.[\w-]+)*")
# 40 characters with / or + are what a secret key of AWS looks like
MIXED = re.compile(r"(?!0[xX])(?=.*[A-Za-z])(?=.*[0-9])(?:[A-Za-z0-9]{20,}|(?=.*[a-z])(?=.*[A-Z])[A-Za-z0-9+/]{40})")
WORD = r"(?:[a-z]*|[A-Z]{1,5}(?=[0-9]))(?:[A-Z]{1,5}[a-z]{2,}|V?[0-9]{1,4}(?![0-9]))*"
NAMES = re.compile(f"{WORD}(?:[/+]{WORD})*")  # OAuth2TokenProvider, src/auth/v2
PLACEHOLDER = re.compile(r"[<$]|.*>$|[x*]{3,}$|.*(?:example|placeholder|change-?me|your|dummy|replace|todo|fixme|redacted|xxxx|sample"
                         r"|test-|fake)", re.I | re.S)


def _secret(name: str, value: str) -> bool:
    value = re.sub(r"""^(['"])(.*)\1$""", r"\2", value.strip()).strip()
    return bool(SECRET.search(name)) and not PLACEHOLDER.match(value) and bool(
        PREFIXED.fullmatch(value) or MIXED.fullmatch(value) and not NAMES.fullmatch(value))


def _assigned(line: str) -> bool:
    found = ASSIGNED.fullmatch(line) if len(line) < 2000 else None
    return bool(found) and _secret(found[1], re.split(r"\s#", found[2], maxsplit=1)[0])


def _tokens(text: str):
    """The tokens in a line, from left to right, none inside another."""
    end = 0
    for x in FORMATS.finditer(text):
        if x.start() >= end:
            end = x.end()
            if not PLACEHOLDER.match(x[0]):
                yield x[0]


def _is_key(texts: list[str], i: int) -> bool:
    heads = [m.end() for m in KEY.finditer(texts[i])]
    below = "\n".join(texts[i:i + 6]) if heads else ""
    return bool(CONTENT.search(texts[i])) or any(end == len(texts[i]) or FOLLOWS.match(below, end) for end in heads)


def _hits(path: str, lines: dict[int, str]):
    """(line number, rule, the text that an exception has the digest of)"""
    end, texts = -1, [text.strip() for text in lines.values()]
    for i, (number, text) in enumerate(zip(lines, texts)):
        if i <= end:
            continue
        if _is_key(texts, i):
            end = next((j for j in range(i, min(i + 200, len(texts))) if "-----END " in texts[j]), i)
            while "-----END " not in texts[end] and end + 1 < len(texts) and KEY_LINE.fullmatch(texts[end + 1]):
                end += 1
            yield number, "PEM private key block", "\n".join(texts[i:end + 1])
        elif not path.lower().endswith((".example", ".sample", ".template", ".dist")) and _assigned(text):
            yield number, "secret-named assignment", text
        else:
            for x in _tokens(text):
                yield number, "AWS access key id" if x[:4] in ("AKIA", "ASIA") else "token in a known format", x
```
