"""Offline probe (operator prep): REAL pinned CLI, FAKE credential, loopback stub upstream, no network, no model call.

Captures the CLI request FRAMING (headers + proxy body_diagnostics, never body text) of any POST /v1/messages it sends.
Usage: python3 c3_offline_cli_probe.py [--models-shape array|data|models]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c3_driver as d  # noqa: E402
import common  # noqa: E402

SHAPE = (sys.argv[sys.argv.index("--models-shape") + 1] if "--models-shape" in sys.argv else "array")
MODELS_SHAPES = {"array": lambda m: m, "data": lambda m: {"data": m}, "models": lambda m: {"models": m}}
MODEL = {"id": "claude-sonnet-5.5", "name": "Claude Sonnet 5.5", "object": "model", "vendor": "Anthropic", "version": "claude-sonnet-5.5",
         "model_picker_enabled": True, "capabilities": {"family": "claude-sonnet-5.5", "type": "chat", "supports": {"streaming": True, "tool_calls": True},
                                                        "limits": {"max_context_window_tokens": 200000, "max_output_tokens": 16000}},
         "supported_endpoints": ["/v1/messages"]}
if "--model-json" in sys.argv:  # schema bisecting: replace the model entry
    MODEL = json.loads(sys.argv[sys.argv.index("--model-json") + 1])
META_SHAPE = (sys.argv[sys.argv.index("--meta-shape") + 1] if "--meta-shape" in sys.argv else "models")
META_SHAPES = MODELS_SHAPES
captured = {}
RealProxy = d.InjectingProxy


class Cap(RealProxy):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        captured["proxy"] = self


class Stub(d.StubCopilotUpstream):
    def __call__(self, host, method, path, headers, body):
        p = path.split("?")[0]
        captured.setdefault("reqs", []).append((host, method, p))
        if p.endswith("/v1/messages"):  # framing only: header names/values (no auth), byte count; never body text
            captured["messages_framing"] = {"headers": {k: v for k, v in headers.items() if k.lower() not in ("authorization", "x-api-key")},
                                            "body_bytes": len(body or b"")}
        if p.startswith("/copilot_internal/v2/token") or p.startswith("/copilot_internal/user"):
            if p.startswith("/copilot_internal/user"):
                return 200, {"content-type": "application/json"}, json.dumps({
                    "login": "stub", "copilot_plan": "enterprise", "chat_enabled": True, "cli_enabled": True,
                    "access_type_sku": "copilot_enterprise_seat", "endpoints": {"api": "https://api.enterprise.githubcopilot.com"}}).encode()
            return super().__call__(host, method, path, headers, body)
        J = {"content-type": "application/json"}
        if p == "/models":
            return 200, J, json.dumps(MODELS_SHAPES[SHAPE]([MODEL])).encode()
        if p == "/meta":
            return 200, J, json.dumps(META_SHAPES[META_SHAPE]([MODEL])).encode()
        if p in ( "/copilot_internal/managed_settings", "/copilot_internal/team_customizations"):
            return 200, J, b"{}"
        return 403, J, b'{"message":"stub: refused"}'


orig_bl = d.build_launch


def bl(**kw):
    kw["model"] = "claude-sonnet-5.5"
    kw["prompt"] = "say hi"
    ln = orig_bl(**kw)
    if "--disable-skills" in sys.argv:  # what c3_profile.disable_builtin_skills leaves behind (same file, same content shape)
        (ln["dirs"]["copilot_home"] / "settings.json").write_text(json.dumps({"disabledSkills": [
            "customize-cloud-agent", "github-pr-media", "pr-stack"]}))
    if "--no-plugin-dir" in sys.argv:
        a = ln["argv"]
        i = a.index("--plugin-dir")
        del a[i:i + 2]
    return ln


_run = common.run


def run2(*a, **k):
    r = _run(*a, **k)
    if k.get("timeout") == 90:
        types = {}
        for ln in (r["stdout"] or "").splitlines():
            try:
                t = json.loads(ln).get("type")
            except ValueError:
                continue
            types[t] = types.get(t, 0) + 1
        print("EVENT_TYPES", json.dumps(types))
        for ln in (r["stdout"] or "").splitlines():
            if '"error' in ln.lower() or "warning" in ln.lower() or "Error" in ln:
                print("STREAM:", ln[:400])
        print("STDERR:", (r["stderr"] or "")[-500:])
    return r


common.run = run2
d.InjectingProxy = Cap
d.StubCopilotUpstream = Stub
d.build_launch = bl
cli = Path(common.copilot_cli_path()).resolve()
r = d.transport_probe(cli, common.CACHE, d.PLUGIN_SRC)
print(json.dumps({k: r[k] for k in ("cli_exit", "timed_out", "request_paths", "output_head")}, indent=1)[:1500])
for e in captured["proxy"].log:
    if e.get("model_request") or e.get("event") in ("error",):
        print(json.dumps({k: v for k, v in e.items()}))
print(captured.get("reqs"))
print("MESSAGES_FRAMING", json.dumps(captured.get("messages_framing")))
