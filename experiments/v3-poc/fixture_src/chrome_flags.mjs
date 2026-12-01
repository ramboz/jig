// Chrome flags that make the unmodified absolute `https://da.live/nx/utils/sdk.js` import resolve
// to the local helper (spec 125-01a "Candidate-side SDK/host affordance").
//
// `--host-resolver-rules` maps da.live and plugin.test to the helper port and every other
// name to ~NOTFOUND; `--ignore-certificate-errors` accepts the helper's throwaway
// self-signed certificate. The remaining flags keep Chrome from reaching anything else
// and make it start under a home-denying sandbox (mock keychain, no password store).
// Under a sandbox that denies the user home, headless Chrome additionally needs
// metadata-only (stat) access to the path chain down to
// ~/Library/Application Support/Google/Chrome/Crashpad.

export const HOSTS = ['da.live', 'plugin.test'];

export function chromeFlags({ port, userDataDir, extra = [] }) {
  const maps = HOSTS.map((h) => `MAP ${h} 127.0.0.1:${port}`).concat(['MAP * ~NOTFOUND']).join(', ');
  return [
    '--headless',
    '--no-sandbox',
    '--disable-gpu',
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-quic',
    '--disable-features=DnsOverHttps,AsyncDns,MediaRouter,OptimizationHints',
    '--disable-component-update',
    '--disable-sync',
    '--disable-default-apps',
    '--no-pings',
    '--disable-domain-reliability',
    '--use-mock-keychain',
    '--password-store=basic',
    '--disable-background-networking',
    '--disable-extensions',
    '--no-proxy-server',
    '--ignore-certificate-errors',
    `--host-resolver-rules=${maps}`,
    `--user-data-dir=${userDataDir}`,
    ...extra,
  ];
}
