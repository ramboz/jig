"""Q5: operator-side credential-injecting TLS proxy for the C3 candidate (125-01b).

The candidate process (inside the deny-default Seatbelt profile) never holds the real GitHub credential:

  * it is given a per-run DUMMY token (TokenMap.dummy_pat) and reaches the network only through this proxy
    (HTTPS_PROXY, the only network-outbound grant of its profile);
  * the proxy terminates TLS with a run-scoped throwaway CA (private key in an operator dir the profile does not grant;
    only the CA certificate is readable by the candidate, trusted via NODE_EXTRA_CA_CERTS and SSL_CERT_FILE: the
    pinned CLI honours either, see evidence/c3/transport-finding.md);
  * it allowlists only the hosts the CLI needs (HOST_PATTERNS) on port 443 and refuses (and logs) everything else;
  * it replaces the dummy Authorization with the real credential on egress, and when the Copilot token exchange
    returns a session token it hands the CLI a DUMMY session token instead and maps it back on later requests;
    every response is scrubbed of the real credential/session tokens;
  * the real credential comes from a CredentialSource and lives only in this process's memory.
"""
from __future__ import annotations

import fnmatch
import http.client
import json
import os
import re
import secrets
import socket
import ssl
import subprocess
import threading
import zlib
from pathlib import Path

OPENSSL = "/usr/bin/openssl"

# Hosts the proxy will CONNECT to (port 443 only). Seed list: api.github.com is the only host the pinned CLI contacts
# before authenticating (proven with the no-credential probe); the Copilot API host family is the token exchange's
# `endpoints.api` (api.githubcopilot.com / api.<plan>.githubcopilot.com). Anything else is refused AND logged: the
# smoke call's receipt lists every refused host, so a needed-but-missing host shows up as a refusal, never as a
# silent widening.
HOST_PATTERNS = ("api.github.com", "api.githubcopilot.com", "api.*.githubcopilot.com")
TOKEN_PATH = "/copilot_internal/v2/token"
# Model-request endpoints: the proxy reads ONLY the `model` field of these POST bodies (never the prompt content).
MODEL_PATH = re.compile(r"(^|/)(chat/completions|responses|messages|completions)$")
_SERVED_MODEL = re.compile(rb'"model"\s*:\s*"([^"\\]{1,100})"')


# Per-host method+path allowlist (nit-free, list-based, reviewable). Everything not listed is refused 403 and logged,
# never forwarded, so the injected operator credential can only ever reach these endpoints.
# Reason: the real `gh auth token` is a full GitHub credential; the CLI needs only Copilot auth/metadata (observed by the
# offline stub probe: /copilot_internal/{user,managed_settings,team_customizations}, /meta) plus the model endpoints
# (/v1/messages was observed in the real smokes and trial on api.enterprise.githubcopilot.com; model calls succeeded there).
ENDPOINT_RULES = (
    ("api.github.com", (("GET", "/copilot_internal/*"),)),
    (("api.githubcopilot.com", "api.*.githubcopilot.com"), (
        ("GET", "/meta"), ("GET", "/models"), ("GET", "/models/*"), ("GET", "/agents"), ("GET", "/agents/*"), ("GET", "/_ping"),
        ("POST", "/chat/completions"), ("POST", "/responses"), ("POST", "/messages"), ("POST", "/completions"),
        # observed in the real --smoke (2026-12-02, api.enterprise.githubcopilot.com): CLI 1.0.115-7 calls Claude models via the
        # Anthropic-style path. Exactly this path; no wildcard, no other /v1/*.
        ("POST", "/v1/messages"))),
)


MAX_DECODED_BODY = 16 * 1024 * 1024  # decode-for-inspection cap (zip-bomb guard); the original bytes are what is forwarded


MAX_REQUEST_BODY = 64 * 1024 * 1024  # read bound for any request body
MAX_HEAD = 64 * 1024  # request head / chunk-size line / trailer bound


def _recv_or_eof(s) -> bytes:
    """recv that maps a TLS EOF without close_notify / a reset to b'' (early EOF); timeouts propagate."""
    try:
        return s.recv(65536)
    except (socket.timeout, TimeoutError):
        raise
    except (ssl.SSLError, ConnectionError):
        return b""


