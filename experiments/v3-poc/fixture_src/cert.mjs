// Throwaway self-signed certificate (SAN da.live, plugin.test) via the system openssl.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export function makeCert(dir) {
  fs.mkdirSync(dir, { recursive: true });
  const conf = path.join(dir, 'openssl.cnf');
  fs.writeFileSync(conf, [
    '[req]', 'distinguished_name=dn', 'x509_extensions=v3', 'prompt=no',
    '[dn]', 'CN=da.live',
    '[v3]', 'subjectAltName=DNS:da.live,DNS:plugin.test', '',
  ].join('\n'));
  const keyFile = path.join(dir, 'k.pem');
  const certFile = path.join(dir, 'c.pem');
  execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2',
    '-keyout', keyFile, '-out', certFile, '-config', conf], { stdio: 'ignore' });
  return { key: fs.readFileSync(keyFile), cert: fs.readFileSync(certFile) };
}
