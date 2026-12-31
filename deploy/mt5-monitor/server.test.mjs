import assert from 'node:assert/strict';
import { request } from 'node:http';
import { duplexPair } from 'node:stream';
import { test } from 'node:test';
import { createMonitor } from './server.mjs';

// Synthetic display fixture. No account identifiers or production data.
export function exampleSnapshot(capturedAt = Math.floor(Date.now() / 1000)) {
  const bars = [];
  let open = 2627.46;
  for (let i = 0; i < 60; i++) {
    const close = Math.round(100 * (2627.46 + i * 0.05 + 1.25 * Math.sin(i / 5)
      + 0.32 * Math.cos(i * 2))) / 100;
    bars.push(['2026-12-29 09:' + String(i).padStart(2, '0'), open,
      Math.round(100 * Math.max(open, close) + 16) / 100,
      Math.round(100 * Math.min(open, close) - 12) / 100, close]);
    open = close;
  }
  return {
    mode: 'demo', symbol: 'XAUUSD-STDc', currency: 'USD', capturedAt,
    quoteTime: '2026-12-29 10:00:05', balance: 1000, equity: 1001.21,
    bid: 2629.8, ask: 2630.02,
    positions: [{
      side: 'buy', lots: 1, entry: 2628.59, sl: 2625, tp: 2635, pnl: 1.21,
      opened: '2026-12-29 09:50:40',
    }],
    bars,
  };
}

const env = { VIEW_PASSWORD: 'A'.repeat(32), INGEST_TOKEN: 'b'.repeat(128) };
const basic = 'Basic ' + Buffer.from('viewer:' + env.VIEW_PASSWORD).toString('base64');
const bearer = 'Bearer ' + env.INGEST_TOKEN;

function setup() {
  let time = 1_800_000_000;
  const server = createMonitor(env, () => time);

  // Pass HTTP through paired memory streams, without binding a port or reaching a network.
  async function call(path, method, authorization, payload, headers = {}) {
    const [client, peer] = duplexPair();
    const credentials = authorization ? { authorization } : {};
    const reqHeaders = { 'x-forwarded-proto': 'https', 'content-type': 'application/json',
      ...credentials, ...headers };
    server.emit('connection', peer);
    try {
      return await new Promise((resolve, reject) => {
        const req = request({ path, method, headers: reqHeaders, createConnection: () => client }, res => {
          const chunks = [];
          res.on('data', chunk => chunks.push(chunk));
          res.on('error', reject);
          res.on('end', () => resolve({ status: res.statusCode, headers: res.headers,
            body: Buffer.concat(chunks).toString() }));
        });
        req.on('error', reject);
        if (Array.isArray(payload)) {
          for (const part of payload) req.write(part);
          req.end();
        } else req.end(payload);
      });
    } finally {
      client.destroy();
      peer.destroy();
    }
  }
  return {
    call,
    now: () => time,
    advance: seconds => { time += seconds; },
    read: async () => JSON.parse((await call('/api/snapshot', 'GET', basic)).body),
    submit: async data => (await call('/ingest', 'POST', bearer, JSON.stringify(data))).status,
  };
}

