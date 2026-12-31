'use strict';

// Run the pure signal source against local fixtures. This restricted translation
// does not compile MQL or emulate terminal, clock, trade, or account APIs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const filename = path.resolve(__dirname, '../../mt5/GoldLogic_M1_Swing/M1Signal.mqh');
const source = fs.readFileSync(filename, 'utf8');
const empty = { side: 0, atr: 0, stop: 0, obstacle: 0, level: 0, period: 0, confluence: 0 };
const fields = Object.keys(empty);
const body = source
  .replace(/\/\/[^\r\n]*|^#.*$/gm, '')
  .replace(/struct M1Setup\s*\{[^}]+\};/, '')
  .replace(/^(?:void|bool|double)\s+(M1\w+)\(([^)]*)\)/gm, (_, name, params) => {
    const names = params.split(',').map(param => {
      const arg = param.trim().match(/^(?:const )?(?:MqlRates|M1Setup|double|int)\s+&?(\w+)(?:\[\])?$/);
      assert.ok(arg, 'Unsupported argument ' + param);
      return arg[1];
    });
    return 'function ' + name + '(' + names.join(',') + ')';
  })
  .replace(/\(long\)/g, '')
  .replace(/\b(?:datetime|double|int)\s+(\w+)/g, 'let $1');

const context = vm.createContext({}, {codeGeneration: { strings: false, wasm: false }});
const shims = [
  "'use strict';",
  'const MathIsValidNumber=Number.isFinite, MathMin=Math.min, MathMax=Math.max;',
  'const MathRound=x=>Math.sign(x)*Math.round(Math.abs(x));',
  'const ArraySize=a=>a.length, ArrayGetAsSeries=a=>a.series===true;',
  'const ZeroMemory=o=>Object.assign(o,' + JSON.stringify(empty) + ');',
];
new vm.Script([...shims, body].join('\n'), { filename }).runInContext(context, { timeout: 1000 });

let malformed = 0;
function evaluate({m,h,four,day}, valid = true) {
  const out = Object.fromEntries(fields.map(k => [k, 123]));
  assert.equal(context.M1Evaluate(m, h, four, day, out), valid);
  if (!valid) malformed++;
  if (!valid || !out.side) assert.deepEqual(out, empty);
  return out;
}

// A common close at 12:00 makes the latest H1 and H4 bars just eligible.
function fixture() {
  const end = Date.UTC(2026, 11, 15, 12) / 1000;
  function bars(count, duration, price, until = end) {
    return Array.from({length:count}, (_, i) => {
      const close = price(i);
      return {time:until - (count - i) * duration, open:close, high:close+1, low:close-1, close};
    });
  }
  const m = bars(200, 60, () => 100);
  m[198].close = 100.5;
  Object.assign(m[199], { open:100.5, high:102, low:100, close:101.5 });
  const h = bars(50, 3600, i => 55+i);
  const four = bars(25, 14400, i => 90+i);
  const day = bars(1, 86400, () => 100, end - 43200);
  Object.assign(day[0], { low:95, high:108 });
  return {m,h,four,day};
}

function mirror(frame) {
  for (const bars of Object.values(frame)) {
    for (const b of bars) Object.assign(b, { open:200-b.open, high:200-b.low, low:200-b.high, close:200-b.close });
  }
  return frame;
}

