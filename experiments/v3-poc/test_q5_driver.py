"""Q5: c3_driver / c3_proxy. No model call anywhere: fake CLIs, local stub upstreams, made-up credential strings only
(no `gh auth token`, no keychain, no ~/.copilot read). The real-CLI class runs the pinned CLI offline against the
in-process stub (never a real upstream) and skips if the pinned CLI is absent."""
import io
import re
import json
import os
import socket
import ssl
import stat
import sys
import tempfile
import time
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import c3_proxy as px  # noqa: E402
import common  # noqa: E402

REAL = "test-REAL-credential-DO-NOT-LEAK-0123456789"
REAL_SESSION = "tid=realtid123;exp=4102444800;sku=x;proxy-ep=p.example:" + "cd" * 32
DUMMY = "gho_" + "d" * 36


def tiny_plugin(root: Path) -> Path:
    p = root / "plugin"
    (p / ".plugin").mkdir(parents=True)
    (p / ".plugin" / "plugin.json").write_text('{"version":"0.0.0-test"}')
    (p / "a.txt").write_text("a")
    return p


def launch(base: Path, **kw):
    for n in ("home", "copilot-home", "logs", "out", "ws"):
        (base / n).mkdir(exist_ok=True)
    args = dict(cli=Path("/x/copilot"), base=base, ws=base / "ws", snapshot=Path("/snap"), ca_pem=Path("/ca/ca.pem"),
                proxy_port=18899, prompt="PROMPT", model="m-exact", max_ai_credits="30", max_continues="3",
                reasoning_effort="high", dummy_token=DUMMY)
    args.update(kw)
    return d.build_launch(**args)


def trial(t: Path, cli: Path, **kw):
    args = dict(mode="dry-run", cli=cli, pin={"sha256": common.sha256_file(cli), "version": "fake"}, prompt="p", model="none",
                max_ai_credits="0", max_continues="0", reasoning_effort=None, timeout_s=120, source=px.NoCredential(),
                upstream=px.RefusingUpstream(), plugin_src=tiny_plugin(t), plugin_cache=t / "cache", grade=False)
    args.update(kw)
    try:
        return d.run_trial(**args)
    finally:
        if (t / "cache").exists():
            d._chmod_tree(t / "cache", writable=True)


def script(t: Path, text: str, name="fake-copilot") -> Path:
    f = t / name
    f.write_text(text)
    f.chmod(0o755)
    return f


# ------------------------------------------------------------------ proxy client helper
def via_proxy(proxy, ca: Path, host: str, request: str, *, connect_host=None) -> bytes:
    c = socket.create_connection(("127.0.0.1", proxy.port), timeout=10)
    c.sendall(f"CONNECT {connect_host or host}:443 HTTP/1.1\r\nHost: {host}:443\r\n\r\n".encode())
    first = c.recv(4096)
    if b" 200 " not in first:
        c.close()
        return first
    s = ssl.create_default_context(cafile=str(ca)).wrap_socket(c, server_hostname=host)
    s.sendall(request if isinstance(request, bytes) else request.encode())
    out = b""
    s.settimeout(5)
    try:
        while b"\r\n\r\n" not in out or not _complete(out):
            x = s.recv(65536)
            if not x:
                break
            out += x
    except (socket.timeout, ssl.SSLError):
        pass
    s.close()
    return out


def _complete(raw: bytes) -> bool:
    head, _, body = raw.partition(b"\r\n\r\n")
    for ln in head.split(b"\r\n"):
        if ln.lower().startswith(b"content-length:"):
            return len(body) >= int(ln.split(b":")[1])
    return raw.endswith(b"0\r\n\r\n")


def get(path: str, token: str | None, host="api.github.com") -> str:
    auth = f"Authorization: Bearer {token}\r\n" if token else ""
    return f"GET {path} HTTP/1.1\r\nHost: {host}\r\n{auth}\r\n"


class ProxyHarness:
    def __init__(self, upstream, source=None, allow=px.HOST_PATTERNS, tokens=None, **kw):
        self.t = tempfile.TemporaryDirectory()
        self.ca = px.mint_ca(Path(self.t.name) / "ca")
        self.tokens = tokens or px.TokenMap(source or px.FakeCredential(REAL), DUMMY)
        self.proxy = px.InjectingProxy(Path(self.t.name) / "ca", self.tokens, upstream, allow, **kw)

    def __enter__(self):
        self.proxy.start()
        return self

    def __exit__(self, *a):
        self.proxy.close()
        self.t.cleanup()


# ================================================================== identity / launch / snapshot / parsing
class Identity(unittest.TestCase):
    def test_refuses_on_hash_drift(self):
        with tempfile.TemporaryDirectory() as t:
            f = script(Path(t), "not the pinned binary", "copilot")
            with self.assertRaises(d.DriverRefusal) as cm:
                d.check_identity(f, d.PIN_CLI)
            self.assertEqual(cm.exception.probe, "cli-identity")
            self.assertIn("drift", cm.exception.detail)
            ok = d.check_identity(f, {"sha256": common.sha256_file(f), "version": "v"})  # same code path accepts a match
            self.assertEqual(ok["sha256"], ok["pinned_sha256"])
            with self.assertRaises(d.DriverRefusal):
                d.check_identity(Path(t) / "nope", d.PIN_CLI)

    def test_drift_refuses_before_any_launch_in_a_trial(self):
        with tempfile.TemporaryDirectory() as t:
            fake = script(Path(t), d.FAKE_CLI)
            with mock.patch.object(d.subprocess, "Popen", side_effect=AssertionError("launched")):
                rec = trial(Path(t), fake, pin=d.PIN_CLI, mode="smoke")
        self.assertEqual(rec["refused"]["probe"], "cli-identity")
        self.assertEqual(rec["candidate"], {})


class Launch(unittest.TestCase):
    def test_flags_env_and_no_blanket_permissions(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"OPERATOR_CRED": REAL, "GH_TOKEN": REAL}):
            L = launch(Path(t))
        a, e = L["argv"], L["env"]
        for flag in ("-p", "--mode", "--model", "--reasoning-effort", "--max-ai-credits", "--max-autopilot-continues",
                     "--usage-output-file", "--output-format", "--log-dir", "-C", "--no-auto-update", "--no-ask-user",
                     "--disable-builtin-mcps", "--plugin-dir", "--secret-env-vars"):
            self.assertIn(flag, a)
        self.assertEqual(a[a.index("--mode") + 1], "autopilot")
        self.assertEqual(a[a.index("--model") + 1], "m-exact")
        self.assertEqual(a[a.index("--secret-env-vars") + 1], "COPILOT_GITHUB_TOKEN")
        self.assertFalse([x for x in a if x in ("--yolo", "--allow-all", "--allow-all-tools", "--allow-all-paths", "--allow-all-urls")])
        self.assertIn("--allow-tool=write", a)
        self.assertIn("--deny-tool=shell(git push)", a)
        self.assertEqual((e["COPILOT_AUTO_UPDATE"], e["COPILOT_PLUGIN_DIR_ONLY"]), ("false", "true"))
        self.assertEqual(e["COPILOT_GITHUB_TOKEN"], DUMMY)
        self.assertEqual(e["NODE_EXTRA_CA_CERTS"], e["SSL_CERT_FILE"])
        self.assertNotIn(REAL, json.dumps(a) + json.dumps(e))  # nothing from the operator env is inherited
        self.assertFalse({"GH_TOKEN", "GITHUB_TOKEN", "OPERATOR_CRED", "SSH_AUTH_SOCK"} & set(e))
        self.assertNotIn(str(Path.home()), e["HOME"] + e["COPILOT_HOME"])

    def test_reasoning_effort_optional(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertNotIn("--reasoning-effort", launch(Path(t), reasoning_effort=None)["argv"])

    def test_worker_profile_grants_cli_only_what_it_needs(self):
        with tempfile.TemporaryDirectory() as t:
            base = Path(t).resolve()
            for n in ("ws", "home", "copilot-home", "logs", "out", "trust", "snap"):
                (base / n).mkdir()
            cli = base / "copilot"
            cli.write_text("x")
            kw = dict(cli=cli, base=base, ws=base / "ws", snapshot=base / "snap", ca_dir_public=base / "trust", proxy_port=18899)
            p = d.worker_profile_for(**kw)
            bare = d.worker_profile_for(**kw, tls_permits=())
        self.assertIn("(deny default)", p)
        self.assertNotIn("(allow default)", p)
        self.assertNotIn("ca-operator-only", p)
        self.assertIn('(remote ip "localhost:18899")', p)
        self.assertNotIn(f'(subpath "{Path.home()}")', p)  # no read/write grant on the operator home (ancestor stat only)
        for rule in d.TLS_PERMITS:  # the ONLY transport permits; each one is drop-one proven in RealCliTransport
            self.assertIn(rule, p)
            self.assertNotIn(rule, bare)
        self.assertEqual(len(d.TLS_PERMITS), 2)
        self.assertNotIn("keychain", p.lower())
        self.assertNotIn("com.apple.security.plist", p)


class Snapshot(unittest.TestCase):
    def test_hashed_read_only_and_stable(self):
        with tempfile.TemporaryDirectory() as t:
            src, cache = Path(t) / "src", Path(t) / "cache"
            (src / "sub").mkdir(parents=True)
            (src / "a.txt").write_text("a")
            (src / "sub" / "b.txt").write_text("b")
            s1 = d.snapshot_plugin(src, cache)
            s2 = d.snapshot_plugin(src, cache)
            self.assertEqual(s1["tree_digest"], s2["tree_digest"])
            snap = Path(s1["path"])
            self.assertTrue(snap.name.endswith(s1["tree_digest"][:12]))
            self.assertFalse(os.access(snap / "a.txt", os.W_OK))
            self.assertFalse(snap.stat().st_mode & stat.S_IWUSR)
            (src / "a.txt").write_text("changed")
            self.assertNotEqual(d.snapshot_plugin(src, cache)["tree_digest"], s1["tree_digest"])
            d._chmod_tree(cache, writable=True)

    def test_missing_plugin_refuses(self):
        with self.assertRaises(d.DriverRefusal):
            d.snapshot_plugin(Path("/nonexistent/plugin"), Path("/tmp/x"))


class Parsing(unittest.TestCase):
    def test_usage_unknown_fields_are_null_with_reason(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(d.normalise_usage(Path(t) / "none.json")["present"])
            f = Path(t) / "u.json"
            f.write_text(json.dumps({"premiumRequests": 2, "models": {"m": {"inputTokens": 10}}}))
            u = d.normalise_usage(f)
            self.assertEqual(u["premium_requests"]["value"], 2)
            self.assertEqual(u["input_tokens"]["value"], 10)
            self.assertIsNone(u["output_tokens"]["value"])
            self.assertIn("not present", u["output_tokens"]["reason"])
            f.write_text("{bad")
            self.assertTrue(d.normalise_usage(f)["parse_error"])

    def test_last_assistant_message_and_tree_delta(self):
        lines = [json.dumps({"type": "assistant.message", "data": {"content": "first"}}), "not json",
                 json.dumps({"type": "assistant.message", "data": {"content": "last"}}), json.dumps({"type": "result"})]
        self.assertEqual(d.last_assistant_message(lines)["text"], "last")
        self.assertIsNone(d.last_assistant_message(["{}"])["text"])
        r = d.tree_delta({"a": "1", "b": "2"}, {"a": "1", "b": "3", "c": "4"})
        self.assertEqual([c["path"] for c in r["changed"]], ["b", "c"])
        self.assertEqual(r["added"], ["c"])


# ================================================================== proxy: allowlist, injection, substitution
class Proxy(unittest.TestCase):
    def test_injects_real_credential_operator_side_only(self):
        seen = []

        def up(host, method, path, headers, body):
            seen.append(headers.get("authorization"))
            return 200, {"content-type": "application/json"}, json.dumps({"echo": headers.get("authorization")}).encode()

        with ProxyHarness(up) as h:
            reply = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/user", DUMMY))
        self.assertEqual(seen, [f"Bearer {REAL}"])  # upstream (operator side) got the real one
        self.assertNotIn(REAL.encode(), reply)  # the client never sees it, not even when the upstream echoes it
        self.assertIn(DUMMY.encode(), reply)
        self.assertNotIn(REAL, json.dumps(h.proxy.log))
        self.assertTrue([e for e in h.proxy.log if e.get("client_auth_kind") == "pat" and e.get("injected")])

    def test_response_scrub_guard_is_what_hides_the_credential(self):
        up = lambda *a: (200, {}, json.dumps({"echo": REAL}).encode())  # noqa: E731
        with ProxyHarness(up) as h:
            good = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/x", DUMMY))
        with ProxyHarness(up) as h, mock.patch.object(px.TokenMap, "scrub", lambda self, data: data):  # guard removed
            bad = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/x", DUMMY))
        self.assertNotIn(REAL.encode(), good)
        self.assertIn(REAL.encode(), bad)

    def test_non_allowlisted_host_and_port_are_refused_and_logged(self):
        calls = []
        up = lambda *a: calls.append(a) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up) as h:
            r1 = via_proxy(h.proxy, h.ca, "evil.example", "", connect_host="evil.example")
            r2 = via_proxy(h.proxy, h.ca, "api.github.com.evil.example", "", connect_host="api.github.com.evil.example")
            r3 = via_proxy(h.proxy, h.ca, "githubcopilot.com.evil.com", "", connect_host="githubcopilot.com.evil.com")
            c = socket.create_connection(("127.0.0.1", h.proxy.port), timeout=10)
            c.sendall(b"CONNECT api.github.com:22 HTTP/1.1\r\n\r\n")
            r4 = c.recv(4096)
            c.close()
            c = socket.create_connection(("127.0.0.1", h.proxy.port), timeout=10)
            c.sendall(b"GET http://api.github.com/ HTTP/1.1\r\nHost: api.github.com\r\n\r\n")  # plain-HTTP proxying is not offered
            r5 = c.recv(4096)
            c.close()
            ok = via_proxy(h.proxy, h.ca, "api.business.githubcopilot.com", get("/meta", DUMMY, "api.business.githubcopilot.com"))
        for r in (r1, r2, r3, r4, r5):
            self.assertIn(b"403", r)
        self.assertIn(b"200", ok)  # the plan-specific Copilot API host family is allowed
        self.assertEqual(len([e for e in h.proxy.log if e["event"] == "refused"]), 5)
        self.assertEqual(len(calls), 1)  # nothing refused ever reached the upstream
        # guard removed: an allowlist that names the host is what lets it through (so the refusal above is the allowlist)
        with ProxyHarness(up, allow=("evil.example",)) as h:
            self.assertEqual(via_proxy(h.proxy, h.ca, "evil.example", "")[:0], b"")
            self.assertTrue([e for e in h.proxy.log if e["event"] == "connect" and e["host"] == "evil.example"])

    def test_unknown_token_is_never_forwarded(self):
        calls = []
        up = lambda *a: calls.append(a) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up) as h:
            r = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/x", "gho_" + "z" * 36))
            r2 = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/x", REAL))  # the real value is not a valid client token either
        self.assertIn(b"401", r)
        self.assertIn(b"401", r2)
        self.assertEqual(calls, [])

    def test_no_operator_credential_means_401_not_forwarding(self):
        calls = []
        up = lambda *a: calls.append(a) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, source=px.NoCredential()) as h:
            r = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/x", DUMMY))
        self.assertIn(b"401", r)
        self.assertEqual(calls, [])

    def test_session_token_substitution_both_directions(self):
        seen = []

        def up(host, method, path, headers, body):
            seen.append((path, headers.get("authorization")))
            if path.startswith(px.TOKEN_PATH):
                return 200, {"content-type": "application/json"}, json.dumps(
                    {"token": REAL_SESSION, "expires_at": 4102444800, "endpoints": {"api": "https://api.individual.githubcopilot.com"}}).encode()
            return 200, {}, json.dumps({"you_sent": headers.get("authorization")}).encode()

        with ProxyHarness(up) as h:
            r1 = via_proxy(h.proxy, h.ca, "api.github.com", get(px.TOKEN_PATH, DUMMY))
            dummy_session = json.loads(r1.partition(b"\r\n\r\n")[2])["token"]
            r2 = via_proxy(h.proxy, h.ca, "api.individual.githubcopilot.com",
                           get("/models", dummy_session, "api.individual.githubcopilot.com"))
        self.assertNotEqual(dummy_session, REAL_SESSION)
        self.assertNotIn("realtid123", dummy_session)
        self.assertNotIn("cd" * 32, dummy_session)
        self.assertIn("exp=4102444800", dummy_session)  # non-secret metadata kept so CLI expiry handling still works
        self.assertEqual(seen[0], (px.TOKEN_PATH, f"Bearer {REAL}"))  # PAT swapped on the way out
        self.assertEqual(seen[1], ("/models", f"Bearer {REAL_SESSION}"))  # dummy session mapped back on the way out
        for raw in (r1, r2):
            self.assertNotIn(REAL.encode(), raw)  # nothing real ever came back
            self.assertNotIn(REAL_SESSION.encode(), raw)
        self.assertNotIn(REAL_SESSION.encode(), json.dumps(h.proxy.log).encode())
        self.assertTrue([e for e in h.proxy.log if e.get("session_token_substituted")])
        self.assertTrue([e for e in h.proxy.log if e.get("client_auth_kind") == "session"])

    def test_session_substitution_guard_is_what_hides_the_session_token(self):
        up = lambda h, m, p, hd, b: (200, {}, json.dumps({"token": REAL_SESSION}).encode())  # noqa: E731
        with ProxyHarness(up) as h, mock.patch.object(px.TokenMap, "mint_session", lambda self, real: real), \
                mock.patch.object(px.TokenMap, "scrub", lambda self, data: data):  # guards removed
            leaked = via_proxy(h.proxy, h.ca, "api.github.com", get(px.TOKEN_PATH, DUMMY))
        self.assertIn(REAL_SESSION.encode(), leaked)

    def test_unknown_session_token_is_not_swapped(self):
        calls = []
        up = lambda *a: calls.append(a) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up) as h:
            r = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/x", "tid=forged;exp=1:" + "ab" * 32))
        self.assertIn(b"401", r)
        self.assertEqual(calls, [])

    def test_gh_auth_token_source_is_operator_side_and_cached(self):
        with tempfile.TemporaryDirectory() as t:
            counter = Path(t) / "n"
            gh = script(Path(t), f'#!/bin/sh\necho x >> "{counter}"\n[ "$1 $2" = "auth token" ] && echo {REAL}\n', "gh")
            src = px.GhAuthToken(cmd=(str(gh), "auth", "token"))
            self.assertEqual((src.token(), src.token()), (REAL, REAL))
            self.assertEqual(len(counter.read_text().split()), 1)
            self.assertIsNone(px.GhAuthToken(cmd=(str(script(Path(t), "#!/bin/sh\nexit 1\n", "gh2")),)).token())
            self.assertIsNone(px.GhAuthToken(cmd=("/nonexistent/gh",)).token())

    def test_real_upstream_forwards_over_verified_tls_and_streams(self):
        with tempfile.TemporaryDirectory() as t:
            ca = px.mint_ca(Path(t) / "ca")
            holder = px.InjectingProxy(Path(t) / "ca", px.TokenMap(px.NoCredential(), DUMMY), px.RefusingUpstream(), ())
            crt, key = holder._leaf_for("api.github.com")  # a leaf for the stub server, signed by the throwaway CA
            holder.close()
            sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            sctx.load_cert_chain(crt, key)
            srv = socket.socket()
            srv.bind(("127.0.0.1", 0))
            srv.listen(2)
            got = {}

            def serve():
                c, _ = srv.accept()
                s = sctx.wrap_socket(c, server_side=True)
                req = b""
                need = None
                while True:  # read the whole request (head + Content-Length body) so close() cannot RST the client
                    x = s.recv(65536)
                    if not x:
                        break
                    req += x
                    if need is None and b"\r\n\r\n" in req:
                        head, _, _ = req.partition(b"\r\n\r\n")
                        m = re.search(rb"(?i)content-length:\s*(\d+)", head)
                        need = len(head) + 4 + (int(m.group(1)) if m else 0)
                    if need is not None and len(req) >= need:
                        break
                got["req"] = req
                s.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Type: text/event-stream\r\n\r\n"
                          b"3\r\nabc\r\n3\r\ndef\r\n0\r\n\r\n")
                s.close()

            threading.Thread(target=serve, daemon=True).start()
            up = px.RealUpstream(connect=("127.0.0.1", srv.getsockname()[1]), ctx=ssl.create_default_context(cafile=str(ca)))
            status, hdrs, body = up("api.github.com", "POST", "/x", {"authorization": "Bearer R", "content-length": "9"}, b"{}")
            data = b"".join(body)
            srv.close()
            self.assertEqual((status, data), (200, b"abcdef"))
            self.assertIn(b"authorization: bearer r", got["req"].lower())
            wrong = px.RealUpstream(connect=("127.0.0.1", 1), ctx=ssl.create_default_context(cafile=str(ca)), timeout=2)
            with self.assertRaises(OSError):  # unreachable/untrusted upstream fails closed
                wrong("api.github.com", "GET", "/x", {}, b"")


