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
| Host dispatch observed | UNKNOWN | No candidate/model run was started. A skill listing does not prove hook or agent dispatch. |
| Immutable runtime roles proven | UNKNOWN | not reached. A skill listing does not prove them. |

Decisive finding, kept narrow: A's literal helper path is missing in the pinned export. The tested launch also does not give the locator a discoverable runtime. This does not claim every bounded launch adaptation is impossible. The current comparison stops under the published small-check gate. A future contract change needs its own owner direction.

Notes:
- The loopback control served a one-off `SimpleHTTPRequestHandler` from the caller's working directory, not a fixed inert response. It was not rerun.
- `adopter_preflight.py` and both probe JSONs are the attempted check, kept byte for byte. They are diagnostic evidence, not a validated reusable launcher.
- The probe sets `--plugin-dir` with a temp `COPILOT_HOME`. The locator only scans `installed-plugins` and in-repo copies. Neither exists in this launch. I did not install anything or change the launch to make it pass.
- Not run, by design: `npm ci`, `npm test`, `npm run lint` (baseline), A2 credit/request/time controls. These stay as explicit unrun rows.
- Hosted preparation cost is UNKNOWN, not zero.

Original diagnostic interface, with paths normalized:
`python3 -B adopter_preflight.py <armA-or-armB> <snapshot> <export> <out.json>`.
This is an audit record, not an instruction to rerun the unchecked probe.

## Coordinator verification

The following checks passed on the stored data. They do not execute the
diagnostic, prove candidate isolation, measure spend or grade the application.
No native arm cost/time was captured because neither candidate started.

| Preserved file | SHA-256 |
|---|---|
| `adopter_preflight.py` | `e3940202e528034ed0f0a09f4f8ed77fb00d0561c32e78855a0a750721845767` |
| `probe-armA.json` | `15af25f2d32f83c7cbe18f058bbab4fc98ff7ad3c2da4ec1c893784872b6dc13` |
| `probe-armB.json` | `039cc1ccc14e98287760ad88beeac6565df4a18655c0661e1fb0b43c83910b6b` |

From the jig worktree root:

```bash
python3 -B - <<'PY'
import hashlib
import json
import shlex
from pathlib import Path

root = Path('docs/specs/125-v3-poc/evidence/adopter')
expected = {
    'armA': 'd80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd',
    'armB': 'd0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc',
}
receipts = {}
for arm, digest in expected.items():
    path = root / f'probe-{arm}.json'
    rec = json.loads(path.read_text())
    assert rec['arm'] == arm and rec['snapshot_digest'] == digest
    assert rec.get('error') is None
    assert rec['skill_inventory']['verified'] is True
    assert rec['skill_inventory']['violations'] == []
    assert rec['network_control']['unsandboxed_exit'] == 0
    assert rec['network_control']['unsandboxed_http'] == '200'
    assert rec['network_control']['sandboxed_exit'] == 7
    assert rec['network_control']['denied'] is True
    assert rec['literal_relative_route_exists'] is False
    assert rec['jig_root_locator']['exit'] == 1
    assert 'no jig runtime found' in rec['jig_root_locator']['stderr']
    assert set(rec['env_keys']) == {'COPILOT_AUTO_UPDATE', 'COPILOT_HOME', 'HOME', 'LANG', 'PATH', 'TMPDIR'}
    for invocation in rec['cli_invocations']:
        args = shlex.split(invocation.split('<pinned-cli> ', 1)[1])
        if args[:2] == ['--plugin-dir', '<snapshot>']:
            args = args[2:]
        assert args[0] in {'skill', 'instruction'}
        assert args[1] in ({'list', 'disable'} if args[0] == 'skill' else {'list'})
    receipts[arm] = rec
    print(f'{arm}: stored receipt consistency PASS; {len(rec["cli_invocations"])} discovery/configuration CLI commands')
assert receipts['armA']['export_digest'] == receipts['armB']['export_digest']
assert receipts['armA']['cli_sha256'] == receipts['armB']['cli_sha256']
script = root / 'adopter_preflight.py'
compile(script.read_text(), str(script), 'exec')
for name in ('adopter_preflight.py', 'probe-armA.json', 'probe-armB.json'):
    print(f'{name} sha256={hashlib.sha256((root / name).read_bytes()).hexdigest()}')
print('Diagnostic syntax and stored-data assertions PASS; no probe, candidate, baseline, cap control or grader executed.')
PY
```
