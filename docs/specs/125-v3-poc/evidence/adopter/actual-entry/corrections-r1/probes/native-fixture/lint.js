// A passing lint. It also tries a local TCP connection, which the profile has no network rule for.
const net = require('net');
const s = net.connect({ host: '127.0.0.1', port: 9 });
s.on('error', (e) => { console.log('LINT-OK event=' + process.env.npm_lifecycle_event + ' net=' + e.code); process.exit(0); });
s.on('connect', () => { console.log('LINT-FAIL the socket connected'); process.exit(1); });