if (import.meta.main) {
  test('credentials are mandatory, bounded, alphanumeric and distinct', () => {
    for (const value of [undefined, '', 'A'.repeat(31), 'A'.repeat(129), 'A'.repeat(32) + '!']) {
      for (const key of Object.keys(env)) {
        assert.throws(() => createMonitor({ ...env, [key]: value }), /distinct/);
      }
    }
    assert.throws(() => createMonitor({ ...env, INGEST_TOKEN: env.VIEW_PASSWORD }), /distinct/);
  });

  test('TLS proxy, viewer and ingest credentials are enforced separately', async () => {
    const { call } = setup();
    const http = { 'x-forwarded-proto': 'http' };
    assert.equal((await call('/healthz', 'GET', null, null, http)).status, 204);
    assert.equal((await call('/ingest', 'POST', bearer, null, http)).status, 403);
    for (const auth of [null, basic, 'Bearer invalid']) {
      assert.equal((await call('/ingest', 'POST', auth)).status, 401);
    }
    for (const path of ['/', '/index.html', '/app.js', '/style.css', '/api/snapshot']) {
      assert.equal((await call(path, 'GET', basic, null, http)).status, 403);
      for (const auth of [null, bearer, 'Basic invalid']) {
        const denied = await call(path, 'GET', auth);
        assert.equal(denied.status, 401);
        assert.match(denied.headers['www-authenticate'], /^Basic /);
        assert.equal(denied.body, '');
      }
      const page = await call(path, 'GET', basic);
      assert.equal(page.status, 200);
      assert.equal(page.headers['cache-control'], 'no-store');
      assert.ok(page.body.length);
      if (path === '/') assert.match(page.body, /src="\/app.js"/);
      if (path === '/app.js') assert.match(page.body, /\/api\/snapshot/);
      assert.doesNotMatch(page.headers['content-security-policy'], /unsafe-inline|unsafe-eval/);
      assert.match(page.headers['content-security-policy'], /frame-ancestors 'none'/);
    }
    for (const path of ['/trade', '/orders', '/ingest', '/server.mjs', '/.env', '/api/snapshot?key=x']) {
      assert.equal((await call(path, 'GET', basic)).status, 404);
    }
    assert.equal((await call('/trade', 'POST', bearer)).status, 404);
    assert.equal((await call('/api/snapshot', 'POST', basic)).status, 404);
  });

  test('accepts example snapshot and tracks quote changes separately from capture time', async () => {
    const { now, advance, read, submit } = setup();
    assert.deepEqual(await read(), { now: now(), receivedAt: null, quoteChangedAt: null, snapshot: null });
    const first = now();
    const s = exampleSnapshot(first);
    assert.equal(await submit(s), 204);
    assert.deepEqual(await read(), { now: first, receivedAt: first, quoteChangedAt: first, snapshot: s });
    advance(5);
    assert.equal(await submit(s), 409);
    assert.equal(await submit({ ...s, capturedAt: first - 1 }), 409);
    assert.equal((await read()).receivedAt, first);
    const next = { ...s, capturedAt: now(), equity: 1000, positions: [] };
    assert.equal(await submit(next), 204);
    advance(2);
    assert.deepEqual(await read(), {
      now: now(), receivedAt: first + 5, quoteChangedAt: first, snapshot: next,
    });
    for (const change of [{ bid: 2629.81 }, { ask: 2630.01 }, { quoteTime: '2026-12-29 10:00:06' }]) {
      Object.assign(next, change, { capturedAt: now() });
      assert.equal(await submit(next), 204);
      assert.equal((await read()).quoteChangedAt, now());
      advance(1);
    }
    assert.equal((await setup().read()).snapshot, null);
  });

  test('rejects invalid data without replacing an accepted demo snapshot', async () => {
    const { now, advance, read, submit } = setup();
    const first = exampleSnapshot(now());
    assert.equal(await submit(first), 204);
    advance(1);
    const s = exampleSnapshot(now());
    const bad = [
      { mode: 'live' }, { symbol: 'XAUUSD' }, { password: 'secret' }, { bid: 0 }, { ask: 2600 },
      { equity: null }, { balance: 1e20 }, { capturedAt: now() - 31 }, { capturedAt: now() + 31 },
      { capturedAt: now() + 0.1 }, { quoteTime: '2026-02-30 12:00:00' },
      { currency: '<html>' }, { currency: 123 }, { positions: Array(51).fill(s.positions[0]) },
      { bars: s.bars.slice(0, 9) }, { bars: [...s.bars, ...s.bars] },
      { bars: s.bars.toReversed() }, { bars: [...s.bars, s.bars.at(-1)] },
    ];
    for (const extra of [{ lots: 0 }, { side: 'other' }, { sl: -1 }, { pnl: '1' },
      { name: 'user' }, { opened: '2026-12-29 88:00:00' }]) {
      bad.push({ positions: [{ ...s.positions[0], ...extra }] });
    }
    for (const bar of [['2026-12-29 10:00', 1, 2, 1, 2], ['2026-12-29 09:59', 3, 2, 1, 1],
      ['2026-12-29 09:59', 1, 3, 2, 1], ['2026-12-29 09:59', 1, 3, 1, 1, 2]]) {
      bad.push({ bars: [...s.bars.slice(0, 59), bar] });
    }
    for (const invalid of [null, [], {}, ...bad.map(value => ({ ...s, ...value }))]) {
      assert.equal(await submit(invalid), 400);
    }
    assert.deepEqual((await read()).snapshot, first);
  });

  test('limits both declared and streamed payloads and accepts JSON only', async () => {
    const { call, read } = setup();
    const post = (body, headers = {}) => call('/ingest', 'POST', bearer, body, headers);
    assert.equal((await post('bad JSON')).status, 400);
    assert.equal((await post('{}', { 'content-type': 'text/plain' })).status, 415);
    assert.equal((await post('{}', { 'content-encoding': 'gzip' })).status, 415);
    const long = 'x'.repeat(34000);
    assert.equal((await post(long + long)).status, 413);
    assert.equal((await post([long, long])).status, 413);
    assert.equal((await read()).snapshot, null);
  });
}
