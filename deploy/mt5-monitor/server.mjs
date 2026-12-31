import { createHash, timingSafeEqual } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';

const maxBytes = 64 * 1024;
const snapshotKeys = [
  'mode', 'symbol', 'currency', 'capturedAt', 'quoteTime',
  'balance', 'equity', 'bid', 'ask', 'positions', 'bars',
];
const positionKeys = ['side', 'lots', 'entry', 'sl', 'tp', 'pnl', 'opened'];
const fileTypes = new Map([
  ['/index.html', 'text/html'],
  ['/app.js', 'text/javascript'],
  ['/style.css', 'text/css'],
]);
const headers = {
  'Cache-Control': 'no-store',
  'Content-Security-Policy': [
    "default-src 'none'", "script-src 'self'", "style-src 'self'", "img-src 'self'",
    "connect-src 'self'", "frame-ancestors 'none'", "base-uri 'none'", "form-action 'none'",
  ].join('; '),
  'Referrer-Policy': 'no-referrer',
  'Strict-Transport-Security': 'max-age=31536000',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
};

function exactKeys(value, keys) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).length === keys.length && keys.every(k => Object.hasOwn(value, k));
}

// Calendar round-trip only. Broker labels are never compared with the VPS clock.
function brokerLabel(value, minutesOnly = false) {
  const length = minutesOnly ? 16 : 19;
  if (typeof value !== 'string' || value.length !== length) return false;
  const iso = value.replace(' ', 'T') + 'Z';
  const time = Date.parse(iso);
  return Number.isFinite(time)
    && new Date(time).toISOString().slice(0, length).replace('T', ' ') === value;
}

const amount = n => Number.isFinite(n) && Math.abs(n) <= 1e15;
const price = n => amount(n) && n > 0;
const optionalPrice = n => n === 0 || price(n);

function position(p) {
  return exactKeys(p, positionKeys) && (p.side === 'buy' || p.side === 'sell')
    && price(p.lots) && price(p.entry) && optionalPrice(p.sl) && optionalPrice(p.tp)
    && amount(p.pnl) && brokerLabel(p.opened);
}

function validSnapshot(s, now) {
  if (!exactKeys(s, snapshotKeys) || s.mode !== 'demo' || s.symbol !== 'XAUUSD-STDc'
    || typeof s.currency !== 'string' || !/^[a-zA-Z0-9]{1,10}$/.test(s.currency)
    || !Number.isSafeInteger(s.capturedAt) || Math.abs(now - s.capturedAt) > 30
    || !brokerLabel(s.quoteTime) || !amount(s.balance) || !amount(s.equity)
    || !price(s.bid) || !price(s.ask) || s.ask < s.bid
    || !Array.isArray(s.positions) || s.positions.length > 50 || !s.positions.every(position)
    || !Array.isArray(s.bars) || s.bars.length < 10 || s.bars.length > 90) return false;

  let previous = '';
  for (const bar of s.bars) {
    if (!Array.isArray(bar) || bar.length !== 5) return false;
    const [time, open, high, low, close] = bar;
    if (!brokerLabel(time, true) || time <= previous || time >= s.quoteTime.slice(0, 16)
      || ![open, high, low, close].every(price)
      || high < Math.max(open, close) || low > Math.min(open, close)) return false;
    previous = time;
  }
  return true;
}

function digest(value) {
  return createHash('sha256').update(value).digest();
}

function publicFiles() {
  return new Map([...fileTypes.keys()].map(path => [
    path, readFileSync(new URL('./public' + path, import.meta.url)),
  ]));
}

export function createMonitor(env, now = () => Math.floor(Date.now() / 1000)) {
  const { VIEW_PASSWORD: password, INGEST_TOKEN: token } = env;
  const valid = s => typeof s === 'string' && /^[a-zA-Z0-9]{32,128}$/.test(s);
  if (!valid(password) || !valid(token) || password === token) {
    throw new Error('VIEW_PASSWORD and INGEST_TOKEN must be distinct 32–128 character alphanumeric secrets.');
  }
  const viewer = digest('Basic ' + Buffer.from('viewer:' + password).toString('base64'));
  const sender = digest('Bearer ' + token);
  const files = publicFiles();
  let snapshot = null;
  let receivedAt = null;
  let quoteChangedAt = null;

  async function handle(req, res) {
    function reply(status, body, extra) {
      res.writeHead(status, { ...headers, ...extra });
      res.end(body);
    }
    const { method, url } = req;
    if (method === 'GET' && url === '/healthz') return reply(204);
    // The only reachable ingress must be a trusted TLS proxy that replaces this header.
    if (req.headers['x-forwarded-proto'] !== 'https') return reply(403);
    const auth = digest(req.headers.authorization ?? '');

    if (method === 'POST' && url === '/ingest') {
      if (!timingSafeEqual(auth, sender)) return reply(401, null, { 'WWW-Authenticate': 'Bearer' });
      if (req.headers['content-encoding'] ||
        !/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(req.headers['content-type'] ?? '')) {
        return reply(415);
      }
      const tooLarge = () => reply(413, null, { Connection: 'close' });
      if (Number(req.headers['content-length']) > maxBytes) return tooLarge();
      const chunks = [];
      let length = 0;
      for await (const chunk of req.iterator({ destroyOnReturn: false })) {
        length += chunk.length;
        if (length > maxBytes) return tooLarge();
        chunks.push(chunk);
      }
      let next;
      try {
        next = JSON.parse(Buffer.concat(chunks).toString('utf8'));
      } catch {
        return reply(400);
      }
      const time = now();
      if (!validSnapshot(next, time)) return reply(400);
      if (snapshot && next.capturedAt <= snapshot.capturedAt) return reply(409);
      if (!snapshot || next.quoteTime !== snapshot.quoteTime ||
        next.bid !== snapshot.bid || next.ask !== snapshot.ask) quoteChangedAt = time;
      snapshot = next;
      receivedAt = time;
      return reply(204);
    }

    const path = url === '/' ? '/index.html' : url;
    if (method !== 'GET' || (path !== '/api/snapshot' && !fileTypes.has(path))) return reply(404);
    if (!timingSafeEqual(auth, viewer)) {
      return reply(401, null, { 'WWW-Authenticate': 'Basic realm="MT5 demo monitor"' });
    }
    if (path === '/api/snapshot') {
      return reply(200, JSON.stringify({ snapshot, receivedAt, quoteChangedAt, now: now() }),
        { 'Content-Type': 'application/json; charset=utf-8' });
    }
    return reply(200, files.get(path), { 'Content-Type': fileTypes.get(path) + '; charset=utf-8' });
  }

  return createServer({
    joinDuplicateHeaders: true, headersTimeout: 10_000, requestTimeout: 15_000,
  }, (req, res) => {
    handle(req, res).catch(() => res.destroy());
  });
}

if (import.meta.main) createMonitor(process.env).listen(8080, '0.0.0.0');
