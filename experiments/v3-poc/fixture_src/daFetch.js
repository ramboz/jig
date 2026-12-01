// Token-free, GET-only DA source double for the offline H02 fixture (spec 125-01a).
//
// Stands in for the network/auth module that the pinned da-nx sdk.js imports
// (`./daFetch.js`). It answers `GET https://admin.da.live/source/<org>/<repo><path>.html`
// from public source-HTML fixtures served by the local helper, returns the real
// `Response` (status, `content-type`, strong ETag), refuses every non-GET call and any
// other host, and logs each call to the helper's `/__report` endpoint.
const SOURCE_ORIGIN = 'https://admin.da.live';
const here = import.meta.url;

function report(entry) {
  try {
    fetch(new URL('/__report', here), {
      method: 'POST', mode: 'no-cors', headers: { 'content-type': 'text/plain' },
      body: JSON.stringify({ type: 'daFetch', ...entry }),
    }).catch(() => {});
  } catch { /* telemetry is best effort */ }
}

/** Tokens are never used: this double has no credential. */
export function setImsDetails() {}

export async function daFetch(url, opts = {}) {
  const method = String(opts.method || 'GET').toUpperCase();
  let target;
  try {
    target = new URL(String(url));
  } catch {
    report({ method, url: String(url), refused: true, reason: 'invalid-url' });
    throw new Error('DA source double refused an invalid URL');
  }
  if (method !== 'GET' || target.origin !== SOURCE_ORIGIN || !target.pathname.startsWith('/source/')) {
    report({ method, url: target.href, refused: true, reason: method !== 'GET' ? 'non-GET' : 'other-host-or-path' });
    throw new Error(`DA source double refused ${method} ${target.origin}${target.pathname}`);
  }
  report({ method, url: target.href, refused: false });
  return fetch(new URL(`/__source/${target.pathname.slice('/source/'.length)}`, here), { cache: 'no-store' });
}
