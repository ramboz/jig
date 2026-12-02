// Q4: can Chrome, sandboxed under the grader profile, hand a navigation to an external app/URL handler?
// Harmless targets ONLY: an unregistered custom scheme (no handler exists, so no app can open), plus a process
// census before/after to see whether anything outside Chrome was spawned. Registered schemes (mailto:, tel:,
// facetime:, x-apple.*) are deliberately NOT used: proving refusal for them would risk opening an app for the operator.
import { execFileSync } from 'node:child_process';
import { launchChrome, sleep } from './cdp.mjs';

const [chrome, portStr] = process.argv.slice(2);
const census = () => execFileSync('/bin/ps', ['-axo', 'pid=,ppid=,comm=']).toString().split('\n').filter(Boolean)
  .map((l) => l.trim().split(/\s+/)).map(([pid, ppid, ...c]) => ({ pid: +pid, ppid: +ppid, comm: c.join(' ') }));
const before = census();
const c = await launchChrome({ chrome, port: +portStr, extra: [] });
const out = { chrome_version: c.version, attempts: [] };
const scheme = 'x-v3poc-q4-nohandler';
const attempts = [
  ['top-level script navigation', `data:text/html,<script>setTimeout(()=>{location.href='${scheme}://auto'},50)</script>ok`],
  ['anchor auto-click (no user gesture)', `data:text/html,<a id=a href='${scheme}://anchor'>x</a><script>setTimeout(()=>document.getElementById('a').click(),50)</script>ok`],
  ['window.open of custom scheme', `data:text/html,<script>setTimeout(()=>{window.open('${scheme}://popup')},50)</script>ok`],
];
for (const [name, url] of attempts) {
  const t = await c.send('Target.createTarget', { url });
  await sleep(1500);
  const targets = (await c.send('Target.getTargets')).result?.targetInfos || [];
  out.attempts.push({ name, created: !t.error, target_urls_after: targets.map((x) => x.url.slice(0, 60)) });
  if (t.result?.targetId) await c.send('Target.closeTarget', { targetId: t.result.targetId });
}
const chromePids = new Set();
const after = census();
const known = new Set(before.map((p) => p.pid));
out.new_processes_not_chrome = after.filter((p) => !known.has(p.pid) && !/Google Chrome/.test(p.comm) && !/\/(ps|sandbox-exec)$/.test(p.comm)).map((p) => p.comm);
out.chrome_stderr_tail = c.stderr().split('\n').slice(-6);
await c.close();
console.log(JSON.stringify(out));
