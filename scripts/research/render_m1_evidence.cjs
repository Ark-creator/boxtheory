// No price data, browser packages, or remote resources are required.
'use strict'
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const folder = path.resolve(__dirname, '../../docs/research/m1-evidence-2026-12-26')
const read = file => fs.readFileSync(path.join(folder, file), 'utf8')
const selection = JSON.parse(read('selection.json'))
const validation = JSON.parse(read('validation.json'))
assert.equal(createHash('sha256').update(read('selection.json')).digest('hex'), validation.selection_sha256)
assert.equal(selection.selected, 9)
assert.equal(validation.selected, selection.selected)
const {passed,groups} = validation.results.round9
assert(!passed && groups.development.base.net_usd > 0 && groups.full.base.net_usd < 0)
const labels = ['Round 9', 'Round 19', 'Local 15', 'Local 15 trailing']
const colors = ['#a43c23','#006e69','#7751aa','#3969bd']
const [header,...rows] = read('daily.csv').trim().split(/\r?\n/)
const keys = header.split(',').slice(1)
assert.deepEqual(keys, ['round9','round19','local15','trailing'])
const dates = []
const values = rows.map(line => {
  const [date,...nums] = line.split(',')
  assert(/^2026-\d\d-\d\d$/.test(date) && (!dates.length || date > dates.at(-1)))
  dates.push(date)
  assert(nums.length === 4 && nums.every(n => Number.isFinite(+n) && +n > 0))
  return nums.map(Number)
})
assert.equal(dates.length, 231)
assert.equal(dates[0], '2026-02-02')
assert.equal(dates.at(-1), '2026-12-22')
const start = dates.indexOf('2026-09-07'), end = dates.indexOf('2026-11-30')
assert.equal(start, groups.earlier.base.days)
assert.equal(end - start + 1, groups.development.base.days)
keys.forEach((key,i) => {
  const g = validation.results[key].groups
  assert(Math.abs(values.at(-1)[i] - g.full.base.balance) < .0051)
  assert(Math.abs(values[start-1][i] - g.earlier.base.balance) < .0051)
})

const net = n => (n < 0 ? '−' : n > 0 ? '+' : '') + '$' + Math.abs(n).toFixed(2)
const cell = n => '<td class="' + (n < 0 ? 'loss' : 'gain') + '">' + net(n) + '</td>'
const percent = n => n.toFixed(2) + '%'
const short = ['Bollinger continuation', 'Require a squeeze first', 'Return inside the band',
  'Five-minute shock reversal', 'Add slow-average alignment', 'Volatile afternoons only',
  'Scale volatility to price', 'Add aligned range failures', 'Separate morning and afternoon signals',
  'Stricter afternoon confirmation']
assert.equal(Object.keys(selection.rounds).length, short.length)
const trials = short.map((title,i) => {
  const {base,stress,wide,worst_dd,eligible} = selection.rounds[i+1]
  return `<tr class="${i+1===selection.selected ? 'selected' : ''}"><th scope="row">${i+1}. ${title}</th>
    <td>${base.per_day.toFixed(2)}</td>${cell(base.net_usd)}${cell(stress.net_usd)}${cell(wide.net_usd)}
    <td>${percent(worst_dd)}</td><td>${eligible ? 'Yes' : 'No'}</td></tr>`
}).join('')
const periods = {earlier:'Feb 2 – Sep 4',development:'Sep 7 – Nov 30 · development',december:'Dec 1 – 16',
  new:'Dec 17 – 22 · newest',ticks:'Dec 4 – 15 · broker ticks', transfer:'Jul – Aug · Twelve Data',full:'Feb 2 – Dec 22 · entire broker history'}
const checks = Object.entries(periods).map(([key,title]) => {
  const {base,stress,wide} = groups[key]
  return `<tr class="${key==='development'?'selected':''}"><th scope="row">${title}</th><td>${base.days}</td>
    <td>${base.closed}</td>${cell(base.net_usd)}${cell(stress.net_usd)}${wide ? cell(wide.net_usd) : '<td>—</td>'}
    <td>${percent(base.equity_drawdown_pct)}</td></tr>`
}).join('')
const controls = labels.map((label,i) =>
  `<label style="--line:${colors[i]}"><input type="checkbox" ${i < 2 ? 'checked' : ''}>${label}</label>`).join('')
const highlights = [['Development',groups.development.base], ['Earlier broker data',groups.earlier.base],
  ['Newest four days',groups.new.base], ['Full broker history',groups.full.base]].map(([title,r]) =>
  `<div><small>${title}</small><strong class="${r.net_usd<0?'loss':'gain'}">${net(r.net_usd)}</strong>
  <span>${r.closed} trades · ${percent(r.equity_drawdown_pct)} drawdown</span></div>`).join('')