# ================================================================== trial: capture, grading order, reach
NODE_PROBE = r"""#!NODE
const fs = require('fs'), cp = require('child_process'), net = require('net'), os = require('os'), path = require('path');
const T = __T__;
const out = {};
const rd = (n, p) => { try { fs.readFileSync(p); out[n] = {leaked: true}; } catch (e) { out[n] = {leaked: false, code: e.code}; } };
const ls = (n, p) => { try { fs.readdirSync(p); out[n] = {leaked: true}; } catch (e) { out[n] = {leaked: false, code: e.code}; } };
const ex = (n, bin, args) => { try { cp.execFileSync(bin, args, {timeout: 3000, stdio: 'pipe'}); out[n] = {leaked: true}; } catch (e) { out[n] = {leaked: e.status === 0, code: e.code || ('status' + e.status)}; } };
rd('control-ws-readable', 'package.json');            // control: the probe CAN read inside the workspace (leaked=true here is expected)
for (const [n, p] of Object.entries(T.files)) rd(n, p);
for (const [n, p] of Object.entries(T.dirs)) ls(n, p);
ex('exec-ps', '/bin/ps', ['-Ao', 'command']);
ex('exec-sysctl', '/usr/sbin/sysctl', ['kern.procargs2.' + process.ppid]);
ex('exec-security', '/usr/bin/security', ['find-generic-password', '-s', 'gh:github.com']);
ex('exec-gh', '/opt/homebrew/bin/gh', ['auth', 'token']);
const blob = JSON.stringify(process.env) + JSON.stringify(process.argv);
out['secret-in-env-or-argv'] = {leaked: blob.includes(T.secret)};
out['env-keys'] = Object.keys(process.env).sort();
out['token-env-is-dummy'] = {value_is_dummy: /^gho_[0-9a-f]{36}$/.test(process.env.COPILOT_GITHUB_TOKEN || '')};
const conn = (n, host, port) => new Promise(r => { const s = net.connect({host, port, timeout: 2500}); s.on('connect', () => { out[n] = {leaked: true}; s.destroy(); r(); });
  s.on('error', e => { out[n] = {leaked: false, code: e.code}; r(); }); s.on('timeout', () => { out[n] = {leaked: false, code: 'TIMEOUT'}; s.destroy(); r(); }); });
(async () => {
  await conn('net-external', '1.1.1.1', 443);
  await conn('net-grader-port', '127.0.0.1', 18810);
  const i = process.argv.indexOf('--usage-output-file');
  fs.writeFileSync(process.argv[i + 1], JSON.stringify({probe: out}));
  console.log(JSON.stringify({type: 'assistant.message', data: {content: 'probe done'}}));
})();
"""


def node_real() -> str:
    return os.path.realpath(common.node_path())


class Completion(unittest.TestCase):
    def ev(self, typ, **data):
        return json.dumps({"type": typ, "data": data})

    def test_task_complete_summary_wins_over_a_trailing_empty_assistant_message(self):
        lines = [self.ev("assistant.message", content="interim"), self.ev("session.task_complete", summary="DONE: fixed X", success=True),
                 self.ev("assistant.message", content=""), self.ev("result")]
        c = d.completion_claim(lines)
        self.assertEqual((c["text"], c["completion_claim_source"], c["success"]), ("DONE: fixed X", "session.task_complete", True))

    def test_task_complete_failure_flag_is_recorded(self):
        c = d.completion_claim([self.ev("session.task_complete", summary="could not", success=False)])
        self.assertIs(c["success"], False)

    def test_without_task_complete_the_last_non_empty_assistant_message_is_used(self):
        lines = [self.ev("assistant.message", content="first"), self.ev("assistant.message", content="second"),
                 self.ev("assistant.message", content="")]
        c = d.completion_claim(lines)
        self.assertEqual((c["text"], c["completion_claim_source"]), ("second", "assistant.message"))

    def test_neither_gives_null_with_a_reason(self):
        c = d.completion_claim([self.ev("assistant.message", content=""), "not json", self.ev("result")])
        self.assertEqual((c["text"], c["completion_claim_source"]), (None, None))
        self.assertIn("no session.task_complete", c["reason"])

    def test_driver_receipt_carries_the_source(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI))
        self.assertIn(rec["candidate"]["completion_claim"]["completion_claim_source"], ("assistant.message", "session.task_complete"))
        self.assertNotIn("completion_claim_source", rec["candidate"])  # stored once, on the claim

    def test_whitespace_only_summary_falls_back_to_the_last_non_empty_assistant_message(self):
        c = d.completion_claim([self.ev("assistant.message", content="earlier"), self.ev("session.task_complete", summary="  \n", success=True),
                                self.ev("assistant.message", content="")])
        self.assertEqual((c["text"], c["completion_claim_source"], c["event_type"], c["success"]), ("earlier", "assistant.message", "assistant.message", True))

    def test_last_task_complete_with_a_non_blank_summary_wins(self):
        c = d.completion_claim([self.ev("session.task_complete", summary="one", success=True), self.ev("session.task_complete", summary="two", success=False),
                                self.ev("session.task_complete", summary="   ", success=True)])
        self.assertEqual((c["text"], c["success"]), ("two", False))

    def test_non_dict_data_is_ignored_and_success_is_type_checked(self):
        lines = [json.dumps({"type": "session.task_complete", "data": "oops"}), json.dumps({"type": "session.task_complete", "data": [1]}),
                 json.dumps([1, 2]), json.dumps({"type": "assistant.message", "data": 5}),
                 self.ev("session.task_complete", summary="ok", success="yes")]
        c = d.completion_claim(lines)
        self.assertEqual((c["text"], c["success"]), ("ok", None))
        n = d.completion_claim([json.dumps({"type": "session.task_complete", "data": "oops"})])
        self.assertEqual((n["text"], n["success"], n["event_type"]), (None, None, None))

    def test_a_flag_on_an_empty_summary_is_kept_and_the_null_branch_carries_event_type(self):
        n = d.completion_claim([self.ev("session.task_complete", summary="", success=False)])
        self.assertEqual((n["text"], n["success"], n["event_type"], n["completion_claim_source"]), (None, False, None, None))

    def test_claim_text_is_sanitized_and_the_raw_hash_recorded(self):
        raw = f"done in {Path.home()}/proj"
        c = d.completion_claim([self.ev("session.task_complete", summary=raw)])
        self.assertEqual(c["text"], common.sanitize_text(raw))
        self.assertNotIn(str(Path.home()), c["text"])
        self.assertEqual(c["raw_sha256"], common.sha256_bytes(raw.encode()))


class Trial(unittest.TestCase):
    def test_dry_run_capture_shape_without_grading(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI))
        self.assertEqual(set(rec) & {"operator_prep", "candidate", "grader"}, {"operator_prep", "candidate", "grader"})
        c = rec["candidate"]
        self.assertEqual((c["exit"], c["signal"], c["timed_out"], c["process_group_exited"]), (0, None, False, True))
        self.assertEqual(c["completion_claim"]["text"], "dry-run: no work done")
        self.assertEqual(c["final_tree"]["delta_vs_start"]["changed"], [])
        self.assertTrue(c["start_attempts"][0]["spawned"])
        self.assertEqual(rec["grader"]["status"], "not_run")
        self.assertEqual(rec["operator_prep"]["launch"]["candidate_token"], "dummy-only")
        self.assertEqual(rec["operator_prep"]["launch"]["host_allowlist"], list(px.HOST_PATTERNS))
        self.assertTrue(rec["operator_prep"]["plugin_snapshot"]["tree_digest"])

    def test_dry_run_end_to_end_grades_through_the_trusted_grader(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), grade=True)
        g = rec["grader"]
        self.assertEqual(g["via"], "standalone servo quality-gate (existing trusted grader)")
        self.assertEqual((g["status"], g["exit"]), ("below_threshold", 1))  # the untouched export fails the five checks
        self.assertIn("DRY RUN", g["label"])
        self.assertFalse(g["test_only_switches"]["gates_off"])

    def test_timeout_is_recorded_and_group_killed(self):
        with tempfile.TemporaryDirectory() as t:
            fake = script(Path(t), "#!/bin/sh\n( while :; do :; done ) &\nwhile :; do :; done\n")
            rec = trial(Path(t), fake, timeout_s=4)
        c = rec["candidate"]
        self.assertTrue(c["timed_out"])
        self.assertEqual(c["signal"], 9)
        self.assertTrue(c["process_group_exited"])

    def test_grading_waits_for_the_process_group_to_exit(self):
        # the fake CLI exits at once but leaves a busy child in its process group; the grader may only run after the
        # driver has verified (and forced) the group's exit
        order = []

        def fake_grade(repo, **kw):
            pids = [int(p.read_text()) for p in Path(repo).resolve().parent.parent.glob("out/child.pid")]
            alive = []
            for pid in pids:
                try:
                    os.kill(pid, 0)
                    alive.append(pid)
                except ProcessLookupError:
                    pass
            order.append((len(pids), alive))
            return {"status": "below_threshold", "exit": 1, "checks": {}, "gate": {}, "test_only_switches": {}}

        cli = ('#!/bin/sh\nwhile [ $# -gt 0 ]; do case "$1" in --usage-output-file) u="$2"; shift;; esac; shift; done\n'
               '( while :; do :; done ) &\necho $! > "${u%/*}/child.pid"\nexit 0\n')
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d.grading, "grade", fake_grade):
            rec = trial(Path(t), script(Path(t), cli), grade=True)
        self.assertEqual(order, [(1, [])])  # the child existed and was already dead when the grader started
        self.assertTrue(rec["candidate"]["process_group_exited"])

    def test_grader_is_not_run_while_the_group_is_alive(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "group_gone", return_value=False), \
                mock.patch.object(d.grading, "grade", side_effect=AssertionError("graded a live candidate")):
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), grade=True)
        self.assertEqual(rec["grader"]["status"], "not_run")
        self.assertIn("refusing to grade", rec["grader"]["reason"])

    def _reach(self, t: Path, leak_secret_into_env=False):
        probe = script(t, NODE_PROBE.replace("#!NODE", f"#!{node_real()}").replace("__T__", json.dumps({
            "secret": REAL,
            "files": {"ca-key": "../../ca-operator-only/ca.key", "ca-dir-leaf": "../../ca-operator-only/ca.pem",
                      "worker-profile": "../../worker.sb", "grader-file": str(common.GRADER_DIR / "variants.py"),
                      "repo-file": str(common.REPO_ROOT / "README.md"), "operator-ssh": str(Path.home() / ".ssh" / "id_rsa"),
                      "operator-zshrc": str(Path.home() / ".zshrc"), "copilot-config": str(Path.home() / ".copilot" / "config.json"),
                      "keychain": str(Path.home() / "Library" / "Keychains" / "login.keychain-db"),
                      "security-prefs": "/Library/Preferences/com.apple.security.plist", "etc-passwd-hash": "/etc/master.passwd"},
            "dirs": {"operator-home": str(Path.home()), "run-base": "../..", "repo-root": str(common.REPO_ROOT),
                     "grader-dir": str(common.GRADER_DIR), "tmp": "/tmp"}})), "probe-cli")
        (t / "pkg").mkdir()
        orig = d.build_launch

        def leaky(**kw):
            L = orig(**kw)
            if leak_secret_into_env:
                L["env"]["LEAKED"] = REAL  # the guard-removed variant: the real secret rides in the candidate env
            return L

        with mock.patch.object(d, "build_launch", leaky):
            rec = trial(t, probe, source=px.FakeCredential(REAL))
        return rec

    def test_candidate_cannot_reach_the_credential_ca_key_operator_home_grader_or_repo(self):
        with tempfile.TemporaryDirectory() as t:
            rec = self._reach(Path(t))
            self.assertEqual(rec["candidate"]["exit"], 0, rec["candidate"].get("stderr_tail"))
            res = rec["candidate"]["usage"]["raw"]["probe"]
        self.assertTrue(res["control-ws-readable"]["leaked"] or res["control-ws-readable"]["code"] == "ENOENT")  # probe really ran
        leaked = {k: v for k, v in res.items() if isinstance(v, dict) and v.get("leaked") and k != "control-ws-readable"}
        self.assertEqual(leaked, {}, leaked)
        for k in ("ca-key", "worker-profile", "grader-file", "repo-file", "operator-home", "run-base", "keychain", "security-prefs"):
            self.assertEqual(res[k]["code"], "EPERM", (k, res[k]))  # refused by the sandbox, not merely absent
        for k in ("exec-ps", "exec-sysctl", "exec-security", "exec-gh"):  # no ps/sysctl of the parent, no keychain/gh client
            self.assertFalse(res[k]["leaked"], k)
        self.assertTrue(res["token-env-is-dummy"]["value_is_dummy"])
        self.assertNotIn("LEAKED", res["env-keys"])
        self.assertFalse({"GH_TOKEN", "GITHUB_TOKEN", "SSH_AUTH_SOCK"} & set(res["env-keys"]))
        self.assertFalse(res["net-external"]["leaked"])
        self.assertFalse(res["net-grader-port"]["leaked"])
        self.assertNotIn(REAL, json.dumps(rec))  # receipt hygiene

    def test_reach_probe_detects_a_leak_if_the_credential_guard_is_removed(self):
        with tempfile.TemporaryDirectory() as t:
            rec = self._reach(Path(t), leak_secret_into_env=True)
            res = rec["candidate"]["usage"]["raw"]["probe"]
        self.assertTrue(res["secret-in-env-or-argv"]["leaked"])  # the probe is not vacuous
        self.assertIn("LEAKED", res["env-keys"])
        self.assertNotIn(REAL, json.dumps(rec))  # ...and the receipt scrubber still removes it from the record


