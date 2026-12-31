// Regenerate from the frozen offline study with Node.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const path = require('node:path')
const dir = path.resolve(__dirname, '../../docs/research/m1-impulse-2026-12-17')
const frozen = fs.readFileSync(path.join(dir, 'selection.json'))
const s = JSON.parse(frozen)
const v = JSON.parse(fs.readFileSync(path.join(dir, 'validation.json')))
assert.equal(createHash('sha256').update(frozen).digest('hex'), v.selection_sha256)
assert.equal(s.selected, 'local15-trail2')
assert.equal(v.selected, s.selected)
const check = v.results[s.selected]
assert(!check.passed && !check.screens.net && !check.screens.drawdown)
const entries = {round19:'Round 19',local15:'+ M15 reversal',breakout:'+ Breakout',
  momentum:'+ Momentum',both:'+ Breakout and momentum',active:'+ All three'}
const exits = {fixed2:'Fixed 2R',trail2:'Trail 2R',half2:'Half 2R',halftrail2:'Both 2R',fixed3:'Fixed 3R',halftrail3:'Both 3R'}
const metrics = ['Base net USD','Stressed net USD','Worst equity drawdown','Base trades per day']
const money = n => (n < 0 ? '−' : n ? '+' : '') + '$' + Math.abs(n).toFixed(2)
const dd = row => Math.max(row.base.equity_drawdown_pct, row.stress.equity_drawdown_pct)
const pct = n => n.toFixed(2) + '%'
const selected = s.development[s.selected]
const eligible = []
function cell(id) {
  const row = s.development[id]
  const {base,stress} = row
  assert.equal(base.days, 61)
  assert.equal(stress.days, 61)
  assert.equal(dd(row), row.dd)
  assert(Math.abs(base.trades_per_day - base.closed / base.days) < 1e-6)
  const pass = [base.net_usd > 0, stress.net_usd > 0, dd(row) <= 2, base.closed >= 2 * base.days]
  const qualifies = pass.every(Boolean) && Object.values(base.month_usd).every(x => x > 0)
  assert.equal(qualifies, row.qualified)
  if (qualifies) eligible.push(id)
  const data = [money(base.net_usd), money(stress.net_usd), pct(dd(row)), (base.closed / base.days).toFixed(2)]
  return `<td data-values="${data.join('|')}" data-pass="${pass.map(Number).join('')}" class="${pass[0]?'yes':'no'}"${id===s.selected?' aria-label="Selected configuration"':''}>${data[0]}</td>`
}
const matrix = Object.entries(entries).map(([key,title]) =>
  `<tr><th scope="row">${title}</th>${Object.keys(exits).map(exit => cell(key+'-'+exit)).join('')}</tr>`).join('')
assert.equal(Object.keys(s.development).length, 36)
assert.deepEqual(eligible, [s.selected])
const periods = {broker:'Broker · Sep 7 – Dec 16',december:'Broker · Dec 1 – 16',
  ticks:'Broker ticks · Dec 4 – 15',transfer:'Twelve Data · Jul – Aug'}