// Build a responsive plot in screen coordinates, with the mobile axis thinned
// independently of data points. Selected values stay in a separate readout.
function dashboard({dates,values,colors,labels,start,end}) {
  const get = id => document.getElementById(id)
  const svg = get('plot'), slider = get('cursor')
  const inputs = Array.from(document.querySelectorAll('input[type=checkbox]'))
  const active = () => inputs.map((el,i) => el.checked ? i : -1).filter(i => i >= 0)
  const usd = n => '$' + n.toFixed(2)
  const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')
  const month = d => months[+d.slice(5,7)-1]
  const left = 58, top = 24, bottom = 269
  let right, x, y
  function select(index) {
    const i = Math.max(0,Math.min(dates.length-1,index))
    slider.value = i
    const text = month(dates[i]) + ' ' + +dates[i].slice(-2)
    slider.setAttribute('aria-valuetext',text)
    get('readout').innerHTML = '<b>' + text + '</b>' + active().map(k =>
      `<span style="color:${colors[k]}">${labels[k]} <b>${usd(values[i][k])}</b></span>`).join('')
    get('markers').innerHTML = `<path stroke="#536765" stroke-dasharray="3 3" d="M${x(i)} ${top}V${bottom}"/>` +
      active().map(k => `<circle cx="${x(i)}" cy="${y(values[i][k])}" r="4" stroke="white" fill="${colors[k]}"/>`).join('')
  }
  function draw() {
    const width = Math.max(svg.clientWidth, 250)
    right = width - 20
    x = i => left + i * (right-left) / (dates.length-1)
    const data = values.flat()
    const lo = Math.floor((Math.min(...data)-2)/20)*20
    const hi = Math.ceil((Math.max(...data)+2)/20)*20
    y = n => bottom - (bottom-top)*(n-lo)/(hi-lo)
    svg.setAttribute('viewBox','0 0 '+width+' 304')
    const markup = [`<rect x="${x(start-.5)}" y="${top}" width="${x(end+.5)-x(start-.5)}" height="${bottom-top}" fill="#fff0cd"/>`]
    let lastTick = -100
    dates.forEach((date,i) => {
      if ((!i || month(date) !== month(dates[i-1])) && x(i)-lastTick >= 38 && x(i) <= width-19) {
        markup.push(`<text x="${x(i)}" y="290" text-anchor="middle">${month(date)}</text>`)
        lastTick = x(i)
      }
    })
    for (let n=lo; n<=hi; n+=20) {
      markup.push(`<path d="M${left} ${y(n)}H${right}" stroke="${n===1000?'#718386':'#d9e1df'}"/><text x="${left-9}" y="${y(n)+4}" text-anchor="end">$${n}</text>`)
    }
    for (const k of active().reverse()) {
      const points = values.map((row,i) => x(i).toFixed(2)+','+y(row[k]).toFixed(2)).join(' ')
      markup.push(`<polyline points="${points}" fill="none" stroke="${colors[k]}" stroke-width="${k===0?2.7:1.95}" stroke-linejoin="round"/>`)
    }
    svg.innerHTML = markup.join('') + '<g id="markers"></g>'
    select(+slider.value)
  }
  const point = event => {
    const box = svg.getBoundingClientRect()
    const px = (event.clientX-box.left) * (right+20)/box.width
    select(Math.round((px-left)/(right-left)*(dates.length-1)))
  }
  svg.addEventListener('pointermove',point)
  svg.addEventListener('pointerdown',point)
  slider.addEventListener('input',() => select(+slider.value))
  inputs.forEach(el => el.addEventListener('change',() => {
    if (!active().length) el.checked = true
    draw()
  }))
  window.addEventListener('resize',draw)
  draw()
}