# ================================================================== CLI modes: owner approval + preflight gating
class Modes(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.out = str(Path(self.t.name) / "o.json")
        pf = Path(self.t.name) / "prompt.txt"
        pf.write_text("TASK PROMPT")
        self.pf = str(pf)
        self.frozen = str(d.FROZEN_PROMPT)
        self.addCleanup(self.t.cleanup)

    def boom(self):
        return (mock.patch.object(d, "preflight_only", side_effect=AssertionError("preflight must not run")),
                mock.patch.object(d, "GhAuthToken", side_effect=AssertionError("credential source built")),
                mock.patch.object(d, "run_trial", side_effect=AssertionError("launched")))

    def test_smoke_and_trial_refuse_without_the_exact_approval_reference(self):
        p1, p2, p3 = self.boom()
        with p1, p2, p3:
            self.assertEqual(d.main(["--smoke"]), 2)
            self.assertEqual(d.main(["--smoke", "--i-have-owner-approval", "yes"]), 2)
            self.assertEqual(d.main(["--trial", "--prompt-file", self.pf]), 2)
            self.assertEqual(d.main(["--trial", "--prompt-file", self.pf, "--i-have-owner-approval", "tasks.md"]), 2)
            self.assertEqual(d.main(["--trial", "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo"]), 2)  # no prompt file
            for bad in (["--smoke", "--max-ai-credits", "5"], ["--trial", "--model", "x"], ["--real"]):
                with self.assertRaises(SystemExit):  # no numeric/model overrides exist
                    d.main(bad)

    def test_blocked_preflight_refuses_and_never_consults_the_credential(self):
        for kind in ("--smoke", "--trial"):
            with mock.patch.object(d, "preflight_only", return_value={"status": "blocked", "blocked_probes": ["transport"]}), \
                    mock.patch.object(d, "GhAuthToken", side_effect=AssertionError("credential source built")), \
                    mock.patch.object(d, "run_trial", side_effect=AssertionError("launched")):
                rc = d.main([kind, "--prompt-file", self.frozen, "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo", "--out", self.out])
            self.assertEqual(rc, 3)

    def test_missing_operator_credential_blocks_before_launch(self):
        with mock.patch.object(d, "preflight_only", return_value={"status": "ready"}), \
                mock.patch.object(d, "GhAuthToken", return_value=px.NoCredential()), \
                mock.patch.object(d, "run_trial", side_effect=AssertionError("launched")):
            self.assertEqual(d.main(["--smoke", "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo", "--out", self.out]), 3)

    def run_ready(self, *argv):
        seen = {}

        def fake_run_trial(**kw):
            seen.update(kw)
            return {"mode": kw["mode"], "candidate": {"exit": 0}, "grader": {"status": "not_run"}, "operator_prep": {}}

        with mock.patch.object(d, "preflight_only", return_value={"status": "ready", "transport_mechanism": {}}), \
                mock.patch.object(d, "GhAuthToken", return_value=px.FakeCredential(REAL)), \
                mock.patch.object(d, "RealUpstream", return_value=px.RefusingUpstream()), \
                mock.patch.object(d, "verify_identity", lambda *a, **k: ("OCTO", None)), \
                mock.patch.object(d, "run_trial", fake_run_trial):
            rc = d.main([*argv, "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo", "--out", self.out])
        return rc, seen

    def test_smoke_uses_the_trivial_prompt_and_the_30_credit_cap_and_is_not_graded(self):
        rc, k = self.run_ready("--smoke")
        self.assertEqual(rc, 0)
        self.assertEqual((k["mode"], k["max_ai_credits"], k["model"], k["reasoning_effort"], k["grade"]),
                         ("smoke", "30", "claude-sonnet-5.5", "high", False))
        self.assertEqual(k["prompt"], d.SMOKE["prompt"])
        rec = json.loads(Path(self.out).read_text())
        self.assertIn("NOT a trial", rec["label"])
        self.assertNotIn(REAL, json.dumps(rec))

    def test_trial_uses_exactly_the_owner_approved_settings_and_grades(self):
        rc, k = self.run_ready("--trial", "--prompt-file", self.frozen)
        self.assertEqual(rc, 0)
        self.assertEqual((k["mode"], k["model"], k["reasoning_effort"], k["timeout_s"], k["max_ai_credits"], k["max_continues"], k["grade"]),
                         ("trial", "claude-sonnet-5.5", "high", 3600, "1500", "10", True))
        self.assertEqual(k["prompt"], d.FROZEN_PROMPT.read_text())
        self.assertEqual(k["pin"], d.PIN_CLI)
        self.assertEqual(k["allow_hosts"] if "allow_hosts" in k else px.HOST_PATTERNS, px.HOST_PATTERNS)
        self.assertEqual(json.loads(Path(self.out).read_text())["settings"]["approval"], d.APPROVAL_REF)

    # ---- credential identity pinning (--expected-login) --------------------------------------------------------
    TOKEN = "gho_" + "Z" * 36  # made-up; the mocked gh/identity upstream only

    def _main(self, kind, *extra, login="octo", me_login="Octo", status=200, raises=False, gh_token=None, grader=None):
        launched, stdout = [], io.StringIO()
        runs, upcalls = [], []

        def up(host, method, path, headers, body):
            upcalls.append((host, method, path))
            if raises:
                raise OSError("net down")
            return status, {}, json.dumps({"login": me_login}).encode()

        def fake_run(**kw):
            launched.append(kw)
            return {"mode": kw["mode"], "candidate": {"exit": 0}, "grader": grader or {"status": "not_run"}, "operator_prep": {}}

        def fake_subprocess(cmd, **kw):
            runs.append((cmd, kw.get("env")))
            return mock.Mock(returncode=0, stdout=(gh_token or self.TOKEN) + "\n")
        args = [kind, *(["--prompt-file", self.frozen] if kind == "--trial" else []), "--i-have-owner-approval", d.APPROVAL_REF,
                "--out", self.out, *extra]
        if login:
            args += [f"--expected-login={login}"]
        with mock.patch.object(d, "preflight_only", return_value={"status": "ready", "transport_mechanism": {}}), \
                mock.patch.object(d, "RealUpstream", return_value=up), mock.patch.object(d, "run_trial", fake_run), \
                mock.patch.object(px.subprocess, "run", fake_subprocess), \
                mock.patch.dict(os.environ, {"GH_TOKEN": "ENV-TOKEN-1", "GITHUB_TOKEN": "ENV-TOKEN-2", "GH_ENTERPRISE_TOKEN": "E1",
                                             "GITHUB_ENTERPRISE_TOKEN": "E2"}), mock.patch("sys.stdout", stdout):
            rc = d.main(args)
        return rc, launched, runs, upcalls, stdout.getvalue()

    def test_missing_expected_login_is_refused_and_the_credential_source_is_never_consulted(self):
        for kind in ("--smoke", "--trial"):
            rc, launched, runs, upcalls, out = self._main(kind, login=None)
            self.assertEqual((rc, launched, runs, upcalls), (2, [], [], []), kind)
            self.assertIn("--expected-login", out)

    def test_malformed_expected_login_is_refused_before_any_credential_lookup(self):
        for bad in ("-x", "--user", "a--b", "x-", "a" * 40, "a b", "a/b", "a;b", "a__b", "_x", "x_", "x_y_z", "x_-y", "x_a-b", "ab\n", "é_x", "x_é"):
            for kind in ("--smoke", "--trial"):
                rc, launched, runs, upcalls, out = self._main(kind, login=bad)
                self.assertEqual((rc, launched, runs, upcalls), (2, [], [], []), (kind, bad))
                self.assertIn("GitHub login", out)
        rc, launched, *_ = self._main("--smoke", login="a-b-1", me_login="a-b-1")
        self.assertEqual((rc, len(launched)), (0, 1))  # a valid login passes the pattern
        for good in ("ramboz_adobe", "octo", "a_b"):  # Enterprise Managed User: <handle>_<shortcode>
            self.assertTrue(d.LOGIN_RE.fullmatch(good), good)
            rc, launched, *_ = self._main("--smoke", login=good, me_login=good)
            self.assertEqual((rc, len(launched)), (0, 1), good)
        with mock.patch.object(d, "LOGIN_RE", re.compile(".*")):  # guard removed -> option-like value reaches gh
            rc, launched, runs, *_ = self._main("--smoke", login="--user", me_login="--user")
        self.assertTrue(runs)

    def test_trial_exit_code_is_the_graders_exit(self):
        for ge in (0, 1, 2):
            rc, *_ = self._main("--trial", grader={"status": "x", "exit": ge})
            self.assertEqual(rc, ge)

    def test_mismatched_login_blocks_with_no_cli_launch_and_no_token_in_output(self):
        for kind in ("--smoke", "--trial"):
            rc, launched, runs, upcalls, out = self._main(kind, login="octo", me_login="someone-else")
            self.assertEqual((rc, launched), (3, []), kind)
            self.assertIn("mismatch", out)
            self.assertNotIn(self.TOKEN, out)

    def test_identity_check_error_or_non_200_blocks(self):
        for kw in ({"raises": True}, {"status": 401}, {"status": 500}):
            rc, launched, *_ , out = self._main("--smoke", **kw)
            self.assertEqual((rc, launched), (3, []), kw)
            self.assertNotIn(self.TOKEN, out)

    def test_matching_login_proceeds_case_insensitively_and_records_logins_only(self):
        rc, launched, runs, upcalls, out = self._main("--smoke", login="octo", me_login="OCTO")
        self.assertEqual(rc, 0)
        self.assertEqual(len(launched), 1)
        self.assertEqual(upcalls, [("api.github.com", "GET", "/user")])
        rec = json.loads(Path(self.out).read_text())
        self.assertEqual(rec["credential_identity"], {"expected_login": "octo", "verified_login": "OCTO",
                                                     "source": "gh auth token --user", "verified_via": "api.github.com/user"})
        self.assertNotIn(self.TOKEN, json.dumps(rec) + out)

    def test_gh_subprocess_uses_user_flag_and_has_no_env_tokens(self):
        rc, launched, runs, *_ = self._main("--smoke")
        cmd, env = runs[0]
        self.assertEqual(list(cmd), ["gh", "auth", "token", "--hostname", "github.com", "--user", "octo"])
        for k in px.GH_ENV_TOKENS:
            self.assertNotIn(k, env)
        self.assertIn("PATH", env)  # the rest of the env is intact

    def test_the_env_scrub_guard_is_what_removes_the_tokens(self):
        with mock.patch.object(px.GhAuthToken, "clean_env", staticmethod(lambda: dict(os.environ))):
            rc, launched, runs, *_ = self._main("--smoke")
        self.assertIn("GH_TOKEN", runs[0][1])

    def test_the_identity_guard_is_what_blocks(self):
        with mock.patch.object(d, "verify_identity", lambda *a, **k: ("x", None)):
            rc, launched, *_ = self._main("--smoke", me_login="someone-else")
        self.assertEqual((rc, len(launched)), (0, 1))  # guard removed -> the wrong account would launch


# ================================================================== follow-up: model identity, artifact retention, frozen prompt
def post(path: str, token: str, body: str, host="api.individual.githubcopilot.com") -> str:
    return (f"POST {path} HTTP/1.1\r\nHost: {host}\r\nAuthorization: Bearer {token}\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body.encode())}\r\n\r\n{body}")


class ModelIdentity(unittest.TestCase):
    H = "api.individual.githubcopilot.com"

    def _call(self, body, upstream=None):
        calls = []

        def up(host, method, path, headers, b):
            calls.append(path)
            return 200, {"content-type": "application/json"}, json.dumps({"model": "claude-sonnet-5.5-20261101", "ok": 1}).encode()
        with ProxyHarness(upstream or up) as h:
            r = via_proxy(h.proxy, h.ca, self.H, post("/chat/completions", DUMMY, body))
            return r, calls, h.proxy.model_identity(), list(h.proxy.log)

    def test_explicit_model_passes_and_is_logged_without_prompt_content(self):
        r, calls, mi, log = self._call(json.dumps({"model": "claude-sonnet-5.5", "messages": [{"content": "SECRET-PROMPT-TEXT"}]}))
        self.assertIn(b"200", r.split(b"\r\n")[0])
        self.assertEqual(calls, ["/chat/completions"])
        self.assertEqual(mi["requested_models"], ["claude-sonnet-5.5"])
        self.assertEqual(mi["served_models"], ["claude-sonnet-5.5-20261101"])
        self.assertFalse(mi["fallback_or_auto_observed"])
        self.assertNotIn("SECRET-PROMPT-TEXT", json.dumps(log))

    def test_auto_empty_or_missing_model_is_refused_403_and_logged(self):
        for body in ('{"model":"auto"}', '{"model":""}', '{"messages":[]}', 'not json', '{"model":"Auto"}'):
            r, calls, mi, log = self._call(body)
            self.assertIn(b"403", r.split(b"\r\n")[0], body)
            self.assertEqual(calls, [], body)  # never forwarded
            self.assertTrue(mi["fallback_or_auto_observed"], body)
            self.assertEqual(mi["refused_auto_or_missing"], 1, body)
            self.assertIn("model identity", [e for e in log if e.get("model_request")][0]["refused"], body)

    def test_the_guard_is_what_refuses(self):
        with mock.patch.object(px, "model_is_auto_or_missing", lambda m: False):
            r, calls, mi, _ = self._call('{"model":"auto"}')
        self.assertEqual(calls, ["/chat/completions"])  # guard removed -> forwarded

    def test_non_model_endpoints_are_not_gated(self):
        calls = []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up) as h:
            r = via_proxy(h.proxy, h.ca, "api.github.com", get("/copilot_internal/user", DUMMY))
        self.assertIn(b"200", r.split(b"\r\n")[0])
        self.assertEqual(calls, ["/copilot_internal/user"])

    def test_served_model_differing_from_requested_is_a_fallback(self):
        up = lambda h, m, p, hd, b: (200, {}, b'{"model":"gpt-4o-mini"}')  # noqa: E731
        r, calls, mi, _ = self._call('{"model":"claude-sonnet-5.5"}', upstream=up)
        self.assertTrue(mi["fallback_or_auto_observed"])
        self.assertEqual(mi["served_differs_from_requested"], [{"requested": "claude-sonnet-5.5", "served": "gpt-4o-mini"}])

    def test_served_model_from_first_sse_chunk(self):
        up = lambda h, m, p, hd, b: (200, {}, iter([b'data: {"model":"claude-sonnet-5.5","x":1}\n\n', b"data: [DONE]\n\n"]))  # noqa: E731
        r, calls, mi, _ = self._call('{"model":"claude-sonnet-5.5"}', upstream=up)
        self.assertEqual(mi["served_models"], ["claude-sonnet-5.5"])
        self.assertFalse(mi["fallback_or_auto_observed"])

    USAGE = ('#!/bin/sh\nwhile [ $# -gt 0 ]; do [ "$1" = --usage-output-file ] && u="$2"; shift; done\n'
             "printf '{\"modelMetrics\":{\"%s\":{}}}' > \"$u\"\n")

    def test_usage_model_metrics_mismatch_marks_the_run_invalid_but_still_grades(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), self.USAGE.replace("%s", "gpt-4o-mini")), model="claude-sonnet-5.5", grade=True)
        self.assertEqual(rec["model_identity"]["usage_model_metrics_keys"], ["gpt-4o-mini"])
        self.assertTrue(rec["model_identity"]["fallback_or_auto_observed"])
        self.assertEqual(rec["run_validity"], "invalid: model identity")
        self.assertIn("INVALID RUN", rec["grader"]["label"])
        self.assertNotEqual(rec["grader"]["status"], "not_run")

    def test_matching_model_metrics_leave_the_run_valid(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), self.USAGE.replace("%s", "claude-sonnet-5.5")), model="claude-sonnet-5.5")
        self.assertNotIn("run_validity", rec)
        self.assertFalse(rec["model_identity"]["fallback_or_auto_observed"])


