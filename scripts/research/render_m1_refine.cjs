// Run with Node. All rows are embedded at build time for offline use.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const dir = path.resolve(__dirname, '../../docs/research/m1-refine-2026-12-17')
const frozen = fs.readFileSync(path.join(dir, 'selection.json'))
const selection = JSON.parse(frozen)
const validation = JSON.parse(fs.readFileSync(path.join(dir, 'validation.json')))
assert.equal(createHash('sha256').update(frozen).digest('hex'), validation.selection_sha256)
assert.equal(selection.selected, validation.selected)
assert.equal(validation.passed, false)
assert.equal(validation.sizing.length, 27)
const periods = [
  ['full_broker', 'Broker history', 'Sep 7 – Dec 16', 'Includes development'],
  ['december', 'December check', 'Dec 1 – 15', 'Part of broker history'],
  ['transfer', 'Earlier feed', 'Jul 1 – Aug 31', 'Separate Twelve Data sample']
]
const balances = [100, 1000, 10000]
const risks = [.05, .1, .2]
const dollars = n => '$' + n.toLocaleString('en-US')
const riskLabel = n => n.toFixed(2) + '%'
const money = n => (n < 0 ? '−' : n ? '+' : '') + '$' + Math.abs(n).toFixed(Math.abs(n) < 1 ? 4 : 2)
const lots = n => n.toFixed(3).replace(/0$/, '')
function card(balance, risk, [key,title,dates,note]) {
  const rows = validation.sizing.filter(r => r.source === key && r.initial === balance && r.risk_pct === risk)
  assert.equal(rows.length, 1)
  const [r] = rows
  assert.equal(r.trial, selection.selected)
  assert.equal(r.cost, 1)
  assert.equal(r.spread, key === 'transfer' ? .37 : .22)
  assert(r.equity_drawdown_pct >= 0 && r.equity_drawdown_pct <= 4)
  assert(r.lot_min > 0 && r.lot_min <= r.lot_median && r.lot_median <= r.lot_max)
  const dd = r.equity_drawdown_pct
  return `<article>
    <small>${dates} · ${r.days} days</small>
    <h2>${title}</h2><div class="note">${note}</div>
    <div class="net">Simulated net USD</div>
    <strong class="${r.net_usd < 0 ? 'loss' : 'gain'}">${money(r.net_usd)}</strong>
    <div class="row"><span>Return</span><b>${r.return_pct.toFixed(3)}%</b></div>
    <div class="row dd"><span>Max equity drawdown</span><b>${dd.toFixed(3)}%</b></div>
    <div class="track"><div style="width:${dd * 25}%"></div></div>
    <div class="row scale"><span>0%</span><span>2%</span><span>4%</span></div>
    <div class="row"><span>Closed tickets</span><b>${r.closed}</b></div>
    <div class="row"><span>Skipped below minimum</span><b>${r.skipped.volume || 0}</b></div>
    <div class="lots">${['min','median','max'].map(k =>
      `<div>${k} lots<b>${lots(r['lot_'+k])}</b></div>`).join('')}</div>
  </article>`
}
function choices(name, label, values, format) {
  return `<fieldset><legend>${label}</legend>${values.map((v,i) =>
    `<label><input type="radio" name="${name}" value="${v}"${i===1 ? ' checked' : ''}><span>${format(v)}</span></label>`).join('')}</fieldset>`
}
const panels = balances.flatMap(b => risks.map(r =>
  `<section data-choice="${b}-${r}"${b===1000 && r===.1 ? '' : ' hidden'}>
  <p>Starting budget per ticket <b>$${(b*r/100).toFixed(2)}</b> · Up to two open tickets · 2026</p>
  <div class="grid">${periods.map(period => card(b,r,period)).join('')}</div>
  </section>`)).join('\n')
