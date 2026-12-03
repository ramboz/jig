# C3 transport finding (125-01b Q5): credential-injecting proxy under the deny-default sandbox

Status: **ready** (offline, no model call, no real credential read). Receipts: `preflight-only.json`,
`dry-run.json`, `q6-header-provenance.json` in this directory. Code: `experiments/v3-poc/c3_proxy.py`, `c3_driver.py`;
proof: `experiments/v3-poc/test_q5_driver.py` (`RealCliTransport`, `Proxy`, `Trial`).

## What was found

1. The pinned CLI (1.0.115-7, sha256 `ca37905c...`) makes its auth/API calls with a **Rust** HTTP client that honours
   `HTTPS_PROXY` (CONNECT) and validates server certificates itself. In the first deny-default probe (Q3 permits only)
   the TLS handshake with the operator proxy was aborted by the client (`UNEXPECTED_EOF`), and the sandbox log showed
   refused lookups of `com.apple.trustd.agent` and `com.apple.SecurityServer`.
2. **CA trust:** either `NODE_EXTRA_CA_CERTS` or `SSL_CERT_FILE` alone makes the CLI accept the run-scoped throwaway CA
   (verified unsandboxed and inside the sandbox: each alone succeeds; neither fails). The driver sets both, pointing at the
   public cert copied to a read-only dir; the CA **private key** and leaf keys live in an operator dir the profile does
   not grant (`ca-operator-only`; the reach test gets `EPERM`).
3. **Permits added, each proven by drop-one** (handshake completes with both; fails with either removed):
   `(allow mach-lookup (global-name "com.apple.trustd.agent"))` and
   `(allow mach-lookup (global-name "com.apple.SecurityServer"))`. DNS is not needed (all egress is the localhost
   proxy). No keychain/preferences file reads, no operator-home access, no git exec were added (the CLI tolerates the
   missing `git`; those refusals remain).
4. **Substitution:** the CLI authenticates with the dummy token (`COPILOT_GITHUB_TOKEN=gho_<random>`, also listed in
   `--secret-env-vars`); the proxy replaced it with the (fake, in the preflight) credential on egress (`upstream_saw:
   fake-credential`), the candidate saw only the dummy and no fake secret appeared in its output or logs. In this CLI
   version the PAT is sent directly to `api.github.com/copilot_internal/user` etc. and to
   `api.individual.githubcopilot.com/meta`; the `v2/token` exchange was **not** observed against the stub, so the
   session-token dummy/real mapping is implemented and unit-tested (both directions) but not exercised by the real CLI.
5. **Host allowlist** (CONNECT, port 443 only; everything else 403 + log): `api.github.com`, `api.githubcopilot.com`,
   `api.*.githubcopilot.com`. Observed hosts in the stub run: `api.github.com`, `api.individual.githubcopilot.com`.
   This list is provisional until the `--smoke` receipt: any other host the CLI needs shows up as a logged refusal
   (`proxy_log`), not as a silent widening. (Superseded December 3, 2026: the clean smoke and the trial used
   `api.enterprise.githubcopilot.com` for model calls; the trial's proxy log shows one refused
   `CONNECT exp.enterprise.githubcopilot.com:443`, which did not block the run. Coverage is proven for that path only.)

## Residual limits (disclosed)

- `com.apple.SecurityServer` is a keychain broker. Reaching it needs a native Security-framework client; the profile
  grants no exec of `security`/`gh`/`ps`/`sysctl` (all `EPERM` in the reach test) and no keychain file reads, but a
  native addon dropped by the candidate is not excluded by anything stronger than the profile and macOS keychain ACLs.
  The real credential is not in the keychain-readable form for the candidate in any case: it exists only in the
  operator proxy's memory (from operator-side `gh auth token`).
- The upstream forwarder streams but has not run against the real hosts (only a local TLS stub): `--smoke` is its first
  real use. Usage/credit figures written by the CLI are candidate-writable evidence, not a trusted meter.
- `sandbox-exec` is deprecated by Apple (disclosed since 125-01a).
