'use strict';

// Compare the pure signal header to the sparse Python plans on archived MT5
// broker candles. No terminal, EA execution or account connection is used.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '../..');
const archive = path.join(root, 'storage/app/private/signal-research');
const source = name => fs.readFileSync(path.join(root, 'mt5/GoldLogic_M1_Evidence', name), 'utf8');
const read = file => JSON.parse(fs.readFileSync(path.join(archive, file), 'utf8'));
const empty = {side:0, atr:0, stop:0, obstacle:0, level:0, period:0, confluence:0};
const fields = Object.keys(empty);

// The same restricted declaration translation as verify_m1_refine.cjs.
const body = ['M1Signal.mqh', 'M1Confirm.mqh', 'M1Momentum.mqh'].map(source).join('\n')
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
const translate = [
  "(() => { 'use strict';",
  'const MathIsValidNumber=Number.isFinite, MathMin=Math.min, MathMax=Math.max;',
  'const MathRound=x=>Math.sign(x)*Math.round(Math.abs(x));',
  'const ArraySize=a=>a.length, ArrayGetAsSeries=a=>a.series===true;',
  'const ZeroMemory=o=>Object.assign(o,' + JSON.stringify(empty) + ');',
  body, 'return M1Momentum; })()',
];
const context = vm.createContext({}, {codeGeneration:{strings:false, wasm:false}});
const momentum = new vm.Script(translate.join('\n')).runInContext(context, {timeout:1000});

function fixture(side, mode, change) {
  function bars(n, seconds, value) {
    return Array.from({length:n}, (_,i) => {
      const close = value(i), time = 10*86400 + 12*3600 - (n-i)*seconds;
      return {time, open:close, close, high:close+.5, low:close-.5};
    });
  }
  const m = bars(201, 60, () => 100);
  const h = bars(51, 3600, i => 55+i);
  const four = bars(26, 14400, i => 90+i);
  const day = bars(1, 86400, () => 100);
  day[0].time -= 12*3600;
  day[0].high = 108;
  Object.assign(m[200], {open:100, high:101, low:100, close:100.75});
  if (mode === 4) {
    Object.assign(m[199], {...m[200], time:m[199].time});
    Object.assign(m[200], {open:100.75, high:101.5, low:100.25, close:101.25});
  }
  if (change) change(m);
  if (side < 0) {
    for (const sequence of [m,h,four,day]) for (const b of sequence) {
      Object.assign(b, {open:200-b.open, high:200-b.low, low:200-b.high, close:200-b.close});
    }
  }
  const result = {side:99, level:99};
  momentum(m,h,four,day,result,mode);
  return result;
}

for (const side of [-1,1]) {
  // The body and closing tail equal their threshold. Confirm both channel
  // endpoints and the direction of the last fully closed M5 and M15 bars.
  for (const mode of [1,2,3,5,6]) {
    assert.deepEqual(fixture(side,mode), {side, atr:1, stop:100-side*.75, obstacle:100+side*5.5,
      level:100+side*.5, period:1, confluence:0});
    const first = mode === 6 ? 190 : 170;
    // Preserve true range even when the ten-minute edge is inside ATR14.
    assert.equal(fixture(side,mode,m=>Object.assign(m[first-1], {high:101,low:100})).side, side);
    assert.equal(fixture(side,mode,m=>Object.assign(m[first], {high:100.65,low:99.65})).side, side);
    assert.deepEqual(fixture(side,mode,m=>Object.assign(m[first], {high:100.66,low:99.66})), empty);
    assert.deepEqual(fixture(side,mode,m=>m[200].open+=.01), empty);
  }
  const atTwoPast = m => {
    for (const bar of m) bar.time+=120;
    m[184].open=m[194].open=99.75;
  };
  assert.equal(fixture(side,3,atTwoPast).side,side);
  for (const index of [184,194]) {
    assert.deepEqual(fixture(side,3,m=>{ atTwoPast(m); m[index].open=100; }), empty);
  }
  // Follow-through changes the stop's ATR, never the preceding breakout's ATR.
  assert.equal(fixture(side,4).atr, 1.01785714);
  assert.deepEqual(fixture(side,4,m=>m[200].close=101), empty);
  assert.deepEqual(fixture(side,4,m=>m[169].high=101), empty);
  assert.equal(fixture(side,4,m=>m[168].high=101).side, side);
}

function verifyBroker() {
  const reference = read('m1-momentum-mt5-2026-12-26/signals.json');
  assert.deepEqual(Object.keys(reference), ['broker']);
  const {bars,frames} = read('m1-evidence-2026-12-26/round19-broker.json');
  const {days,plans} = reference.broker;
  assert.equal(frames.length, 138600);
  assert.equal(days.length*600, frames.length);
  const totals = Array(7).fill(0);
  for (let n=0; n<frames.length; n++) {
    const [i,j,k,d] = frames[n];
    const time = bars.M1[i].time;
    assert.equal(time, days[Math.floor(n/600)] + n%600*60);
    const m = bars.M1.slice(i-201, i), h = bars.H1.slice(j-51, j);
    const four = bars.H4.slice(k-26, k), day = bars.D1.slice(d-1, d);
    assert.equal(m[200].time + 60, time);
    assert.equal(h[50].time + 3600, time - time%3600);
    assert.equal(four[25].time + 14400, time - time%14400);
    assert.ok(day[0].time + 86400 <= time);
    for (let mode=1; mode<=6; mode++) {
      const expected = plans[mode===2 || mode===5 ? 1 : mode][time] || empty;
      const out = {};
      momentum(m,h,four,day,out,mode);
      for (const key of fields) {
        if (!(Math.abs(out[key]-expected[key])<=1e-9)) {
          assert.fail(JSON.stringify({time,mode,key,expected,out}));
        }
      }
      if (out.side) totals[mode]++;
    }
  }
  for (const [mode,entries] of Object.entries(plans)) {
    assert.equal(totals[mode], Object.keys(entries).length);
  }
  console.log('MT5 broker', frames.length, 'decision minutes,', frames.length*6, 'comparisons, signals before regular priority and order checks', totals.slice(1));
}

verifyBroker();