const html = `<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gold M1 · Position sizing study</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f3ee;color:#19363c;font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main,header>div{width:min(1110px,92%);margin:auto}
header{background:#15333a;color:white;padding:27px 0}
h1,h2,p{margin:0}h1{font-size:clamp(26px,4vw,40px);letter-spacing:-.035em}
small,legend{font-size:12px;text-transform:uppercase;font-weight:700;letter-spacing:.07em}
header small{color:#efd49a}header p{color:#fff1d6;margin-top:6px}
form{display:flex;gap:15px 45px;flex-wrap:wrap;margin:24px 0 16px}
fieldset{border:0;padding:0;margin:0;min-width:0}
legend{margin-bottom:6px}label{position:relative;cursor:pointer}
input{position:absolute;opacity:0}
label span{display:inline-block;background:white;border:1px solid #cbd3d2;padding:8px clamp(7px,2vw,26px);border-radius:8px;margin-right:4px;font-weight:600}
input:checked+span{color:white;background:#155c5b;border-color:#155c5b}
input:focus-visible+span{outline:3px solid #b17016;outline-offset:2px}
label:hover span{border-color:#155c5b}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px;margin:14px 0 20px}
article{background:white;padding:clamp(15px,1.9vw,24px);border:1px solid #d9dedb;border-radius:15px}
article small,.note,.net,.scale,.lots,footer{color:#53666b}
h2{font-size:22px;letter-spacing:-.02em}
.note,.net,footer{font-size:14px}
.net{margin-top:18px}
strong{font-size:32px;letter-spacing:-.035em;line-height:1.25}
.gain{color:#087265}.loss{color:#b5382f}
.row{display:flex;justify-content:space-between;gap:6px;margin:5px 0;font-size:15px}
.dd{margin-top:14px}
.track{background:#f0e8df;border-radius:6px;height:10px;position:relative}
.track div{height:100%;background:#c9712a;border-radius:6px}
.track:after{content:'';position:absolute;left:50%;top:-2px;bottom:-2px;border-left:1px solid #7f634f}
.scale{font-size:12px;margin:0 0 14px}
.lots{border-top:1px solid #e0e5e2;display:flex;justify-content:space-between;padding-top:13px;margin-top:15px;font-size:13px;text-transform:capitalize}
.lots b{display:block;text-align:center;font-size:18px;color:#19363c}
footer{padding-bottom:32px}footer p{margin:9px 0}
@media(max-width:900px){.grid{grid-template-columns:1fr}article{padding:20px}main,header>div{max-width:560px}}
@media print{.grid{grid-template-columns:repeat(3,1fr)}article{break-inside:avoid}label:has(input:not(:checked)){display:none}}
</style>
<header><div><small>XAUUSD-STDc · M1 · Trial ${selection.selected} · 27 simulations</small>
<h1>Gold position sizing</h1>
<p><b>Unvalidated strategy.</b> It failed the profitability and trade count checks. All balances are hypothetical. No trading recommendation.</p></div></header>
<main>
<form>${choices('balance','Starting balance · USD',balances,dollars)}${choices('risk','Risk budget per ticket',risks,riskLabel)}</form>
<noscript>Enable JavaScript to change the default $1,000 and 0.10% scenario.</noscript>
<div aria-live="polite">${panels}</div>
<footer>
<p><b>How to read the results.</b> Each period starts with the chosen balance. December overlaps the full broker period. The earlier feed lost money in all nine sizing scenarios. Compare periods separately.</p>
<p><b>Lot sizing.</b> One lot represents 1 oz of gold. The simulation rounds down to 0.01 lots and skips orders below that minimum. It applies the risk budget to the lower of balance and equity, including a reserve for costs. A gap through a stop can exceed that budget. There is no margin model.</p>
<p><b>Base costs per ounce.</b> Assumed spreads are $0.22 for the broker and $0.37 for the earlier feed. Each fill includes $0.10 slippage plus a $0.07 fee per round trip. Drawdown includes open positions. The conservative sequence of M1 highs and lows may overstate the decline from peak equity.</p>
</footer></main>
<script>
const form = document.querySelector('form')
function update() {
  const choice = form.elements.balance.value + '-' + form.elements.risk.value
  for (const panel of document.querySelectorAll('[data-choice]')) panel.hidden = panel.dataset.choice !== choice
}
form.addEventListener('change', update)
update()
</script></html>\n`
assert(validation.sizing.filter(r => r.source === 'transfer').every(r => r.net_usd < 0))
assert(!validation.screens.enough_trades && !validation.screens.profitable_checks)
fs.writeFileSync(path.join(dir, 'sizing.html'), html)