class FramingError(ConnectionError):
    """Malformed/short/oversize request framing: refused (400) and logged, never forwarded."""


class BodyUndecodable(Exception):
    """Raised with a reason class; the model check then fails closed (the request is refused, never forwarded)."""


def _inflate(data: bytes, wbits: int) -> bytes:
    d = zlib.decompressobj(wbits)
    out = d.decompress(data, MAX_DECODED_BODY + 1)
    if len(out) > MAX_DECODED_BODY or d.unconsumed_tail:
        raise BodyUndecodable("decoded-size-limit")
    if not d.eof or d.unused_data:  # truncated stream, or trailing bytes/extra members that the upstream might read differently
        raise zlib.error("truncated-or-trailing")
    return out


def decode_for_inspection(body: bytes, content_encoding: str) -> bytes:
    """Stdlib-only decode of a request body, for model-identity INSPECTION only (never forwarded). Unknown or undecodable
    encodings raise BodyUndecodable(reason) so the caller fails closed."""
    encs = [e.strip().lower() for e in (content_encoding or "").split(",") if e.strip()]
    for enc in reversed(encs):  # encodings are listed in the order applied; undo last-first
        try:
            if enc == "identity":
                continue
            if enc in ("gzip", "x-gzip"):
                body = _inflate(body, 31)
            elif enc == "deflate":
                try:
                    body = _inflate(body, 15)
                except zlib.error:
                    body = _inflate(body, -15)
            elif enc == "zstd":
                try:
                    from compression import zstd  # stdlib in Python 3.14+
                except ImportError:
                    raise BodyUndecodable("undecodable-encoding:zstd-unavailable") from None
                zd = zstd.ZstdDecompressor()
                body = zd.decompress(body, max_length=MAX_DECODED_BODY + 1)
                if len(body) > MAX_DECODED_BODY:
                    raise BodyUndecodable("decoded-size-limit")
                if not zd.eof or zd.unused_data:  # truncated frame, or trailing frames/garbage
                    raise ValueError("truncated-or-trailing")
            else:
                raise BodyUndecodable(f"undecodable-encoding:{re.sub(r'[^a-z0-9.+-]', '?', enc)[:20]}")
        except BodyUndecodable:
            raise
        except Exception:  # noqa: BLE001 - corrupt stream
            raise BodyUndecodable(f"undecodable-encoding:{re.sub(r'[^a-z0-9.+-]', '?', enc)[:20]}") from None
    return body


def inspect_model_body(hdr: dict, body: bytes) -> tuple[object, dict]:
    """(requested model or None, diagnostics). Diagnostics hold framing metadata and a failure-reason class only: never body
    text, never a token; the first two bytes are logged as hex (magic only)."""
    diag = {"content_type": hdr.get("content-type", "")[:80], "content_encoding": hdr.get("content-encoding", "")[:40],
            "transfer_encoding": hdr.get("transfer-encoding", "")[:40], "content_length": hdr.get("content-length", "")[:20],
            "expect": hdr.get("expect", "")[:40], "body_bytes": len(body), "body_magic_hex": body[:2].hex()}
    if not body:
        diag["parse_failure"] = "empty-body"
        return None, diag
    try:
        raw = decode_for_inspection(body, hdr.get("content-encoding", ""))
    except BodyUndecodable as e:
        diag["parse_failure"] = str(e)
        return None, diag
    try:
        obj = json.loads(raw)
    except ValueError:
        diag["parse_failure"] = "json-error"
        return None, diag
    if not isinstance(obj, dict):
        diag["parse_failure"] = "not-dict"
        return None, diag
    if "model" not in obj:
        diag["parse_failure"] = "no-model-key"
        return None, diag
    return obj.get("model"), diag


