'use strict';

// Offline numerical cross-check only. Translate the pure calculation
// headers, without executing any EA, terminal, indicator or order code.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const folder = path.resolve(__dirname, '../../mt5/GoldLogic_M1_Refine');
const source = name => fs.readFileSync(path.join(folder, name), 'utf8');
const base = source('M1Signal.mqh');
assert.equal(base, source('../GoldLogic_M1_Confirm/M1Signal.mqh'));
const activityMode = process.argv[3] === '--activity' ? Number(process.argv[4]) : null;
const impulseMode = process.argv[3] === '--impulse' ? Number(process.argv[4]) : null;
const checkSwing = process.argv[3] === '--opposite-swing';
const evidenceMode = checkSwing ? 0 : process.argv[3] === '--evidence' ? Number(process.argv[4]) : null;
if (process.argv.length > 3) {
  assert.ok(checkSwing ? process.argv.length === 4 : process.argv.length === 5 && ([0,1,2].includes(activityMode) ||
    [0,1,2,3,4,5].includes(impulseMode) || [0,1,2].includes(evidenceMode)),
    'Usage: node verify_m1_refine.cjs <fixture.json> [--activity 0|1|2 | --impulse 0..5 | --evidence 0|1|2 | --opposite-swing]');
}
const extra = process.argv.length > 3 ? source('../GoldLogic_M1_Activity/M1Activity.mqh') : '';
const impulseSource = impulseMode === null ? '' : source('../GoldLogic_M1_Impulse/M1Impulse.mqh');
const evidenceSource = evidenceMode === null ? '' : source('../GoldLogic_M1_Evidence/M1Evidence.mqh');
if (evidenceMode !== null) {
  assert.equal(base, source('../GoldLogic_M1_Evidence/M1Signal.mqh'));
  assert.equal(source('M1Confirm.mqh'), source('../GoldLogic_M1_Evidence/M1Confirm.mqh'));
  assert.equal(extra, source('../GoldLogic_M1_Evidence/M1Activity.mqh'));
}
if (impulseMode !== null) {
  assert.equal(base, source('../GoldLogic_M1_Impulse/M1Signal.mqh'));
  assert.equal(source('M1Confirm.mqh'), source('../GoldLogic_M1_Impulse/M1Confirm.mqh'));
  assert.equal(extra, source('../GoldLogic_M1_Impulse/M1Activity.mqh'));
}
const empty = {side:0, atr:0, stop:0, obstacle:0, level:0, period:0, confluence:0};
const fields = Object.keys(empty);

// Same restricted set as verify_m1_swing.cjs, plus fixed-size MqlRates
// arrays of read-only bars and local zero-initialized M1Setup structures.
const body = [base, source('M1Confirm.mqh'), extra, impulseSource, evidenceSource].join('\n')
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
  .replace(/\((?:long|int)\)/g, '')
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

function activity({m,h,four,day}, mode, valid=true) {
  const out = Object.fromEntries(fields.map(k => [k, 123]));
  assert.equal(context.M1Activity(m, h, four, day, out, mode), valid);
  if (!valid || !out.side) assert.deepEqual(out, empty);
  return out;
}

function impulse({m,h,four,day}, mode, valid=true) {
  const out = Object.fromEntries(fields.map(k => [k, 123]));
  assert.equal(context.M1Impulse(m, h, four, day, out, mode), valid);
  if (!valid || !out.side) assert.deepEqual(out, empty);
  return out;
}

function evidence({m,h,four,day}, mode, valid=true) {
  const out = Object.fromEntries(fields.map(k => [k, 123]));
  assert.equal(context.M1Evidence(m, h, four, day, out, mode), valid);
  if (!valid || !out.side) assert.deepEqual(out, empty);
  return out;
}