const checks = Object.entries(periods).map(([key,title]) => {
  const r = check.groups[key]
  return `<tr><th scope="row">${title}</th><td>${r.base.closed}</td><td>${money(r.base.net_usd)}</td><td>${money(r.stress.net_usd)}</td><td>${pct(dd(r))}</td></tr>`
}).join('')
assert(check.groups.transfer.base.net_usd < 0 && check.groups.transfer.stress.net_usd < 0 && dd(check.groups.transfer) > 2)
const html = `<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gold M1 · Entry and exit comparisons</title>
<style>
*{box-sizing:border-box}body{background:#f4f4ef;color:#17373c;font:16px/1.45 system-ui,sans-serif;margin:0}
main{width:min(1030px,94%);margin:28px auto}h1,h2,p{margin:7px 0}h1{font-size:clamp(26px,4vw,36px);letter-spacing:-.03em}
small{font-weight:700;text-transform:uppercase;letter-spacing:.09em;color:#366763}
aside{padding:13px 17px;color:#812e20;background:#ffe7da;border-left:4px solid #a54324;margin:15px 0}
section{background:#fff;border:1px solid #dae2de;border-radius:14px;margin:16px 0;padding:clamp(12px,2vw,22px)}
h2{font-size:21px;margin-top:0}button{font:inherit;font-size:14px;padding:8px 11px;cursor:pointer;border-radius:7px;background:#fff;color:inherit;border:1px solid #97b4b1;margin:0 4px 5px 0}
button[aria-pressed=true]{background:#174e50;color:#fff}button:hover{border-color:#103c40}
.scroll{overflow:auto;margin:8px 0}table{width:100%;border-spacing:3px;text-align:right;font-variant-numeric:tabular-nums;font-size:15px}
th,td{background:#f0f3f3;white-space:nowrap;padding:8px 10px;border-radius:4px}th:first-child{text-align:left;position:sticky;left:0}
thead th{background:#1d3d43;color:white;font-size:13px}td.yes{background:#d6f0e7;color:#0d5048}td.no,tbody.checks tr:last-child>*{background:#fce2d9;color:#832b21}
td[aria-label]{box-shadow:inset 0 0 0 3px #17373c;font-weight:800}
.note{font-size:14px;color:#445d61}code{font-size:.95em}footer{padding-bottom:18px}
@media(max-width:700px){th,td{font-size:13px;padding:7px}th:first-child{white-space:normal;min-width:114px}}
</style>
<main><small>Gold M1 · Offline simulation · 2026</small>
<h1>Six entry sets and six ways to exit</h1>
<p>Hypothetical $1,000 balance · 0.10% risk per ticket · 500× leverage · Up to two tickets</p>
<aside><b>Failed validation.</b> The only configuration that passed development lost money under both cost settings on the separate feed. Its equity drawdown there exceeded 2%.</aside>
<section><h2>Development · Sep 7 – Nov 30</h2>
<div role="group" aria-label="Development metric">${metrics.map((name,i) =>
  `<button aria-pressed="${i===0}">${name}</button>`).join('')}</div>
<div class="scroll" tabindex="0" aria-label="Development matrix"><table>
<thead><tr><th scope="col">Entry set</th>${Object.values(exits).map(t=>'<th scope="col">'+t+'</th>').join('')}</tr></thead>
<tbody>${matrix}</tbody></table></div>
<p class="note">Green meets the displayed threshold. Coral misses it. The outline marks the only overall qualifier. Each row adds signals to Round 19.</p>
<p><b>M15 reversal and trailing stop</b> (<code>local15-trail2</code>) averaged ${selected.base.trades_per_day.toFixed(2)} trades across 61 weekdays, above the two per day minimum. Every base month was profitable. Net results were ${money(selected.base.net_usd)} at base costs and ${money(selected.stress.net_usd)} under stress. Peak equity drawdown across both runs was ${pct(dd(selected))}, within the 2% limit.</p>
<p class="note">R measures entry risk to the initial stop. Columns show target caps. At a gain of 1R, Trail starts following price at a distance of 1R, Half closes up to half once, and Both combines them. Management checks the first quote of each later minute.</p></section>
<section><h2>Frozen selection · Historical checks</h2>
<div class="scroll" tabindex="0" aria-label="Selected configuration checks"><table><thead><tr><th>Sample</th><th>Base trades</th><th>Base net</th><th>Stressed net</th><th>Worst drawdown</th></tr></thead>
<tbody class="checks">${checks}</tbody></table></div>
<p class="note">The full broker period includes development and December. Tick dates overlap December. The earlier provider uses a $0.37 spread proxy. These results did not determine the selection.</p></section>
<footer class="note">Stress doubles slippage and fees. Worst drawdown includes open trades and uses the larger figure across base and stress. Historical simulations cannot establish future profitability.</footer></main>
<script>
const buttons = document.querySelectorAll('button')
const cells = document.querySelectorAll('[data-values]')
buttons.forEach((button,index) => button.onclick = () => {
  buttons.forEach(b => b.setAttribute('aria-pressed',String(b===button)))
  cells.forEach(c => {
    c.textContent = c.dataset.values.split('|')[index]
    c.className = c.dataset.pass[index] === '1' ? 'yes' : 'no'
  })
})
</script></html>\n`
fs.writeFileSync(path.join(dir, 'comparison.html'), html)