def endpoint_allowed(host: str, method: str, path: str, rules=ENDPOINT_RULES) -> bool:
    if "#" in path:  # a fragment is never legitimate on the wire; refuse rather than normalize
        return False
    p = path.split("?")[0]
    if not p.startswith("/") or ".." in p or "//" in p or "%" in p or "\\" in p:
        return False
    for hosts, eps in rules:
        pats = (hosts,) if isinstance(hosts, str) else hosts
        if any(fnmatch.fnmatchcase(host.lower(), h) for h in pats) and any(method == m and fnmatch.fnmatchcase(p, pat) for m, pat in eps):
            return True
    return False


class ModelPolicy:
    """Exact model match; only exception is an explicit dated suffix (`<model>-YYYYMMDD`)."""

    def __init__(self, approved: str, others=()):
        self.approved, self.others = approved, frozenset(others)

    @property
    def allowed(self) -> frozenset:
        return self.others | {self.approved}

    def permits(self, model) -> bool:
        if not isinstance(model, str):
            return False
        return any(model == a or re.fullmatch(re.escape(a) + r"-\d{8}", model) for a in self.allowed)


def model_is_auto_or_missing(m) -> bool:
    if not isinstance(m, str) or not m.strip():
        return True
    m = m.strip().lower()
    return m == "auto" or m.startswith("auto-") or m.endswith("-auto") or m == "copilot-auto"


# Closed, exact-string table of served-ID spellings observed for the SAME model (third smoke: requested `claude-sonnet-5.5`, served
# `claude-sonnet-5-5`). Nothing else is equivalent: no family/prefix/normalisation matching, no dated suffix on an alias.
SERVED_ID_EQUIVALENCE = {"claude-sonnet-5.5": frozenset({"claude-sonnet-5-5"}), "claude-opus-5.5": frozenset({"claude-opus-5-5"})}


def served_alias_applied(requested, served) -> bool:
    return isinstance(requested, str) and isinstance(served, str) and served != requested \
        and served in SERVED_ID_EQUIVALENCE.get(requested, frozenset())


def same_model(requested: str, served: str) -> bool:
    """Exact, or served = requested + an explicit dated suffix (-YYYYMMDD), or an exact alias from SERVED_ID_EQUIVALENCE."""
    return served == requested or served_alias_applied(requested, served) or bool(re.fullmatch(re.escape(requested) + r"-\d{8}", served))


def host_allowed(host: str, patterns) -> bool:
    h = host.lower()
    return bool(re.fullmatch(r"[a-z0-9.-]+", h)) and any(fnmatch.fnmatchcase(h, p) for p in patterns)


def new_dummy_pat() -> str:
    """Shape-valid (gho_ + 36 chars) but meaningless token: the candidate's COPILOT_GITHUB_TOKEN."""
    return "gho_" + secrets.token_hex(18)


# ------------------------------------------------------------------ credential sources
class CredentialSource:
    name = "abstract"

    def token(self) -> str | None:  # pragma: no cover - interface
        raise NotImplementedError


class NoCredential(CredentialSource):
    name = "none"

    def token(self) -> str | None:
        return None


class FakeCredential(CredentialSource):
    """Tests and the real-CLI preflight use ONLY this: a made-up string, never a real credential."""
    name = "fake-test-credential"

    def __init__(self, value: str):
        self._v = value

    def token(self) -> str | None:
        return self._v


GH_ENV_TOKENS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")


class GhAuthToken(CredentialSource):
    """Operator-side `gh auth token --hostname github.com --user LOGIN`, invoked once when first asked (the driver
    primes it only after preflight is ready), cached in memory, never written to disk / argv / env of any child.
    The four env-token variables are removed from THIS subprocess's env only, so an ambient GH_TOKEN cannot override the
    explicitly chosen login; no `gh auth switch`/refresh and no global gh state change. stderr is discarded."""
    name = "gh auth token --user"

    def __init__(self, expected_login: str | None = None, cmd=None):
        self.expected_login = expected_login
        self.cmd = tuple(cmd) if cmd else ("gh", "auth", "token", "--hostname", "github.com", "--user", expected_login or "")
        self._tok, self._done = None, False

    @staticmethod
    def clean_env() -> dict:
        return {k: v for k, v in os.environ.items() if k not in GH_ENV_TOKENS}

    def token(self) -> str | None:
        if not self._done:
            self._done = True
            try:
                r = subprocess.run(self.cmd, capture_output=True, text=True, timeout=30, env=self.clean_env())
                self._tok = r.stdout.strip() or None if r.returncode == 0 else None
            except (OSError, subprocess.SubprocessError):
                self._tok = None
        return self._tok