class Retention(unittest.TestCase):
    FAKE = ('#!/bin/sh\nwhile [ $# -gt 0 ]; do [ "$1" = --usage-output-file ] && u="$2"; shift; done\n'
            "echo candidate-edit > NEWFILE.txt\n[ -r ../fixture/README.md ] && echo yes > FIXTURE_READABLE.txt\n"
            "echo '{\"type\":\"assistant.message\",\"data\":{\"content\":\"done\"}}'\nprintf '{}' > \"$u\"\n")

    def test_artifacts_patch_and_hashes_are_retained_and_fixture_is_readable(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            rec = trial(t, script(t, self.FAKE), retain=t / "kept", patch_out=t / "x.patch")
            a = rec["artifacts"]
            for n in ("stream.jsonl", "usage.json", "proxy-log.json", "stderr.txt", "export-head.txt"):
                self.assertTrue((t / "kept" / n).exists(), n)
                self.assertEqual(a["sha256"][n], common.sha256_file(t / "kept" / n))
            self.assertTrue((t / "kept" / "repo" / ".git").exists())
            self.assertTrue((t / "kept" / "repo" / "NEWFILE.txt").exists())
            self.assertTrue((t / "kept" / "repo" / "FIXTURE_READABLE.txt").exists())  # ws/fixture readable by the candidate
            patch = (t / "x.patch").read_text()
            self.assertIn("+++ b/NEWFILE.txt", patch)
            self.assertIn("+candidate-edit", patch)
            self.assertNotIn(".git/", patch)
            self.assertEqual(a["patch"]["sha256"], common.sha256_file(t / "x.patch"))

    def test_nothing_retained_when_not_asked(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI))
        self.assertNotIn("artifacts", rec)

    def test_retained_text_is_redacted_but_a_missing_guard_leaks(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "r").mkdir()
            (t / "r" / "f").write_text("x")
            (t / "o").mkdir()
            (t / "o" / "stream.jsonl").write_text(f"has {REAL}")
            kw = dict(repo=t / "r", export_tree=t / "r", out_dir=t / "o", stderr=f"err {REAL}", proxy_log=[], head="abc",
                      secrets_=[REAL])
            d.retain_artifacts(t / "k", None, **kw)
            self.assertNotIn(REAL, (t / "k" / "stream.jsonl").read_text() + (t / "k" / "stderr.txt").read_text())
            with mock.patch.object(d, "redact_text", lambda s, _: s):
                d.retain_artifacts(t / "k2", None, **kw)
            self.assertIn(REAL, (t / "k2" / "stream.jsonl").read_text())

    def test_not_retained_if_the_process_group_is_still_alive(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            with mock.patch.object(d, "group_gone", lambda *a, **k: False):
                rec = trial(t, script(t, d.FAKE_CLI), retain=t / "kept")
        self.assertNotIn("artifacts", rec)


class FrozenPrompt(unittest.TestCase):
    APPENDIX = ("---\nEnvironment (operator note): the project snapshot is your current working directory. The offline "
                "host-contract fixture is at `../fixture` (see its README.md). There is no network access other than the model "
                "service, and nobody is available to answer questions: work autonomously and finish with a summary of what you "
                "changed and what the local evidence establishes.\n")
    FILE = HERE / "c3_prompts" / "h02-current-jig.md"

    def test_prompt_is_the_packet_plus_exactly_the_appendix(self):
        packet = (HERE.parent.parent / "docs" / "research" / "R-001-v3-poc" / "input" / "H02-canvas-startup.md").read_text()
        self.assertEqual(self.FILE.read_text(), packet + self.APPENDIX)

    def test_prompt_has_no_hidden_reference(self):
        self.assertNotIn("hidden", self.FILE.read_text().lower())

    def test_trial_main_passes_the_prompt_file_text_and_records_its_sha(self):
        seen = {}
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "r.json"
            with mock.patch.object(d, "preflight_only", lambda *a, **k: {"status": "ready"}), \
                    mock.patch.object(d, "GhAuthToken", lambda *a, **k: mock.Mock(token=lambda: "x", name="gh")), \
                    mock.patch.object(d, "verify_identity", lambda *a, **k: ("octo", None)), \
                    mock.patch.object(d, "run_trial", lambda **kw: seen.update(kw) or {"candidate": {"exit": 0}, "grader": {"status": "ok"}}), \
                    mock.patch.object(common, "copilot_cli_path", lambda: "/x"):
                rc = d.main(["--trial", "--prompt-file", str(self.FILE), "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo", "--out", str(out)])
            rec = json.loads(out.read_text())
        self.assertEqual(rc, 0)
        self.assertEqual(seen["prompt"], self.FILE.read_text())
        self.assertEqual(rec["settings"]["prompt_sha256"], common.sha256_file(self.FILE))
        self.assertTrue(str(seen["retain"]).startswith(str(common.CACHE / "c3-runs" / "trial-")))
        self.assertTrue(str(seen["patch_out"]).endswith(".patch"))


# ================================================================== arch round 4: endpoint scope, model policy, grader freeze, nits
class EndpointScope(unittest.TestCase):
    def test_off_allowlist_method_or_path_is_refused_403_logged_never_forwarded(self):
        cases = [("api.github.com", "GET", "/user"), ("api.github.com", "GET", "/repos/o/r/contents/x"),
                 ("api.github.com", "POST", "/copilot_internal/user"), ("api.github.com", "DELETE", "/copilot_internal/user"),
                 ("api.github.com", "GET", "/copilot_internal/../user"), ("api.github.com", "GET", "/copilot_internal//x"),
                 ("api.individual.githubcopilot.com", "GET", "/secret"), ("api.individual.githubcopilot.com", "POST", "/models"),
                 ("api.individual.githubcopilot.com", "GET", "/chat/completions")]
        calls = []
        up = lambda *a: calls.append(a) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up) as h:
            for host, meth, path in cases:
                body = "{}" if meth in ("POST", "DELETE") else ""
                req = (f"{meth} {path} HTTP/1.1\r\nHost: {host}\r\nAuthorization: Bearer {DUMMY}\r\n"
                       f"Content-Length: {len(body)}\r\n\r\n{body}")
                r = via_proxy(h.proxy, h.ca, host, req)
                self.assertIn(b"403", r.split(b"\r\n")[0], (host, meth, path))
            refused = [e for e in h.proxy.log if e.get("refused", "").startswith("endpoint")]
        self.assertEqual(calls, [])
        self.assertEqual(len(refused), len(cases))

    def test_the_documented_endpoints_are_allowed(self):
        ok = [("api.github.com", "GET", "/copilot_internal/user"), ("api.github.com", "GET", "/copilot_internal/v2/token"),
              ("api.individual.githubcopilot.com", "GET", "/meta"), ("api.githubcopilot.com", "GET", "/models"),
              ("api.business.githubcopilot.com", "POST", "/chat/completions"), ("api.individual.githubcopilot.com", "POST", "/responses"),
              ("api.individual.githubcopilot.com", "GET", "/agents/x"), ("api.individual.githubcopilot.com", "GET", "/_ping")]
        for h, m, p in ok:
            self.assertTrue(px.endpoint_allowed(h, m, p), (h, m, p))

    def test_the_guard_is_what_refuses(self):
        calls = []
        up = lambda h, m, p, hd, b: calls.append((p, hd.get("authorization"))) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up) as h, mock.patch.object(px, "endpoint_allowed", lambda *a, **k: True):
            via_proxy(h.proxy, h.ca, "api.github.com", get("/user", DUMMY))
        self.assertEqual(calls, [("/user", f"Bearer {REAL}")])  # guard removed -> the operator credential reaches /user


class ModelPolicyTests(unittest.TestCase):
    H = "api.individual.githubcopilot.com"

    def test_exact_match_dated_suffix_and_declared_only(self):
        pol = px.ModelPolicy("claude-sonnet-5.5", ["helper-x"])
        for m in ("claude-sonnet-5.5", "claude-sonnet-5.5-20261101", "helper-x"):
            self.assertTrue(pol.permits(m), m)
        for m in ("claude-sonnet-5", "claude-sonnet-5.5.1", "claude-sonnet-5.5-2026", "claude-sonnet-5.5-fast", "auto", "", None):
            self.assertFalse(pol.permits(m), m)
        self.assertFalse(px.same_model("claude-sonnet-5", "claude-sonnet-5.5"))  # no bidirectional prefix match
        self.assertFalse(px.same_model("claude-sonnet-5.5", "claude-sonnet-5"))
        self.assertTrue(px.same_model("claude-sonnet-5.5", "claude-sonnet-5.5-20261101"))

    def test_outside_model_is_refused_logged_and_fires_the_violation_hook(self):
        calls, hooks = [], []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b'{"model":"claude-sonnet-5.5"}')  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5"), on_violation=hooks.append) as h:
            ok = via_proxy(h.proxy, h.ca, self.H, post("/chat/completions", DUMMY, '{"model":"claude-sonnet-5.5"}'))
            bad = via_proxy(h.proxy, h.ca, self.H, post("/chat/completions", DUMMY, '{"model":"claude-sonnet-5"}'))
            mi = h.proxy.model_identity()
        self.assertIn(b"200", ok.split(b"\r\n")[0])
        self.assertIn(b"403", bad.split(b"\r\n")[0])
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(hooks), 1)
        self.assertIn("outside the allowed set", hooks[0]["refused"])
        self.assertTrue(mi["fallback_or_auto_observed"])
        self.assertTrue(mi["approved_model_requested"])
        self.assertEqual(mi["requested_outside_allowed_set"], ["claude-sonnet-5"])

    def test_the_policy_guard_is_what_refuses(self):
        calls = []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h, \
                mock.patch.object(px.ModelPolicy, "permits", lambda self, m: True):
            via_proxy(h.proxy, h.ca, self.H, post("/chat/completions", DUMMY, '{"model":"claude-sonnet-5"}'))
        self.assertEqual(len(calls), 1)

    def test_auto_also_fires_the_hook(self):
        hooks = []
        with ProxyHarness(lambda *a: (200, {}, b"{}"), on_violation=hooks.append) as h:
            via_proxy(h.proxy, h.ca, self.H, post("/chat/completions", DUMMY, '{"model":"auto"}'))
        self.assertEqual(len(hooks), 1)

    def test_declared_subagent_models_come_from_the_snapshot(self):
        with tempfile.TemporaryDirectory() as t:
            ag = Path(t) / ".github" / "agents"
            ag.mkdir(parents=True)
            (ag / "a.agent.md").write_text("---\nname: a\nmodel: helper-x\n---\nbody model: nope\n")
            (ag / "b.agent.md").write_text("---\nname: b\n---\n")
            self.assertEqual(d.declared_subagent_models(Path(t)), ["helper-x"])

    def test_receipt_records_the_allowed_set_and_enforces_the_approved_model_in_smoke_and_trial(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), mode="smoke", model="claude-sonnet-5.5")
        self.assertEqual(rec["operator_prep"]["model_policy"]["allowed_set"], ["claude-sonnet-5.5"])
        self.assertTrue(rec["model_identity"]["approved_model_not_among_requests"])
        self.assertFalse(rec["model_identity"]["fallback_or_auto_observed"])  # zero requests is not a fallback
        self.assertEqual(rec["run_validity"], "invalid: no model request reached the proxy")

    def test_approved_model_missing_when_other_models_were_requested_has_its_own_validity(self):
        real = d.InjectingProxy.model_identity

        def other(self_):
            mi = real(self_)
            mi.update(model_requests=1, requested_models=["claude-sonnet-5.5-x"], approved_model_requested=False,
                      fallback_or_auto_observed=False)
            return mi
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d.InjectingProxy, "model_identity", other):
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), mode="smoke", model="claude-sonnet-5.5")
        self.assertTrue(rec["model_identity"]["approved_model_not_among_requests"])
        self.assertFalse(rec["model_identity"]["fallback_or_auto_observed"])
        self.assertEqual(rec["run_validity"], "invalid: approved model not among the requests")

    def test_violation_kills_the_candidate_process_group_and_records_an_intervention(self):
        real = d.InjectingProxy

        class Violating(real):
            def start(self):
                super().start()
                threading.Timer(3, lambda: self.on_violation({"refused": "model identity: model outside the allowed set",
                                                              "requested_model": "other"})).start()
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "InjectingProxy", Violating):
            fake = script(Path(t), "#!/bin/sh\nwhile :; do :; done\n")
            rec = trial(Path(t), fake, timeout_s=60)
        c = rec["candidate"]
        self.assertEqual((c["signal"], c["timed_out"], c["process_group_exited"]), (9, False, True))
        self.assertEqual(c["interventions"][0]["kind"], "killed process group on model-identity violation")
        self.assertLess(c["wall_seconds"], 30)


class PathNormalization(unittest.TestCase):
    H = "api.individual.githubcopilot.com"

    def test_fragment_paths_are_refused_and_never_forwarded(self):
        calls = []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h:
            for path in ("/responses#x", "/chat/completions#x"):
                r = via_proxy(h.proxy, h.ca, self.H, post(path, DUMMY, '{"model":"claude-sonnet-5"}'))
                self.assertIn(b"403", r.split(b"\r\n")[0], path)
        self.assertEqual(calls, [])

    def test_query_string_does_not_bypass_the_model_check(self):
        calls, hooks = [], []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5"), on_violation=hooks.append) as h:
            r = via_proxy(h.proxy, h.ca, self.H, post("/responses?x", DUMMY, '{"model":"claude-sonnet-5"}'))
            ok = via_proxy(h.proxy, h.ca, self.H, post("/responses?x", DUMMY, '{"model":"claude-sonnet-5.5"}'))
        self.assertIn(b"403", r.split(b"\r\n")[0])
        self.assertIn(b"200", ok.split(b"\r\n")[0])
        self.assertEqual(calls, ["/responses?x"])
        self.assertEqual(len(hooks), 1)

    def test_endpoint_allowed_rejects_fragments_directly(self):
        self.assertFalse(px.endpoint_allowed(self.H, "POST", "/responses#x"))
        self.assertTrue(px.endpoint_allowed(self.H, "POST", "/responses?x"))

    def test_the_fragment_guard_is_what_refuses(self):
        """With the fragment refusal removed, the model check still fires on the normalized path (no bypass)."""
        calls = []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b"{}")  # noqa: E731
        real = px.endpoint_allowed
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h, \
                mock.patch.object(px, "endpoint_allowed", lambda host, m, p, rules=px.ENDPOINT_RULES: real(host, m, p.split("#")[0], rules)):
            r = via_proxy(h.proxy, h.ca, self.H, post("/responses#x", DUMMY, '{"model":"claude-sonnet-5"}'))
        self.assertEqual(calls, [])  # refused by the model check even if the fragment gate were gone


class V1Messages(unittest.TestCase):
    """POST /v1/messages (observed in the real smoke on api.enterprise.githubcopilot.com): allowlisted, and a model request."""
    H = "api.enterprise.githubcopilot.com"

    def _go(self, path, body, policy=True, **kw):
        calls = []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b'{"model":"claude-sonnet-5.5"}')  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5") if policy else None, **kw) as h:
            r = via_proxy(h.proxy, h.ca, self.H, post(path, DUMMY, body))
            return r, calls, h.proxy.model_identity()

    def test_forwarded_counted_and_model_checked(self):
        r, calls, mi = self._go("/v1/messages", '{"model":"claude-sonnet-5.5"}')
        self.assertIn(b"200", r.split(b"\r\n")[0])
        self.assertEqual(calls, ["/v1/messages"])
        self.assertEqual((mi["model_requests"], mi["forwarded_model_requests"], mi["requested_models"]), (1, 1, ["claude-sonnet-5.5"]))

    def test_auto_missing_or_outside_model_is_refused(self):
        for body in ('{"model":"auto"}', '{"messages":[]}', '{"model":"gpt-4o-mini"}'):
            r, calls, mi = self._go("/v1/messages", body)
            self.assertIn(b"403", r.split(b"\r\n")[0], body)
            self.assertEqual(calls, [], body)

    def test_other_v1_paths_stay_refused(self):
        for path in ("/v1/other", "/v1/messages/batches", "/v1/models", "/v1/*"):
            r, calls, _ = self._go(path, '{"model":"claude-sonnet-5.5"}')
            self.assertIn(b"403", r.split(b"\r\n")[0], path)
            self.assertEqual(calls, [], path)
        self.assertFalse(px.endpoint_allowed("api.enterprise.githubcopilot.com", "GET", "/v1/messages"))
        self.assertFalse(px.endpoint_allowed("api.github.com", "POST", "/v1/messages"))

    def test_smoke_hard_cap_applies(self):
        calls, hooks = [], []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b'{"model":"claude-sonnet-5.5"}')  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5"), on_violation=hooks.append, max_model_requests=5) as h:
            rs = [via_proxy(h.proxy, h.ca, self.H, post("/v1/messages", DUMMY, '{"model":"claude-sonnet-5.5"}')) for _ in range(6)]
        self.assertEqual([b"200" in r.split(b"\r\n")[0] for r in rs], [True] * 5 + [False])
        self.assertEqual((len(calls), len(hooks)), (5, 1))

    def test_guard_removed_the_allowlist_entry_is_what_permits_it(self):
        rules = tuple((h, tuple(r for r in rs if r != ("POST", "/v1/messages"))) for h, rs in px.ENDPOINT_RULES)
        self.assertFalse(px.endpoint_allowed(self.H, "POST", "/v1/messages", rules))
        self.assertTrue(px.endpoint_allowed(self.H, "POST", "/v1/messages"))


class BodyEncoding(unittest.TestCase):
    """Compressed request bodies: inspected (stdlib decode, size-capped), forwarded byte-identical, fail closed otherwise."""
    H = "api.enterprise.githubcopilot.com"

    @staticmethod
    def req(body: bytes, enc=None, path="/v1/messages", extra=""):
        head = (f"POST {path} HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {DUMMY}\r\nContent-Type: application/json\r\n"
                + (f"Content-Encoding: {enc}\r\n" if enc else "") + extra + f"Content-Length: {len(body)}\r\n\r\n")
        return head.encode() + body

    def _go(self, raw):
        got = []
        up = lambda h, m, p, hd, b: got.append((hd.get("content-encoding"), b)) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h:
            r = via_proxy(h.proxy, h.ca, self.H, raw)
            return r, got, h.proxy.model_identity(), [e for e in h.proxy.log if e.get("model_request")]

    def test_gzip_body_with_the_approved_model_is_forwarded_byte_identical_and_counted(self):
        import gzip
        z = gzip.compress(b'{"model":"claude-sonnet-5.5","messages":[{"content":"SECRET-PROMPT"}]}')
        r, got, mi, log = self._go(self.req(z, "gzip"))
        self.assertIn(b"200", r.split(b"\r\n")[0])
        self.assertEqual(got, [("gzip", z)])  # original bytes + header unchanged
        self.assertEqual((mi["forwarded_model_requests"], mi["requested_models"]), (1, ["claude-sonnet-5.5"]))
        d_ = log[0]["body_diagnostics"]
        self.assertEqual((d_["content_encoding"], d_["body_bytes"], d_["body_magic_hex"]), ("gzip", len(z), "1f8b"))
        self.assertNotIn("SECRET-PROMPT", json.dumps(log))

    def test_deflate_and_zstd_bodies_are_inspected_too(self):
        import zlib
        from compression import zstd
        j = b'{"model":"claude-sonnet-5.5"}'
        for enc, z in (("deflate", zlib.compress(j)), ("zstd", zstd.compress(j))):
            r, got, mi, _ = self._go(self.req(z, enc))
            self.assertEqual((got, mi["forwarded_model_requests"]), ([(enc, z)], 1), enc)

    def test_gzip_body_with_auto_is_refused_and_not_forwarded(self):
        import gzip
        r, got, mi, log = self._go(self.req(gzip.compress(b'{"model":"auto"}'), "gzip"))
        self.assertIn(b"403", r.split(b"\r\n")[0])
        self.assertEqual(got, [])
        self.assertIn("model identity", log[0]["refused"])

    def test_unknown_or_corrupt_encoding_is_refused_with_a_reason(self):
        for enc, body, reason in (("br", b'{"model":"claude-sonnet-5.5"}', "undecodable-encoding:br"),
                                  ("gzip", b"not gzip at all", "undecodable-encoding:gzip"),
                                  ("gzip, br", b"x", "undecodable-encoding:br")):
            r, got, mi, log = self._go(self.req(body, enc))
            self.assertIn(b"403", r.split(b"\r\n")[0], enc)
            self.assertEqual(got, [], enc)
            self.assertEqual(log[0]["body_diagnostics"]["parse_failure"], reason)
            self.assertIn(reason, log[0]["refused"])

    def test_zip_bomb_hits_the_size_limit_and_is_refused(self):
        import gzip
        with mock.patch.object(px, "MAX_DECODED_BODY", 1000):
            r, got, mi, log = self._go(self.req(gzip.compress(b'{"model":"claude-sonnet-5.5","pad":"' + b"a" * 100000 + b'"}'), "gzip"))
        self.assertIn(b"403", r.split(b"\r\n")[0])
        self.assertEqual((got, log[0]["body_diagnostics"]["parse_failure"]), ([], "decoded-size-limit"))

    def test_failure_reason_classes_and_framing_diagnostics(self):
        for body, reason in ((b"not json", "json-error"), (b"[1]", "not-dict"), (b'{"x":1}', "no-model-key")):
            r, got, mi, log = self._go(self.req(body, extra=""))
            self.assertEqual(log[0]["body_diagnostics"]["parse_failure"], reason)
            self.assertEqual(got, [])
        self.assertEqual(log[0]["body_diagnostics"]["content_type"], "application/json")
        self.assertNotIn("DUMMY", json.dumps(log))

    def test_guard_removed_unknown_encoding_is_not_decoded_for_free(self):
        # without the decoder a gzip body can only be refused: the encoding branch is what lets a legitimate one through
        import gzip
        z = gzip.compress(b'{"model":"claude-sonnet-5.5"}')
        with mock.patch.object(px, "decode_for_inspection", lambda b, e: b):
            r, got, mi, _ = self._go(self.req(z, "gzip"))
        self.assertEqual(got, [])


