'use strict';

// Offline numerical cross-check only. Translate the two pure calculation
// headers, without executing any EA, terminal, indicator or order code.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const folder = path.resolve(__dirname, '../../mt5/GoldLogic_M1_Confirm');
const source = name => fs.readFileSync(path.join(folder, name), 'utf8');
const base = source('M1Signal.mqh');
assert.equal(base, source('../GoldLogic_M1_Swing/M1Signal.mqh'));
const empty = {side:0, atr:0, stop:0, obstacle:0, level:0, period:0, confluence:0};
const fields = Object.keys(empty);

// Same restricted set as verify_m1_swing.cjs, plus fixed-size MqlRates
// arrays of read-only bars and local zero-initialized M1Setup structures.
const body = (base + '\n' + source('M1Confirm.mqh'))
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
  .replace(/\bMqlRates (\w+)\[(\d+)\];/g, 'let $1=new Array($2);')
  .replace(/\bM1Setup (\w+)=\{\};/g, 'let $1={}; ZeroMemory($1);')
  .replace(/\b(?:datetime|double|int)\s+(\w+)/g, 'let $1');
const shims = [
  "'use strict';",
  'const MathIsValidNumber=Number.isFinite, MathMin=Math.min, MathMax=Math.max;',
  'const MathRound=x=>Math.sign(x)*Math.round(Math.abs(x));',
  'const ArraySize=a=>a.length, ArrayGetAsSeries=a=>a.series===true;',
  'const ZeroMemory=o=>Object.assign(o,' + JSON.stringify(empty) + ');',
];
const context = vm.createContext({}, {codeGeneration: {strings:false, wasm:false}});
new vm.Script([...shims, body].join('\n')).runInContext(context, {timeout:1000});

function confirm({m,h,four,day}, valid=true) {
  const out = Object.fromEntries(fields.map(k => [k, 123]));
  assert.equal(context.M1Confirm(m, h, four, day, out), valid);
  if (!valid || !out.side) assert.deepEqual(out, empty);
  return out;
}

function fixture(hour=12, minute=0, fade=false) {
  const end = Date.UTC(2026, 11, 15, hour, minute) / 1000;
  function rows(count, duration, price, width=1) {
    return Array.from({length:count}, (_, i) => {
      const close = price(i);
      const time = end - end % duration - (count - i) * duration;
      return {time, open:close, high:close+width, low:close-width, close};
    });
  }
  const m = rows(201, 60, () => 100, fade ? 1 : .5);
  if (fade) {
    Object.assign(m[199], {open:100, high:102, low:100, close:101.5});
    Object.assign(m[200], {open:101.5, high:101.5, low:99.5, close:100.5});
  } else {
    m[198].close = 100.25;
    Object.assign(m[199], {open:100.25, high:100.75, low:99.75, close:100.625});
    Object.assign(m[200], {open:100.625, high:101.5, low:100.5, close:101.25});
  }
  const h = rows(51, 3600, i => 55+i);
  const four = rows(26, 14400, i => 90+i);
  const day = rows(1, 86400, () => 100, 8);
  return {m,h,four,day};
}

function mirror(frame) {
  for (const rows of Object.values(frame)) {
    for (const b of rows) Object.assign(b, {open:200-b.open, high:200-b.low, low:200-b.high, close:200-b.close});
  }
  return frame;
}

// Both current and prior trend must qualify across the exact hour boundary.
const buy = {side:1, atr:1, stop:99.25, obstacle:106, level:100.004375, period:200, confluence:0};
assert.deepEqual(confirm(fixture()), buy);
assert.deepEqual(confirm(mirror(fixture())), {...buy, side:-1, stop:100.75, obstacle:94, level:99.995625});
assert.deepEqual(confirm(fixture(9, 0)), empty);
assert.deepEqual(confirm(fixture(9, 1)), buy);
for (const tf of ['h', 'four']) {
  for (const n of [-1,-2]) {
    const frame = fixture();
    Object.assign(frame[tf].at(n), {close:70, low:69});
    assert.deepEqual(confirm(frame), empty);
  }
}
const quiet = fixture();
for (const b of quiet.m.slice(0, 100)) Object.assign(b, {close:102, high:103});
assert.equal(confirm(quiet).period, 100);
for (const b of quiet.m.slice(100, 150)) Object.assign(b, {close:102, high:103});
assert.deepEqual(confirm(quiet), empty);
const equality = fixture();
equality.m[200].close = equality.m[199].high;
assert.deepEqual(confirm(equality), empty);
const priorGap = fixture();
priorGap.m[0].time -= 60;
assert.deepEqual(confirm(priorGap), empty);

// Exactly 2 ATR at the 14:00 decision belongs to the reversal branch.
const sell = {side:-1, atr:2, stop:102.9, obstacle:99, level:101, period:0, confluence:0};
assert.deepEqual(confirm(fixture(13, 59, true)), empty);
assert.deepEqual(confirm(fixture(14, 0, true)), sell);
assert.deepEqual(confirm(mirror(fixture(14, 0, true))), {...sell, side:1, stop:97.1, obstacle:101, level:99});
const breakout = fixture(14, 0, true);
breakout.m[168].high = 103;
assert.deepEqual(confirm(breakout), sell);
breakout.m[169].high = 103;
assert.deepEqual(confirm(breakout), empty);
for (const change of [
  m => { m[200].close = 101; },
  m => { m[199].close = 101; },
  m => { m[200].low += .01; },
]) {
  const frame = fixture(14, 0, true);
  change(frame.m);
  assert.deepEqual(confirm(frame), empty);
}
for (const change of [
  f => { f.m.shift(); },
  f => { f.m[0].time -= 60; f.m[1].time -= 60; },
  f => { f.h[50].time += 3600; },
  f => { f.four[25].time += 14400; },
  f => { f.day[0].time += 86400; },
  f => { f.m[200].high = NaN; },
]) {
  const frame = fixture();
  change(frame);
  confirm(frame, false);
}

const counts = {buy:0, sell:0, hold:0, fade:0, pullback:0};
if (process.argv[2]) {
  const {bars, frames} = JSON.parse(fs.readFileSync(process.argv[2] === '-' ? 0 : process.argv[2], 'utf8'));
  assert.ok(frames.length);
  for (const [i,j,k,d,expected] of frames) {
    assert.equal(bars.M1[i-1].time + 60, bars.M1[i].time);
    const actual = confirm({
      m:bars.M1.slice(i-201,i), h:bars.H1.slice(j-51,j),
      four:bars.H4.slice(k-26,k), day:bars.D1.slice(d-1,d),
    });
    for (const field of fields) {
      const target = (expected ?? empty)[field];
      assert.ok(Number.isFinite(target) && Math.abs(actual[field] - target) <= 1e-9,
        'Signal mismatch at M1 index ' + i + ', field ' + field);
    }
    counts[actual.side === 1 ? 'buy' : actual.side === -1 ? 'sell' : 'hold']++;
    if (actual.side) counts[actual.period ? 'pullback' : 'fade']++;
  }
}
console.log(JSON.stringify({translated_M1Confirm:'passed', synthetic:'passed', historical:counts}));