# ------------------------------------------------------------------ dummy <-> real token map
class TokenMap:
    def __init__(self, source: CredentialSource, dummy_pat: str):
        self.source, self.dummy_pat = source, dummy_pat
        self._sess: dict[str, str] = {}  # dummy session token -> real session token
        self._lock = threading.Lock()

    def to_real(self, auth: str | None):
        """-> (real Authorization value | None, kind) with kind in none|pat|session|unknown. Unknown tokens are never
        forwarded (the proxy answers 401): only a token this run minted can be swapped."""
        if not auth:
            return None, "none"
        scheme, _, tok = auth.partition(" ")
        tok = tok.strip()
        if tok == self.dummy_pat:
            real = self.source.token()
            return (f"{scheme} {real}" if real else None), "pat"
        with self._lock:
            real = self._sess.get(tok)
        if real:
            return f"{scheme} {real}", "session"
        return None, "unknown"

    def mint_session(self, real: str) -> str:
        """A dummy that keeps the shape (`k=v;k=v:<hex signature>`) but not the secret parts: tid and signature are
        random. Non-secret metadata (exp, sku, endpoints) is kept so the CLI's own expiry handling still works."""
        dummy = re.sub(r"tid=[^;:]*", "tid=" + secrets.token_hex(8), real)
        dummy = re.sub(r":[0-9a-fA-F]{16,}$", ":" + secrets.token_hex(32), dummy)
        if dummy == real or real in dummy:
            dummy = "dummy-session-" + secrets.token_hex(24)
        with self._lock:
            self._sess[dummy] = real
        return dummy

    def secrets(self) -> list[str]:
        with self._lock:
            out = list(self._sess.values())
        real = self.source.token() if getattr(self.source, "_done", True) else None
        return [s for s in [real, *out] if s]

    def scrub(self, data: bytes) -> bytes:
        for s in self.secrets():
            data = data.replace(s.encode(), self.dummy_pat.encode())
        return data


def redact_text(text: str, secrets_: list[str]) -> str:
    for s in secrets_:
        text = text.replace(s, "<redacted>")
    return text


def redact(obj, secrets_: list[str]):
    """JSON round trip that removes every known real secret (receipt/log hygiene; the candidate never had them)."""
    text = json.dumps(obj)
    for s in secrets_:
        text = text.replace(s, "<redacted>")
    return json.loads(text)


# ------------------------------------------------------------------ upstreams
class RefusingUpstream:
    name = "refusing-stub"

    def __call__(self, host, method, path, headers, body):
        return 403, {"content-type": "application/json"}, b'{"message":"stub upstream: refused"}'


class RealUpstream:
    """Forwards to the real host over TLS verified with the OPERATOR's trust store (outside the sandbox). Streams the
    response. `connect`/`ctx` let a test point it at a local stub server."""
    name = "https-forwarder"
    DROP = {"host", "content-length", "connection", "proxy-connection", "transfer-encoding", "accept-encoding", "keep-alive"}

    def __init__(self, connect=None, ctx: ssl.SSLContext | None = None, timeout: float = 900):
        self.connect, self.ctx, self.timeout = connect, ctx or ssl.create_default_context(), timeout

    def __call__(self, host, method, path, headers, body):
        h = {k: v for k, v in headers.items() if k not in self.DROP}
        h["accept-encoding"] = "identity"
        h["host"] = host
        conn = (_HostBoundConnection(self.connect, host, self.ctx, self.timeout) if self.connect
                else http.client.HTTPSConnection(host, 443, timeout=self.timeout, context=self.ctx))
        conn.request(method, path, body=body or None, headers=h)
        resp = conn.getresponse()
        rh = {k.lower(): v for k, v in resp.getheaders() if k.lower() not in self.DROP and k.lower() != "content-encoding"}
        if resp.getheader("content-encoding") not in (None, "identity"):
            rh["content-encoding"] = resp.getheader("content-encoding")

        def chunks():
            try:
                while True:
                    c = resp.read1(8192)
                    if not c:
                        return
                    yield c
            finally:
                conn.close()

        if path.split("?")[0].startswith(TOKEN_PATH):  # must be parsed whole
            try:
                return resp.status, rh, b"".join(chunks())
            finally:
                conn.close()
        return resp.status, rh, chunks()