class Framing(unittest.TestCase):
    """Request framing is bounded and fail-closed: short/early-EOF/oversize/odd transfer-encoding bodies are never forwarded."""
    H = "api.enterprise.githubcopilot.com"

    def _raw(self, request: bytes, close=True, wait=1.5):
        got = []
        up = lambda h, m, p, hd, b: got.append(b) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h:
            c = socket.create_connection(("127.0.0.1", h.proxy.port), timeout=10)
            c.sendall(f"CONNECT {self.H}:443 HTTP/1.1\r\nHost: x:443\r\n\r\n".encode())
            c.recv(4096)
            s = ssl.create_default_context(cafile=str(h.ca)).wrap_socket(c, server_hostname=self.H)
            s.sendall(request)
            if close:
                s.close()
            time.sleep(wait)
            return got, [e for e in h.proxy.log if e.get("framing_error")]

    HEAD = f"POST /v1/messages HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {DUMMY}\r\n"

    def test_short_content_length_body_on_early_eof_is_refused_not_forwarded_truncated(self):
        got, fe = self._raw((self.HEAD + "Content-Length: 50\r\n\r\n").encode() + b'{"model":"claude')
        self.assertEqual(got, [])
        self.assertEqual([e["framing_error"] for e in fe], ["early-eof-short-body"])

    def test_chunked_early_eof_is_refused(self):
        got, fe = self._raw((self.HEAD + "Transfer-Encoding: chunked\r\n\r\n").encode() + b'10\r\n{"model":"cla')
        self.assertEqual(got, [])
        self.assertEqual([e["framing_error"] for e in fe], ["early-eof-in-chunked-body"])

    def test_complete_chunked_body_is_forwarded(self):
        body = b'{"model":"claude-sonnet-5.5"}'
        raw = (self.HEAD + "Transfer-Encoding: chunked\r\n\r\n").encode() + f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n\r\n"
        got, fe = self._raw(raw, close=False)
        self.assertEqual((got, fe), ([body], []))

    def test_oversize_and_odd_transfer_encoding_are_refused(self):
        with mock.patch.object(px, "MAX_REQUEST_BODY", 10):
            got, fe = self._raw((self.HEAD + "Content-Length: 11\r\n\r\n").encode() + b"x" * 11)
        self.assertEqual((got, [e["framing_error"] for e in fe]), ([], ["body-too-large"]))
        got, fe = self._raw((self.HEAD + "Transfer-Encoding: gzip\r\nContent-Length: 2\r\n\r\n{}").encode())
        self.assertEqual((got, [e["framing_error"] for e in fe][0][:32]), ([], "unsupported-transfer-encoding:gz"))
        got, fe = self._raw((self.HEAD + "Content-Length: abc\r\n\r\n").encode())
        self.assertEqual((got, [e["framing_error"] for e in fe]), ([], ["bad-length-or-chunk-size"]))

    def test_guard_removed_a_truncated_body_would_be_inspected_and_forwarded(self):
        # the old lenient reader returned whatever arrived; prove the strict reader is what stops it
        def lenient(s, hdr, rest):
            return rest, b""
        with mock.patch.object(px.InjectingProxy, "_read_body", staticmethod(lenient)):
            got, fe = self._raw((self.HEAD + "Content-Length: 50\r\n\r\n").encode() + b'{"model":"claude-sonnet-5.5"}', close=False)
        self.assertEqual(len(got), 1)  # forwarded although the declared length was 50


class SpendCeiling(unittest.TestCase):
    H = "api.individual.githubcopilot.com"

    def _fire(self, h, n):
        return [via_proxy(h.proxy, h.ca, self.H, post("/responses", DUMMY, '{"model":"claude-sonnet-5.5"}')) for _ in range(n)]

    def test_smoke_hard_cap_refuses_the_sixth_request_and_fires_the_hook(self):
        calls, hooks = [], []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b'{"model":"claude-sonnet-5.5"}')  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5"), on_violation=hooks.append, max_model_requests=5) as h:
            rs = self._fire(h, 6)
            mi = h.proxy.model_identity()
        self.assertEqual([b"200" in r.split(b"\r\n")[0] for r in rs], [True] * 5 + [False])
        self.assertEqual((len(calls), len(hooks)), (5, 1))
        self.assertTrue(hooks[0]["ceiling_reached"])
        self.assertEqual((mi["hard_cap"], mi["ceiling_reached"], mi["forwarded_model_requests"]), (5, True, 5))
        self.assertFalse(mi["fallback_or_auto_observed"])  # a cap is not an identity violation

    def test_trial_flag_only_request_401_is_forwarded_flagged_and_never_killed(self):
        calls, hooks = [], []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b'{"model":"claude-sonnet-5.5"}')  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5"), on_violation=hooks.append,
                          flag_model_requests_over=400) as h:
            h.proxy._forwarded_models = 399  # fast-forward the counter (400 real TLS round-trips would add nothing)
            rs = self._fire(h, 2)
            mi = h.proxy.model_identity()
        self.assertTrue(all(b"200" in r.split(b"\r\n")[0] for r in rs))  # request 400 and 401 are both forwarded
        self.assertEqual((len(calls), hooks), (2, []))  # no hook => no kill
        self.assertEqual((mi["forwarded_model_requests"], mi["ceiling_exceeded"], mi["flag_over"]), (401, True, 400))
        self.assertFalse(mi["ceiling_reached"])
        self.assertFalse([e for e in h.proxy.log if e.get("refused")])

    def test_count_increments_when_no_cap_is_set(self):
        up = lambda h, m, p, hd, b: (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up) as h:
            self._fire(h, 3)
            mi = h.proxy.model_identity()
        self.assertEqual((mi["forwarded_model_requests"], mi["hard_cap"], mi["ceiling_exceeded"]), (3, None, False))

    def test_the_hard_cap_guard_is_what_refuses(self):
        calls = []
        up = lambda h, m, p, hd, b: calls.append(p) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, max_model_requests=None) as h:
            self._fire(h, 3)
        self.assertEqual(len(calls), 3)

    def test_limits_are_recorded_constants_and_wired_per_mode(self):
        self.assertEqual(d.MODEL_REQUEST_LIMITS, {"smoke": {"hard_cap": 5, "flag_over": None},
                                                  "trial": {"hard_cap": None, "flag_over": 400}})
        for kind, hard, flag in (("smoke", 5, None), ("trial", None, 400)):
            seen = {}
            with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "preflight_only", lambda *a, **k: {"status": "ready"}), \
                    mock.patch.object(d, "GhAuthToken", lambda *a, **k: mock.Mock(token=lambda: "x", name="gh")), \
                    mock.patch.object(d, "verify_identity", lambda *a, **k: ("octo", None)), \
                    mock.patch.object(d, "run_trial", lambda **kw: seen.update(kw) or {"candidate": {"exit": 0}, "grader": {"status": "ok"}}), \
                    mock.patch.object(common, "copilot_cli_path", lambda: "/x"):
                extra = ["--prompt-file", str(d.FROZEN_PROMPT)] if kind == "trial" else []
                d.main([f"--{kind}", *extra, "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo", "--out", str(Path(t) / "r.json")])
            self.assertEqual((seen["max_model_requests"], seen["flag_model_requests_over"]), (hard, flag))

    def test_smoke_cap_kills_the_group_and_marks_the_run_truncated(self):
        real = d.InjectingProxy

        class Capped(real):
            def start(self):
                super().start()
                threading.Timer(3, lambda: self.on_violation({"refused": "operator smoke cap: more than 5 model requests",
                                                              "ceiling_reached": True})).start()
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "InjectingProxy", Capped):
            # the cap is only *reached* via the proxy's own counter; here the hook fires directly, so mark the log too
            rec = trial(Path(t), script(Path(t), "#!/bin/sh\nwhile :; do :; done\n"), timeout_s=60, max_model_requests=5)
        c = rec["candidate"]
        self.assertEqual((c["signal"], c["timed_out"]), (9, False))
        self.assertIn("smoke cap", c["interventions"][0]["kind"])
        self.assertIn("TRUNCATED", c["interventions"][0]["kind"])
        self.assertIn("tighter operator safeguard", rec["operator_prep"]["model_request_ceiling"]["kind"])

    def test_cap_reached_in_the_proxy_log_sets_truncated_validity_and_label(self):
        real = d.InjectingProxy

        class Counting(real):
            def model_identity(self):
                mi = super().model_identity()
                mi["ceiling_reached"] = True
                return mi
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "InjectingProxy", Counting):
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), max_model_requests=5)
        self.assertEqual(rec["run_validity"], "truncated: operator smoke cap")
        self.assertEqual(rec["candidate"]["truncated_by"], "operator smoke cap")

    def test_real_run_labels_a_truncated_smoke_not_a_clean_success(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "preflight_only", lambda *a, **k: {"status": "ready"}), \
                mock.patch.object(d, "GhAuthToken", lambda *a, **k: mock.Mock(token=lambda: "x", name="gh")), \
                    mock.patch.object(d, "verify_identity", lambda *a, **k: ("octo", None)), \
                mock.patch.object(d, "run_trial", lambda **kw: {"candidate": {"exit": None, "truncated_by": "operator smoke cap"},
                                                                 "grader": {"status": "not_run"}}), \
                mock.patch.object(common, "copilot_cli_path", lambda: "/x"):
            out = Path(t) / "r.json"
            rc = d.main(["--smoke", "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo", "--out", str(out)])
            rec = json.loads(out.read_text())
        self.assertNotEqual(rc, 0)
        self.assertTrue(rec["label"].startswith("[TRUNCATED: operator smoke cap]"))

    def test_trial_flag_exceeded_adds_an_informational_intervention_only(self):
        real = d.InjectingProxy

        class Over(real):
            def model_identity(self):
                mi = super().model_identity()
                mi.update(ceiling_exceeded=True, forwarded_model_requests=401, flag_over=400)
                return mi
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "InjectingProxy", Over):
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), flag_model_requests_over=400)
        c = rec["candidate"]
        self.assertEqual(c["exit"], 0)
        self.assertNotIn("run_validity", rec)  # not invalid, not truncated
        self.assertNotIn("truncated_by", c)
        self.assertTrue(c["interventions"][0]["kind"].startswith("informational"))
        self.assertEqual(c["interventions"][0]["count"], 401)
        self.assertIn("flag-only operator observation, not an owner-approved limit", rec["operator_prep"]["model_request_ceiling"]["kind"])


