// Offline source checks only. Every terminal call below is a JavaScript mock.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');

// Translate only the declarations, casts and output arguments used in this file.
const impulse = process.argv.includes('--impulse');
const evidence = process.argv.includes('--evidence');
const activity = impulse || evidence || process.argv.includes('--activity');
const refined = activity || process.argv.includes('--refine');
const strategy = evidence ? 'GoldLogic_M1_Evidence' : impulse ? 'GoldLogic_M1_Impulse' :
  activity ? 'GoldLogic_M1_Activity' : refined ? 'GoldLogic_M1_Refine' :
  process.argv.includes('--confirm') ? 'GoldLogic_M1_Confirm' : 'GoldLogic_M1_Swing';
const folder = path.join(__dirname, '../../mt5', strategy);
const main = fs.readFileSync(path.join(folder, strategy + '.mq5'), 'utf8');
const controls = main.match(/^bool M1(?:CanAdd|Manage|WithinLimits)\(.*?\n\{[\s\S]*?^\}/gm);
assert.equal(controls?.length, 3, 'Expected the three EA control functions');
if (evidence) {
  controls.push(main.match(/^int OnInit\(\)\n\{[\s\S]*?^\}/m)[0]);
  controls.push(fs.readFileSync(path.join(folder, 'M1Group.mqh'), 'utf8'));
  const signal = fs.readFileSync(path.join(folder, 'M1Signal.mqh'), 'utf8');
  controls.push(signal.match(/^double M1MeanClose\(.*?\n\{[\s\S]*?^\}/m)[0]);
  controls.push(main.match(/^bool M1EntryPasses\(.*?\n\{[\s\S]*?^\}/m)[0]);
  controls.push(main.match(/^double M1Grid\(.*?\n\{[\s\S]*?^\}/m)[0]);
  // Run the exact management sequence. True means the tick reached the session
  // and signal checks, before a possible new entry or any historical data load.
  const gate = main.match(/^void OnTick\(\)\n\{\n([\s\S]*?)   MqlDateTime parts=/m)[1];
  controls.push('bool tickGate()\n{\n' + gate.replaceAll('return;', 'return false;') + 'return true;\n}');
}
if (impulse || evidence) {
  const prices = main.match(/^bool M1Prices\(.*?\n\{[\s\S]*?^\}/m)[0];
  // Capture the two output arguments when the original final test succeeds.
  controls.push(prices.replace(/return (side\*\(tp-entry\).*);/, 'return ($1) ? {sl,tp} : false;'));
}
const src = [fs.readFileSync(path.join(folder, 'M1Execution.mqh'), 'utf8'), ...controls].join('\n');
const code = src.replace(/^#.*$/gm, '').replace(/^struct.*$/m, '')
  .replace(/M1Bracket m1_brackets\[(2|4|10)\];/, 'const m1_brackets=Array.from({length:$1},()=>({ticket:0}));')
  .replace(/^(?:bool|int|double) (\w+)\((.*)\)/gm, (_, name, args) =>
    'function ' + name + '(' + args.replace(/(?:const )?\w+ &?/g, '').replaceAll('[]', '') + ')')
  .replace(/\((?:ulong|long|datetime|int)\)/g, '')
  .replace(/\b(\w+)\[(\d+)\]=\{\}/g, '$1=Array($2).fill(0)')
  // MQL5 integer division drops fractional minutes.
  .replace(/\b(minute|opened|now|stamp)\/60\b/g, 'Math.trunc($1/60)')
  .replace(/\b(?:int|uint|ulong|long|double|datetime|bool|M1Bracket|MqlTick|MqlTradeRequest|MqlTradeResult|MqlTradeCheckResult) (\w+)=/g, 'let $1=')
  .replace(/let req=\{\}/g, 'let req={position:0}')
  .replace(/SymbolInfoInteger\(_Symbol,(\w+),(\w+)\)/g, '(($2=SymbolInfoInteger(_Symbol,$1))!==undefined)')
  .replaceAll('start,stop,pnl)', 'start,stop,value=>pnl=value)');

const constants = Object.fromEntries(src.match(/\b[A-Z_]{3,}\b/g).map(k => [k, k]));
const tick = { bid: 100, ask: 100.20, time: 1204 };
const positions = new Map();
const pending = [];
let deals = [], history = [], canRead = true, selectedOrder;
let demo = false, tester = false, hedge = true, hedgeAllowed = true, fifo = false, equity = 10000, now = tick.time;
let balance = 10000, contract = 100, accountUnits = 1;
const minutes = refined ? 30 : 15;
if (refined) {
  if (!evidence) assert.match(main, /const int\s+InpMinutes=30;/);
  if (!impulse && !evidence) assert.match(main, /const double\s+InpTargetR=2\.0;/);
  assert.match(main, /input double\s+InpFeeUSDPerOz=0\.07;/);
}
let order = 0, selected, submitted = 0, retcode = 'TRADE_RETCODE_DONE', misfill = false;
let slip = 0, approve = true;
const requests = [];
const policyNames = ['Classic19', 'Independent', 'Covered', 'SwingOverlap', 'Selective', 'SingleHedge', 'LossHedge', 'StrongAdd'];
const broker = {
  ...constants, _Point: .01, _Digits: 2, _Symbol: 'XAU', InpRiskPercent: .1, InpMagic: 231004,
  // Run the original guard tests in Classic mode before comparing the new policies.
  ...Object.fromEntries(policyNames.map((name, id) => [name, id])), InpPolicy: 0, InpGroupR: 0,
  Fixed2R: 0, Trail2R: 1, Half2R: 2, HalfTrail2R: 3, Fixed3R: 4, HalfTrail3R: 5, InpExit: 0,
  InpCommissionPerLotRoundTurn: 7, InpFeeUSDPerOz: .07, InpDeviationPoints: 10, InpMinutes: minutes,
  InpMaxTickets: 2, InpEntryFilter: 0, InpMomentum: 0, InpAddR: 0, InpExecutionStudy: 0, g_halted: false, g_processed: 0,
  _Period: 'PERIOD_M1', PERIOD_M1: 'PERIOD_M1', InpModel: 0, Baseline19: 0, LocalRange15: 1, Study9: 2,
  EnumToString: String, SymbolInfoString: (_, k) => k === 'SYMBOL_CURRENCY_BASE' ? 'XAU' : 'USD',
  AccountInfoInteger: k => ({
    ACCOUNT_MARGIN_MODE: hedge ? 'ACCOUNT_MARGIN_MODE_RETAIL_HEDGING' : 'net',
    ACCOUNT_HEDGE_ALLOWED: hedgeAllowed,
    ACCOUNT_FIFO_CLOSE: fifo, ACCOUNT_TRADE_MODE: demo ? 'ACCOUNT_TRADE_MODE_DEMO' : 'real',
  })[k] ?? true,
  AccountInfoDouble: k => k === 'ACCOUNT_BALANCE' ? balance : equity,
  MQLInfoInteger: k => k === 'MQL_TESTER' ? tester : true,
  TerminalInfoInteger: () => true, PositionSelectByTicket: t => !!(selected = positions.get(t)),
  PositionGetString: k => selected[k], PositionGetInteger: k => selected[k], PositionGetDouble: k => selected[k],
  PositionsTotal: () => positions.size, PositionGetTicket: i => {
    const key = [...positions.keys()][i];
    selected = positions.get(key);
    return key;
  },
  OrdersTotal: () => pending.length, OrderGetTicket: i => { selectedOrder = pending[i]; return i + 1; },
  OrderGetString: k => selectedOrder[k], OrderGetInteger: k => selectedOrder[k],
  HistorySelect: (from, to) => {
    history = deals.filter(d => from <= d.DEAL_TIME && d.DEAL_TIME <= to);
    return canRead;
  },
  HistoryDealsTotal: () => history.length, HistoryDealGetTicket: i => i + 1,
  HistoryDealGetInteger: (id, k) => history[id - 1][k], HistoryDealGetString: (id, k) => history[id - 1][k],
  HistoryDealGetDouble: (id, k) => history[id - 1][k],
  SymbolInfoDouble: (_, k) => ({
    SYMBOL_VOLUME_MIN: .01, SYMBOL_VOLUME_STEP: .01, SYMBOL_VOLUME_MAX: 100, SYMBOL_TRADE_TICK_SIZE: .01,
  })[k],
  SymbolInfoInteger: (_, k) => ({
    SYMBOL_CHART_MODE: 'SYMBOL_CHART_MODE_BID', SYMBOL_SUBSCRIPTION_DELAY: false,
    SYMBOL_TRADE_EXEMODE: 'SYMBOL_TRADE_EXECUTION_INSTANT', SYMBOL_FILLING_MODE: 1, SYMBOL_TRADE_STOPS_LEVEL: 20,
    SYMBOL_TRADE_FREEZE_LEVEL: 0,
  })[k],
  SymbolInfoTick: (_, dst) => Object.assign(dst, tick), TimeCurrent: () => now, TimeTradeServer: () => now,
  MathIsValidNumber: Number.isFinite, MathMin: Math.min, MathAbs: Math.abs, MathFloor: Math.floor,
  ArraySize: array => array.length, MathRound: Math.round, NormalizeDouble: (v, d) => +v.toFixed(d),
  Print: () => {}, PrintFormat: () => {},
  OrderCalcProfit: (type, symbol, volume, start, stop, out) => {
    out((stop - start) * volume * contract * accountUnits * (type === 'ORDER_TYPE_BUY' ? 1 : -1));
    return true;
  },
  OrderCheck: (_, check) => approve && Object.assign(check, { retcode: 0 }),
  OrderSend: (req, result) => {
    submitted++;
    requests.push({ ...req });
    if (retcode !== 'TRADE_RETCODE_DONE') return Object.assign(result, { order, retcode });
    if (req.position) {
      const pos = positions.get(req.position);
      if (req.action === 'TRADE_ACTION_SLTP') {
        pos.POSITION_SL = req.sl;
        pos.POSITION_TP = req.tp;
      } else if (req.volume < pos.POSITION_VOLUME - 1e-9) {
        pos.POSITION_VOLUME = +(pos.POSITION_VOLUME - req.volume).toFixed(8);
      } else positions.delete(req.position);
    } else positions.set(++order, {
      POSITION_IDENTIFIER: order, POSITION_MAGIC: req.magic, POSITION_SYMBOL: req.symbol, POSITION_TIME: tick.time,
      POSITION_TYPE: req.type === 'ORDER_TYPE_BUY' ? 'POSITION_TYPE_BUY' : 'POSITION_TYPE_SELL',
      POSITION_VOLUME: req.volume, POSITION_PRICE_OPEN: req.price + (req.type === 'ORDER_TYPE_BUY' ? slip : -slip),
      POSITION_SL: misfill ? 0 : req.sl, POSITION_TP: req.tp,
    });
    return Object.assign(result, { order, retcode });
  },
};
vm.runInNewContext(code, broker, { timeout: 1000, contextCodeGeneration: { strings: false, wasm: false } });
const { M1Allowed, M1Open, M1Close, M1Protected, M1CanAdd, M1Manage, M1WithinLimits } = broker;
const buy = () => M1Open(1, tick, 97, 106);
let checks = 0;
function check(value, expected) {
  assert.equal(value, expected);
  checks++;
}

check(M1Allowed(), false);
check(buy(), false);
check(submitted, 0);
tester = true; check(M1Allowed(), true);
tester = false; demo = true; check(M1Allowed(), !activity);
if (activity) {
  check(buy(), false);
  check(submitted, 0);
  tester = true;
}
hedge = false; check(M1Allowed(), false);
hedge = true; fifo = true; check(M1Allowed(), false);
fifo = false; equity = 100; check(buy(), false);
equity = 10000;
check(M1Open(1, tick, 97.001, 106), false);
check(M1Open(1, tick, 99.90, 106), false);
check(M1Open(1, { ...tick, ask: 100.25 }, 97, 106), false);
check(M1Open(1, { ...tick, time: 1199 }, 97, 106), false); // Five seconds old, previous minute.
tick.time = 1200; now = 1206; check(buy(), false); // Older than five seconds.
tick.time = 1209; now = 1210; check(buy(), false); // Preflight crossed the exclusive cutoff.
check(submitted, 0);
now = 1209; check(buy(), true);
check(positions.get(1).POSITION_VOLUME, .02);
check(M1Protected(1), true);
check(M1Open(1, tick, 96, 110), true);
check(buy(), false);
positions.get(2).POSITION_TP = 112;
check(M1Protected(2), false);
check(M1Protected(1), true);
now = 1215; check(M1Close(1), true); // Time window applies to entries only.
check(M1Close(1), false);
check(positions.size, 1);
positions.get(2).POSITION_MAGIC = 0;
check(M1Close(2), false);
positions.get(2).POSITION_MAGIC = broker.InpMagic;
check(M1Close(2), true);
tick.time = now = 1260;
check(M1Open(-1, tick, 104, 94), true);
check(M1Protected(3), true);
tester = false; demo = false; check(M1Close(3), false);
demo = true;
if (activity) {
  check(M1Close(3), false);
  tester = true;
}
check(M1Close(3), true);
misfill = true; check(buy(), false);
check(positions.size, 0);
check(broker.g_halted, true);
broker.g_halted = false; misfill = false; retcode = 'TRADE_RETCODE_TIMEOUT';
check(buy(), false);
check(broker.g_halted, true);

// The opt-in also applies to management of existing demo positions.
if (activity) {
  assert.doesNotMatch(main, /InpAllowDemoOrders/);
  if (!evidence) assert.match(main, /const double\s+InpRiskPercent=0\.10;/);
  if (impulse) {
    assert.match(main, /return M1Impulse\(m,h,four,day,plan,\(int\)InpModel\);/);
    assert.match(main, /input ImpulseModel InpModel=Baseline19;/);
    assert.match(main, /input ImpulseExit InpExit=Fixed2R;/);
    assert.match(main, /const ulong\s+InpMagic=2612173;/);
    assert.match(main, /AccountInfoInteger\(ACCOUNT_LEVERAGE\)!=500/);
    for (const name of ['Fixed2R', 'Trail2R', 'Half2R', 'HalfTrail2R', 'Fixed3R', 'HalfTrail3R']) {
      assert.ok(main.includes(name + '=' + broker[name]));
    }
  } else if (evidence) {
    assert.match(main, /#property version "1\.10"/);
    assert.match(main, /input int\s+InpExecutionStudy=0;/);
    assert.match(main, /width=m\[200\].high-m\[200\].low;/);
    assert.match(main, /M1Prices\(plan,close,tick,sl,tp,width\)/);
    assert.match(main, /if\(InpExecutionStudy==9 && parts.hour<14\) return;/);
    assert.match(main, /#include "M1Group\.mqh"/);
    assert.match(main, /#include "M1Momentum\.mqh"/);
    assert.match(main, /if\(!M1Evidence\(m,h,four,day,plan,\(int\)InpModel\)\) return false;[\s\S]*?if\(InpMomentum==1 \|\| \(InpMomentum>1 && plan\.side==0\)\)\s*M1Momentum\(m,h,four,day,plan,InpMomentum\);/);
    assert.match(main, /if\(plan\.side==0 && InpPolicy>=SwingOverlap && PositionsTotal\(\)>0\)\s*M1OppositeSwing\(m,h,day,plan\);/);
    assert.match(main, /M1OppositeSwing\(m,h,day,plan\);[\s\S]*?if\(plan\.side!=0 && !M1EntryPasses\(m,plan\)\) ZeroMemory\(plan\);/);
    assert.match(main, /!M1CanAdd\(plan\.side,tick,plan\.period<0,plan\.period==1\)\) return;/);
    assert.match(main, /bool available=M1Manage\(minute\);\s*if\(!M1Group\(minute,tick\) \|\| !available \|\| g_halted \|\| minute<=g_processed\) return;/);
    assert.match(main, /g_processed=minute;\s*if\(plan\.side==0\) return;\s*if\(!M1WithinLimits\(tick\.time\)\) return;/);
    assert.match(main, /input EvidenceModel InpModel=Baseline19;/);
    assert.match(main, /Baseline19=0,/);
    assert.match(main, /input EntryPolicy InpPolicy=SwingOverlap;/);
    assert.match(main, /InpPolicy<Classic19 \|\| InpPolicy>StrongAdd/);
    assert.match(main, /input double\s+InpGroupR=0\.0;/);
    assert.match(main, /InpGroupR!=0\.0 && InpGroupR!=0\.25 && InpGroupR!=0\.50 && InpGroupR!=1\.0/);
    for (const name of policyNames) {
      assert.ok(main.includes(name + '=' + broker[name]));
    }
    assert.match(main, /input double\s+InpTargetR=3\.0;/);
    assert.match(main, /input int\s+InpMomentum=0;/);
    assert.match(main, /input double\s+InpAddR=0\.0;/);
    assert.match(main, /input int\s+InpMinutes=30;/);
    assert.match(main, /input int\s+InpEntryFilter=0;/);
    assert.match(main, /InpEntryFilter<0 \|\| InpEntryFilter>31/);
    assert.match(main, /input int\s+InpMaxTickets=10;/);
    assert.match(main, /InpMaxTickets<1 \|\| InpMaxTickets>10/);
    // JS arrays grow on assignment, while the EA needs fixed storage for all ten.
    assert.match(src, /M1Bracket m1_brackets\[10\];/);
    assert.match(src, /ulong g_groupClosing\[10\]=\{\};/);
    assert.match(src, /ulong tickets\[10\]=\{\};/);
    assert.match(main, /long ids\[10\]=\{\};/);
    assert.match(main, /double openingCosts\[10\]=\{\},volumes\[10\]=\{\};/);
    assert.match(main, /input double\s+InpRiskPercent=0\.50;/);
    assert.match(main, /!MathIsValidNumber\(InpRiskPercent\) \|\| InpRiskPercent<=0 \|\| InpRiskPercent>2\.00/);
    const trials = [
      [1, 30, 3], [2, 30, 3], [4, 30, 3], [8, 30, 3], [16, 30, 3],
      [0, 60, 3], [0, 60, 4], [8, 60, 4], [16, 60, 4], [10, 60, 4],
    ];
    const momentumCases = [
      [1, 0, 60, 4], [2, 0, 60, 4], [3, 0, 60, 4], [4, 0, 60, 4], [0, 0, 90, 5],
      [5, .5, 60, 4], [5, 1, 60, 4], [6, .5, 60, 4], [3, .5, 60, 4], [3, .5, 90, 5],
    ];
    const presets = [
      ['Round19.set', '2.00', 2], ['Round19-0.10pct.set', '0.10', 2], ['Round19-3R-2pct.set', '2.00', 3],
      ['Round19-2R-0.50pct-4.set', '0.50', 2, 4], ['Round19-3R-0.50pct-4.set', '0.50', 3, 4],
      ['Round19-Classic.set', '0.50', 3, 4, broker.Classic19],
      ['Round19-Independent.set', '0.50', 3, 4, broker.Independent],
      ['Round19-Covered.set', '0.50', 3, 4, broker.Covered],
      ['Round19-SwingOverlap.set', '0.50', 3, 4, broker.SwingOverlap],
      ['Round19-Classic-10.set', '0.50', 3, 10, broker.Classic19],
      ['Round19-Independent-10.set', '0.50', 3, 10, broker.Independent],
      ['Round19-Covered-10.set', '0.50', 3, 10, broker.Covered],
      ['Round19-SwingOverlap-10.set', '0.50', 3, 10, broker.SwingOverlap],
      ['Round19-Selective-10.set', '0.50', 3, 10, broker.Selective],
      ['Round19-Selective-Group-10.set', '0.50', 3, 10, broker.Selective, '0.25'],
      ['Round19-Covered-Group-10.set', '0.50', 3, 10, broker.Covered, '0.25'],
      ['Round19-SwingOverlap-Group-10.set', '0.50', 3, 10, broker.SwingOverlap, '0.25'],
      ['Round19-SingleHedge-10.set', '0.50', 3, 10, broker.SingleHedge],
      ['Round19-LossHedge-10.set', '0.50', 3, 10, broker.LossHedge],
      ['Round19-LossHedge-Group-10.set', '0.50', 3, 10, broker.LossHedge, '0.25'],
      ['Round19-Selective-Group50-10.set', '0.50', 3, 10, broker.Selective, '0.50'],
      ['Round19-Selective-Group100-10.set', '0.50', 3, 10, broker.Selective, '1.0'],
      ['Round19-StrongAdd-Group-10.set', '0.50', 3, 10, broker.StrongAdd, '0.25'],
      ...trials.map(([mask, duration, target], i) => [
        'Round19-Trial' + String(i + 1).padStart(2, '0') + '.set', '0.50', target, 10, broker.Covered, '0.0', mask, duration,
      ]),
      ['Round19-WinnersOnly.set', '0.50', 4, 10, broker.Covered, '0.0', 0, 60, 0, .5],
      ...momentumCases.map(([mode, add, duration, target], i) => [
        'Round19-Momentum' + String(i + 1).padStart(2, '0') + '.set', '0.50', target, 10, broker.Covered, '0.0', 0, duration, mode, add,
      ]),
    ];
    for (const [file, risk, cap, slots = 2, policy = broker.Classic19, group = '0.0', filter = 0, hold = 30, mode = 0, add = 0] of presets) {
      const preset = fs.readFileSync(path.join(folder, file), 'utf8');
      assert.deepEqual(preset.trim().split(/\r?\n/), [
        'InpModel=0', 'InpPolicy=' + policy, 'InpTargetR=' + cap.toFixed(1),
        'InpMaxTickets=' + slots, 'InpRiskPercent=' + risk,
        'InpFeeUSDPerOz=0.07', 'InpDeviationPoints=10', 'InpGroupR=' + group,
        'InpEntryFilter=' + filter, 'InpMinutes=' + hold,
        'InpMomentum=' + mode, 'InpAddR=' + add.toFixed(1),
      ]);
      for (const line of preset.trim().split(/\r?\n/)) {
        const [field, value] = line.split('=');
        broker[field] = Number(value);
      }
      check(broker.OnInit(), 'INIT_SUCCEEDED');
      for (const side of [-1, 1]) {
        const entry = side === 1 ? 100.20 : 100;
        const distance = filter & 8 ? 4.20 : 3.20;
        const plan = {side, atr: 2, stop: entry - side * distance, obstacle: 0};
        const quote = {bid: 100, ask: 100.20};
        const prices = broker.M1Prices(plan, 100, quote);
        check(prices.sl, +plan.stop.toFixed(2));
        check(prices.tp, +(entry + side * distance * cap).toFixed(2));
        plan.obstacle = entry + side * 5;
        const shortened = broker.M1Prices(plan, 100, quote);
        if (filter & 16) check(shortened, false);
        else check(shortened.tp, +(entry + side * 4.90).toFixed(2));
      }
    }
    for (const study of [6, 9, 21]) {
      const base = fs.readFileSync(path.join(folder, 'Round19-Momentum09.set'), 'utf8').trim();
      const file = study === 21 ? 'Round19-L21.set' : 'Round19-E0' + study + '.set';
      const preset = fs.readFileSync(path.join(folder, file), 'utf8').trim();
      const expected = study === 21 ? base.replace('InpAddR=0.5', 'InpAddR=0.25') : base;
      assert.deepEqual(preset.split(/\r?\n/), [...expected.split(/\r?\n/), 'InpExecutionStudy=' + study]);
      for (const line of preset.split(/\r?\n/)) {
        const [field, value] = line.split('=');
        broker[field] = Number(value);
      }
      check(broker.OnInit(), 'INIT_SUCCEEDED');
      for (const side of [-1, 1]) {
        const entry = side === 1 ? 100.20 : 100;
        const plan = {side, atr: 2, stop: entry - side * 3.20, obstacle: 0};
        for (const width of [2.99, 3, 3.01]) {
          const active = study !== 9 && width >= 3;
          const dist = active ? 3.50 : 3.20;
          const bracket = broker.M1Prices(plan, 100, {bid:100, ask:100.20}, 0, 0, width);
          check(bracket.sl, +(entry-side*dist).toFixed(2));
          check(bracket.tp, +(entry+side*dist*(active ? 3 : 4)).toFixed(2));
        }
      }
      broker.InpAddR = study === 21 ? .5 : .25;
      check(broker.OnInit(), 'INIT_PARAMETERS_INCORRECT');
      broker.InpAddR = study === 21 ? .25 : .5;
      broker.InpRiskPercent = 2;
      check(broker.OnInit(), 'INIT_PARAMETERS_INCORRECT');
    }
    Object.assign(broker, {InpTargetR:3, InpMinutes:30, InpEntryFilter:0, InpGroupR:0, InpRiskPercent:.1,
      InpExecutionStudy:0,
      InpMaxTickets:2, InpPolicy:broker.Covered, InpMomentum:0, InpAddR:0});
    for (const [field, badValues] of Object.entries({
      InpMomentum:[-1, 7], InpAddR:[-.5, .25, .75, 1.5, NaN, Infinity], InpExecutionStudy:[-1, 1, 6, 9, 10],
      InpMinutes:[0, 15, 45, 75, 91], InpTargetR:[0, 1, 2.5, 4.5, 6],
    })) {
      const saved = broker[field];
      for (const bad of badValues) {
        broker[field] = bad;
        check(broker.OnInit(), 'INIT_PARAMETERS_INCORRECT');
      }
      broker[field] = saved;
    }
    for (const [field, value] of [['InpMomentum', 2], ['InpAddR', .5], ['InpMinutes', 90], ['InpTargetR', 5]]) {
      const saved = broker[field];
      broker[field] = value;
      for (const model of [broker.Baseline19, broker.LocalRange15, broker.Study9]) {
        broker.InpModel = model;
        for (const name of policyNames) {
          broker.InpPolicy = broker[name];
          check(broker.OnInit(), name === 'Covered' && model === broker.Baseline19 ? 'INIT_SUCCEEDED' : 'INIT_PARAMETERS_INCORRECT');
        }
      }
      broker[field] = saved;
    }
    broker.InpModel = broker.Baseline19;
    broker.InpPolicy = broker.Classic19;
  } else assert.match(main, /return M1Activity\(m,h,four,day,plan,\(int\)InpModel\);/);
} else assert.match(main, /input bool\s+InpAllowDemoOrders=false;/);
for (const name of ['OnInit', 'OnTick']) {
  const body = main.split(name + '()')[1].trim();
  if (activity) assert.match(body, /^\{\s*if\(!M1Allowed\(\)\)/);
  else assert.match(body, /^\{\s*if\(!M1Allowed\(\) \|\| \(!M1Testing\(\) && !InpAllowDemoOrders\)\)/);
}
const noon = 86400 + 12 * 3600;
if (evidence) {
  function barsAt(offset) {
    return Array.from({length: 201}, (_, i) => ({
      time: noon + (i + offset - 201) * 60, open: 100, high: 102, low: 98, close: 100,
    }));
  }
  for (const side of [-1, 1]) {
    const plan = {side, atr: 2};
    broker.InpEntryFilter = 1;
    const bars = barsAt(0);
    // Exact half ATR and outer-quarter close are both inclusive.
    bars[200].close = 100 + side;
    check(broker.M1EntryPasses(bars, plan), true);
    bars[200].open += side * .01;
    check(broker.M1EntryPasses(bars, plan), false);
    bars[200].open = 100 - side;
    bars[200].close -= side * .01;
    check(broker.M1EntryPasses(bars, plan), false);
    bars[200].close = 100 + side;
    bars[200].open = 100 + side * 2;
    check(broker.M1EntryPasses(bars, plan), false);

    // Test all alignments of the M1 decision within an M5 bucket. Only
    // the prior completed M5 body counts, even when the current one reverses.
    broker.InpEntryFilter = 2;
    for (let offset = 0; offset < 5; ++offset) {
      const m = barsAt(offset);
      const last = 200 - offset;
      m[last - 4].open = 100 - side;
      for (let i = last + 1; i <= 200; ++i) m[i].close = 100 - side * 2;
      check(broker.M1EntryPasses(m, plan), true);
      m[last].close = m[last - 4].open;
      check(broker.M1EntryPasses(m, plan), false);
      m[last].close -= side;
      for (let i = last + 1; i <= 200; ++i) m[i].close = 100 + side * 2;
      check(broker.M1EntryPasses(m, plan), false);
      m[last].close = 100;
      m[last - 4].time -= 60;
      check(broker.M1EntryPasses(m, plan), false);
    }
    // The close 51 candles back is excluded, the latest one is included.
    const m = barsAt(0);
    broker.InpEntryFilter = 4;
    m[150].close = 100 + side * 2;
    check(broker.M1EntryPasses(m, plan), false);
    m[200].close = 100 + side;
    check(broker.M1EntryPasses(m, plan), true);
    m[200].close = 100 - side;
    check(broker.M1EntryPasses(m, plan), false);
    m[200].close = 100 + side;

    // $3.73 to the quoted stop plus $0.27 for slippage and fees. A
    // $0.21 spread makes the all-in cost exactly 12% of the $4 risk.
    // At a $0.10 obstacle buffer the post-cost upside is exactly $8.
    function prices(spread, room) {
      const entry = side === 1 ? 100 + spread : 100;
      return broker.M1Prices({...plan, stop: entry - side * 3.73, obstacle: entry + side * room},
        100, {bid: 100, ask: 100 + spread});
    }
    for (let mask = 0; mask <= 31; mask++) {
      broker.InpEntryFilter = mask;
      check(broker.M1EntryPasses(m, plan), true);
      m[196].open = 100 + 2 * side;
      check(broker.M1EntryPasses(m, plan), !(mask & 2));
      m[196].open = 100;
      m[200].open = 100 + .01 * side;
      check(broker.M1EntryPasses(m, plan), !(mask & 1));
      m[200].open = 100;
      m[175].close = 100 + 2 * side;
      check(broker.M1EntryPasses(m, plan), !(mask & 4));
      m[175].close = 100;
      check(!!prices(.21, 8.37), true);
      check(!!prices(.22, 8.37), !(mask & 8));
      check(!!prices(.21, 8.369), !(mask & 16));
      check(!!prices(.22, 8.36), !(mask & 24));
    }
    broker.InpEntryFilter = 24;
    broker.InpFeeUSDPerOz = .08;
    check(prices(.21, 8.37), false);
    broker.InpFeeUSDPerOz = .07;
    broker.InpDeviationPoints = 11;
    check(prices(.21, 8.37), false);
    broker.InpDeviationPoints = 10;
  }
  broker.InpEntryFilter = 0;
}
const leg = (side, changes = {}) => ({
  POSITION_IDENTIFIER: 101, POSITION_MAGIC: broker.InpMagic, POSITION_SYMBOL: broker._Symbol,
  POSITION_TYPE: side === 1 ? 'POSITION_TYPE_BUY' : 'POSITION_TYPE_SELL', POSITION_VOLUME: .01,
  POSITION_TIME: noon + 9, POSITION_PRICE_OPEN: 100, POSITION_SL: 100 - side * 4, POSITION_TP: 100 + side * 8,
  ...changes,
});
function seedLeg(side, changes = {}) {
  positions.set(101, leg(side, changes));
  if (impulse) {
    // Impulse requires its own record of each original fill and expected protection.
    vm.runInContext('m1_brackets', broker)[0] = {
      ticket: 101, side, entry: 100, initial: .01, volume: .01, risk: 4,
      sl: 100 - side * 4, tp: 100 + side * 8, managed: 0, attempted: false, closing: false,
    };
  }
}
broker.g_halted = misfill = false;
retcode = 'TRADE_RETCODE_DONE';
check(M1CanAdd(1, tick), true);
pending.push({ ORDER_SYMBOL: 'XAU', ORDER_POSITION_ID: 0 });
check(M1CanAdd(1, tick), false);
pending.pop();
seedLeg(1);
check(M1CanAdd(1, { bid: 100.99, ask: 101.20 }), false);
check(M1CanAdd(1, { bid: 101, ask: 101.20 }), true);
check(M1CanAdd(-1, { bid: 98, ask: 98.20 }), false);
seedLeg(-1);
check(M1CanAdd(-1, { bid: 98.81, ask: 99.01 }), false);
check(M1CanAdd(-1, { bid: 98.80, ask: 99 }), true);
positions.set(102, leg(-1, { POSITION_IDENTIFIER: 102 }));
check(M1CanAdd(-1, { bid: 98.80, ask: 99 }), false);
positions.set(102, leg(1, { POSITION_IDENTIFIER: 102, POSITION_MAGIC: 0 }));
check(M1CanAdd(-1, { bid: 98.80, ask: 99 }), false);
check(M1Manage(noon + (minutes - 1) * 60), true);
pending.push({ ORDER_SYMBOL: 'XAU', ORDER_POSITION_ID: 101 });
check(M1Manage(noon + minutes * 60), false);
check(positions.has(101), true);
pending.pop();
check(M1Manage(noon + minutes * 60), false);
check(positions.has(101), false);
check(positions.has(102), true);
positions.delete(102);
seedLeg(1, { POSITION_SL: 0 });
check(M1CanAdd(1, { bid: 101, ask: 101.2 }), false);
check(M1Manage(noon + 60), false);
check(broker.g_halted, true);
check(positions.has(101), false);
const cutoff = 86400 + 19 * 3600 + 1800;
seedLeg(1, { POSITION_TIME: cutoff - 60 });
positions.set(102, leg(1, { POSITION_IDENTIFIER: 102, POSITION_SYMBOL: 'EUR' }));
check(M1Manage(cutoff - 60), true);
check(M1Manage(cutoff), false);
check(positions.has(101), false);
check(positions.has(102), true);
positions.clear();

if (evidence) {
  for (const duration of [60, 90]) {
    broker.InpMinutes = duration;
    for (const side of [-1, 1]) {
      seedLeg(side);
      check(M1Manage(noon + 30 * 60), true);
      check(M1Manage(noon + (duration - 1) * 60), true);
      check(M1Manage(noon + duration * 60), false);
      check(positions.size, 0);
      seedLeg(side, { POSITION_TIME: cutoff - 31 * 60 });
      check(M1Manage(cutoff - 60), true);
      check(M1Manage(cutoff), false);
      check(positions.size, 0);
    }
  }
  broker.InpMinutes = minutes;
}

// Use completed trades where possible so the daily limits are independent of concurrency.
const deal = (id, time, opening, changes = {}) => ({
  DEAL_SYMBOL: broker._Symbol, DEAL_MAGIC: broker.InpMagic, DEAL_POSITION_ID: id, DEAL_TIME: time,
  DEAL_TYPE: opening ? 'DEAL_TYPE_BUY' : 'DEAL_TYPE_SELL', DEAL_ENTRY: opening ? 'DEAL_ENTRY_IN' : 'DEAL_ENTRY_OUT',
  DEAL_COMMISSION: -.05, DEAL_FEE: -.01, DEAL_PROFIT: 0, DEAL_SWAP: 0, DEAL_VOLUME: .01, ...changes,
});
function ledger(count, losses) {
  return Array.from({ length: count }, (_, i) => {
    const start = noon - (count - i) * 300;
    // A small gross gain becomes a net loss only after both sets of costs.
    return [deal(i + 1, start, true), deal(i + 1, start + 60, false, { DEAL_PROFIT: i < losses ? .1 : .5 })];
  }).flat();
}
canRead = false; check(M1WithinLimits(noon), false);
canRead = true; check(M1WithinLimits(noon), true);
positions.set(1, leg(1, { POSITION_IDENTIFIER: 1, POSITION_TIME: noon - 180 + 9 }));
check(M1WithinLimits(noon), false); // Missing opening deal.
deals = [deal(1, noon - 120, true)]; check(M1WithinLimits(noon), false);
deals = [deal(1, noon - 180 + 9, true)]; check(M1WithinLimits(noon), true);
positions.get(1).POSITION_VOLUME = .02; check(M1WithinLimits(noon), false);
positions.clear(); check(M1WithinLimits(noon), false); // Missing closing deal.
deals.push(deal(1, noon, false)); check(M1WithinLimits(noon), false);
deals = ledger(7, 2); check(M1WithinLimits(noon), true);
deals = ledger(8, 0); check(M1WithinLimits(noon), false);
deals = ledger(3, 3); check(M1WithinLimits(noon), false);
deals.at(-1).DEAL_MAGIC = 0; check(M1WithinLimits(noon), false); // Manual third loss.
check(M1WithinLimits(noon + 86400), true);
deals = ledger(1, 0); deals.at(-1).DEAL_VOLUME = .005; check(M1WithinLimits(noon), false);
deals = [deal(1, noon - 60, true, { DEAL_MAGIC: 0 })]; check(M1WithinLimits(noon), true);
deals = [deal(1, noon - 120, false)]; check(M1WithinLimits(noon), false);
deals = [deal(1, noon - 360, true), deal(1, noon - 330, true)]; check(M1WithinLimits(noon), false);
if (refined) {
  // $1 at risk on a 1 oz contract with a $3.20 stop plus two fills and a fee.
  contract = 1;
  for (const units of [1, 100]) {
    accountUnits = units;
    for (const side of [-1, 1]) {
      const req = {type: side === 1 ? 'ORDER_TYPE_BUY' : 'ORDER_TYPE_SELL', price: 4000, sl: 4000 - side * 3.2};
      for (const [b, e] of [[1000, 1500], [1500, 1000]]) {
        balance = b * units;
        equity = e * units;
        check(broker.M1ExecVolume(req, side), true);
        check(req.volume, .28);
        if (evidence) {
          broker.InpRiskPercent = 2;
          check(broker.M1ExecVolume(req, side), true);
          check(req.volume, 5.76); // $20 budget, $3.47/oz, 0.01-lot steps.
          for (const invalid of [2.01, 0, -1, NaN, Infinity]) {
            broker.InpRiskPercent = invalid;
            check(broker.M1ExecVolume(req, side), false);
          }
          broker.InpRiskPercent = .1;
        }
      }
      equity = 34 * units;
      check(broker.M1ExecVolume(req, side), false);
      equity = 35 * units;
      check(broker.M1ExecVolume(req, side), true);
      check(req.volume, .01);
    }
  }
}
if (impulse) {
  // Two losses so far. Neither an open remainder nor a second closing deal
  // counts as a separate loss. Reconcile the actual remaining lot count.
  deals = ledger(2, 2);
  deals.push(deal(3, noon - 240, true, { DEAL_VOLUME: .03 }),
    deal(3, noon - 120, false, { DEAL_PROFIT: -.50 }));
  positions.set(3, leg(1, { POSITION_IDENTIFIER: 3, POSITION_VOLUME: .02 }));
  check(M1WithinLimits(noon), true);
  positions.get(3).POSITION_VOLUME = .01;
  check(M1WithinLimits(noon), false);
  positions.clear();
  check(M1WithinLimits(noon), false);
  deals.push(deal(3, noon - 60, false, { DEAL_PROFIT: .60, DEAL_VOLUME: .02 }));
  check(M1WithinLimits(noon), false); // +0.10 gross less 3 x 0.06.
  deals.at(-1).DEAL_PROFIT = .80;
  check(M1WithinLimits(noon), true);
  deals.at(-1).DEAL_TIME = noon;
  check(M1WithinLimits(noon), false);
  deals.at(-1).DEAL_TIME = noon - 60;
  deals.at(-1).DEAL_VOLUME = .03;
  check(M1WithinLimits(noon), false);

  let start = noon;
  function quote(offset, bid, ask) {
    tick.time = now = start + offset * 60;
    tick.bid = bid;
    tick.ask = ask;
  }
  function begin(mode, initial = 1000) {
    start += 86400;
    broker.InpExit = mode;
    broker.g_halted = false;
    accountUnits = contract = 1;
    balance = equity = initial;
    quote(0, 100, 100.20);
  }
  for (let mode = 0; mode <= 5; mode++) {
    for (const side of [1, -1]) {
      begin(mode);
      const half = [2, 3, 5].includes(mode), trail = [1, 3, 5].includes(mode);
      const entry = side === 1 ? 100.20 : 100;
      const plan = { side, atr: 2, stop: entry - side * 3.20, obstacle: 0 };
      const { sl, tp } = broker.M1Prices(plan, 100, tick);
      check(sl, +plan.stop.toFixed(2));
      check(tp, +(entry + side * 3.20 * (mode >= 4 ? 3 : 2)).toFixed(2));
      const near = { ...plan, obstacle: entry + side * 5 };
      check(broker.M1Prices(near, 100, tick).tp, +(entry + side * 4.90).toFixed(2));
      check(M1Open(side, tick, sl, tp), true);
      const pos = positions.get(order);
      check(pos.POSITION_VOLUME, .28);
      check(M1Protected(order), true);
      const move = (offset, distance) => {
        const mark = entry + side * distance;
        quote(offset, side === 1 ? mark : mark - .20, side === 1 ? mark + .20 : mark);
      };
      move(0, 4);
      M1Manage(now);
      check(pos.POSITION_VOLUME, .28);
      check(pos.POSITION_SL, sl);
      move(1, 3.19);
      M1Manage(now);
      move(1, 4); // Same minute. Ignore an intraminute threshold crossing.
      M1Manage(now);
      check(pos.POSITION_VOLUME, .28);
      check(pos.POSITION_SL, sl);
      move(2, 3.20);
      const prior = submitted;
      check(M1Manage(now), !half);
      check(submitted - prior, Number(half) + Number(trail));
      if (half) check(requests[prior].action, 'TRADE_ACTION_DEAL');
      if (trail) check(requests.at(-1).action, 'TRADE_ACTION_SLTP');
      check(pos.POSITION_VOLUME, half ? .14 : .28);
      check(pos.POSITION_SL, trail ? entry : sl);
      check(pos.POSITION_TP, tp);
      check(M1Protected(order), true);
      check(M1CanAdd(side, tick), !half);
      move(2, 3.99);
      M1Manage(now);
      check(pos.POSITION_SL, trail ? entry : sl);
      move(3, 3.789); // Outward rounding on a sub-tick mark.
      M1Manage(now);
      const ratchet = trail ? +(entry + side * .58).toFixed(2) : sl;
      check(pos.POSITION_SL, ratchet);
      check(pos.POSITION_TP, tp);
      check(pos.POSITION_VOLUME, half ? .14 : .28);
      move(4, 3.20);
      M1Manage(now);
      check(pos.POSITION_SL, ratchet); // Never loosen on a retrace.
      move(5, .79);
      check(M1CanAdd(side, tick), false);
      move(5, .80);
      check(M1CanAdd(side, tick), true); // Original 3.20 risk still governs.
      move(30, 5);
      const beforeExpiry = submitted;
      M1Manage(now);
      check(submitted - beforeExpiry, 1);
      check(positions.size, 0);
    }
  }

  // The quoted 100.20 entry fills 0.10 higher. Its true 1R level is 103.60.
  begin(3, 1020);
  slip = .10;
  check(buy(), true);
  slip = 0;
  const odd = positions.get(order);
  check(odd.POSITION_VOLUME, .29);
  quote(1, 103.50, 103.70);
  M1Manage(now);
  check(odd.POSITION_VOLUME, .29);
  check(odd.POSITION_SL, 97);
  quote(2, 103.60, 103.80);
  M1Manage(now);
  check(odd.POSITION_VOLUME, .15);
  check(odd.POSITION_SL, 100.30);
  quote(3, 105.90, 106.10);
  M1Manage(now);
  check(odd.POSITION_SL, 100.30); // TP is inside the broker stops level.
  check(M1Close(order), true);

  begin(3, 35);
  check(buy(), true);
  quote(1, 103.40, 103.60);
  check(M1Manage(now), true);
  check(positions.get(order).POSITION_VOLUME, .01); // Too small to split.
  check(positions.get(order).POSITION_SL, 100.20);
  check(M1Close(order), true);

  begin(3);
  approve = false;
  const beforeReject = submitted;
  check(buy(), false);
  check(submitted, beforeReject);
  approve = true;
  check(buy(), true);
  retcode = 'TRADE_RETCODE_TIMEOUT';
  quote(1, 103.40, 103.60);
  check(M1Manage(now), false);
  check(broker.g_halted, true);
  check(positions.get(order).POSITION_SL, 97);
  const afterTimeout = submitted;
  quote(2, 104, 104.20);
  M1Manage(now);
  check(submitted, afterTimeout); // Uncertain half close is never repeated.
  quote(30, 104, 104.20);
  M1Manage(now);
  check(submitted, afterTimeout + 1);
  M1Manage(now);
  check(submitted, afterTimeout + 1); // No duplicate full close after timeout.
}
if (evidence) {
  positions.clear();
  broker.g_halted = false;
  broker.InpMaxTickets = 4;
  broker.InpRiskPercent = .5;
  balance = equity = 1000;
  accountUnits = contract = 1;
  retcode = 'TRADE_RETCODE_DONE';
  tick.time = now = 1260;
  const tickets = [];
  for (let i = 0; i < 4; i++) {
    check(buy(), true);
    tickets.push(order);
    check(positions.get(order).POSITION_VOLUME, 1.44);
    check(M1Protected(order), true);
    check(M1CanAdd(1, {bid:102,ask:102.20}), i < 3);
    check(M1CanAdd(-1, {bid:98,ask:98.20}), false);
  }
  check(buy(), false);
  positions.get(order).POSITION_TP = 107;
  check(M1Protected(order), false);
  positions.get(order).POSITION_TP = 106;
  check(M1Close(tickets[1]), true);
  check(buy(), true);
  check(positions.size, 4);
  check(M1Protected(order), true);
  for (const id of [...positions.keys()]) check(M1Close(id), true);

  // A hedging account type and permission to open opposite positions are distinct.
  for (const name of policyNames) {
    const policy = broker[name];
    broker.InpPolicy = policy;
    const classic = policy === broker.Classic19;
    const swing = policy === broker.SwingOverlap;
    const guarded = policy >= broker.Selective;
    const single = policy === broker.SingleHedge;
    const loss = policy === broker.LossHedge;
    const strong = policy === broker.StrongAdd;
    for (const side of [1, -1]) {
      const quote = move => {
        const mark = 100 + side * move;
        return side === 1 ? {bid:mark, ask:mark + .20} : {bid:mark - .20, ask:mark};
      };
      check(M1CanAdd(side, quote(0), true), false); // Swing fallback cannot initiate a position.
      seedLeg(side);
      const unrestricted = policy === broker.Independent || swing;
      check(M1CanAdd(side, quote(-1)), unrestricted);
      check(M1CanAdd(side, quote(.16)), unrestricted);
      check(M1CanAdd(side, quote(.17)), !classic && !strong); // .10 exit slippage and .07 fee
      check(M1CanAdd(side, quote(.99)), !classic && !strong);
      check(M1CanAdd(side, quote(1)), !strong);
      check(M1CanAdd(side, quote(1), true), false);
      check(M1CanAdd(-side, quote(-1)), (!classic && !guarded) || single);
      check(M1CanAdd(-side, quote(-1), true), swing || single);
      if (guarded) {
        check(M1CanAdd(side, {bid:NaN, ask:103}), false);
        check(M1CanAdd(-side, {bid:103, ask:102}, true), false);
        check(M1CanAdd(side, quote(2.25)), !strong);
        check(M1CanAdd(side, quote(2.26)), true);
        check(M1CanAdd(side, quote(2.26), true), false);
        // After a 0.17 reserve, +/- half of 4.17 requires +2.255 or -1.915.
        for (const reversal of [false, true]) {
          check(M1CanAdd(-side, quote(2.25), reversal), single);
          check(M1CanAdd(-side, quote(2.26), reversal), !loss);
          check(M1CanAdd(-side, quote(-1.91), reversal), single);
          check(M1CanAdd(-side, quote(-1.92), reversal), loss || single);
          hedgeAllowed = false;
          check(M1CanAdd(-side, quote(loss ? -1.92 : 2.26), reversal), false);
          hedgeAllowed = true;
          // The first trade has reached its threshold but the second has not.
          const entry = 100 + (loss ? -side : side);
          positions.set(102, leg(side, {POSITION_IDENTIFIER:102,
            POSITION_PRICE_OPEN:entry, POSITION_SL:entry - 4 * side}));
          check(M1CanAdd(-side, quote(loss ? -2 : 3), reversal), single);
          check(M1CanAdd(-side, quote(loss ? -2.92 : 3.26), reversal), true);
          check(M1CanAdd(side, quote(3)), !strong);
          check(M1CanAdd(side, quote(3.26)), true);
          // A qualifying hedge cannot add a third ticket to a mixed book.
          const other = loss ? 100 : 100 + 6 * side;
          positions.set(102, leg(-side, {POSITION_IDENTIFIER:102,
            POSITION_PRICE_OPEN:other, POSITION_SL:other + 4 * side}));
          check(M1CanAdd(-side, quote(loss ? -3 : 3), reversal), false);
          check(M1CanAdd(side, quote(3), reversal), false);
          positions.delete(102);
        }
      }
      hedgeAllowed = false;
      check(M1Allowed(), true);
      check(M1CanAdd(-side, quote(-1)), false);
      check(M1CanAdd(-side, quote(-1), true), false);
      check(M1CanAdd(side, quote(3)), true);
      hedgeAllowed = true;
      pending.push({ORDER_SYMBOL:'XAU'});
      check(M1CanAdd(-side, quote(-1)), false);
      pending.pop();
      seedLeg(side, {POSITION_MAGIC:0});
      check(M1CanAdd(-side, quote(-1)), false);
      seedLeg(side, {POSITION_SL:0});
      check(M1CanAdd(-side, quote(-1)), false);
      positions.clear();
    }

    // A new minute can admit another signal, never a repeated fill in the
    // same minute. Classic still requires three distinct minute boundaries.
    seedLeg(1);
    for (const ago of [0, 1, 2, 3]) {
      const opened = noon - 60 * ago + 9;
      positions.get(101).POSITION_TIME = opened;
      deals = [deal(101, opened, true)];
      check(M1WithinLimits(noon + 9), ago >= (classic ? 3 : 1));
    }
    positions.clear();
    deals = [deal(101, noon - 300, true), deal(101, noon + 1, false)];
    check(M1WithinLimits(noon + 9), false);
    check(M1WithinLimits(noon + 60), true);
    deals = ledger(7, 2); check(M1WithinLimits(noon), true);
    deals = ledger(8, 0); check(M1WithinLimits(noon), false);
    deals = ledger(3, 3); check(M1WithinLimits(noon), false);
    canRead = false; check(M1WithinLimits(noon), false);
    canRead = true;
    deals = [];
    if (classic || guarded) continue;

    // Open both sides and reconcile by ticket. Expiring the older buy must
    // never close the newer sell, even if the account now denies new hedges.
    tick.time = now = noon + 9;
    check(buy(), true);
    const long = order;
    deals.push(deal(long, now, true, {DEAL_VOLUME:positions.get(long).POSITION_VOLUME}));
    tick.time = now = noon + 60;
    check(M1WithinLimits(now), true);
    check(M1CanAdd(-1, tick, swing), true);
    check(M1Open(-1, tick, 104, 94), true);
    const short = order;
    deals.push(deal(short, now, true, {DEAL_TYPE:'DEAL_TYPE_SELL', DEAL_VOLUME:positions.get(short).POSITION_VOLUME}));
    check(positions.size, 2);
    check(M1Protected(long), true);
    check(M1Protected(short), true);
    check(M1WithinLimits(now), false);
    check(M1WithinLimits(now + 60), true);
    // An opposite leg cannot exempt the same-side leg from cost checks.
    check(M1CanAdd(1, tick), policy !== broker.Covered);
    check(M1CanAdd(1, {bid:100.37, ask:100.57}), true);
    check(M1CanAdd(1, tick, true), swing);
    broker.InpMaxTickets = 2;
    check(M1CanAdd(-1, tick), false);
    check(M1CanAdd(1, tick, true), false);
    broker.InpMaxTickets = 4;
    hedgeAllowed = false;
    tick.time = now = noon + minutes * 60;
    check(M1Manage(now), false);
    check(requests.at(-1).position, long);
    check(requests.at(-1).type, 'ORDER_TYPE_SELL');
    check(positions.has(long), false);
    check(M1Protected(short), true);
    check(M1Close(short), true);
    check(requests.at(-1).position, short);
    check(requests.at(-1).type, 'ORDER_TYPE_BUY');
    check(positions.size, 0);
    hedgeAllowed = true;
  }

  // Regular signals may initiate trades. In modes 5 and 6 the momentum
  // signal itself can only add to an existing position in the same direction.
  broker.InpPolicy = broker.Covered;
  for (const mode of [0, 1, 2, 3, 4, 5, 6]) {
    broker.InpMomentum = mode;
    for (const floor of (mode === 3 ? [0, .25, .5, 1] : [0, .5, 1])) {
      broker.InpAddR = floor;
      if (floor === .25) {
        // Only the L21 preset can enable this floor. Its OnInit and bracket
        // tests above use all required parameters. Isolate M1CanAdd here.
        check(broker.OnInit(), 'INIT_PARAMETERS_INCORRECT');
      } else check(broker.OnInit(), 'INIT_SUCCEEDED');
      for (const side of [1, -1]) {
        const quote = move => {
          const mark = 100 + side * move;
          return side === 1 ? {bid:mark, ask:mark + .20} : {bid:mark - .20, ask:mark};
        };
        for (const momentum of [false, true]) {
          const addOnly = momentum && mode >= 5;
          const valid = (move, direction = side) => M1CanAdd(direction, quote(move), false, momentum);
          if ((mode === 0 && momentum) || (mode === 1 && !momentum)) {
            check(valid(0), false);
            seedLeg(side);
            check(valid(5), false);
            positions.clear();
            continue;
          }
          check(valid(0), !addOnly);
          check(M1CanAdd(side, quote(4), true, true), false);
          if (floor || momentum) {
            check(M1CanAdd(side, {bid:NaN, ask:102}, false, momentum), false);
            check(M1CanAdd(side, {bid:102, ask:101}, false, momentum), false);
          }
          positions.set(102, leg(side, {POSITION_IDENTIFIER:102, POSITION_SYMBOL:'EUR'}));
          check(valid(0), !addOnly); // Another symbol never supplies the required ticket.
          positions.clear();
          seedLeg(side);
          // The mock's fill is $100, stop distance $4, remaining reserve $0.17.
          // Mark existing buys at bid and sells at ask to estimate their net.
          const threshold = .17 + floor * 4.17;
          check(valid(threshold - .001), false);
          check(valid(threshold), true);
          check(valid(threshold + .001), true);
          check(valid(0, -side), !floor && !addOnly);
          pending.push({ORDER_SYMBOL:'XAU'});
          check(valid(threshold), false);
          pending.pop();
          broker.InpFeeUSDPerOz = .08;
          check(valid(threshold), false);
          broker.InpFeeUSDPerOz = .07;
          // Require the threshold on *each* trade. A larger, more profitable
          // first ticket cannot compensate for even a small shortfall here.
          positions.get(101).POSITION_VOLUME = 2;
          const entry = 100 + side;
          positions.set(102, leg(side, {POSITION_IDENTIFIER:102,
            POSITION_PRICE_OPEN:entry, POSITION_SL:entry - side * 4}));
          check(valid(threshold + .999), false);
          check(valid(threshold + 1), true);
          positions.set(102, leg(-side, {POSITION_IDENTIFIER:102, POSITION_PRICE_OPEN:100 + side * 3,
            POSITION_SL:100 + side * 7}));
          check(valid(threshold), !floor && !addOnly);
          positions.delete(102);
          seedLeg(side, {POSITION_MAGIC:0});
          check(valid(threshold), false);
          seedLeg(side, {POSITION_SL:0});
          check(valid(threshold), false);
          positions.clear();
        }
      }
    }
  }
  broker.InpMomentum = broker.InpAddR = 0;
  // Completed positions free slots but still count toward the broker day's limit.
  broker.InpPolicy = broker.SwingOverlap;
  for (const slots of [8, 9, 10]) {
    broker.InpMaxTickets = slots;
    deals = ledger(slots - 1, 2); check(M1WithinLimits(noon), true);
    deals = ledger(slots, 0); check(M1WithinLimits(noon), false);
    deals = ledger(slots + 1, 0); check(M1WithinLimits(noon), false);
    deals = ledger(3, 3); check(M1WithinLimits(noon), false);
  }

  // Open ten distinct tickets on successive minutes, alternating directions.
  broker.InpMaxTickets = 10;
  deals = [];
  const mixed = [];
  for (let i = 0; i < 10; i++) {
    tick.time = now = noon + i * 60;
    const side = i % 2 === 0 ? 1 : -1;
    check(M1WithinLimits(now), true);
    check(M1CanAdd(side, tick, i > 0), true);
    check(side === 1 ? buy() : M1Open(-1, tick, 103.20, 94), true);
    mixed.push(order);
    const position = positions.get(order);
    check(position.POSITION_TYPE, side === 1 ? 'POSITION_TYPE_BUY' : 'POSITION_TYPE_SELL');
    check(M1Protected(order), true);
    deals.push(deal(order, now, true, {
      DEAL_TYPE: side === 1 ? 'DEAL_TYPE_BUY' : 'DEAL_TYPE_SELL', DEAL_VOLUME: position.POSITION_VOLUME,
    }));
    check(M1WithinLimits(now), false);
  }
  tick.time = now = noon + 10 * 60;
  check(positions.size, 10);
  check(M1WithinLimits(now), false);
  check(M1CanAdd(1, tick), false);
  check(M1CanAdd(-1, tick, true), false);
  const beforeEleventh = submitted;
  check(buy(), false);
  check(submitted, beforeEleventh);
  const tenth = mixed[9];
  positions.get(tenth).POSITION_TP = 93;
  check(M1Protected(tenth), false);
  positions.get(tenth).POSITION_TP = 94;
  positions.get(tenth).POSITION_SL = 104;
  check(M1Protected(tenth), false);
  positions.get(tenth).POSITION_SL = 103.20;
  check(M1Protected(tenth), true);

  // Every expiry must send exactly one close and preserve the remaining tickets.
  tick.time = now = noon + (minutes - 1) * 60;
  check(M1Manage(now), true);
  for (const [i, ticket] of mixed.entries()) {
    tick.time = now = noon + (minutes + i) * 60;
    const volume = positions.get(ticket).POSITION_VOLUME;
    check(M1Manage(now), false);
    check(submitted, beforeEleventh + i + 1);
    check(requests.at(-1).position, ticket);
    check(requests.at(-1).type, i % 2 === 0 ? 'ORDER_TYPE_SELL' : 'ORDER_TYPE_BUY');
    check(positions.has(ticket), false);
    check(positions.size, 9 - i);
    if (i < 9) check(M1Protected(tenth), true);
    deals.push(deal(ticket, now, false, {
      DEAL_TYPE: i % 2 === 0 ? 'DEAL_TYPE_SELL' : 'DEAL_TYPE_BUY', DEAL_VOLUME: volume, DEAL_PROFIT: .5,
    }));
  }
  check(M1WithinLimits(now + 60), false);
  check(M1WithinLimits(noon + 86400), true);

  // Exercise the entry gate and group management using common, executable
  // quotes. Synthetic ticket numbers are distinct from the fills above.
  broker.InpPolicy = broker.Selective;
  let start = noon;
  function group(target = .25) {
    positions.clear();
    start += 86400;
    broker.InpGroupR = target;
    broker.g_halted = false;
  }
  function add(id, side, changes = {}) {
    positions.set(id, leg(side, {POSITION_IDENTIFIER:id, POSITION_TIME:start - 60, ...changes}));
  }
  function visit(offset, bid, ask = bid + .20, seconds = 0) {
    tick.time = now = start + offset * 60 + seconds;
    tick.bid = bid;
    tick.ask = ask;
    return broker.tickGate();
  }
  group(0);
  add(101, 1); add(102, 1);
  check(visit(0, 105), true);
  check(positions.size, 2);

  for (const side of [1, -1]) {
    group();
    add(101, side, {POSITION_VOLUME:.03});
    add(102, -side);
    const quote = (offset, move, sec = 0) => {
      const mark = 100 + side * move;
      return side > 0 ? visit(offset, mark, mark + .20, sec) : visit(offset, mark - .20, mark, sec);
    };
    const before = submitted;
    tester = false;
    check(quote(0, 3), false);
    tester = true;
    // Weighted net at 2.52 is 0.0416, short of 0.25 * 0.04 * 4.17 = 0.0417.
    check(quote(1, 2.52), true);
    check(quote(1, 3, 2), true); // No second group evaluation within the minute.
    check(submitted, before);
    check(quote(2, 2.53), false);
    check(submitted, before + 2);
    check(positions.size, 0);
    for (const request of requests.slice(before)) {
      const isBuy = request.position === 101 ? side === 1 : side === -1;
      check(request.type, isBuy ? 'ORDER_TYPE_SELL' : 'ORDER_TYPE_BUY');
      check(request.price, isBuy ? tick.bid : tick.ask);
      check(request.volume, request.position === 101 ? .03 : .01);
    }
    check(quote(2, 3, 4), false); // No immediate re-entry, even with the book flat.
    check(quote(3, 3), true);
  }

  for (const [target, below, above] of [[.25, 1.21, 1.22], [.5, 2.25, 2.26], [1, 4.33, 4.34]]) {
    group(target);
    add(101, 1);
    add(103, 1, {POSITION_MAGIC:0});
    add(104, 1, {POSITION_SYMBOL:'EUR'});
    check(visit(0, 105), true); // Only one managed position.
    add(102, 1);
    check(visit(1, 100 + below), true);
    check(positions.size, 4);
    check(visit(2, 100 + above), false);
    assert.deepEqual([...positions.keys()], [103, 104]);
  }

  group();
  add(101, 1);
  add(102, -1);
  for (const [offset, bid] of [97, 100, 103].entries()) {
    check(visit(offset, bid), true); // Equal lots lock in a loss at a constant spread.
    check(positions.size, 2);
  }
  group();
  add(101, 1, {POSITION_VOLUME:.02});
  add(102, 1, {POSITION_SL:95});
  check(visit(0, 101.29), true); // Each stop distance contributes to total risk.
  check(visit(1, 101.30), false);
  check(positions.size, 0);

  for (const fault of ['expiry', 'missing SL']) {
    group();
    add(101, 1, fault === 'expiry' ? {POSITION_TIME:start - 1800 + 9} : {POSITION_SL:0});
    add(102, 1);
    check(visit(0, 103), false);
    check(broker.g_halted, fault === 'missing SL');
    check(positions.has(101), false);
    check(positions.has(102), true); // Mandatory exit happens first, leaving a single ticket.
  }
  group();
  add(101, 1);
  add(102, 1, {POSITION_TP:102});
  check(visit(0, 101.50, NaN), false);
  check(visit(0, 101.50, 101.70, 1), true); // The invalid opening quote consumed this minute.
  check(visit(1, 102), false); // A broker TP might already be settling.
  check(positions.size, 2);
  check(visit(2, 101.50), false);
  check(positions.size, 0);

  // The winner closes, but a working order prevents a duplicate close of
  // the loser. Keep trying that specific ticket after the group ceases to exist.
  group();
  add(101, 1, {POSITION_VOLUME:.03});
  add(102, -1);
  pending.push({ORDER_SYMBOL:'XAU', ORDER_POSITION_ID:102});
  const beforeRetry = submitted;
  check(visit(0, 103), false);
  check(positions.has(101), false);
  check(positions.has(102), true);
  check(broker.M1GroupPending(102), true);
  check(visit(0, 103.1, 103.3, 1), false);
  check(submitted, beforeRetry + 1);
  pending.pop();
  broker.g_halted = true;
  check(visit(1, 103.50), false);
  check(requests.at(-1).position, 102);
  check(broker.M1GroupPending(102), false);
  check(positions.size, 0);
  broker.g_halted = false;
  check(visit(1, 103, 103.2, 2), false);
  check(visit(2, 103), true);
  check(submitted, beforeRetry + 2);

  group();
  for (let i = 101; i <= 110; i++) add(i, 1);
  approve = false;
  check(visit(0, 103), false);
  check(positions.size, 10);
  for (const id of positions.keys()) check(broker.M1GroupPending(id), true);
  approve = true;
  const beforeAll = submitted;
  check(visit(0, 99, 99.20, 1), false); // The threshold need not be reached again.
  check(submitted, beforeAll + 10);
  check(new Set(requests.slice(beforeAll).map(r => r.position)).size, 10);
  check(positions.size, 0);
  check(visit(1, 99), true);
}
console.log('Offline M1 execution mock passed', checks, 'assertions. Native MQL execution remains untested.');