const long = { side:1, atr:2, stop:98.5, obstacle:105, level:100.01, period:200, confluence:0 };
assert.deepEqual(evaluate(fixture()), long);
assert.deepEqual(evaluate(mirror(fixture())), { ...long, side:-1, stop:101.5, obstacle:95, level:99.99 });
for (const period of [100, 50, 25]) {
  const frame = fixture();
  for (const b of frame.m.slice(0, 200-period)) Object.assign(b, {close:102, high:103});
  assert.equal(evaluate(frame).period, period);
  assert.equal(evaluate(mirror(frame)).period, period);
}
const combined = fixture();
combined.m[199].low = 99.1;
assert.equal(evaluate(combined).confluence, 1);
assert.equal(evaluate(combined).period, 200);
const horizontal = fixture();
horizontal.m[199].low = 98.6;
horizontal.day[0].high = 103;
assert.deepEqual(evaluate(horizontal), {
  side:1, atr:2.1, stop:98.6 - .25 * 2.1, obstacle:103, level:99, period:0, confluence:1,
});
assert.equal(evaluate(mirror(horizontal)).level, 101);
// The first valid support wins, even when a later one is nearer the wick.
const priority = fixture();
priority.m[199].low = 98.6;
priority.h[44].low = 98.7;
priority.day[0].low = 98.6;
assert.equal(evaluate(priority).level, 99);
priority.m[139].low = 95;
assert.equal(evaluate(priority).level, 98.7);
priority.h[44].low = 96;
assert.equal(evaluate(priority).level, 98.6);
// No artificial cap when every prior high has already been cleared.
const breakout = fixture();
breakout.h.forEach(b => { for (const k of ['open','high','low','close']) b[k] -= 10; });
breakout.day[0].high = breakout.m[199].close;
assert.equal(evaluate(breakout).obstacle, 0);
assert.equal(evaluate(mirror(breakout)).obstacle, 0);
const wick = fixture().m;
wick[199].low = 99.5;
assert.equal(context.M1Rejects(wick, 1, 100.5, 2), true);
assert.equal(context.M1Rejects(wick, 1, 100.5, 1.99), false);
assert.equal(context.M1Rejects(wick, 1, 98.5, 5), true);
assert.equal(context.M1Rejects(wick, 1, 98.5, 4.99), false);
for (const mutate of [
  f => { f.h[49].close = f.h[49].open = 70; f.h[49].low = 69; },
  f => { f.four[24].close = f.four[24].open = 70; f.four[24].low = 69; },
  f => { f.m[199].open = 101.5; },
  f => { f.m[199].high = 104; },
  f => { f.m[199].low = 94; },
  f => { f.m[198].close = 100; },
]) {
  const frame = fixture();
  mutate(frame);
  assert.deepEqual(evaluate(frame), empty);
  assert.deepEqual(evaluate(mirror(frame)), empty);
}
for (const key of ['m', 'h', 'four', 'day']) {
  for (const mutate of [
    bars => bars.pop(),
    bars => { bars.series = true; },
    bars => { bars[0].low = 0; },
    bars => { bars[0].high = NaN; },
    bars => { bars[0].close = bars[0].high + 1; },
    bars => { bars[0].time++; },
    bars => { bars.at(-1).time = bars.length === 1 ? bars[0].time + 86400 : bars[0].time; },
  ]) {
    const frame = fixture();
    mutate(frame[key]);
    evaluate(frame, false);
  }
}
for (const key of ['h', 'four']) {
  const frame = fixture();
  frame[key].at(-1).time += key === 'h' ? 3600 : 14400;
  evaluate(frame, false);
}

// Optional records exported by the independent research engine. Keep prices private.
const counts = {buy:0, sell:0, hold:0};
if (require.main === module && process.argv[2]) {
  const records = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  assert.ok(Array.isArray(records) && records.length > 0);
  for (const [i, row] of records.entries()) {
    const actual = evaluate(row);
    for (const k of fields) {
      const expected = row.expected[k];
      assert.ok(Number.isFinite(expected) && Math.abs(actual[k] - expected) <= 1e-9,
        'Signal mismatch in fixture ' + i + ', field ' + k);
    }
    counts[actual.side === 1 ? 'buy' : actual.side === -1 ? 'sell' : 'hold']++;
  }
}
if (require.main === module) {
  console.log(JSON.stringify({translated_M1Signal:'passed', synthetic:'passed', malformed, historical:counts}));
}
module.exports = evaluate;
