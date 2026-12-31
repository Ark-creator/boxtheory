#!/usr/bin/env node
'use strict';

// Offline sensitivity check against the original, already reviewed V2 signals.
// No terminal, Laravel bootstrap, credentials, network, or broker calls.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '../..');
const research = path.join(root, 'docs/research');
const archive = path.join(research, 'scalper-upgrade-2026-11-02');
const privateData = path.join(root, 'storage/app/private/signal-research');
const output = path.join(research, 'scalper-mt5-2026-12-16/delay.json');
const read = (dir, file) => JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const minute = iso => Date.parse(iso) / 60000;
const rounded = x => Number(x.toFixed(5));
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, `Unexpected replay difference: ${a} vs ${b}`);

function earlierProvider() {
  const report = read(archive, 'external-validation-results.json');
  const bytes = fs.readFileSync(path.join(privateData, 'external-validation/twelvedata-jun-aug-2026-m1.json'));
  assert.equal(hash(bytes), report.input_sha256);
  const packet = read(archive, 'external-entry-snapshots.json');
  assert.equal(packet.input_sha256, report.input_sha256);
  assert.equal(hash(JSON.stringify(packet, null, 2) + '\n'), report.entry_snapshot_sha256);

  // New York stays on EDT throughout this archived June–August window.
  const bars = JSON.parse(bytes).m1.filter(bar => {
    if (bar.timestamp < '2026-06-01' || bar.timestamp >= '2026-09-01') return false;
    const t = new Date(bar.timestamp), day = t.getUTCDay(), hour = t.getUTCHours();
    return day !== 6 && !(day === 0 && hour < 22) && !(day === 5 && hour >= 21) && hour !== 21;
  });
  assert.equal(bars.length, report.coverage.observed_m1_in_frozen_period);
  return {
    source: 'Twelve Data June–August 2026', bars,
    plans: packet.snapshots.filter(row => row.trend_session_pass),
    reference: factor => report.cases.find(c => c.model === 'trend-session'
      && c.cost === (factor === 1 ? 'assumed-costs' : 'doubled-costs')),
  };
}

function brokerDevelopment() {
  const data = read(privateData, 'scalper-upgrade-2026-11-02/input-utcplus3.json');
  const signals = read(research, 'rsi-scalper-backtest-2026-11-02/signals-utcplus3.json');
  const filters = read(archive, 'filter-decisions-utcplus3.json');
  const id = hash(JSON.stringify([data.source, data.symbol, data.m1, data.m5]));
  assert.equal(id, signals.diagnostics.input_sha256);
  assert.equal(id, filters.baseline_diagnostics.input_sha256);
  const plans = filters.rows.filter(row => row.trend_pass && row.session_pass).map(row => {
    const signal = signals.entries[row.decision_at];
    assert.equal(row.action, signal.action);
    assert.equal(row.signal_open, signal.timestamp);
    return { ...row, ...signal.trade_plan };
  });
  return {
    source: 'Broker CSV September–October 2026', bars: data.m1, plans,
    reference: factor => read(archive, `trend-session-utcplus3-full-tp1-${factor === 2 ? 'double-' : ''}assumed-costs.json`),
  };
}

function replay(bars, plans, factor, delay, limits) {
  const scheduled = new Map(plans.map(plan => [minute(plan.decision_at) + delay, plan]));
  assert.equal(scheduled.size, plans.length);
  const daily = new Map(), trades = [];
  const rejected = { busy: 0, cooldown: 0, daily_cap: 0, drift: 0, bracket: 0 };
  const slip = factor * 0.10, fee = factor * 0.07;
  let p = null, lastExit = -Infinity;
  for (const bar of bars) {
    const spread = factor * bar.spread, t = bar.time;
    const plan = scheduled.get(t);
    if (plan) {
      scheduled.delete(t);
      const day = bar.timestamp.slice(0, 10), count = daily.get(day) || 0;
      const side = plan.action === 'BUY' ? 1 : -1;
      const quote = bar.open + (side === 1 ? spread : 0), entry = quote + side * slip;
      const sl = plan.stop_loss, tp = plan.take_profit_1, risk = side * (entry - sl);
      if (p) rejected.busy++;
      else if (limits && t - lastExit < 30) rejected.cooldown++;
      else if (limits && count >= 3) rejected.daily_cap++;
      else if (Math.abs(quote - plan.entry_price) > 0.1 * side * (plan.entry_price - sl)) rejected.drift++;
      else if (side * (quote - sl) <= 0 || risk <= 0 || side * (tp - entry) <= 0) rejected.bracket++;
      else {
        p = { side, entry, sl, tp, risk, opened_at: bar.timestamp };
        daily.set(day, count + 1);
      }
    }
    if (!p) continue;
    const { side, entry, sl, tp, risk } = p;
    const offset = side === -1 ? spread : 0, open = bar.open + offset;
    let price;
    if (side * (open - sl) <= 0) price = open;
    else if (side * (open - tp) >= 0) price = tp;
    else if (side === 1 ? bar.low <= sl : bar.high + offset >= sl) price = sl;
    else if (side === 1 ? bar.high >= tp : bar.low + offset <= tp) price = tp;
    else continue;
    const exit = price - side * slip;
    trades.push({ ...p, exit_minute_open: bar.timestamp, exit, net_r: ((exit - entry) * side - fee) / risk });
    lastExit = t;
    p = null;
  }
  const missing = scheduled.size;
  assert.equal(trades.length + Number(!!p) + missing + Object.values(rejected).reduce((a, b) => a + b), plans.length);
  return { trades, open: p, rejected: { ...rejected, missing } };
}

