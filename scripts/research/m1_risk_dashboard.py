"""Build the standalone MT5 risk comparison from the study summary."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-risk-mt5-2026-12-26"
RISKS = (.5, .75, 1., 1.5, 2.)
FIELDS = ("risk_pct base_net dd_pct trades peak_open combined_pct margin_pct worst_day worst_trade_pct "
          "stress_net stress_dd wide_net omit_net median2 worst2 best2 losing2 doubled2 tick_net preflight_net").split()


def render(rows):
    results = {}
    for row in rows:
        numbers = {k: float(row[k]) for k in FIELDS}
        key = numbers["risk_pct"], row["test"]
        if key in results or not all(math.isfinite(n) for n in numbers.values()):
            raise ValueError(f"Invalid or duplicate result for {key}")
        results[key] = dict(test=row["test"], **numbers)
    order = [(risk, test) for risk in RISKS for test in ("L21", "WF1")]
    if set(results) != set(order):
        raise ValueError("Expected one L21 and one WF1 result per risk setting")
    data = json.dumps([results[k] for k in order], separators=(",", ":"))
    return PAGE.replace("__DATA__", data)


def build():
    with (DOC / "summary.csv").open(encoding="utf-8-sig", newline="") as source:
        page = render(csv.DictReader(source))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Risk per trade</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:#173336;background:#f3f5f1;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1140px;margin:auto;padding:24px}
header,nav,.tabs,.row,.legend{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.row{justify-content:space-between}
header{font-size:13px;font-weight:650}header strong{font-size:12px;letter-spacing:.09em}
header strong:before{content:"";display:inline-block;vertical-align:-2px;width:8px;height:13px;background:#ae7416;transform:skewX(-14deg);margin-right:9px}
a{color:#11635c;text-underline-offset:3px}
h1{font-size:clamp(27px,4vw,38px);letter-spacing:-.04em;margin:18px 0 4px;line-height:1.15}
p{margin:6px 0;color:#445e60}
.alert{font-size:14px;color:#704914;border-left:3px solid #bb852d;padding-left:10px}
.tabs{gap:3px;padding:4px;border-radius:11px;background:#e1e8e4;margin:17px 0 12px;width:fit-content}
button,select{font:inherit;cursor:pointer;color:inherit}
button{background:none;border:0}
.tabs button{font-size:14px;font-weight:600;border-radius:8px;padding:7px 13px}
.tabs button:hover{background:white}.tabs button[aria-pressed=true]{color:white;background:#173f40}
button:focus-visible,select:focus-visible,a:focus-visible,.scroll:focus-visible{outline:3px solid #c28618;outline-offset:-2px}
section{background:white;border:1px solid #d7dfd9;border-radius:14px;overflow:hidden}
.inner{padding:14px 18px 10px}
label{font-weight:600;font-size:13px}
select{padding:6px 10px;border:1px solid #b8c8c4;background:white;border-radius:8px;margin-left:6px;font-size:15px}
.legend{font-size:13px}.dot{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
.L21{background:#0d8273}.WF1{background:#c78319}
#context{font-size:14px;margin:8px 0 10px}
.pair,.axis{display:grid;grid-template-columns:80px minmax(70px,1fr) 104px;align-items:center;gap:10px}
.pair{padding:4px 0;border-top:1px solid #eaf0ec}
.axis{font-size:11px;color:#4a6262;padding-bottom:5px}
.axis span:last-child,.values{text-align:right}
.scale{position:relative;height:17px}.scale span{position:absolute}
.scale span:last-child{right:0}
.track{position:relative;height:35px;background:#f4f7f4;border-radius:4px;overflow:hidden}
.track i{position:absolute;height:12px;top:4px;border-radius:2px}
.track i.WF1{top:19px}.track b{position:absolute;top:0;height:100%;border-left:1px solid #638281}
.track b.goal{border-color:#6b4b0a;border-style:dashed;border-width:0 0 0 2px}
.pair strong{font-size:14px}.values{font-size:13px;line-height:1.4;font-weight:650}
.values div:first-child{color:#086c60}.values div:last-child{color:#8a570c}
.note,footer{font-size:13px;color:#476062}
.note{margin:8px 0 2px}
.scroll{overflow:auto}
table{border-spacing:0;min-width:745px;width:100%;font-size:14px}
th,td{text-align:right;white-space:nowrap;padding:7px 12px;border-bottom:1px solid #e5ebe8}
th:first-child{position:sticky;left:0;text-align:left;background:white;box-shadow:1px 0 #e5ebe8}
thead th,thead th:first-child{background:#edf2f0;font-size:12px}
thead th{padding:0}thead button{width:100%;text-align:right;padding:10px 12px;font-weight:650;text-decoration:underline;text-decoration-style:dotted;text-underline-offset:3px}
thead button:hover,thead button[aria-pressed=true]{background:#cee6df;color:#124c41}
tbody tr:nth-child(even)>*{border-bottom:2px solid #d5e1dd}
td.selected{background:#edf7f3;font-weight:650}tbody tr:hover>*{background:#e7f3ef}
th em{display:inline-block;min-width:55px;font-weight:500;font-style:normal}
.loss{color:#9a342e}
footer{margin-top:14px}
@media(max-width:700px){
main{padding:17px 10px}.tabs button{padding:7px 8px;font-size:13px}
.inner{padding:12px}.pair,.axis{grid-template-columns:54px minmax(60px,1fr) 80px;gap:6px}
.values,.pair strong{font-size:12px}.scale{font-size:10px}
th,td,thead button{padding:7px 8px}th em{min-width:46px}.row{gap:8px}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="summary.csv">Results CSV</a></nav></header>
<h1>How higher risk changes gold trading results</h1>
<p>$1,000 starting balance · Five planned risk levels per ticket · L21 and the fixed WF1 monthly selection schedule</p>
<p class="alert">Historical simulation only. Several tickets can be open together, and actual losses can exceed the planned amount. No live settings changed.</p>
<noscript>Open the CSV above for all results, or enable JavaScript to compare scenarios.</noscript>
<div class="tabs" role="group" aria-label="Comparison">
<button data-view="base">Profit &amp; drawdown</button>
<button data-view="exposure">Exposure</button>
<button data-view="costs">Stress tests</button>
<button data-view="windows">Two-month target</button>
<button data-view="ticks">Recorded quotes</button>
</div>
<section>
<div class="inner">
<div class="row">
<label>Chart <select id="metric"></select></label>
<div class="legend"><span><i class="dot L21"></i>L21 reference</span><span><i class="dot WF1"></i>WF1 monthly</span></div>
</div>
<p id="context"></p>
<div id="chart" aria-live="polite"></div>
<p class="note" id="note"></p>
</div>
<div class="scroll" tabindex="0" role="region" aria-label="Scrollable comparison table">
<table aria-label="Results at each risk level">
<thead id="head"></thead><tbody id="body"></tbody>
</table></div>
</section>
<footer>
<p>Select any result heading to change the chart. All dollar results are in USD after modeled trading costs. Dates follow the broker clock.</p>
<p>These MT5 prices have been used in earlier studies. There is no independent holdout. Past results do not establish a safe sizing level or forecast returns.</p>
</footer>
</main>
<script>
const rows=__DATA__, el=id=>document.getElementById(id);
const metric=el('metric'), tabs=[...document.querySelectorAll('[data-view]')];
const labels={
 base_net:'Net profit',dd_pct:'Max drawdown',trades:'Trades',peak_open:'Peak open',combined_pct:'Peak risk',margin_pct:'Peak margin',
 worst_day:'Worst day',worst_trade_pct:'Worst trade',stress_net:'Double costs',stress_dd:'Stress drawdown',wide_net:'Wide spread',
 omit_net:'Skip Mar 18–19',median2:'Median end',worst2:'Worst end',best2:'Best end',losing2:'Losing',doubled2:'Doubled',
 tick_net:'Immediate',preflight_net:'Quote check'
};
const views={
 base:[['base_net','dd_pct','worst_day','worst_trade_pct','trades'],
 '231 sessions from February 2 to December 22, 2026. Maximum drawdown measures the largest peak-to-trough decline in simulated equity.'],
 exposure:[['combined_pct','margin_pct','peak_open','worst_trade_pct','dd_pct'],
 'Peak risk combines the original stop budgets of open tickets as a percentage of capital at entry. Peak margin measures margin used relative to equity. Peak open counts simultaneous positions.'],
 costs:[['stress_net','stress_dd','wide_net','omit_net','base_net'],
 'Double costs applies twice the usual slippage and fees. Stress drawdown belongs to that run. Separate replays widen the spread from $0.22 to $0.32 per ounce or skip March 18–19 entries.'],
 windows:[['median2','worst2','best2','losing2','doubled2'],
 '189 overlapping two-month windows start at $1,000 each. Losing counts endings below $1,000. Doubled counts endings at or above $2,000. Overlap prevents interpreting these counts as independent odds.'],
 ticks:[['tick_net','preflight_net'],
 'Both runs use 15 recorded sessions from December 4 to 24, 2026. The quote check requires an unchanged bid and ask after 150 ms, then adds 250 ms of simulated transmission time.']
};
const isCount=k=>['peak_open','trades','losing2','doubled2'].includes(k);
const isWindow=k=>['median2','worst2','best2'].includes(k);
const isPct=k=>k.endsWith('_pct')||k==='stress_dd';
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
function format(k,v){
 if(isCount(k))return String(v);
 if(isPct(k))return v.toFixed(2)+'%';
 return usd.format(v);
}
let view='base';
function draw(){
 const [keys,context]=views[view],key=metric.value;
 const finish=isWindow(key),base=finish?1000:0,values=rows.map(r=>r[key]);
 const low=Math.min(base,...values),high=Math.max(base,finish?2000:base,...values);
 const pad=(high-low||1)*.02,left=low-pad,right=high+pad;
 const x=v=>100*(v-left)/(right-left);
 const bar=r=>{
  const start=Math.min(x(base),x(r[key])),width=Math.abs(x(base)-x(r[key]));
  return '<i class="'+r.test+'" style="left:'+start+'%;width:'+width+'%"></i>';
 };
 const guide='<b style="left:'+x(base)+'%"></b>'+(finish?'<b class="goal" style="left:'+x(2000)+'%"></b>':'');
 let html='<div class="axis"><span>Risk</span><div class="scale"><span style="left:2%">'+format(key,low)+'</span><span style="right:2%">'+(high===low?'':format(key,high))+'</span></div><span>'+labels[key]+'</span></div>';
 for(let i=0;i<rows.length;i+=2){
  const a=rows[i],b=rows[i+1];
  html+='<div class="pair"><strong>'+format('risk_pct',a.risk_pct)+'</strong><div class="track" aria-hidden="true">'+bar(a)+bar(b)+guide+'</div><div class="values"><div>'+format(key,a[key])+'</div><div>'+format(key,b[key])+'</div></div></div>';
 }
 el('chart').innerHTML=html;
 el('context').textContent=context;
 el('note').textContent=finish?'Bars start at $1,000. The dashed line marks the $2,000 target.':'Each pair shows L21 above WF1. Risk is the planned stop budget per trade.';
 el('head').innerHTML='<tr><th scope="col">Risk · Rule</th>'+keys.map(k=>'<th scope="col"><button data-key="'+k+'" aria-pressed="'+(key===k)+'">'+labels[k]+'</button></th>').join('')+'</tr>';
 el('body').innerHTML=rows.map(r=>{
  const title='<th scope="row"><em>'+format('risk_pct',r.risk_pct)+'</em><i class="dot '+r.test+'"></i>'+r.test+'</th>';
  return '<tr>'+title+keys.map(k=>{
   const n=r[k],loss=(n<(isWindow(k)?1000:0));
   return '<td class="'+(k===key?'selected ':'')+(loss?'loss':'')+'">'+format(k,n)+(['losing2','doubled2'].includes(k)?' / 189':'')+'</td>';
  }).join('')+'</tr>';
 }).join('');
}
function switchView(name){
 view=name;
 tabs.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));
 metric.innerHTML=views[view][0].map(k=>'<option value="'+k+'">'+labels[k]+'</option>').join('');
 metric.value=views[view][0][0];
 draw();
}
tabs.forEach(t=>t.addEventListener('click',()=>switchView(t.dataset.view)));
metric.addEventListener('change',draw);
el('head').addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button)return;
 metric.value=button.dataset.key;
 draw();
 el('head').querySelector('[data-key="'+metric.value+'"]').focus({preventScroll:true});
});
switchView('base');
</script></body></html>"""


if __name__ == "__main__":
    build()