class _HostBoundConnection(http.client.HTTPSConnection):
    def __init__(self, connect, host, ctx, timeout):
        super().__init__(host, 443, timeout=timeout, context=ctx)
        self._connect_to = connect

    def connect(self):  # noqa: D102
        raw = socket.create_connection(self._connect_to, self.timeout)
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


# ------------------------------------------------------------------ CA
def _sh(*argv: str) -> None:
    subprocess.run(argv, check=True, capture_output=True)


def mint_ca(d: Path) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    _sh(OPENSSL, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(d / "ca.key"), "-out", str(d / "ca.pem"),
        "-days", "2", "-subj", "/CN=v3poc-c3-proxy-ca", "-addext", "basicConstraints=critical,CA:TRUE",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-addext", "subjectKeyIdentifier=hash")
    os.chmod(d / "ca.key", 0o600)
    return d / "ca.pem"


# ------------------------------------------------------------------ the proxy
class InjectingProxy(threading.Thread):
    def __init__(self, ca_dir: Path, tokens: TokenMap, upstream, allow_hosts, port: int = 0, idle_s: float = 300,
                 endpoint_rules=ENDPOINT_RULES, model_policy: ModelPolicy | None = None, on_violation=None,
                 max_model_requests: int | None = None, flag_model_requests_over: int | None = None):
        super().__init__(daemon=True)
        # max_model_requests: HARD operator cap (smoke only: a tighter safeguard inside the approved 30-credit smoke).
        # flag_model_requests_over: FLAG-ONLY operator observation (trial): never refuses, kills or changes grading;
        # the trial is ended only by the owner-approved 60-min kill and soft 1500-credit cap.
        self.max_model_requests, self.flag_model_requests_over = max_model_requests, flag_model_requests_over
        self._forwarded_models, self._model_attempts, self._count_lock = 0, 0, threading.Lock()
        self.endpoint_rules, self.model_policy, self.on_violation = endpoint_rules, model_policy, on_violation
        self.ca_dir, self.tokens, self.upstream, self.allow_hosts = Path(ca_dir), tokens, upstream, tuple(allow_hosts)
        self.idle_s = idle_s
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", port))
        self.sock.listen(32)
        self.sock.settimeout(0.3)
        self.port = self.sock.getsockname()[1]
        self.log: list[dict] = []
        self._stop_evt = threading.Event()
        self._leaf: dict[str, tuple[str, str]] = {}
        self._lock = threading.Lock()

    def _leaf_for(self, host: str) -> tuple[str, str]:
        with self._lock:
            if host in self._leaf:
                return self._leaf[host]
            d = self.ca_dir
            k, c, csr, ext = d / f"{host}.key", d / f"{host}.crt", d / f"{host}.csr", d / f"{host}.ext"
            ext.write_text(f"subjectAltName=DNS:{host}\nbasicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n"
                           "keyUsage=digitalSignature,keyEncipherment\nauthorityKeyIdentifier=keyid\n")
            _sh(OPENSSL, "req", "-newkey", "rsa:2048", "-nodes", "-keyout", str(k), "-out", str(csr), "-subj", f"/CN={host}")
            _sh(OPENSSL, "x509", "-req", "-in", str(csr), "-CA", str(d / "ca.pem"), "-CAkey", str(d / "ca.key"),
                "-CAcreateserial", "-out", str(c), "-days", "2", "-extfile", str(ext))
            self._leaf[host] = (str(c), str(k))
            return self._leaf[host]

    def run(self):
        while not self._stop_evt.is_set():
            try:
                c, _ = self.sock.accept()
            except (socket.timeout, OSError):
                continue
            threading.Thread(target=self._handle, args=(c,), daemon=True).start()

    @staticmethod
    def _read_head(s: socket.socket, buf: bytes = b"") -> tuple[bytes, bytes] | None:
        while b"\r\n\r\n" not in buf:
            if len(buf) > MAX_HEAD:
                raise FramingError("head-too-large")
            x = s.recv(65536)
            if not x:
                return None
            buf += x
        head, _, rest = buf.partition(b"\r\n\r\n")
        if len(head) > MAX_HEAD:
            raise FramingError("head-too-large")
        return head, rest

    def _handle(self, c: socket.socket):
        s = None
        try:
            c.settimeout(10)
            got = self._read_head(c)
            if not got:
                return
            line = got[0].split(b"\r\n")[0].decode(errors="replace")
            m = re.match(r"CONNECT ([^:\s]+):(\d+) HTTP/1\.[01]$", line)
            if not m or m.group(2) != "443" or not host_allowed(m.group(1), self.allow_hosts):
                self.log.append({"event": "refused", "request_line": line[:80]})
                c.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
                return
            host = m.group(1).lower()
            self.log.append({"event": "connect", "host": host})
            c.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(*self._leaf_for(host))
            try:
                s = ctx.wrap_socket(c, server_side=True)
            except (ssl.SSLError, OSError) as e:
                self.log.append({"event": "tls-handshake-failed", "host": host, "error": type(e).__name__, "reason": str(e)[:120]})
                return
            self.log.append({"event": "tls-established", "host": host})
            s.settimeout(self.idle_s)
            rest = b""
            while True:
                got = self._read_head(s, rest)
                if not got:
                    return
                head, rest = got
                lines = head.decode(errors="replace").split("\r\n")
                hdr = {h.split(":", 1)[0].lower(): h.split(":", 1)[1].strip() for h in lines[1:] if ":" in h}
                if hdr.get("expect", "").lower() == "100-continue" and not rest:
                    s.sendall(b"HTTP/1.1 100 Continue\r\n\r\n")  # otherwise a waiting client never sends its body
                meth, path = lines[0].split(" ")[:2]
                try:
                    body, rest = self._read_body(s, hdr, rest)
                except FramingError as fe:
                    self.log.append({"event": "request", "host": host, "method": meth, "path": path.split("?")[0].split("#")[0][:80],
                                     "refused": f"request framing: {fe}", "framing_error": str(fe), "injected": False,
                                     "framing": {k: hdr.get(k, "")[:40] for k in ("transfer-encoding", "content-length", "expect",
                                                                                   "content-encoding")}})
                    s.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                    return
                self._serve(s, host, meth, path, hdr, body)
        except Exception as e:  # noqa: BLE001 - the proxy must never take the driver down
            self.log.append({"event": "error", "error": type(e).__name__})
        finally:
            for sk in (s, c):
                try:
                    if sk is not None:
                        sk.close()
                except OSError:
                    pass

    @staticmethod
    def _read_body(s, hdr, rest):
        """Bounded, fail-closed body read: an early EOF/timeout, a bad length or a body over MAX_REQUEST_BODY raises FramingError
        (the request is then refused and logged, never forwarded truncated)."""
        te = hdr.get("transfer-encoding", "").lower()
        if te and te.strip() not in ("chunked", "identity"):
            raise FramingError(f"unsupported-transfer-encoding:{re.sub(r'[^a-z0-9,-]', '?', te)[:20]}")
        try:
            if "chunked" in te:
                body = b""
                while True:
                    while b"\r\n" not in rest:
                        if len(rest) > MAX_HEAD:
                            raise FramingError("chunk-line-too-long")
                        x = _recv_or_eof(s)
                        if not x:
                            raise FramingError("early-eof-in-chunked-body")
                        rest += x
                    size_line, _, rest = rest.partition(b"\r\n")
                    if len(size_line) > MAX_HEAD:
                        raise FramingError("chunk-line-too-long")
                    n = int(size_line.split(b";")[0], 16)
                    if n < 0 or len(body) + n > MAX_REQUEST_BODY:
                        raise FramingError("body-too-large")
                    while len(rest) < n + 2:
                        x = _recv_or_eof(s)
                        if not x:
                            raise FramingError("early-eof-in-chunked-body")
                        rest += x
                    if n and rest[n:n + 2] != b"\r\n":
                        raise FramingError("bad-chunk-terminator")
                    body = body + rest[:n]
                    rest = rest[n + 2:] if n else rest  # n == 0: the bytes after the size line are the trailer section
                    if n == 0:
                        while True:  # consume trailers up to the blank line
                            while b"\r\n" not in rest:
                                if len(rest) > MAX_HEAD:
                                    raise FramingError("trailer-too-long")
                                x = _recv_or_eof(s)
                                if not x:
                                    raise FramingError("early-eof-in-chunked-body")
                                rest += x
                            line, _, rest = rest.partition(b"\r\n")
                            if not line:
                                return body, rest
            n = int(hdr.get("content-length", "0") or 0)
        except ValueError:
            raise FramingError("bad-length-or-chunk-size") from None
        except (socket.timeout, TimeoutError):
            raise FramingError("timeout-reading-body") from None
        if n < 0 or n > MAX_REQUEST_BODY:
            raise FramingError("body-too-large")
        try:
            while len(rest) < n:
                x = _recv_or_eof(s)
                if not x:
                    raise FramingError("early-eof-short-body")
                rest += x
        except (socket.timeout, TimeoutError):
            raise FramingError("timeout-reading-body") from None
        return rest[:n], rest[n:]

    def _serve(self, s, host, meth, path, hdr, body):
        real_auth, kind = self.tokens.to_real(hdr.get("authorization"))
        npath = path.split("#")[0].split("?")[0]  # the one normalized value: allowlist, model check and token-path check all use it
        entry = {"event": "request", "host": host, "method": meth, "path": npath[:80],
                 "client_auth_kind": kind, "injected": bool(real_auth)}
        self.log.append(entry)
        if not endpoint_allowed(host, meth, path, self.endpoint_rules):
            entry["refused"] = "endpoint not allowlisted (method/path)"
            entry["injected"] = False
            s.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            return
        if kind == "unknown" or (kind in ("pat", "session") and not real_auth):
            entry["refused"] = "unknown token" if kind == "unknown" else "no operator credential available"
            s.sendall(b'HTTP/1.1 401 Unauthorized\r\nContent-Length: 0\r\n\r\n')
            return
        if meth == "POST" and MODEL_PATH.search(npath):
            req_model, diag = inspect_model_body(hdr, body)
            entry["body_diagnostics"] = diag
            entry["model_request"] = True
            entry["requested_model"] = req_model[:100] if isinstance(req_model, str) else None
            outside = (self.model_policy is not None and not model_is_auto_or_missing(req_model)
                       and not self.model_policy.permits(req_model))
            if model_is_auto_or_missing(req_model) or outside:
                pf = diag.get("parse_failure", "")
                entry["refused"] = ("model identity: model outside the allowed set" if outside
                                    else f"model identity: request body undecodable for inspection ({pf})"
                                    if pf.startswith(("undecodable", "decoded-size")) else "model identity: auto, empty or missing model")
                entry["model_identity_violation"] = True
                if self.on_violation:
                    try:
                        self.on_violation(dict(entry))
                    except Exception:  # noqa: BLE001
                        pass
                msg = b'{"message":"refused: model must be explicit (no auto)"}'
                s.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Type: application/json\r\n"
                          + f"Content-Length: {len(msg)}\r\n\r\n".encode() + msg)
                return
        if entry.get("model_request"):
            with self._count_lock:
                self._model_attempts += 1
                over = self.max_model_requests is not None and self._model_attempts > self.max_model_requests
                if not over:
                    self._forwarded_models += 1  # always counted, capped or not
                    if self.flag_model_requests_over is not None and self._forwarded_models > self.flag_model_requests_over:
                        entry["ceiling_exceeded"] = True  # flag only: still forwarded
            if over:
                entry["refused"] = f"operator smoke cap: more than {self.max_model_requests} model requests"
                entry["ceiling_reached"] = True
                if self.on_violation:
                    try:
                        self.on_violation(dict(entry))
                    except Exception:  # noqa: BLE001
                        pass
                s.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
                return
        if real_auth:
            hdr["authorization"] = real_auth
        status, rh, rb = self.upstream(host, meth, path, hdr, body)
        rh = {k: v for k, v in rh.items() if k.lower() not in ("content-length", "transfer-encoding", "connection")}
        if npath.startswith(TOKEN_PATH) and status == 200 and isinstance(rb, (bytes, bytearray)):
            try:
                obj = json.loads(rb)
                if isinstance(obj.get("token"), str):
                    obj["token"] = self.tokens.mint_session(obj["token"])
                    rb = json.dumps(obj).encode()
                    entry["session_token_substituted"] = True
                    ep = (obj.get("endpoints") or {}).get("api")
                    if ep:
                        entry["token_endpoints_api"] = str(ep)[:80]
            except ValueError:
                pass
        if entry.get("model_request") and isinstance(rb, (bytes, bytearray)):
            m = _SERVED_MODEL.search(bytes(rb)[:65536])
            entry["served_model"] = m.group(1).decode(errors="replace") if m else None
        head = f"HTTP/1.1 {status} X\r\n" + "".join(f"{k}: {v}\r\n" for k, v in rh.items())
        if isinstance(rb, (bytes, bytearray)):
            rb = self.tokens.scrub(bytes(rb))
            s.sendall(head.encode() + f"Content-Length: {len(rb)}\r\n\r\n".encode() + rb)
            return
        s.sendall(head.encode() + b"Transfer-Encoding: chunked\r\n\r\n")
        peeked = 0
        for ch in rb:
            if entry.get("model_request") and "served_model" not in entry and peeked < 3:
                peeked += 1  # the served model rides in the first SSE chunks; look at the first three only
                m = _SERVED_MODEL.search(ch)
                if m:
                    entry["served_model"] = m.group(1).decode(errors="replace")
            ch = self.tokens.scrub(ch)
            if ch:
                s.sendall(f"{len(ch):x}\r\n".encode() + ch + b"\r\n")
        s.sendall(b"0\r\n\r\n")

    def model_identity(self) -> dict:
        reqs = [e for e in self.log if e.get("model_request")]
        requested = sorted({e["requested_model"] for e in reqs if e.get("requested_model")})
        served = sorted({e["served_model"] for e in reqs if e.get("served_model")})
        refused = [e for e in reqs if e.get("model_identity_violation")]
        mismatch = [{"requested": e["requested_model"], "served": e["served_model"]} for e in reqs
                    if e.get("requested_model") and e.get("served_model") is not None
                    and not same_model(e["requested_model"], e["served_model"])]
        unobserved = sum(1 for e in reqs if e.get("served_model") is None)
        applied = sorted({(e["requested_model"], e["served_model"]) for e in reqs
                          if served_alias_applied(e.get("requested_model"), e.get("served_model"))})
        pol = self.model_policy
        outside = sorted(m for m in requested if pol is not None and not pol.permits(m))
        return {"model_requests": len(reqs), "requested_models": requested, "served_models": served,
                "refused_auto_or_missing_or_outside": len(refused), "refused_auto_or_missing": len(refused),
                "requested_outside_allowed_set": outside, "served_differs_from_requested": mismatch,
                "served_model_unobserved": unobserved,
                "served_id_equivalence_applied": [{"requested": a, "served": b} for a, b in applied],
                "served_id_equivalence_table": {k: sorted(v) for k, v in SERVED_ID_EQUIVALENCE.items()},
                "approved_model_requested": bool(pol and pol.approved in requested),
                "allowed_models": sorted(pol.allowed) if pol else None,
                "fallback_or_auto_observed": bool(refused or mismatch or outside),
                "forwarded_model_requests": self._forwarded_models, "model_request_attempts": self._model_attempts,
                "hard_cap": self.max_model_requests, "ceiling": self.max_model_requests,
                "ceiling_reached": any(e.get("ceiling_reached") for e in reqs),
                "flag_over": self.flag_model_requests_over,
                "ceiling_exceeded": any(e.get("ceiling_exceeded") for e in reqs)}

    def close(self):
        self._stop_evt.set()
        try:
            self.sock.close()
        except OSError:
            pass