function metrics(trades) {
  let net = 0, gains = 0, losses = 0, peak = 0, drawdown = 0;
  for (const { net_r: r } of trades) {
    net += r;
    peak = Math.max(peak, net);
    drawdown = Math.max(drawdown, peak - net);
    gains += Math.max(0, r);
    losses += Math.max(0, -r);
  }
  return { closed_trades: trades.length, wins: trades.filter(t => t.net_r > 0).length,
    net_r: net, profit_factor_r: losses ? gains / losses : null, max_closed_trade_drawdown_r: drawdown };
}

function verify(reference, result, stats) {
  assert.equal(result.trades.length, reference.trades.length);
  assert.equal(!!result.open, !!reference.open_position_at_end);
  const check = (actual, expected, closed) => {
    for (const key of ['side', 'opened_at', ...(closed ? ['exit_minute_open'] : [])]) assert.equal(actual[key], expected[key]);
    for (const key of ['entry', 'risk', 'sl', 'tp', ...(closed ? ['exit', 'net_r'] : [])]) near(actual[key], expected[key]);
  };
  result.trades.forEach((trade, i) => check(trade, reference.trades[i], true));
  if (result.open) check(result.open, reference.open_position_at_end, false);
  for (const [key, value] of Object.entries(stats)) near(value, reference.metrics[key]);
}

function evaluate({ source, bars, plans, reference }) {
  let previous = -Infinity;
  for (const bar of bars) {
    bar.time = minute(bar.timestamp);
    bar.spread = bar.spread_usd ?? bar.spread_points * 0.01;
    assert.ok(Number.isInteger(bar.time) && bar.time > previous && Number.isFinite(bar.spread) && bar.spread >= 0);
    previous = bar.time;
  }
  for (const plan of plans) {
    assert.ok(['BUY', 'SELL'].includes(plan.action));
    assert.equal(minute(plan.decision_at), minute(plan.signal_open) + 5);
  }
  const cases = [];
  for (const factor of [1, 2]) {
    const original = reference(factor);
    assert.equal(plans.length, original.signals);
    for (const [limits, delay] of [[false, 0], [true, 0], [true, 1], [true, 2]]) {
      const result = replay(bars, plans, factor, delay, limits);
      const stats = metrics(result.trades);
      if (!limits) verify(original, result, stats);
      cases.push({ cost_multiplier: factor, entry_limits: limits, delay_minutes: delay,
        ...Object.fromEntries(Object.entries(stats).map(([k, v]) => [k, v === null ? null : rounded(v)])),
        open_at_end: Number(!!result.open), rejected: result.rejected });
    }
  }
  return { source, minutes: bars.length, signals: plans.length, cases };
}

const report = {
  study: 'XAUUSD RSI Gold Scalper V2 fixed entry delay stress test on earlier M1 history',
  reproduce: 'Run node scripts/research/scalper_delay.cjs from the repository with the original private M1 archives present.',
  method: [
    'Replay the archived trend and session signals and original SL and full TP1. Make one attempt at the exact M1 open 0, 1 or 2 minutes after M5 close, within the 180-second lifetime. Skip missing quotes and drift over 0.1R.',
    'One position at a time. With entry_limits enabled, allow three entries per UTC day and wait 30 minutes from the last exit minute. Compare delays within this group. This separate historical study omits the November–December spread cap and time exit.',
    'Filter Twelve Data to regular gold trading hours by the New York clock and assume $0.37/oz spread. Use the original broker UTC+3 assumption and minute minimum spread at $0.01/point for the broker CSV. Add $0.10/oz slippage per fill and $0.07/oz round-trip fees. Stress doubles all three costs.',
    'Buy at ask and sell at bid. Short exits use ask. Opening gaps fill at the adverse open or capped target. Resolve intraminute ties stop first. R is the filled entry-to-stop distance. Drawdown and net R use closed trades only.',
  ],
  limitations: [
    'Both datasets have been inspected. Separate simulations use different providers and assumed costs. Neither measures live profitability.',
    'Fixed delays are hypothetical. Actual polling phase, retries, quote age, latency, bid/ask ticks, historical clocks, swaps, gaps and holidays remain unverified.',
    'Only two bridge limits are approximated. No account history, sizing, margin, tick rounding, order checks, daily or weekly loss stops, equity drawdown controls or floating P/L are simulated.',
  ],
  verification: 'All four immediate baselines without entry limits match archived trade times, directions, fills, risk, SL, TP, net R, open positions and summary metrics.',
  datasets: [evaluate(earlierProvider()), evaluate(brokerDevelopment())],
};
fs.mkdirSync(path.dirname(output), { recursive: true });
fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
console.log([report.study, report.reproduce, ...report.method, ...report.limitations, report.verification].join('\n'));
for (const { source, cases } of report.datasets) {
  console.log(source);
  console.table(cases.map(({ rejected, ...row }) => row));
}