const html = `<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gold M1 · Ten rounds under review</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f1;color:#153536;font:15px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
header{background:#123538;color:white;padding:29px 0}main,header>div{width:min(1110px,94%);margin:auto}
h1,h2,p{margin:0}h1{font-size:clamp(27px,3.4vw,40px);line-height:1.17;letter-spacing:-.033em;margin:9px 0}
header p{color:#dceceb}small{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.08em}
header small{color:#f8d89b}.gain{color:#00695e}.loss{color:#a23620}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}
.cards>div,section{background:white;border:1px solid #d5dfda;padding:18px;border-radius:14px}
.cards>div:last-child{background:#ffece1;border-color:#ebc3ad}
strong{display:block;font-size:31px;letter-spacing:-.03em}section{margin-bottom:16px;padding:clamp(11px,2vw,22px)}
h2{font-size:22px;letter-spacing:-.02em}p,.cards span,footer{font-size:14px;color:#465f60}
section p{margin-top:6px}nav,#readout{display:flex;gap:8px 20px;align-items:center;flex-wrap:wrap}
nav{margin-top:13px}label{display:flex;align-items:center;gap:6px;cursor:pointer;color:var(--line);font-weight:650}
input{accent-color:var(--line,#006e69);margin:0}input[type=checkbox]{width:17px;height:17px}
.shade{display:inline-block;background:#fff0cd;padding:3px 8px;color:#75500c;font-size:13px;border-radius:4px}
svg{display:block;width:100%;font:12px system-ui;fill:#455f60;touch-action:pan-y;cursor:crosshair}
input[type=range]{display:block;width:calc(100% - 64px);margin:0 12px 10px 52px;cursor:pointer}
#readout{background:#f0f5f3;border-radius:8px;padding:10px 14px;min-height:43px}
.scroll{overflow:auto;margin:13px 0 8px}table{border-collapse:separate;border-spacing:0;width:100%;font-size:14px}
td,th{text-align:right;padding:9px;border-bottom:1px solid #dde5e2;white-space:nowrap}
th:first-child{text-align:left}thead th{background:#1d4143;color:white;font-size:13px}
tbody th{background:white;font-weight:600;position:sticky;left:0}.selected>*{background:#fff0cd;font-weight:700}
footer{padding:0 4px 32px}
@media(max-width:960px){.cards{grid-template-columns:repeat(2,1fr)}.cards>div{padding:12px}}
@media(max-width:640px){.cards{gap:7px}.cards span{font-size:12px;display:block}small{font-size:10px}strong{font-size:25px}
table{font-size:13px}th:first-child{min-width:123px;max-width:155px;white-space:normal}nav{gap:10px}label{font-size:13px}}
</style>
<header><div><small>Gold · XAUUSD-STDc · 1 minute · 2026 · Simulated</small>
<h1>Round 9 gained in development and lost on every other sample</h1>
<p>Ten rounds · $1,000 starting balance · 0.10% risk per ticket · 500× leverage · No live trades</p></div></header>
<main><div class="cards">${highlights}</div>
<section><h2>End-of-day balances · 231 broker sessions</h2>
<p>Feb 2 – Dec 22 · One continuous simulation per line at base costs. Move over the plot or use the slider to inspect a date.</p>
<nav aria-label="Balance lines">${controls}<span class="shade">Development · Sep 7 – Nov 30</span></nav>
<svg id="plot" role="img" aria-label="Simulated USD balances with development shaded amber"></svg>
<input type="range" id="cursor" min="0" max="${dates.length-1}" value="${dates.length-1}" aria-label="Trading date">
<div id="readout" aria-live="polite"></div>
<p>Round 19 is the original control. Local 15 adds 15-minute range reversals. Trailing adds a moving stop. The chart shows closing balances. Reported drawdowns include open positions and conservative intraminute extremes.</p></section>
<section><h2>Round 9 failed validation</h2>
<p>Each row restarts at $1,000. The tick dates overlap December and the second provider covers part of the earlier broker period. Do not sum these rows.</p>
<div class="scroll" tabindex="0"><table><thead><tr><th>Sample</th><th>Days</th><th>Trades</th><th>Base net</th><th>Stress net</th><th>Wider net</th><th>Base drawdown</th></tr></thead>
<tbody>${checks}</tbody></table></div>
<p>Delaying tick entry by one second produced ${net(groups.ticks.delay.net_usd)} across ${groups.ticks.delay.closed} trades. All four newer days together produced ${net(groups.new.base.net_usd)}. Four days alone cannot establish a lasting result.</p></section>
<section><h2>Ten development rounds · 61 broker sessions</h2>
<p>Round 9 combined morning range failures and afternoon reversals after sharp moves. It had the highest minimum net profit across three cost models among eligible rounds.</p>
<div class="scroll" tabindex="0"><table><thead><tr><th>Technique</th><th>Trades/day</th><th>Base net</th><th>Stress net</th><th>Wider net</th><th>Worst drawdown</th><th>Eligible</th></tr></thead>
<tbody>${trials}</tbody></table></div>
<p>Eligibility required at least two trades per day on average, 30 active days, both directions, a gain in each base month, a gain under each cost setting and no more than 2% equity drawdown under any setting.</p></section>
<footer><b>Costs and limits.</b> Broker bars assume $0.22 spread per ounce, recorded ticks use bid and ask, and Twelve Data assumes $0.37. Base costs include $0.10 slippage per fill and a $0.07 round-trip fee per ounce. Stress doubles slippage and fees. Wider uses a $0.32 spread on broker bars with base costs. These historical simulations offer no guarantee of future profits.</footer></main>
<script>(${dashboard.toString()})(${JSON.stringify({dates,values,colors,labels,start,end})})</script></html>\n`
fs.writeFileSync(path.join(folder, 'comparison.html'), html)