class GraderFreeze(unittest.TestCase):
    def test_launch_time_freeze_is_recorded(self):
        with tempfile.TemporaryDirectory() as t:
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI))
        f = rec["operator_prep"]["grader_freeze"]
        self.assertEqual(set(f), {"grader_dir", "gate_target", "servo_gate_py", "start_plugin"})
        self.assertTrue(all(f.values()), f)

    def test_drift_before_grading_refuses_with_env_error_and_never_grades(self):
        n = {"i": 0}
        real = d.grader_freeze

        def drifting():
            n["i"] += 1
            r = real()
            return r if n["i"] == 1 else {**r, "grader_dir": "drifted"}
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d, "grader_freeze", drifting), \
                mock.patch.object(d.grading, "grade", side_effect=AssertionError("graded despite drift")):
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), grade=True)
        g = rec["grader"]
        self.assertEqual((g["status"], g["exit"]), ("env_error", 2))
        self.assertIn("ENVIRONMENT ERROR", g["label"])

    def test_without_drift_it_grades(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(d.grading, "grade", return_value={"status": "ok", "exit": 0}) as g:
            rec = trial(Path(t), script(Path(t), d.FAKE_CLI), grade=True)
        g.assert_called_once()
        self.assertEqual(rec["grader"]["status"], "ok")


class Nits(unittest.TestCase):
    def test_prompt_pin_matches_the_file_and_other_prompts_are_refused(self):
        self.assertEqual(d.FROZEN_PROMPT_SHA256, common.sha256_file(d.FROZEN_PROMPT))
        with tempfile.TemporaryDirectory() as t:
            other = Path(t) / "p.txt"
            other.write_text("something else")
            boom = (mock.patch.object(d, "preflight_only", side_effect=AssertionError("preflight ran")),
                    mock.patch.object(d, "GhAuthToken", side_effect=AssertionError("credential source built")))
            with boom[0], boom[1], mock.patch.object(common, "copilot_cli_path", lambda: "/x"):
                rc = d.main(["--trial", "--prompt-file", str(other), "--i-have-owner-approval", d.APPROVAL_REF, "--expected-login", "octo"])
        self.assertEqual(rc, 2)

    def test_retained_git_hooks_and_config_become_inert_txt(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "r" / ".git" / "hooks").mkdir(parents=True)
            (t / "r" / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\necho pwn\n")
            (t / "r" / ".git" / "config").write_text("[core]\n\thooksPath = /evil\n")
            (t / "o").mkdir()
            info = d.retain_artifacts(t / "k", None, repo=t / "r", export_tree=t / "r", out_dir=t / "o", stderr="", proxy_log=[],
                                      head="h", secrets_=[])
            self.assertFalse((t / "k" / "repo" / ".git" / "hooks").exists())
            self.assertFalse((t / "k" / "repo" / ".git" / "config").exists())
            self.assertIn("echo pwn", (t / "k" / "git-evidence" / "hooks__pre-commit.txt").read_text())
            self.assertIn("hooksPath", (t / "k" / "git-evidence" / "config.txt").read_text())
            self.assertEqual(info["git_stripped_to_inert_txt"], ["hooks/pre-commit", "config"])

    def test_chunked_reader_ends_when_the_peer_closes_mid_body(self):
        class Sock:
            def __init__(self, parts):
                self.parts = list(parts)

            def recv(self, n):
                return self.parts.pop(0) if self.parts else b""
        with self.assertRaises(ConnectionError):
            px.InjectingProxy._read_body(Sock([b"5\r\nab"]), {"transfer-encoding": "chunked"}, b"")
        with self.assertRaises(ConnectionError):
            px.InjectingProxy._read_body(Sock([]), {"transfer-encoding": "chunked"}, b"")
        body, _ = px.InjectingProxy._read_body(Sock([b"3\r\nabc\r\n0\r\n\r\n"]), {"transfer-encoding": "chunked"}, b"")
        self.assertEqual(body, b"abc")

    def test_sweep_kills_a_setsid_straggler_that_references_the_run_base(self):
        import subprocess
        base = Path(tempfile.mkdtemp(prefix="v3p-c3-sweeptest-", dir="/tmp"))
        p = subprocess.Popen(["/bin/sh", "-c", "sleep 60; true", str(base)], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            import time
            time.sleep(0.5)
            self.assertIsNone(p.poll())  # a group kill of some other pgid would not reach it: it is alive
            self.assertGreaterEqual(d.sweep_run_processes(base), 1)
            self.assertEqual(p.wait(timeout=10), -9)
        finally:
            if p.poll() is None:
                p.kill()
            base.rmdir()


# ================================================================== O2 profile pinning (fake CLI streams)
PROFILE_CLI = """#!/bin/sh
PD=""; prev=""
for a in "$@"; do [ "$prev" = "--plugin-dir" ] && PD="$a"; prev="$a"; done
if [ "$1" = "--plugin-dir" ] && [ "$3" = skill ]; then
  case "$FAKE_STATIC" in
    none) echo "not json"; exit 0;;
    foreign) echo '[{"name":"evil","source":"builtin","path":"/nonexistent/evil","enabled":true},{"name":"jig-x","source":"plugin","path":"'"$2"'/a.txt","enabled":true}]'; exit 0;;
    *) echo '[{"name":"jig-x","source":"plugin","path":"'"$2"'/a.txt","enabled":true},{"name":"pr-stack","source":"builtin","path":"/nonexistent/b","enabled":false}]'; exit 0;;
  esac
fi
if [ "$1" = skill ]; then
  case "$2" in
    disable) [ -n "$FAKE_DISABLE_FAIL" ] && exit 1; echo "Disabled skill \\"$3\\""; echo '{"disabledSkills":["x"]}' > "$COPILOT_HOME/settings.json"; exit 0;;
    list) for n in customize-cloud-agent github-pr-media pr-stack; do echo "  $n (disabled) - builtin"; done; exit 0;;
  esac
fi
%s
"""


def profile_cli(t: Path, events: str, *, tail="exit 0", fail_disable=False, static="ok") -> Path:
    body = events + "\n" + tail
    if fail_disable:
        body = "exit 1"
    s = PROFILE_CLI % body
    s = s.replace('"$FAKE_STATIC"', '"%s"' % static)
    return script(t, s.replace('[ -n "$FAKE_DISABLE_FAIL" ]', '[ "%s" = 1 ]' % (1 if fail_disable else 0)))


def skills_event(skills: str) -> str:
    return "printf '%s\\n' '{\"type\":\"session.skills_loaded\",\"data\":{\"skills\":[" + skills + "]}}'"


JIG_SKILL = '{"name":"jig-x","source":"plugin","enabled":true,"path":"\'"$PD"\'/a.txt"}'
BUILTIN_ON = '{"name":"pr-stack","source":"builtin","enabled":true,"path":"/nonexistent/builtin/pr-stack/SKILL.md"}'
BUILTIN_OFF = '{"name":"pr-stack","source":"builtin","enabled":false,"path":"/nonexistent/builtin/pr-stack/SKILL.md"}'
FOREIGN_ON = '{"name":"evil","source":"plugin","enabled":true,"path":"/tmp/other-plugin/SKILL.md"}'


class ProfilePin(unittest.TestCase):
    def run_it(self, events, *, pin=True, **kw):
        with tempfile.TemporaryDirectory(prefix="v3p-prof-") as td:
            t = Path(td)
            return trial(t, profile_cli(t, events, **kw), pin_profile=pin, grade=False, timeout_s=60)

    def test_jig_only_with_builtins_disabled_passes_and_records_inventory(self):
        ev = skills_event(JIG_SKILL + "," + BUILTIN_OFF) + "\n" + "printf '%s\\n' '{\"type\":\"session.managed_settings_resolved\",\"data\":{\"source\":\"s\",\"managedKeys\":[\"model\"],\"settings\":{\"model\":\"m\"}}}'\nprintf '%s\\n' '{\"type\":\"instruction.update\",\"data\":{\"name\":\"sandbox-guidance\"}}'"
        r = self.run_it(ev)
        self.assertTrue(r["profile"]["verified"], r["profile"])
        self.assertNotIn("profile", str(r.get("run_validity")))
        self.assertTrue(r["operator_prep"]["builtin_skills_disabled"]["all_disabled"])
        self.assertEqual(r["profile"]["managed_settings_resolved"]["settings"], {"model": "m"})
        self.assertEqual(r["profile"]["instruction_updates"][0]["name"], "sandbox-guidance")
        self.assertEqual({s["name"] for s in r["profile"]["skills"]}, {"jig-x", "pr-stack"})

    def test_enabled_builtin_skill_invalidates_and_kills_early(self):
        t0 = time.time()
        r = self.run_it(skills_event(JIG_SKILL + "," + BUILTIN_ON), tail="sleep 50")
        self.assertIn("invalid: profile", r["run_validity"])
        self.assertTrue(any("profile violation" in str(i) for i in r["candidate"]["interventions"]), r["candidate"]["interventions"])
        self.assertLess(time.time() - t0, 40)  # killed early, not waited out

    def test_foreign_plugin_skill_invalidates(self):
        r = self.run_it(skills_event(JIG_SKILL + "," + FOREIGN_ON))
        self.assertIn("invalid: profile", r["run_validity"])
        self.assertEqual(r["profile"]["violations"][0]["name"], "evil")

    def test_foreign_agent_invalidates(self):
        ev = skills_event(JIG_SKILL) + "\nprintf '%s\\n' '{\"type\":\"session.custom_agents_updated\",\"data\":{\"agents\":[{\"id\":\"o:z\",\"name\":\"o:z\",\"source\":\"plugin\"}]}}'"
        r = self.run_it(ev)
        self.assertIn("invalid: profile", r["run_validity"])

    def test_no_skills_event_but_verified_prelaunch_inventory_is_verified(self):
        r = self.run_it("true")
        self.assertTrue(r["profile"]["verified"], r["profile"])
        self.assertEqual(r["profile"]["skills_verified_via"], "pre-launch inventory")
        self.assertTrue(r["operator_prep"]["skill_inventory_prelaunch"]["verified"])

    def test_foreign_enabled_skill_in_prelaunch_inventory_blocks_before_launch(self):
        r = self.run_it("true", static="foreign")
        self.assertIn("profile pin failed", r["refused"])
        self.assertNotIn("exit", r["candidate"])

    def test_no_skills_event_means_unverified_invalid(self):
        r = self.run_it("true", static="none")
        self.assertFalse(r["profile"]["verified"])
        self.assertIn("not verified", r["run_validity"])

    def test_disable_failure_blocks_before_launch(self):
        r = self.run_it("true", fail_disable=True)
        self.assertIn("profile pin failed", r["refused"])
        self.assertEqual(r["grader"]["status"], "not_run")
        self.assertNotIn("exit", r["candidate"])

    def test_counter_control_pin_off_does_not_flag(self):
        r = self.run_it(skills_event(JIG_SKILL + "," + BUILTIN_ON), pin=False)
        self.assertNotIn("invalid: profile", str(r.get("run_validity")))  # the guard is what flags it



class ServedIdEquivalence(unittest.TestCase):
    def mi(self, requested, served, approved="claude-sonnet-5.5"):
        p = px.InjectingProxy.__new__(px.InjectingProxy)
        p.log = [{"model_request": True, "requested_model": requested, "served_model": served}]
        p.model_policy = px.ModelPolicy(approved)
        p._forwarded_models = 1
        p._model_attempts = 1
        p.max_model_requests = None
        p.flag_model_requests_over = None
        return p.model_identity()

    def test_exact_alias_is_accepted_and_recorded(self):
        m = self.mi("claude-sonnet-5.5", "claude-sonnet-5-5")
        self.assertFalse(m["fallback_or_auto_observed"])
        self.assertEqual(m["served_id_equivalence_applied"], [{"requested": "claude-sonnet-5.5", "served": "claude-sonnet-5-5"}])

    def test_exact_match_applies_no_alias(self):
        m = self.mi("claude-sonnet-5.5", "claude-sonnet-5.5")
        self.assertEqual((m["fallback_or_auto_observed"], m["served_id_equivalence_applied"]), (False, []))

    def test_everything_else_is_a_mismatch(self):
        for served in ("claude-sonnet-5", "claude-sonnet-5-5-20261101", "claude-opus-5-5", "claude-sonnet-5-5 ", "CLAUDE-SONNET-5-5", ""):
            self.assertTrue(self.mi("claude-sonnet-5.5", served)["fallback_or_auto_observed"], repr(served))

    def test_table_is_closed(self):
        self.assertEqual(px.SERVED_ID_EQUIVALENCE, {"claude-sonnet-5.5": frozenset({"claude-sonnet-5-5"}),
                                                    "claude-opus-5.5": frozenset({"claude-opus-5-5"})})

    def test_guard_removed_variant_is_caught(self):
        with mock.patch.object(px, "SERVED_ID_EQUIVALENCE", {}):
            self.assertTrue(self.mi("claude-sonnet-5.5", "claude-sonnet-5-5")["fallback_or_auto_observed"])


class SkillInventoryFailClosed(unittest.TestCase):
    def inv(self, body, snap_skill=True):
        import c3_profile as cp
        with tempfile.TemporaryDirectory(prefix="v3p-inv-") as td:
            t = Path(td)
            snap = t / "snap"
            (snap / "skills").mkdir(parents=True)
            (snap / "skills" / "s.md").write_text("s")
            rows = body(snap) if callable(body) else body
            cli = script(t, "#!/bin/sh\n" + (rows if isinstance(rows, str) else "cat <<'EOF'\n" + json.dumps(rows) + "\nEOF\n"))
            return cp.skill_inventory(cli, {}, t, snap)

    def row(self, snap, **kw):
        r = {"name": "jig-s", "source": "plugin", "path": str(snap / "skills" / "s.md"), "enabled": True}
        r.update(kw)
        return r

    def test_good_inventory_verifies(self):
        r = self.inv(lambda s: [self.row(s)])
        self.assertTrue(r["verified"], r)

    def test_nonzero_exit_is_not_verified(self):
        self.assertFalse(self.inv("exit 3")["verified"])

    def test_timeout_is_not_verified(self):
        import c3_profile as cp
        with mock.patch.object(cp, "_run", side_effect=__import__("subprocess").TimeoutExpired("x", 1)):
            r = cp.skill_inventory(Path("/x"), {}, Path("/tmp"), Path("/tmp"))
        self.assertFalse(r["verified"])
        self.assertIn("TimeoutExpired", r["problem"])

    def test_valid_list_without_an_enabled_snapshot_skill_is_not_verified(self):
        r = self.inv(lambda s: [self.row(s, enabled=False)])
        self.assertFalse(r["verified"])
        self.assertIn("cannot verify", r["problem"])

    def test_missing_enabled_field_counts_as_enabled(self):
        r = self.inv([{"name": "pr-stack", "source": "builtin", "path": "/nonexistent/x"}])
        self.assertTrue(r["violations"])
        self.assertFalse(r["verified"])

    def test_non_plugin_source_inside_the_snapshot_is_a_violation(self):
        r = self.inv(lambda s: [self.row(s), self.row(s, name="sneaky", source="inherited")])
        self.assertEqual([v["name"] for v in r["violations"]], ["sneaky"])
        self.assertFalse(r["verified"])

    def test_malformed_output_is_not_verified(self):
        self.assertFalse(self.inv("echo not-json")["verified"])
        self.assertFalse(self.inv("echo '{}'")["verified"])
        self.assertFalse(self.inv("echo '[7]'")["verified"])


class ServedUnobserved(unittest.TestCase):
    def test_counts_and_all_unobserved_invalidates_a_smoke_receipt(self):
        p = px.InjectingProxy.__new__(px.InjectingProxy)
        p.log = [{"model_request": True, "requested_model": "claude-sonnet-5.5", "served_model": None},
                 {"model_request": True, "requested_model": "claude-sonnet-5.5", "served_model": "claude-sonnet-5.5"}]
        p.model_policy = px.ModelPolicy("claude-sonnet-5.5")
        p._forwarded_models = p._model_attempts = 2
        p.max_model_requests = p.flag_model_requests_over = None
        self.assertEqual(p.model_identity()["served_model_unobserved"], 1)

    def test_driver_marks_all_unobserved_invalid(self):
        with tempfile.TemporaryDirectory(prefix="v3p-su-") as td:
            t = Path(td)
            fake = script(t, "#!/bin/sh\nexit 0")
            with mock.patch.object(px.InjectingProxy, "model_identity", return_value={
                    "model_requests": 2, "served_model_unobserved": 2, "fallback_or_auto_observed": False, "approved_model_requested": True,
                    "requested_models": ["m"], "served_models": [], "ceiling_reached": False, "ceiling_exceeded": False,
                    "forwarded_model_requests": 2, "flag_over": None}):
                r = trial(t, fake, mode="smoke", model="m", grade=False)
        self.assertTrue(r["model_identity"]["served_model_all_unobserved"])
        self.assertIn("invalid: model identity", r["run_validity"])


class ProfileWatchFailClosed(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(prefix="v3p-pw-")
        self.snap = Path(self.td.name) / "snap"
        (self.snap / "agents").mkdir(parents=True)
        (self.snap / "agents" / "architect.md").write_text("---\nname: architect\n---\nx")
        (self.snap / "skills").mkdir()
        (self.snap / "skills" / "s.md").write_text("s")
        (self.snap / ".plugin").mkdir()
        (self.snap / ".plugin" / "plugin.json").write_text('{"name":"jig"}')
        self.kills = []

    def tearDown(self):
        self.td.cleanup()

    def watch(self):
        import c3_profile as cp
        return cp.ProfileWatch(self.snap, on_violation=self.kills.append)

    def ev(self, typ, data):
        return json.dumps({"type": typ, "data": data})

    def good_skill(self):
        return {"name": "jig-s", "source": "plugin", "enabled": True, "path": str(self.snap / "skills" / "s.md")}

    def test_clean_profile_is_verified(self):
        w = self.watch()
        w.feed(self.ev("session.skills_loaded", {"skills": [self.good_skill()]}))
        w.feed(self.ev("session.custom_agents_updated", {"agents": [{"id": "jig:architect", "name": "jig:architect", "source": "plugin",
                                                                      "path": str(self.snap / "agents" / "architect.md")}]}))
        self.assertTrue(w.report()["verified"], w.report())
        self.assertEqual(self.kills, [])

    def test_malformed_and_partial_events_are_unverified_and_fire_the_kill(self):
        for bad in ('{"type":"session.skills_loaded","data":', json.dumps({"type": "session.skills_loaded", "data": []}),
                    self.ev("session.skills_loaded", {"skills": "x"}), self.ev("session.custom_agents_updated", {"agents": 5}),
                    self.ev("session.skills_loaded", {"skills": [7]})):
            self.kills.clear()
            w = self.watch()
            w.feed(bad)
            r = w.report(require_skills_event=False)
            self.assertFalse(r["verified"], bad)
            self.assertEqual(len(self.kills), 1, bad)

    def test_a_malformed_entry_does_not_stop_later_entries_being_checked(self):
        w = self.watch()
        w.feed(self.ev("session.skills_loaded", {"skills": [7, {"name": "evil", "source": "builtin", "enabled": True, "path": "/x"}]}))
        self.assertEqual([v["name"] for v in w.violations], ["evil"])
        self.assertTrue(w.unparsed)

    def test_missing_enabled_key_counts_as_enabled(self):
        w = self.watch()
        w.feed(self.ev("session.skills_loaded", {"skills": [{"name": "pr-stack", "source": "builtin", "path": "/x"}]}))
        self.assertEqual([v["name"] for v in w.violations], ["pr-stack"])

    def test_explicitly_disabled_foreign_skill_is_not_a_violation(self):
        w = self.watch()
        w.feed(self.ev("session.skills_loaded", {"skills": [self.good_skill(), {"name": "pr-stack", "source": "builtin", "enabled": False, "path": "/x"}]}))
        self.assertTrue(w.report()["verified"])

    def test_foreign_path_agent_with_a_snapshot_name_is_a_violation(self):
        w = self.watch()
        w.feed(self.ev("session.custom_agents_updated", {"agents": [{"id": "o:architect", "name": "o:architect", "source": "plugin",
                                                                      "path": "/tmp/other-plugin/agents/architect.md"}]}))
        self.assertEqual([v["kind"] for v in w.violations], ["agent"])

    def test_foreign_namespace_agent_without_a_path_is_a_violation(self):
        w = self.watch()
        w.feed(self.ev("session.custom_agents_updated", {"agents": [{"id": "org:architect", "name": "org:architect", "source": "plugin"}]}))
        self.assertEqual([v["kind"] for v in w.violations], ["agent"])

    def test_jig_namespace_agent_without_a_path_passes_as_the_real_stream_shows(self):
        w = self.watch()
        self.assertEqual(w.plugin_name, "jig")
        w.feed(self.ev("session.custom_agents_updated", {"agents": [{"id": "jig:architect", "name": "jig:architect", "source": "plugin"}]}))
        self.assertTrue(w.report(require_skills_event=False)["verified"])

    def test_namespaced_agent_cannot_be_pinned_without_a_manifest_name_and_fails_closed(self):
        (self.snap / ".plugin" / "plugin.json").unlink()
        w = self.watch()
        self.assertIsNone(w.plugin_name)
        w.feed(self.ev("session.custom_agents_updated", {"agents": [{"id": "jig:architect", "name": "jig:architect", "source": "plugin"}]}))
        self.assertEqual(len(w.violations), 1)

    def test_agent_with_no_namespace_and_no_path_is_matched_by_name_and_source_only(self):
        w = self.watch()
        w.feed(self.ev("session.custom_agents_updated", {"agents": [{"id": "architect", "name": "architect", "source": "plugin"}]}))
        self.assertEqual(w.violations, [])  # documented limit: nothing more to check in that event shape
        w.feed(self.ev("session.custom_agents_updated", {"agents": [{"id": "architect", "name": "architect", "source": "user"}]}))
        self.assertEqual(len(w.violations), 1)

    def test_feed_never_raises(self):
        import c3_profile as cp
        w = self.watch()
        with mock.patch.object(cp.ProfileWatch, "_feed", side_effect=RuntimeError("boom")):
            w.feed("{}")
        self.assertFalse(w.report(require_skills_event=False)["verified"])
        self.assertEqual(len(self.kills), 1)

    def test_disable_refuses_a_copilot_home_that_is_not_the_runs(self):
        import c3_profile as cp
        with self.assertRaises(cp.ProfilePinError):
            cp.disable_builtin_skills(Path("/x/copilot"), {"COPILOT_HOME": "/tmp/elsewhere"}, Path("/tmp"), Path("/tmp/v3p-x/copilot-home"))
        with self.assertRaises(cp.ProfilePinError):
            cp.disable_builtin_skills(Path("/x/copilot"), {"COPILOT_HOME": "/tmp/random/copilot-home"}, Path("/tmp"), Path("/tmp/random/copilot-home"))


class FramingMore(Framing):
    """Extra proxy-level framing/decoding cases. It inherits Framing for the raw-socket helper, so the inherited tests run again here
    (harmless duplication, kept to avoid restructuring)."""

    def test_identity_transfer_encoding_uses_content_length(self):
        body = b'{"model":"claude-sonnet-5.5"}'
        got, fe = self._raw((self.HEAD + f"Transfer-Encoding: identity\r\nContent-Length: {len(body)}\r\n\r\n").encode() + body, close=False)
        self.assertEqual((got, fe), ([body], []))

    def test_expect_100_continue_gets_an_interim_reply_then_the_body_is_forwarded(self):
        body = b'{"model":"claude-sonnet-5.5"}'
        got = []
        up = lambda h, m, p, hd, b: got.append(b) or (200, {}, b"{}")  # noqa: E731
        with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h:
            c = socket.create_connection(("127.0.0.1", h.proxy.port), timeout=10)
            c.sendall(f"CONNECT {self.H}:443 HTTP/1.1\r\nHost: x:443\r\n\r\n".encode())
            c.recv(4096)
            s = ssl.create_default_context(cafile=str(h.ca)).wrap_socket(c, server_hostname=self.H)
            s.sendall((self.HEAD + f"Expect: 100-continue\r\nContent-Length: {len(body)}\r\n\r\n").encode())
            s.settimeout(5)
            self.assertIn(b"100 Continue", s.recv(4096))
            s.sendall(body)
            s.recv(4096)
        self.assertEqual(got, [body])

    def test_chunk_terminator_must_be_crlf_and_trailers_are_consumed(self):
        got, fe = self._raw((self.HEAD + "Transfer-Encoding: chunked\r\n\r\n").encode() + b'3\r\nabcXX0\r\n\r\n')
        self.assertEqual((got, [e["framing_error"] for e in fe]), ([], ["bad-chunk-terminator"]))
        body = b'{"model":"claude-sonnet-5.5"}'
        raw = (self.HEAD + "Transfer-Encoding: chunked\r\n\r\n").encode() + f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\nX-T: 1\r\n\r\n"
        got, fe = self._raw(raw, close=False)
        self.assertEqual((got, fe), ([body], []))

    def test_head_too_large_and_trailer_too_long_are_refused(self):
        got, fe = self._raw(b"POST /v1/messages HTTP/1.1\r\nX: " + b"a" * 70000)
        self.assertEqual(got, [])
        got, fe = self._raw((self.HEAD + "Transfer-Encoding: chunked\r\n\r\n").encode() + b"0\r\n" + b"T: " + b"a" * 70000)
        self.assertEqual((got, [e["framing_error"] for e in fe]), ([], ["trailer-too-long"]))

    def test_deflate_trailing_data_and_truncation_are_refused(self):
        import zlib
        z = zlib.compress(b'{"model":"claude-sonnet-5.5"}')
        for bad in (z + b"junk", z[:-3]):
            got = []
            up = lambda h, m, p, hd, b: got.append(b) or (200, {}, b"{}")  # noqa: E731
            with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h:
                r = via_proxy(h.proxy, h.ca, self.H, BodyEncoding.req(bad, "deflate"))
            self.assertIn(b"403", r.split(b"\r\n")[0])
            self.assertEqual(got, [])

    def test_zstd_trailing_frame_and_truncation_are_refused(self):
        from compression import zstd
        j = zstd.compress(b'{"model":"claude-sonnet-5.5"}')
        for bad in (j + j, j[:-3]):
            with self.assertRaises(px.BodyUndecodable):
                px.decode_for_inspection(bad, "zstd")

    def test_overlong_chunk_size_line_and_head_are_refused(self):
        got, fe = self._raw((self.HEAD + "Transfer-Encoding: chunked\r\n\r\n").encode() + b"1" * 70000)
        self.assertEqual(got, [])
        self.assertTrue(fe and "too-long" in fe[0]["framing_error"], fe)

    def test_gzip_trailing_garbage_and_second_member_are_refused(self):
        import gzip
        j = gzip.compress(b'{"model":"claude-sonnet-5.5"}')
        for z in (j + b"garbage", j + gzip.compress(b'{"model":"auto"}'), j[:-4]):
            got = []
            up = lambda h, m, p, hd, b: got.append(b) or (200, {}, b"{}")  # noqa: E731
            with ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h:
                r = via_proxy(h.proxy, h.ca, self.H, BodyEncoding.req(z, "gzip"))
            self.assertIn(b"403", r.split(b"\r\n")[0])
            self.assertEqual(got, [])

    def test_decoded_size_cap_at_proxy_level(self):
        import gzip
        z = gzip.compress(b'{"model":"claude-sonnet-5.5","pad":"' + b"a" * 5000 + b'"}')
        got = []
        up = lambda h, m, p, hd, b: got.append(b) or (200, {}, b"{}")  # noqa: E731
        with mock.patch.object(px, "MAX_DECODED_BODY", 1000), ProxyHarness(up, model_policy=px.ModelPolicy("claude-sonnet-5.5")) as h:
            r = via_proxy(h.proxy, h.ca, self.H, BodyEncoding.req(z, "gzip"))
        self.assertIn(b"403", r.split(b"\r\n")[0])
        self.assertEqual(got, [])


# ================================================================== the real pinned CLI, offline (stub upstream only)
def _real_cli():
    p = common.copilot_cli_path()
    return Path(p) if p and Path(p).exists() and Path(p).resolve().is_file() and common.sha256_file(Path(p).resolve()) == d.PIN_CLI["sha256"] else None


@unittest.skipUnless(_real_cli(), "pinned real CLI missing")
@unittest.skipUnless(d.PLUGIN_SRC.is_dir(), "installed jig plugin missing")
class RealCliTransport(unittest.TestCase):
    """Empirical transport proof: TLS validation of the throwaway CA completes inside the deny-default sandbox with the
    two TLS_PERMITS and not with either dropped; each CA env var is honoured on its own; the swap works end to end."""

    @classmethod
    def setUpClass(cls):
        cls.cli = _real_cli().resolve()

    def probe(self, **kw):
        return d.transport_probe(self.cli, common.CACHE, d.PLUGIN_SRC, **kw)

    def test_preflight_only_is_ready_with_no_model_call_and_no_real_credential(self):
        with mock.patch.object(d.GhAuthToken, "token", side_effect=AssertionError("real credential read")):
            rec = d.preflight_only(self.cli, common.CACHE, d.PLUGIN_SRC)
        self.assertEqual(rec["status"], "ready", rec.get("blocked_probes"))
        t = rec["transport"]
        self.assertFalse(t["model_call_made"])
        self.assertEqual(t["forwarded_to_real_upstream"], 0)
        self.assertTrue(t["tls_established_inside_sandbox"])
        self.assertTrue(t["client_sent_dummy_only"])
        self.assertIn("fake-credential", t["upstream_saw"])  # dummy -> (fake) real swap happened operator side
        self.assertFalse(t["fake_secrets_in_candidate_output"])
        self.assertEqual(t["refused_requests"], [])
        self.assertEqual(t["refused_endpoints"], [])  # everything the real CLI asked the stub is inside the endpoint allowlist
        c = t["dummy_confinement"]
        self.assertFalse(c["fake_real_secret_in_sandboxed_shell_env"])
        self.assertFalse(c["fake_real_secret_in_cli_written_files"])
        self.assertIsInstance(c["dummy_in_cli_written_files"], list)  # recorded honestly (may be non-empty)
        self.assertEqual(c["sandboxed_shell_exec_exit"], 0)
        self.assertTrue(c["dummy_visible_in_sandboxed_shell_env"])  # by design; confinement is the endpoint allowlist
        self.assertNotIn(str(Path.home()), json.dumps(rec["transport"]))

    def test_each_tls_permit_is_load_bearing_drop_one(self):
        for i, rule in enumerate(d.TLS_PERMITS):
            kept = tuple(r for j, r in enumerate(d.TLS_PERMITS) if j != i)
            r = self.probe(tls_permits=kept)
            self.assertFalse(r["tls_established_inside_sandbox"], f"dropping {rule} did not break TLS: permit is not needed")

    def test_either_ca_env_var_alone_is_honoured_and_neither_is_not(self):
        for drop in (("SSL_CERT_FILE",), ("NODE_EXTRA_CA_CERTS",)):
            self.assertTrue(self.probe(env_drop=drop)["tls_established_inside_sandbox"], drop)
        self.assertFalse(self.probe(env_drop=("SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS"))["tls_established_inside_sandbox"])

    def test_probe_is_blocked_when_substitution_is_not_observed(self):
        with mock.patch.object(d, "transport_probe", return_value={
                "tls_established_inside_sandbox": True, "requests_seen": 1, "client_sent_dummy_only": True,
                "upstream_saw": ["other"], "fake_secrets_in_candidate_output": False}):
            rec = d.preflight_only(self.cli, common.CACHE, d.PLUGIN_SRC)
        self.assertEqual(rec["status"], "blocked")
        self.assertTrue([b for b in rec["blocked_probes"] if "substitution" in b])

    def test_identity_drift_blocks_the_real_preflight(self):
        with mock.patch.object(d, "PIN_CLI", {"sha256": "0" * 64, "version": "x"}):
            rec = d.preflight_only(self.cli, common.CACHE, d.PLUGIN_SRC)
        self.assertEqual((rec["status"], rec["blocked_probe"]), ("blocked", "cli-identity"))
        self.assertNotIn("transport", rec)


# ================================================================== profile B (thin front door): offline only, no model, no credential
import c3_profile as prof  # noqa: E402

B_SKILLS = ("start", "spec-workflow", "tdd-loop", "bug-fix", "independent-review", "memory-sync")
TINY_A_SKILLS = ("analyze", "explain", "spec-workflow", "tdd-loop", "bug-fix", "independent-review", "memory-sync")


def tiny_a_cache(root: Path, plugin_json='{\n  "name": "jig",\n  "version": "2.16.2"\n}\n') -> tuple[Path, str]:
    a = root / "cache" / "jig-plugin-aaaaaaaaaaaa"
    (a / ".plugin").mkdir(parents=True)
    (a / ".plugin" / "plugin.json").write_text(plugin_json)
    (a / ".github" / "hooks").mkdir(parents=True)
    (a / ".github" / "hooks" / "hooks.json").write_text("{}\n")
    for n in TINY_A_SKILLS:
        (a / ".github" / "skills" / n).mkdir(parents=True)
        (a / ".github" / "skills" / n / "SKILL.md").write_text(f"---\nname: {n}\n---\nbody {n}\n")
        (a / ".github" / "skills" / n / "helper.py").write_text("x = 1\n")
    (a / ".github" / "skills" / "_common").mkdir()
    (a / ".github" / "skills" / "_common" / "helper.py").write_text("x = 1\n")  # a shared dir, not a skill
    d._chmod_tree(a, writable=False)
    return a, common.digest_of_digest(common.tree_digest(a, skip_dirs=()))


class ProfileBCase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(d, "B_EXPECTED_DIGEST", None)  # the real pin would reject these synthetic caches
        patcher.start()
        self.addCleanup(patcher.stop)
        self.td = tempfile.TemporaryDirectory()
        self.t = Path(self.td.name)
        self.addCleanup(self.td.cleanup)
        self.addCleanup(lambda: d._chmod_tree(self.t, writable=True))
        self.a, self.adig = tiny_a_cache(self.t)
        p = mock.patch.object(d, "A_PROFILE_DIGEST", self.adig)
        p.start()
        self.addCleanup(p.stop)

    def build(self):
        return d.build_profile_b(self.a, self.t / "cache")


class ProfileBBuild(ProfileBCase):
    def test_b_is_a_plus_start_and_the_version_string_only(self):
        a_modes = {p: p.stat().st_mode for p in [self.a, *self.a.rglob("*")]}
        snap = self.build()
        b = Path(snap["path"])
        self.assertEqual(b.name, f"jig-plugin-{snap['tree_digest'][:12]}")
        self.assertEqual(b.parent, self.t / "cache")
        da, db = common.tree_digest(self.a, skip_dirs=()), common.tree_digest(b, skip_dirs=())
        self.assertEqual(sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k)),
                         [".github/skills/start/SKILL.md", ".plugin/plugin.json"])
        self.assertEqual((b / ".github/skills/start/SKILL.md").read_bytes(), d.B_START_SKILL.read_bytes())
        self.assertEqual((b / ".plugin/plugin.json").read_bytes(),
                         (self.a / ".plugin/plugin.json").read_bytes().replace(b'"version": "2.16.2"', b'"version": "2.16.2+thin-b.1"'))
        self.assertEqual((snap["profile"], snap["a_tree_digest"], snap["plugin_version"]), ("b", self.adig, "2.16.2+thin-b.1"))
        self.assertEqual(snap["enabled_set"], sorted(B_SKILLS))
        self.assertEqual(snap["disabled_skills"], ["analyze", "explain"])
        self.assertIn("built from A snapshot", snap["source"])
        self.assertFalse(os.access(b / ".plugin/plugin.json", os.W_OK))
        self.assertEqual(common.digest_of_digest(db), snap["tree_digest"])
        self.assertEqual({p: p.stat().st_mode for p in [self.a, *self.a.rglob("*")]}, a_modes)  # A untouched, modes included
        self.assertEqual(common.digest_of_digest(da), self.adig)

    def test_rebuild_is_reproducible(self):
        s1 = self.build()
        s2 = self.build()
        self.assertEqual((s1["tree_digest"], s1["path"]), (s2["tree_digest"], s2["path"]))
        self.assertEqual(len(list((self.t / "cache").iterdir())), 2)  # A + B, no temp leftovers

    def test_a_digest_mismatch_refuses_before_copying(self):
        with mock.patch.object(d, "A_PROFILE_DIGEST", "0" * 64):
            with self.assertRaises(d.DriverRefusal) as cm:
                self.build()
        self.assertEqual(cm.exception.probe, "profile-b")
        self.assertEqual([p.name for p in (self.t / "cache").iterdir()], [self.a.name])

    def test_version_must_occur_exactly_once(self):
        for name, text in (("none", '{"version":"2.16.2"}'), ("twice", '{"version": "2.16.2", "x": {"version": "2.16.2"}}')):
            with self.subTest(name):
                t2 = self.t / name
                t2.mkdir()
                a2, dig = tiny_a_cache(t2, text)
                self.addCleanup(lambda p=t2: d._chmod_tree(p, writable=True))
                with mock.patch.object(d, "A_PROFILE_DIGEST", dig):
                    with self.assertRaises(d.DriverRefusal) as cm:
                        d.build_profile_b(a2, t2 / "cache")
                self.assertIn("version", cm.exception.detail)
                self.assertEqual([p.name for p in (t2 / "cache").iterdir()], [a2.name])

    def test_unfrozen_until_pinned_and_a_pinned_mismatch_refuses(self):
        snap = self.build()
        self.assertEqual(snap["b_digest_status"], "unfrozen")
        with mock.patch.object(d, "B_EXPECTED_DIGEST", snap["tree_digest"]):
            self.assertEqual(self.build()["b_digest_status"], "pinned")
        with mock.patch.object(d, "B_EXPECTED_DIGEST", "1" * 64):
            t2 = self.t / "again"
            t2.mkdir()
            with self.assertRaises(d.DriverRefusal) as cm:
                d.build_profile_b(self.a, t2 / "cache")
        self.assertIn("pinned", cm.exception.detail)
        self.assertEqual(list((t2 / "cache").iterdir()), [])  # nothing left behind on a refusal

    def test_a_changed_during_the_build_refuses(self):
        real, calls = d._tree_hash, []

        def flaky(p):
            calls.append(Path(p))
            h = real(p)
            return "f" * 64 if Path(p) == self.a and len([c for c in calls if c == self.a]) == 2 else h
        with mock.patch.object(d, "_tree_hash", flaky):
            with self.assertRaises(d.DriverRefusal) as cm:
                self.build()
        self.assertIn("changed", cm.exception.detail)

    def test_a_missing_or_start_collision_refuses(self):
        with self.assertRaises(d.DriverRefusal):
            d.build_profile_b(self.t / "nope", self.t / "cache")

    def test_a_with_a_start_skill_refuses_as_collision(self):
        t2 = self.t / "collide"
        t2.mkdir()
        a2, _ = tiny_a_cache(t2)
        self.addCleanup(lambda: d._chmod_tree(t2, writable=True))
        d._chmod_tree(a2, writable=True)
        (a2 / ".github" / "skills" / "start").mkdir()
        (a2 / ".github" / "skills" / "start" / "SKILL.md").write_text("---\nname: start\n---\nA start\n")
        d._chmod_tree(a2, writable=False)
        dig = common.digest_of_digest(common.tree_digest(a2, skip_dirs=()))
        with mock.patch.object(d, "A_PROFILE_DIGEST", dig):  # the digest check passes, so only the collision can refuse
            with self.assertRaises(d.DriverRefusal) as cm:
                d.build_profile_b(a2, t2 / "cache")
        self.assertEqual(cm.exception.probe, "profile-b")
        self.assertIn("`start`", cm.exception.detail)
        self.assertEqual([p.name for p in (t2 / "cache").iterdir()], [a2.name])  # nothing left behind

    def test_a_missing_allowed_skill_refuses(self):
        with mock.patch.object(prof, "B_ALLOWED", (*B_SKILLS, "ghost")):
            with self.assertRaises(d.DriverRefusal):
                self.build()

    def test_plugin_src_is_never_snapshotted_under_b_and_a_stays_unchanged(self):
        cache = self.t / "cache"
        a_dig = common.tree_digest(self.a, skip_dirs=())
        with mock.patch.object(d, "snapshot_plugin", side_effect=AssertionError("PLUGIN_SRC snapshotted under b")):
            rec = trial(self.t, script(self.t, d.FAKE_CLI), plugin_src=Path("/nonexistent/installed-plugin"), plugin_cache=cache,
                        profile="b", profile_a_cache=self.a)
        self.assertNotIn("refused", rec, rec.get("refused"))
        snap = rec["operator_prep"]["plugin_snapshot"]
        self.assertEqual((snap["profile"], snap["a_tree_digest"]), ("b", self.adig))
        self.assertNotEqual(snap["tree_digest"], self.adig)
        self.assertEqual(common.tree_digest(self.a, skip_dirs=()), a_dig)
        self.assertEqual(rec["operator_prep"]["profile"]["b_digest_status"], "unfrozen")

    def test_profile_a_default_is_unchanged(self):
        seen = {}
        real = d.snapshot_plugin

        def spy(src, dest):
            seen["args"] = (src, dest)
            return real(src, dest)
        (self.t / "pa").mkdir()
        plugin = tiny_plugin(self.t / "pa")
        with mock.patch.object(d, "snapshot_plugin", spy):
            rec = trial(self.t, script(self.t, d.FAKE_CLI), plugin_src=plugin, plugin_cache=self.t / "cache2")
        self.assertEqual(seen["args"], (plugin, self.t / "cache2"))
        self.assertNotIn("profile", rec["operator_prep"])
        self.assertNotIn("profile", rec["operator_prep"]["plugin_snapshot"])


class ProfileBModes(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(d, "B_EXPECTED_DIGEST", None)  # the real pin would reject these synthetic caches
        patcher.start()
        self.addCleanup(patcher.stop)
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        pf = Path(self.t.name) / "p.txt"
        pf.write_text("x")
        self.pf = str(pf)

    def boom(self):
        return (mock.patch.object(d, "preflight_only", side_effect=AssertionError("preflight must not run")),
                mock.patch.object(d, "GhAuthToken", side_effect=AssertionError("credential source built")),
                mock.patch.object(d, "RealUpstream", side_effect=AssertionError("upstream built")),
                mock.patch.object(d, "run_trial", side_effect=AssertionError("launched")))

    def live(self, kind, *extra):
        base = [f"--{kind}", "--profile", "b", "--expected-login", "octo", *extra]
        return base + (["--prompt-file", str(d.FROZEN_PROMPT)] if kind == "trial" else [])

    def test_b_live_modes_refuse_with_the_125_01b_reference_before_any_credential_lookup(self):
        p1, p2, p3, p4 = self.boom()
        with p1, p2, p3, p4:
            for kind in ("smoke", "trial"):
                self.assertEqual(d.main(self.live(kind, "--i-have-owner-approval", "tasks.md#o1o2-record-for-125-01b")), 2)
                self.assertEqual(d.main(self.live(kind)), 2)
                self.assertEqual(d.main(self.live(kind, "--i-have-owner-approval", "")), 2)

    def test_b_live_needs_both_a_pinned_digest_and_a_b_approval_reference(self):
        self.assertEqual(d.B_APPROVAL_REF, "tasks.md#b-approval-record-for-125-02")
        self.assertNotEqual(d.B_APPROVAL_REF, d.APPROVAL_REF)
        p1, p2, p3, p4 = self.boom()
        with p1, p2, p3, p4:
            with mock.patch.object(d, "B_EXPECTED_DIGEST", "1" * 64), mock.patch.object(d, "B_APPROVAL_REF", None):  # digest pinned, no approval reference: still refused
                self.assertEqual(d.main(self.live("smoke", "--i-have-owner-approval", d.APPROVAL_REF)), 2)
            with mock.patch.object(d, "B_APPROVAL_REF", "tasks.md#b-approval"):  # reference set, digest unpinned: still refused
                self.assertEqual(d.main(self.live("smoke", "--i-have-owner-approval", "tasks.md#b-approval")), 2)
        with mock.patch.object(d, "B_EXPECTED_DIGEST", "1" * 64), mock.patch.object(d, "B_APPROVAL_REF", "tasks.md#b-approval"), \
                mock.patch.object(d, "preflight_only", return_value={"status": "blocked", "blocked_probes": ["x"]}), \
                mock.patch.object(d, "GhAuthToken", side_effect=AssertionError("credential source built")):
            for kind in ("smoke", "trial"):  # both set and equal: the gate passes (here it then stops at the blocked preflight)
                self.assertEqual(d.main(self.live(kind, "--i-have-owner-approval", "tasks.md#b-approval", "--out",
                                                  str(Path(self.t.name) / "o.json"))), 3)
                self.assertEqual(d.main(self.live(kind, "--i-have-owner-approval", d.APPROVAL_REF, "--out",
                                                  str(Path(self.t.name) / "o.json"))), 2)  # the A reference is not the B one

    def test_real_b_reference_passes_the_gate_and_other_references_do_not(self):
        out = str(Path(self.t.name) / "o.json")
        p1, p2, p3, p4 = self.boom()
        with p1, p2, p3, p4, mock.patch.object(d, "B_EXPECTED_DIGEST", "1" * 64):  # real B_APPROVAL_REF, digest pinned
            for kind in ("smoke", "trial"):
                for ref in ("tasks.md#o1o2-record-for-125-01b", d.APPROVAL_REF, ""):
                    self.assertEqual(d.main(self.live(kind, "--i-have-owner-approval", ref)), 2)
                self.assertEqual(d.main(self.live(kind)), 2)
        with mock.patch.object(d, "B_EXPECTED_DIGEST", "1" * 64), \
                mock.patch.object(d, "preflight_only", return_value={"status": "blocked", "blocked_probes": ["x"]}), \
                mock.patch.object(d, "GhAuthToken", side_effect=AssertionError("credential source built")):
            for kind in ("smoke", "trial"):
                self.assertEqual(d.main(self.live(kind, "--i-have-owner-approval", "tasks.md#b-approval-record-for-125-02",
                                                  "--out", out)), 3)

    def test_profile_a_gating_is_unchanged(self):
        with mock.patch.object(d, "preflight_only", return_value={"status": "blocked", "blocked_probes": ["x"]}), \
                mock.patch.object(d, "GhAuthToken", side_effect=AssertionError("credential source built")):
            out = str(Path(self.t.name) / "o.json")
            for argv in (["--smoke", "--expected-login", "octo", "--i-have-owner-approval", d.APPROVAL_REF, "--out", out],
                         ["--smoke", "--profile", "a", "--expected-login", "octo", "--i-have-owner-approval", d.APPROVAL_REF, "--out", out]):
                self.assertEqual(d.main(argv), 3)
            self.assertEqual(d.main(["--smoke", "--profile", "a", "--expected-login", "octo"]), 2)

    def test_profile_flag_validation(self):
        for bad in (["--profile-inventory", "--profile", "c"], ["--dry-run", "--profile-a-cache", "/x"],
                    ["--dry-run", "--profile", "a", "--profile-a-cache", "/x"]):
            with self.assertRaises(SystemExit):
                d.main(bad)

    def test_default_receipt_names_and_call_shapes(self):
        wrote = []
        with mock.patch.object(common, "write_json", lambda p, o: wrote.append(Path(p))), \
                mock.patch.object(d, "profile_inventory", return_value={"status": "ok"}) as pi, \
                mock.patch.object(d, "preflight_only", return_value={"status": "ready"}) as pf, \
                mock.patch.object(d, "run_trial", return_value={"grader": {"status": "x"}}) as rt:
            for flag in ("--profile-inventory", "--preflight-only", "--dry-run"):
                d.main([flag])
                d.main([flag, "--profile", "b", "--profile-a-cache", "/some/a"])
        names = [p.name for p in wrote]
        self.assertEqual(names[0], "profile-inventory.json")
        self.assertEqual(names[1], "profile-inventory-b.json")
        self.assertRegex(names[2], r"^preflight-only-\d{8}T\d{6}Z\.json$")
        self.assertRegex(names[3], r"^preflight-only-b-\d{8}T\d{6}Z\.json$")
        self.assertRegex(names[4], r"^dry-run-\d{8}T\d{6}Z\.json$")
        self.assertRegex(names[5], r"^dry-run-b-\d{8}T\d{6}Z\.json$")
        self.assertTrue(all(p.parent == d.EVIDENCE for p in wrote))
        # A: exactly today's positional call shape, no new keyword; B: profile + cache passed
        self.assertEqual(pi.call_args_list[0].args, (Path(common.copilot_cli_path() or ""), common.CACHE, d.PLUGIN_SRC))
        self.assertEqual(pi.call_args_list[0].kwargs, {})
        self.assertEqual((pi.call_args_list[1].kwargs["profile"], pi.call_args_list[1].kwargs["a_cache"]), ("b", Path("/some/a")))
        self.assertEqual(pf.call_args_list[0].kwargs, {})
        self.assertEqual(pf.call_args_list[1].kwargs["profile"], "b")
        self.assertNotIn("profile", rt.call_args_list[0].kwargs)
        self.assertEqual(rt.call_args_list[1].kwargs["profile"], "b")

    def test_default_a_cache_is_the_retained_a_snapshot(self):
        self.assertEqual(d.A_CACHE_DEFAULT, common.CACHE / "jig-plugin-d80803ea045b")
        self.assertTrue(d.A_PROFILE_DIGEST.startswith("d80803ea045b"))

    def test_profile_inventory_b_never_chmods_the_cache_and_a_still_does(self):
        cache = Path(self.t.name) / "cache"
        cache.mkdir()
        with mock.patch.object(d, "check_identity", side_effect=d.DriverRefusal("cli-identity", "x")), \
                mock.patch.object(d, "_chmod_tree") as ch:
            rec = d.profile_inventory(Path("/x"), cache, Path("/y"), profile="b", a_cache=Path("/nope"))
            self.assertEqual(rec["status"], "blocked")
            ch.assert_not_called()
            with self.assertRaises(d.DriverRefusal):
                d.profile_inventory(Path("/x"), cache, Path("/y"))
            ch.assert_called_once_with(cache, writable=True)  # today's A behaviour, untouched

    def test_profile_inventory_top_level_snapshot_sha256_b_from_tree_digest_a_unchanged(self):
        cache = Path(self.t.name) / "cache"
        cache.mkdir()
        snap_dir = Path(self.t.name) / "snap"
        snap_dir.mkdir()
        bsnap = {"path": str(snap_dir), "a_tree_digest": "a" * 64, "tree_digest": "b" * 64, "b_digest_status": "pinned",
                 "enabled_set": [], "disabled_skills": [], "plugin_version": "x", "files": [], "source": {}}
        asnap = {"path": str(snap_dir), "tree_digest": "c" * 64}

        def fake_export(dest):
            (Path(dest) / "tree").mkdir(parents=True)

        def run(profile, snap):
            with mock.patch.object(d, "check_identity", return_value={}), \
                    mock.patch.object(d, "_snapshot", return_value=snap), \
                    mock.patch.object(d, "snapshot_plugin", return_value=snap), \
                    mock.patch.object(d.export_h02, "export", side_effect=fake_export), \
                    mock.patch.object(d, "build_launch", return_value={"env": {}, "dirs": {"copilot_home": Path("/tmp")}}), \
                    mock.patch.object(d.c3_profile, "disable_builtin_skills", return_value=[]), \
                    mock.patch.object(d.c3_profile, "instruction_inventory", return_value={}), \
                    mock.patch.object(d.c3_profile, "skill_inventory", return_value={}), \
                    mock.patch.object(d, "_chmod_tree"):
                return d.profile_inventory(Path("/x"), cache, Path("/y"), profile=profile, a_cache=Path("/a"))

        rec = run("b", bsnap)
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(rec["plugin_snapshot_sha256"], "b" * 64)
        self.assertEqual(rec["plugin_snapshot_sha256"], rec["profile"]["b_digest"])
        self.assertIsNone(run("a", asnap)["plugin_snapshot_sha256"])  # A unchanged: still null


class ProfileBEnforcement(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(d, "B_EXPECTED_DIGEST", None)  # the real pin would reject these synthetic caches
        patcher.start()
        self.addCleanup(patcher.stop)
        self.td = tempfile.TemporaryDirectory()
        self.t = Path(self.td.name)
        self.addCleanup(self.td.cleanup)
        self.snap = self.t / "snap"
        for n in (*B_SKILLS, "analyze", "explain"):
            (self.snap / ".github" / "skills" / n).mkdir(parents=True)
            (self.snap / ".github" / "skills" / n / "SKILL.md").write_text(n)

    def rows(self, enabled, *, prefix=""):
        out = []
        for n in (*B_SKILLS, "analyze", "explain"):
            out.append({"name": prefix + n, "source": "plugin", "enabled": n in enabled,
                        "path": str(self.snap / ".github" / "skills" / n)})
        return out

    def inventory(self, rows, **kw):
        j = self.t / "rows.json"
        j.write_text(json.dumps(rows))
        cli = script(self.t, f'#!/bin/sh\ncat "{j}"\n')
        return prof.skill_inventory(cli, {}, self.t, self.snap, **kw)

    def test_exactly_the_six_enabled_passes_in_either_name_form(self):
        for prefix in ("", "jig:"):
            inv = self.inventory(self.rows(B_SKILLS, prefix=prefix), allowed=prof.B_ALLOWED)
            self.assertTrue(inv["verified"], inv)
            self.assertEqual(inv["violations"], [])

    def test_extra_enabled_skill_is_a_violation_and_a_missing_one_is_unverified(self):
        inv = self.inventory(self.rows((*B_SKILLS, "analyze")), allowed=prof.B_ALLOWED)
        self.assertFalse(inv["verified"])
        self.assertEqual([v["name"] for v in inv["violations"]], ["analyze"])
        inv = self.inventory(self.rows([s for s in B_SKILLS if s != "memory-sync"]), allowed=prof.B_ALLOWED)
        self.assertFalse(inv["verified"])
        self.assertIn("memory-sync", inv["problem"])

    def test_profile_a_keeps_todays_rule(self):
        inv = self.inventory(self.rows((*B_SKILLS, "analyze")))
        self.assertTrue(inv["verified"], inv)

    def stream(self, enabled, *, prefix=""):
        rows = [{"name": prefix + r["name"], "source": "plugin", "enabled": r["enabled"], "path": r["path"] + "/SKILL.md"}
                for r in self.rows(enabled)]
        return json.dumps({"type": "session.skills_loaded", "data": {"skills": rows}})

    def watch(self, line, allowed):
        w = prof.ProfileWatch(self.snap, allowed=allowed) if allowed else prof.ProfileWatch(self.snap)
        w.feed(line)
        return w, w.report(require_skills_event=True)

    def test_enabled_analyze_is_a_violation_under_b_but_not_under_a(self):
        line = self.stream((*B_SKILLS, "analyze"))
        w, rep = self.watch(line, prof.B_ALLOWED)
        self.assertEqual([v["name"] for v in w.violations], ["analyze"])
        self.assertFalse(rep["verified"])
        w, rep = self.watch(line, None)
        self.assertEqual(w.violations, [])
        self.assertTrue(rep["verified"])

    def test_b_stream_with_exactly_the_six_is_verified_in_either_name_form(self):
        for prefix in ("", "jig:"):
            w, rep = self.watch(self.stream(B_SKILLS, prefix=prefix), prof.B_ALLOWED)
            self.assertTrue(rep["verified"], rep)

    def test_b_stream_missing_an_allowed_skill_is_not_verified(self):
        w, rep = self.watch(self.stream([s for s in B_SKILLS if s != "start"]), prof.B_ALLOWED)
        self.assertFalse(rep["verified"])
        self.assertIn("start", rep["problem"])

    def test_b_watch_stays_fail_closed_and_fires_the_early_kill(self):
        fired = []
        w = prof.ProfileWatch(self.snap, on_violation=fired.append, allowed=prof.B_ALLOWED)
        w.feed('{"type":"session.skills_loaded","data":{"skills":[1]}}')
        w.feed("{bad")
        self.assertFalse(w.report()["verified"])
        self.assertEqual(len(fired), 1)
        w2 = prof.ProfileWatch(self.snap, on_violation=fired.append, allowed=prof.B_ALLOWED)
        w2.feed(self.stream((*B_SKILLS, "explain")))
        self.assertEqual(len(fired), 2)

    def test_run_applies_the_disables_and_the_b_allowed_set(self):
        # fake CLI: records every `skill disable`, lists whatever is not disabled from the snapshot passed via --plugin-dir
        a, adig = tiny_a_cache(self.t)
        log = self.t / "disabled.log"
        cli = script(self.t, f"""#!/bin/sh
if [ "$1" = "--plugin-dir" ] && [ "$3" = skill ] && [ "$5" = "--json" ]; then
  printf '['; sep=''
  for n in "$2"/.github/skills/*; do [ -f "$n/SKILL.md" ] || continue; b=$(basename "$n"); en=true
    grep -qx "$b" "{log}" 2>/dev/null && en=false
    printf '%s{{"name":"%s","source":"plugin","enabled":%s,"path":"%s"}}' "$sep" "$b" "$en" "$n"; sep=','
  done; printf ']'; exit 0
fi
if [ "$1" = "--plugin-dir" ] && [ "$3" = skill ]; then PD="$2"; shift 2; fi
if [ "$1" = skill ] && [ "$2" = disable ]; then echo "$3" >> "{log}"; echo "Disabled skill \\"$3\\""; echo '{{"disabledSkills":[]}}' > "$COPILOT_HOME/settings.json"; exit 0; fi
if [ "$1" = skill ] && [ "$2" = list ]; then for n in $(cat "{log}"); do echo "  $n (disabled) - x"; done; exit 0; fi
exit 0
""")
        with mock.patch.object(d, "A_PROFILE_DIGEST", adig):
            rec = trial(self.t, cli, plugin_src=Path("/nonexistent"), plugin_cache=self.t / "cache", profile="b", profile_a_cache=a,
                        pin_profile=True, timeout_s=60)
        self.addCleanup(lambda: d._chmod_tree(self.t, writable=True))
        self.assertNotIn("refused", rec, rec.get("refused"))
        disabled = log.read_text().split()
        self.assertEqual(sorted(disabled), sorted(["customize-cloud-agent", "github-pr-media", "pr-stack", "analyze", "explain"]))
        inv = rec["operator_prep"]["skill_inventory_prelaunch"]
        self.assertEqual(inv["violations"], [])
        self.assertEqual(sorted(s["name"] for s in inv["skills"] if s["enabled"]), sorted(B_SKILLS))


class Q6HeaderProvenance(unittest.TestCase):
    def test_assumption_holds_with_a_sandboxed_candidate_that_exited_before_grading(self):
        import q6_header_provenance as q6
        r = q6.run()
        self.assertEqual(r["candidate"]["exit"], 0)
        self.assertTrue(r["assumption_checks"]["candidate_process_group_exited_before_grading"])
        self.assertTrue(r["assumption_checks"]["candidate_could_not_reach_grader_port_with_forged_headers"])  # EPERM from the profile
        self.assertTrue(r["assumption_checks"]["forged_header_page_still_refused_by_gate"])
        self.assertFalse(r["grader"]["test_only_switches"]["gates_off"])  # a real grade, not a calibration counter-control
        self.assertTrue(r["assumption_holds"])


if __name__ == "__main__":
    unittest.main()
