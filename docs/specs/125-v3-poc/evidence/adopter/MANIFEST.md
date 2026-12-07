# Adopter A1 offline preflight (December 7, 2026)

Result: A1 FAIL. The baseline and A2 were not run. Nothing here ticks a 125-03 box. `H04_APPROVAL_REF` stays `None`.

Target: public `ramboz/airlockjs` at `d2fc4b74adc7807ec2b49128fd010dabd63a2649` (git tree `29e4b447f723832ab6a42c179559d17698a378cd`). Scratch exports only. The configured main checkout was not read.

| Check | Result | Receipt |
|---|---|---|
| Profile A snapshot digest `d80803ea…822fd` recomputed | PASS | probe-armA.json `snapshot_digest` (same value as frozen) |
| Profile B snapshot digest `d0a21391…43dc` recomputed | PASS | probe-armB.json `snapshot_digest` |
| Pinned CLI 1.0.115-7 sha256 equals `PIN_CLI` | PASS (observed) | both probes `cli_sha256` |
| armA and armB task trees identical (tree digest `785d4b5c…94d6f`) | PASS | probe `export_digest`, both equal |
| No skill, agent or hook file in the task tree outside `node_modules` | Observed once, enumeration not retained | ad hoc export scan, no receipt |
| Listing-only probe ran with no model call and a closed environment | Observed, narrow | `env_keys` records the keys supplied. It does not prove absence of credentials or keychain authority. |
| Loopback socket denial under the sandbox | Observed, narrow | `network_control.denied` true in both. One curl to a loopback server returned 200 unsandboxed and failed sandboxed. This is one socket-level denial, not every egress or system-service path. |
| Skill inventory only from the pinned snapshot, no shadowing in the listing | Observed | `skill_inventory.verified` true, no violations, both arms |
| Enabled set matches each profile (A: 20 plugin skills, B: 6 allowed) | Observed | probe skill lists |
| A literal `python3 skills/spec-workflow/workflow.py` routes resolve | FAIL | `skills/` does not exist in airlockjs |
| `$JIG_ROOT` locator finds a runtime in the tested launch | FAIL (trusted locator observation) | `jig_root.py` exits 1 in both arms: "no jig runtime found". The script runs `jig_root.py` outside Seatbelt, so this is not candidate-context dispatch proof. |
| Host dispatch observed | UNKNOWN | needs a model run, none allowed. A skill listing does not prove hook or agent dispatch. |
| Immutable runtime roles proven | UNKNOWN | not reached. A skill listing does not prove them. |

Decisive finding, kept narrow: A's literal helper path is missing in the pinned export. The tested launch also does not give the locator a discoverable runtime. This does not claim every bounded launch adaptation is impossible. The current comparison stops under the published small-check gate. A future contract change needs its own owner direction.

Notes:
- The loopback control served a one-off `SimpleHTTPRequestHandler` from the caller's working directory, not a fixed inert response. It was not rerun.
- `adopter_preflight.py` and both probe JSONs are the attempted check, kept byte for byte. They are diagnostic evidence, not a validated reusable launcher.
- The probe sets `--plugin-dir` with a temp `COPILOT_HOME`. The locator only scans `installed-plugins` and in-repo copies. Neither exists in this launch. I did not install anything or change the launch to make it pass.
- Not run, by design: `npm ci`, `npm test`, `npm run lint` (baseline), A2 credit/request/time controls. These stay as explicit unrun rows.
- Hosted preparation cost is UNKNOWN, not zero.

Reproduce: `python3 -B adopter_preflight.py armA|armB <snapshot> <export> <out.json>` (this directory).
