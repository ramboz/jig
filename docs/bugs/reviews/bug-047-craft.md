---
bug: 047
pass: craft
verdict: pass
reviewer: reviewer subagent
reviewed_at: 2026-12-09T00:55:58Z
prompt_source: craft pass
---

verdict: pass

Flat and batched shapes work; fail-open on non-JSON preserved; any-call-denied semantics; spawn failure denies. Minor notes (translate_payload shim returns first call, only last call's stdout forwarded on allow) documented in the docstring.
