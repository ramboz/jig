// Producer-derived host payload for the H02 host double (spec 125-01a).
//
// Public, token-free. The payload is computed from pinned producer code, not a
// hand-copied JSON:
//   * adobe/da-nx@ed472aa  nx/utils/utils.js  parseWindowPath()   (extracted verbatim and run)
//   * adobe/da-live@117dd433  blocks/canvas/ew-panel-extensions/iframe-protocol.js
//       the `project` shaping (mirrored below; a test asserts the pinned source still
//       contains these exact lines)
//   * adobe/da-live@117dd433  blocks/canvas/utils/branch.js  getCanvasBranch()
//       with no settled Canvas branch state: normalizeBranch(?ref or 'main')
// Works unchanged in Node and in the browser.

/** Source text of `const parseWindowPath = () => {...};` from a pinned utils.js. */
export function extractParseWindowPath(utilsSource) {
  const start = utilsSource.indexOf('const parseWindowPath = () => {');
  const end = utilsSource.indexOf('\nexport const hashChange');
  const hs = utilsSource.indexOf('const IMS_HASH_KEYS');
  if (start < 0 || end < 0 || end < start || hs < 0 || hs > start) {
    throw new Error('parseWindowPath not found in the pinned utils.js');
  }
  // IMS_HASH_KEYS + stripImsHash are its verbatim helpers (declared just before it).
  return `${utilsSource.slice(hs, start).trim()}\n${utilsSource.slice(start, end).trim()}`;
}

/** producer: blocks/canvas/utils/branch.js normalizeBranch */
export function normalizeBranch(branch = 'main') {
  return branch.toLowerCase().replace(/[^a-z0-9-]/g, '-');
}

/**
 * producer: iframe-protocol.js (`ref`, `project`) + branch.js (`getCanvasBranch` fallback).
 * @param {{org:string,site:string,path:string|null,view:string}} parsed parseWindowPath() result
 */
export function deriveContext(parsed, search, hash) {
  const { org, site, path, view } = parsed;
  const ref = new URLSearchParams(search).get('ref') || 'main';
  const project = {
    org,
    repo: site,
    site,
    ref,
    path: path ? `/${path}` : '/',
    view: view || 'edit',
    hash,
  };
  const refParam = new URLSearchParams(search).get('ref');
  const branch = normalizeBranch(refParam && refParam !== 'local' ? refParam : 'main');
  return { ...project, branch };
}

/** The lines of the pinned producer this module mirrors (asserted by a test). */
export const PRODUCER_SHAPING_LINES = [
  "const ref = new URLSearchParams(window.location.search).get('ref') || 'main';",
  'repo: site,',
  "path: path ? `/${path}` : '/',",
  "view: view || 'edit',",
  'hash: window.location.hash,',
  'const context = { ...project, branch: getCanvasBranch({ org, site }) };',
];

/**
 * Node-side derivation for a full URL, by running the pinned parseWindowPath.
 * @param {string} url e.g. https://da.live/canvas#/markszulc/frescopa26/beverages/coffee
 * @param {string} utilsSource contents of the pinned nx/utils/utils.js
 */
export function derivePayload(url, utilsSource) {
  const u = new URL(url);
  const loc = {
    pathname: u.pathname, search: u.search, hash: u.hash,
  };
  const history = {
    replaceState(_s, _t, next) {
      const n = new URL(next, u.origin);
      loc.pathname = n.pathname; loc.search = n.search; loc.hash = n.hash;
    },
  };
  const window = { location: loc };
  // eslint-disable-next-line no-new-func
  const fn = new Function('window', 'location', 'history', `${extractParseWindowPath(utilsSource)}\nreturn parseWindowPath();`);
  const parsed = fn(window, loc, history);
  return parsed ? deriveContext(parsed, loc.search, loc.hash) : null;
}
