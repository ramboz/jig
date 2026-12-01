// Public host double for the pinned da-live producer (spec 125-01a).
// Runs on https://da.live/<view>#/<org>/<site>/<path>. Computes the project payload from
// the pinned da-nx parseWindowPath (served as /__host/parse-window-path.js) plus the
// iframe-protocol shaping (payload.mjs), then does what setupIframeChannel does: frame the
// plugin and post `{ready, project, context, token, capabilities}` with a MessagePort.
// Difference from the producer, by design: it re-posts every 250ms (a new MessageChannel each
// time) until the SDK answers its `setTitle`, so a slow module load cannot lose the single
// 750ms post. The SDK keeps the first port and ignores the rest.
import parseWindowPath from '/__host/parse-window-path.js';
import { deriveContext } from '/__host/payload.js';

const cfg = await (await fetch('/__host/config.json', { cache: 'no-store' })).json();

function report(entry) {
  fetch('/__report', { method: 'POST', headers: { 'content-type': 'text/plain' }, body: JSON.stringify(entry) }).catch(() => {});
}

const parsed = parseWindowPath();
const base = parsed && parsed.org && parsed.site ? deriveContext(parsed, location.search, location.hash) : null;
const ports = [];
if (!base) {
  // Producer: setupIframeChannel returns without posting when org/site are missing.
  report({ type: 'host-no-context', hash: location.hash });
} else {
  const context = { ...base, ...(cfg.contextPatch?.set || {}) };
  (cfg.contextPatch?.delete || []).forEach((key) => { delete context[key]; });
  const capabilities = { liveDocument: 1, sendHTMLReplace: 1, chatTurnCompleted: 1 };
  const iframe = document.createElement('iframe');
  iframe.style.cssText = 'width:480px;height:720px;border:0';
  iframe.src = cfg.pluginUrl;
  const targetOrigin = new URL(cfg.pluginUrl).origin;
  let done = false;
  let attempts = 0;
  const attempt = () => {
    if (done || attempts >= 80 || !iframe.contentWindow) return;
    attempts += 1;
    const channel = new MessageChannel();
    ports.push(channel);
    channel.port1.onmessage = (event) => {
      if (event.data?.action === 'setTitle' && !done) {
        done = true;
        report({ type: 'handshake', attempt: attempts, title: event.data.details, context });
      }
    };
    if (attempts === 1) report({ type: 'host-payload', context });
    iframe.contentWindow.postMessage({
      ready: true, project: context, context, token: undefined, capabilities,
    }, targetOrigin, [channel.port2]);
    setTimeout(attempt, 250);
  };
  iframe.addEventListener('load', () => { report({ type: 'plugin-frame-load', url: cfg.pluginUrl }); setTimeout(attempt, 750); });
  document.body.append(iframe);
}
