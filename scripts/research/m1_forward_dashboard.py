"""Build a self-contained, offline chart of simulated session-end balances."""
import json


def build(dest,summary,daily,resets=None):
    payload = json.dumps(dict(rows=summary,daily=daily,reset=resets),allow_nan=False,
                         separators=(",",":")).replace("<",r"\u003c")
    nav = ('<a href="REPORT.md">Rehearsal report</a> &nbsp; <a href="historical-check.csv">Results CSV</a>'
           if resets is not None else '<a href="summary.csv">Summary</a> &nbsp; <a href="daily.csv">Daily results</a>')
    page = HTML.replace("__LINKS__",nav).replace("__PAYLOAD__",payload)
    (dest/"index.html").write_text(page,encoding="utf8")


HTML = r"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>GoldLogic | Continuous account replay</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
*{box-sizing:border-box}body{background:#f2f5f0;color:#183538;font:15px/1.45 system-ui,sans-serif;margin:0;font-variant-numeric:tabular-nums}
main{max-width:1060px;margin:auto;padding:24px 18px}header,.split{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center}
header{font-size:13px;font-weight:700}a{color:#145851}h1{letter-spacing:-.04em;font-size:clamp(26px,4.4vw,37px);margin:16px 0 3px}
p{margin:.35rem 0}.sub{color:#506465;font-size:14px}.notice{margin:17px 0;background:#fff4df;border-left:4px solid #b97217;padding:10px 13px;color:#774400}
section{padding:18px 20px;margin:14px 0;background:#fff;border:1px solid #d9e3da;border-radius:14px}
h2{margin:0;font-size:19px}select{font:inherit;font-weight:650;color:#133c40;border:1px solid #b0c7bd;border-radius:8px;padding:6px;max-width:100%;background:white}
#legend{display:flex;flex-wrap:wrap;gap:20px;color:#365255;margin:13px 0 0;font-size:13px}
.key:before{content:"";display:inline-block;width:26px;vertical-align:middle;border-top:3px solid #007b69;margin-right:6px}
.alt:before{border-top:3px dashed #ba6712}
svg{width:100%;display:block;min-height:116px}input{width:100%;accent-color:#007b69;margin:5px 0 6px;cursor:pointer}
#inspect{background:#123d40;color:white;border-radius:9px;padding:12px 16px;display:flex;gap:15px;justify-content:space-between;flex-wrap:wrap}
#inspect span{font-size:12px;color:#cce1db;display:block}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;margin:8px 0;white-space:nowrap;font-size:14px}
td,th{padding:10px 8px;text-align:right;border-bottom:1px solid #e5ece6}th{color:#3f5858;font-size:12px}td:first-child,th:first-child{text-align:left}
tr.active{background:#e8f5f0}button{border:0;background:transparent;color:#115b54;font:inherit;font-weight:700;cursor:pointer;padding:0}
.neg{color:#9d362c}.pos{color:#006a58}
@media(max-width:600px){main{padding:15px 9px}section{padding:11px}#inspect{gap:10px;font-size:14px}.sub{font-size:13px}svg{min-height:100px}}
</style><main>
<header><span>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc</span><nav id="links">__LINKS__</nav></header>
<h1>What changed when the account carried over?</h1><p class="sub" id="period"></p>
<p class="notice" id="notice"></p>
<section><div class="split"><h2>Session-end balance</h2><select id="case" aria-label="Strategy and quote policy"></select></div>
<div id="legend"><span class="key">Continuous account</span></div>
<svg id="chart" viewBox="0 0 932 218" role="img" aria-label="Balance over broker sessions"></svg>
<input id="day" type="range" min="1" step="1" aria-label="Inspect broker session">
<div id="inspect" aria-live="polite"></div><p class="sub" id="hint"></p></section>
<section><h2>Four fixed setups</h2><div class="scroll"><table><thead id="head"></thead><tbody id="results"></tbody></table></div>
<p class="sub">All net results include modeled costs. Equity drawdown includes open positions. The main simulation checks prices after 150 ms and models 250 ms in transit. Recheck adds 150 ms for a refreshed request. Stress doubles fees and slippage.</p></section>
<p class="sub">Each setup starts with $1,000 at 1:500 modeled leverage. The chart uses closed balances. Delays are assumptions. No broker orders were placed. Fewer than 20 trades falls below the study’s minimum for a comparison.</p></main>
<script>
const {rows,daily,reset}=__PAYLOAD__,el=id=>document.getElementById(id),sel=el('case'),slider=el('day');
const names=['Daily pause','Skip large candles','Daily pause, tighter refresh','Avoid chop, tighter refresh'];
const tag=r=>r.code+' / '+r.policy, usd=v=>(v<0?'−':'')+'$'+Math.abs(v).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const dates=daily.filter(t=>tag(t)===tag(rows[0])).map(t=>t.date);
el('period').textContent=dates[0]+' to '+dates.at(-1)+'  ·  '+dates.length+' broker sessions  ·  Offline quote replay';
el('notice').textContent=reset?'Historical rehearsal only. The orange line adds results from separate $1,000 accounts that reset every day. It cannot represent a running account.':'Offline replay of demo quotes. Each account carries its balance and loss streak across sessions.';
if(reset)el('legend').innerHTML+='<span class="key alt">Sum of separate daily tests plus $1,000</span>';
el('hint').textContent='Move the slider to inspect a date. The first trade’s planned risk reflects the loss streak carried into that day.';
sel.innerHTML=rows.map((r,i)=>'<option value="'+i+'">'+tag(r)+' · '+names[i]+'</option>').join('');
slider.max=dates.length;slider.value=reset?dates.indexOf('2026-12-14')+1:dates.length;
el('head').innerHTML='<tr><th>Setup</th><th>Trades</th><th>Net</th><th>End</th><th>Max DD</th><th>Recheck</th><th>Stress</th>'+(reset?'<th>Daily reset sum</th>':'')+'</tr>';
const cell=x=>'<td class="'+(x<0?'neg':'pos')+'">'+usd(x)+'</td>';
function draw(){
 const r=rows[+sel.value],match=t=>tag(t)===tag(r),items=daily.filter(match),n=+slider.value,t=items[n-1];
 const live=[1000,...items.map(a=>a.ending)],alt=[1000];
 if(reset)reset.filter(match).forEach(z=>alt.push(alt.at(-1)+z.reset_net));
 const step=Math.max(10,10*Math.ceil(Math.max(...live.concat(alt).map(x=>Math.abs(x-1000)))/20));
 const x=i=>74+828*i/items.length,y=v=>99-40*(v-1000)/step;
 let content='';
 for(let k=-2;k<=2;k++){const v=1000+k*step;content+='<path d="M74 '+y(v)+'H902" stroke="'+(k?'#dfe8e1':'#8eaaa1')+'"/><text x="65" y="'+(y(v)+5)+'" fill="#536762" text-anchor="end">$'+v+'</text>'}
 content+='<path d="M'+x(n)+' 10V190" stroke="#91aaa5" stroke-dasharray="3 3"/>';
 function line(values,c,dash){
  content+='<polyline fill="none" stroke="'+c+'" stroke-width="3" stroke-dasharray="'+dash+'" points="'+values.map((v,i)=>x(i)+','+y(v)).join(' ')+'"/><circle fill="'+c+'" cx="'+x(n)+'" cy="'+y(values[n])+'" r="5"/>';
 }
 if(reset)line(alt,'#ba6712','7 5');line(live,'#007b69','none');
 content+='<g fill="#516967"><text x="74" y="210">Start</text><text x="902" y="210" text-anchor="end">'+dates.at(-1)+'</text></g>';
 el('chart').innerHTML=content;
 const pairs=[['Session',t.date],['Trades',t.trades],['First risk',t.trades?t.first_risk_pct+'%':'—'],['Day net',usd(t.net)],['Balance',usd(t.ending)]];
 if(reset)pairs.push(['Daily reset line',usd(alt[n])]);
 el('inspect').innerHTML=pairs.map(([k,v])=>'<div><span>'+k+'</span><strong>'+v+'</strong></div>').join('');
 el('results').innerHTML=rows.map((a,i)=>'<tr class="'+(match(a)?'active':'')+'"><td><button data-i="'+i+'">'+tag(a)+'</button></td><td>'+a.trades+'</td>'+cell(a.net)+'<td>'+usd(a.balance)+'</td><td>'+a.equity_dd_pct.toFixed(2)+'%</td>'+cell(a.recheck)+cell(a.stress)+(reset?cell(a.reset_net):'')+'</tr>').join('');
}
el('results').onclick=e=>{if(e.target.dataset.i!==undefined){sel.value=e.target.dataset.i;draw()}};
sel.onchange=slider.oninput=draw;draw();
</script></html>"""
