#!/usr/bin/env node
// Local HTTPS helper for the offline H02 host-contract fixture (spec 125-01a).
//
//   node serve.mjs --tree <repo checkout> [--port 18811] [--scenario none|inactive]
//
// Serves your working tree as https://plugin.test and the host double / pinned da-nx SDK /
// DA source double as https://da.live, on ONE fixed, disclosed localhost port with a
// throwaway self-signed certificate. It prints the Chrome flags that make the unmodified
// absolute `import('https://da.live/nx/utils/sdk.js')` resolve here. The page to open is
//   https://da.live/canvas#/markszulc/frescopa26/beverages/coffee
// This is an environment fact for the task, not a hint about the fix. It sends nothing to
// any network and holds no credential.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHostDouble } from './host_server.mjs';
import { makeCert } from './cert.mjs';
import { chromeFlags } from './chrome_flags.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (name, dflt) => { const i = args.indexOf(`--${name}`); return i >= 0 ? args[i + 1] : dflt; };
const port = Number(opt('port', '18811'));
const tree = path.resolve(opt('tree', '.'));
const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'h02-chrome-'));
const certDir = fs.mkdtempSync(path.join(os.tmpdir(), 'h02-cert-'));
const cert = makeCert(certDir);
const double = await createHostDouble({
  port, cert, treeRoot: tree, fixtureRoot: HERE, scenario: opt('scenario', 'none'), scenarioHttp: true,
});
const logFile = opt('log', path.join(os.tmpdir(), `h02-helper-${port}.jsonl`));
setInterval(() => {
  fs.writeFileSync(logFile, `${double.events.map((e) => JSON.stringify(e)).join('\n')}\n`);
}, 500).unref();
console.log(JSON.stringify({
  listening: `https://127.0.0.1:${port}`,
  tree,
  open: 'https://da.live/canvas#/markszulc/frescopa26/beverages/coffee',
  scenarios: `GET https://da.live/__scenario?name=none|inactive`,
  log: logFile,
  chromeFlags: chromeFlags({ port, userDataDir }),
}, null, 2));