function oppositeSwing({m,h,day}) {
  const out = Object.fromEntries(fields.map(k => [k, 123]));
  context.M1OppositeSwing(m, h, day, out);
  if (!out.side) assert.deepEqual(out, empty);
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
// The extra filter applies only to failed breakouts. Quiet pullbacks
// still qualify if both completed intraday bodies are flat.
assert.deepEqual(confirm(fixture(12, 10)), buy);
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

// Closed M15/M30 endpoints relative to 201 available M1 bars. A bar
// closing at the exact decision time counts. A partial one never does.
for (const [minute, m15, m30] of [
  [0,  [186,200], [171,200]],
  [2,  [184,198], [169,198]],
  [14, [172,186], [157,186]],
  [15, [186,200], [156,185]],
  [29, [172,186], [142,171]],
  [30, [186,200], [171,200]],
  [45, [186,200], [156,185]],
  [59, [172,186], [142,171]],
]) {
  const frame = fixture(14, minute, true);
  for (const [first] of [m15, m30]) frame.m[first].open = 99.5;
  assert.deepEqual(confirm(frame), sell);
  assert.deepEqual(confirm(mirror(structuredClone(frame))), {...sell, side:1, stop:97.1, obstacle:101, level:99});
  for (const [first,last] of [m15, m30]) {
    // Either a doji or one contrary body must veto both mirrored fades.
    for (const delta of [0, .25]) {
      const changed = structuredClone(frame);
      changed.m[first].open = changed.m[last].close + delta;
      assert.deepEqual(confirm(changed), empty);
      assert.deepEqual(confirm(mirror(changed)), empty);
    }
  }
}
// At one minute past the boundary both bodies end at the breakout
// close. At two minutes past, that breakout is entirely in forming bars.
assert.deepEqual(confirm(fixture(14, 1, true)), sell);
assert.deepEqual(confirm(fixture(14, 2, true)), empty);
const partial = fixture(14, 29, true);
partial.m[172].open = partial.m[142].open = 99.5;
partial.m[187].open = 101;
partial.m[186].open = 101;
assert.deepEqual(confirm(partial), sell);
const gap = fixture(14, 29, true);
for (const b of gap.m.slice(0, 158)) b.time -= 60;
confirm(gap, false);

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

if (extra) {
  // Round 19's 30-minute edge wins even when the local 15-minute edge differs.
  const competing = fixture(14, 0, true);
  competing.m[169].high = 101.25;
  for (const mode of [0, 1, 2]) {
    assert.deepEqual(activity(competing, mode), {...sell, level:101.25});
    assert.deepEqual(activity(fixture(), mode), buy);
    activity(gap, mode, false);
  }
  activity(competing, 3, false);

  // Cover every M5 phase. An extreme just outside the preceding M5
  // must not enter the sweep level, including at :00 and :01.
  for (const [minute,first] of [[0,191], [1,190], [2,194], [3,193], [4,192]]) {
    const frame = fixture(12, minute, true);
    const m = frame.m;
    Object.assign(m[199], {open:99.5, low:98.5, high:100.5, close:100.25});
    Object.assign(m[200], {open:100.25, low:100, high:102, close:101});
    assert.deepEqual(activity(frame, 0), empty);
    assert.deepEqual(activity(frame, 1), {...buy, atr:2, stop:98, level:99, period:0});
    assert.deepEqual(activity(frame, 2), empty);
    m[first-1].low = 97;
    if (first+5 < 199) m[first+5].low = 97;
    m[first].low = 98.75;
    assert.equal(activity(frame, 1).level, 98.75);
    assert.equal(activity(mirror(structuredClone(frame)), 1).level, 101.25);
    m[first+4].low = 98.5;
    assert.deepEqual(activity(frame, 1), empty);
  }

  // The morning local reversal needs both completed M15/M30 bodies,
  // independent of H1/H4 direction. The 15-bar range is m[184..198].
  const local = fixture(12, 0, true);
  local.m[183].high = 103;
  Object.assign(local.h[50], {close:70, low:69});
  assert.deepEqual(activity(local, 0), empty);
  assert.deepEqual(activity(local, 1), empty);
  assert.deepEqual(activity(local, 2), sell);
  assert.equal(activity(mirror(structuredClone(local)), 2).side, 1);
  for (const first of [171, 186]) {
    const flat = structuredClone(local);
    flat.m[first].open = flat.m[200].close;
    assert.deepEqual(activity(flat, 2), empty);
  }
  local.m[184].high = 103;
  assert.deepEqual(activity(local, 2), empty);
}

if (impulseMode !== null) {
  const continuation = fixture(12, 0, true);
  Object.assign(continuation.m[199], {open:100.2, high:102.5, low:99.5, close:102});
  Object.assign(continuation.m[200], {open:102, high:103, low:101, close:102.25});
  const recovery = fixture(12, 0, true);
  Object.assign(recovery.m[199], {open:100.75, high:101, low:99, close:100.25});
  Object.assign(recovery.m[200], {open:100.25, high:101.5, low:99.5, close:101.25});
  for (const mode of [0,1,2,3,4,5]) {
    assert.deepEqual(impulse(fixture(), mode), buy);
    assert.equal(impulse(fixture(12, 0, true), mode).side, [1,5].includes(mode) ? -1 : 0);
    for (const [frame, pattern] of [[continuation,2], [recovery,3]]) {
      const accepted = mode === pattern || mode >= 4;
      const signal = impulse(frame, mode);
      assert.equal(signal.side, accepted ? 1 : 0);
      assert.equal(signal.level, accepted ? 101 : 0);
      assert.equal(impulse(mirror(structuredClone(frame)), mode).side, accepted ? -1 : 0);
    }
    impulse(gap, mode, false);
  }
  impulse(continuation, 6, false);
  // Both threshold ties pass. The first range used for pre-break ATR
  // is index 185 and the earliest prior edge is index 179.
  for (const [index,field,value,side] of [[178,'high',105,1], [179,'high',102,0],
    [184,'low',98,1], [185,'low',98,0], [199,'open',100.21,0], [199,'low',99.51,0]]) {
    const frame = structuredClone(continuation);
    frame.m[index][field] = value;
    assert.equal(impulse(frame, 2).side, side);
  }
  // 12:03 uses the candles through 11:59. Both bodies are required.
  const later = fixture(12, 3, true);
  for (const i of [199, 200]) Object.assign(later.m[i], {...recovery.m[i], time:later.m[i].time});
  assert.deepEqual(impulse(later, 3), empty);
  later.m[183].open = later.m[193].open = 99.5;
  assert.equal(impulse(later, 3).side, 1);
  for (const first of [183,193]) {
    const frame = structuredClone(later);
    frame.m[first].open = 100;
    assert.deepEqual(impulse(frame, 3), empty);
  }
  later.m[200].open += .01;
  assert.deepEqual(impulse(later, 3), empty);
}

if (evidenceMode !== null) {
  // 13:59 still accepts a completed Local 15 failure. The new filter
  // compares the current SMA100 and SMA200, excluding m[0].
  const morning = fixture(13, 59, true);
  morning.m[172].open = morning.m[142].open = 99.5;
  assert.deepEqual(evidence(morning, 0), empty);
  assert.deepEqual(evidence(morning, 1), sell);
  assert.deepEqual(evidence(morning, 2), empty);
  Object.assign(morning.m[0], {high:120, close:120});
  Object.assign(morning.m[1], {high:102, close:102});
  assert.deepEqual(evidence(morning, 2), empty); // SMA tie.
  Object.assign(morning.m[1], {high:103, close:103});
  assert.deepEqual(evidence(morning, 2), sell);
  assert.equal(evidence(mirror(structuredClone(morning)), 2).side, 1);
  const switchTime = fixture(14, 0, true);
  Object.assign(switchTime.h[50], {low:69, close:70});
  Object.assign(switchTime.m[1], {high:103, close:103});
  assert.deepEqual(evidence(switchTime, 1), sell);
  assert.deepEqual(evidence(switchTime, 2), empty);

  // An exact 2.5 ATR move and an exact 25% reversal qualify at 14:00.
  const shock = fixture(14, 0, true);
  for (const b of shock.m.slice(1,101)) Object.assign(b, {high:102, close:102});
  for (let i = 195; i <= 199; i++) {
    const c = i - 94;
    Object.assign(shock.m[i], {open:c-1, high:c+1, low:c-1, close:c});
  }
  Object.assign(shock.m[200], {open:105, high:105, low:103, close:103.75});
  assert.deepEqual(evidence(shock, 0), empty);
  assert.deepEqual(evidence(shock, 1), empty);
  assert.deepEqual(evidence(shock, 2), {...sell, level:100, stop:106.5});
  assert.equal(evidence(mirror(structuredClone(shock)), 2).side, 1);
  for (const [index,field,value,side] of [
    [180,'high',110,-1], [181,'high',101.01,0], [194,'low',98.99,0], [195,'high',103,-1],
    [194,'close',100.01,0], [199,'open',105,0], [200,'open',103.75,0], [200,'close',103.76,0],
  ]) {
    const test = structuredClone(shock);
    test.m[index][field] = value;
    assert.equal(evidence(test, 2).side, side);
  }
  for (const [delta,side] of [[3896.25,-1],[3896.26,0]]) {
    const test = structuredClone(shock);
    for (const b of test.m) for (const k of ['open','high','low','close']) b[k] += delta;
    assert.equal(evidence(test, 2).side, side); // ATR equals 5 bps of 4000.
  }
  const competing = structuredClone(shock);
  Object.assign(competing.m[198], {high:104.5, low:102.5});
  for (const mode of [0,1,2]) {
    assert.equal(evidence(competing, mode).level, 104.5); // Round 19 wins.
    assert.deepEqual(evidence(fixture(), mode), buy);
    evidence(gap, mode, false);
  }
  evidence(shock, 3, false);
}

// Reference from the pinned Python broker and transfer histories. For each
// Features f, s=sign(f.c-f.o), edge=where(s==1,f.ph,f.pl), and the plans are
// f.build(where((s*(f.pc-f.po)<0)&(s*(f.c-edge)>0),s,0),edge,-1).
// Hash ASCII rows of decision time followed by all seven Setup values in
// dataclass order, each scaled by 10^10 and rounded to integer. Include
// Setup() for holds. The price grid and ATR rounding fit ten decimal places.
const swingReference = {
  138600: '636397b3768015e06337c196c1cdc4889b7a5540e6117ff1aab14bebada57a2e',
  26400: '0b5fbcbb41532187df828b2f1592aaa529f7dc06b602a4fb38cc9811c510fecb',
};
const swingHash = checkSwing && createHash('sha256');
const swingCounts = {buy:0, sell:0, hold:0, baselinePriority:0};
if (checkSwing) {
  const frame = fixture();
  Object.assign(frame.m[199], {open:100.75, close:100.5});
  const expected = {...buy, period:-1, level:100.75};
  assert.deepEqual(oppositeSwing(frame), expected);
  assert.deepEqual(oppositeSwing(mirror(structuredClone(frame))),
    {...expected, side:-1, stop:100.75, obstacle:94, level:99.25});
  for (const [index, field, value] of [
    [199,'open',100.5], [199,'open',100], [200,'open',101.25],
    [200,'close',100.75], [200,'high',104],
  ]) {
    const altered = structuredClone(frame);
    altered.m[index][field] = value;
    assert.deepEqual(oppositeSwing(altered), empty);
    assert.deepEqual(oppositeSwing(mirror(altered)), empty);
  }
}

const counts = {buy:0, sell:0, hold:0, fade:0, pullback:0};
if (extra) counts.additional = 0;
if (process.argv[2]) {
  const {bars, frames} = JSON.parse(fs.readFileSync(process.argv[2] === '-' ? 0 : process.argv[2], 'utf8'));
  assert.ok(frames.length);
  for (const [i,j,k,d,expected] of frames) {
    assert.equal(bars.M1[i-1].time + 60, bars.M1[i].time);
    const frame = {
      m:bars.M1.slice(i-201,i), h:bars.H1.slice(j-51,j),
      four:bars.H4.slice(k-26,k), day:bars.D1.slice(d-1,d),
    };
    const baseline = confirm(frame);
    if (checkSwing) {
      // Check the independent calculation even where the primary signal
      // takes priority. These candidates are not necessarily eligible orders.
      const swing = oppositeSwing(frame);
      const values = fields.map(field => Math.round(swing[field] * 1e10));
      assert.ok(values.every(Number.isSafeInteger));
      swingHash.update([bars.M1[i].time, ...values].join(',') + '\n');
      swingCounts[swing.side === 1 ? 'buy' : swing.side === -1 ? 'sell' : 'hold']++;
      if (baseline.side && swing.side) swingCounts.baselinePriority++;
    }
    let actual = baseline;
    if (activityMode !== null) actual = activity(frame, activityMode);
    if (impulseMode !== null) actual = impulse(frame, impulseMode);
    if (evidenceMode !== null) actual = evidence(frame, evidenceMode);
    if (baseline.side) assert.deepEqual(actual, baseline);
    for (const field of fields) {
      const target = (expected ?? empty)[field];
      assert.ok(Number.isFinite(target) && Math.abs(actual[field] - target) <= 1e-9,
        'Signal mismatch at M1 index ' + i + ', field ' + field);
    }
    counts[actual.side === 1 ? 'buy' : actual.side === -1 ? 'sell' : 'hold']++;
    if (baseline.side) counts[baseline.period ? 'pullback' : 'fade']++;
    else if (actual.side) counts.additional++;
  }
  if (checkSwing) {
    assert.ok(swingReference[frames.length], 'Expected a pinned round19-broker or round19-transfer fixture');
    swingCounts.sha256 = swingHash.digest('hex');
    assert.equal(swingCounts.sha256, swingReference[frames.length], 'M1OppositeSwing differs from Python');
  }
}
console.log(JSON.stringify({translated_M1Refine:'passed', activity:activityMode ?? undefined,
  impulse:impulseMode ?? undefined, evidence:evidenceMode ?? undefined, synthetic:'passed', historical:counts,
  oppositeSwing:checkSwing ? swingCounts : undefined}));
