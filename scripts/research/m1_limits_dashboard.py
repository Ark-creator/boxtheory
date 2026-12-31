"""Build the standalone MT5 portfolio and daily limit comparison from the study summary."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-limits-mt5-2026-12-26"
POLICIES = ("Base", "Combined", "Daily", "Both", "Flex", "Buffer")
FIELDS = ("base_net dd_pct trades peak_open combined_pct margin_pct worst_day worst_day_pct "
          "worst_trade_pct blocked_open blocked_day resized days_below_floor "
          "stress_net stress_dd wide_net omit_net median2 worst2 best2 losing2 doubled2 tick_net preflight_net").split()


def render(rows):
    results = {}
    for row in rows:
        numbers = {k: float(row[k]) for k in FIELDS}
        key = row["policy"], row["test"]
        if key in results or not all(math.isfinite(n) for n in numbers.values()):
            raise ValueError(f"Invalid or duplicate result for {key}")
        results[key] = dict(policy=row["policy"], test=row["test"], **numbers)
    order = [(policy, test) for policy in POLICIES for test in ("L21", "WF1")]
    if set(results) != set(order):
        raise ValueError("Expected one L21 and one WF1 result per limit policy")
    data = json.dumps([results[k] for k in order], separators=(",", ":"))
    return PAGE.replace("__DATA__", data)


def build():
    with (DOC / "summary.csv").open(encoding="utf-8-sig", newline="") as source:
        page = render(csv.DictReader(source))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Daily and portfolio risk limits</title>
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
.pair,.axis{display:grid;grid-template-columns:102px minmax(70px,1fr) 110px;align-items:center;gap:10px}
.pair{padding:4px 0;border-top:1px solid #eaf0ec}
.axis{font-size:11px;color:#4a6262;padding-bottom:5px}
.axis span:last-child,.values{text-align:right}
.scale{position:relative;height:17px}.scale span{position:absolute}
.scale span:last-child{right:0}
.track{position:relative;height:35px;background:#f4f7f4;border-radius:4px;overflow:hidden}
.track i{position:absolute;height:12px;top:4px;border-radius:2px}
.track i.WF1{top:19px}.track b{position:absolute;top:0;height:100%;border-left:1px solid #638281}
.track b.goal{border-color:#6b4b0a;border-style:dashed;border-width:0 0 0 2px}
.pair button{font-size:14px;font-weight:650;text-align:left;padding:6px 4px;border-radius:6px}
.pair button:hover,.pair button[aria-pressed=true]{background:#cde9df;color:#074d42}
.compare{display:grid;grid-template-columns:1fr 175px 175px;gap:14px;align-items:center;background:#163f40;color:white;padding:14px 16px}
.compare label{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
.compare p{color:#def1eb;font-size:13px;margin:5px 0 0}
.compare div+div{padding-left:14px;border-left:1px solid #ffffff40}
.compare b{font-size:20px;display:block}
.compare small{color:#cde4df;font-size:12px}
.compare select{color:#173336;padding:3px 6px}
.compare span{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#f9cd79}
tr.emphasis th{color:#08483e;background:#dfefe8}
.values{font-size:13px;line-height:1.4;font-weight:650}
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
th em{display:inline-block;min-width:85px;font-weight:500;font-style:normal}
.loss{color:#9a342e}
footer{margin-top:14px}
@media(max-width:700px){
main{padding:17px 10px}.tabs button{padding:7px 8px;font-size:13px}
.inner{padding:12px}.pair,.axis{grid-template-columns:76px minmax(60px,1fr) 75px;gap:6px}
.values,.pair button{font-size:12px}
.compare{grid-template-columns:1fr 1fr;gap:10px}.compare div:first-child{grid-column:1/-1}
.compare div+div{padding-left:8px}.compare b{font-size:18px}.scale{font-size:10px}
th,td,thead button{padding:7px 8px}th em{min-width:70px;font-size:12px}.row{gap:8px}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="summary.csv">Results CSV</a></nav></header>
<h1>How daily and portfolio limits change gold trades</h1>
<p>$1,000 starting balance · 1% planned risk per full ticket · Six policies for L21 and the fixed WF1 monthly schedule</p>
<p class="alert">Offline research only. The limits control new entries. Gaps and execution costs can still push losses beyond the planned budget.</p>
<noscript>Open the CSV above for all results, or enable JavaScript to compare scenarios.</noscript>
<div class="tabs" role="group" aria-label="Comparison">
<button data-view="base">Profit &amp; drawdown</button>
<button data-view="daily">Daily limits</button>
<button data-view="exposure">Open risk</button>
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
<div class="compare">
<div><label>Compare with Base <select id="policy"></select><span id="primary"></span></label><p id="detail"></p></div>
<div id="first"></div><div id="second"></div>
</div>
<div class="scroll" tabindex="0" role="region" aria-label="Scrollable comparison table">
<table aria-label="Results by policy and strategy">
<thead id="head"></thead><tbody id="body"></tbody>
</table></div>
</section>
<footer>
<p>Select a policy to compare its results with Base. Select a result heading to change the chart. All dollar results include modeled costs. Dates follow the broker clock.</p>
<p>Every policy stops new entries after three losing exits in a day. A combined limit skips a full entry if total planned risk on open trades would exceed 2%. A daily limit uses the day’s realized net result and reserves the planned stop risk on open trades.</p>
<p>These MT5 prices have been used in earlier studies. There is no independent holdout. Past results do not establish a safe sizing level or forecast returns.</p>
</footer>
</main>
<script>
const rows=__DATA__, el=id=>document.getElementById(id);
const metric=el('metric'), tabs=[...document.querySelectorAll('[data-view]')];
const policy=el('policy');
const policies={
 Base:'The reference keeps the three-loss stop with no additional daily or combined cap.',
 Combined:'Cap combined open risk at 2%. No additional daily loss limit.',
 Daily:'Apply a 2% daily loss budget. No additional combined risk cap.',
 Both:'Cap combined open risk and the daily loss budget at 2% each. Skip trades that do not fit.',
 Flex:'Use both 2% limits. Reduce a trade to fit the remaining daily budget when possible.',
 Buffer:'Cap combined open risk at 2% and daily loss at 1.8%. Reduce a trade to fit the remaining daily budget when possible.'
};
policy.innerHTML=Object.keys(policies).map(p=>'<option>'+p+'</option>').join('');
policy.value='Both';
const labels={
 base_net:'Net profit',dd_pct:'Max drawdown',trades:'Trades',peak_open:'Peak open',combined_pct:'Peak risk',margin_pct:'Peak margin',
 worst_day:'Worst day',worst_trade_pct:'Worst trade',stress_net:'Double costs',stress_dd:'Stress drawdown',wide_net:'Wide spread',
 omit_net:'Skip Mar 18–19',median2:'Median end',worst2:'Worst end',best2:'Best end',losing2:'Losing',doubled2:'Doubled',
 tick_net:'Immediate',preflight_net:'Quote check',worst_day_pct:'Worst day %',blocked_open:'Open skips',
 blocked_day:'Daily skips',resized:'Reduced size',days_below_floor:'Days below floor'
};
const views={
 base:[['base_net','dd_pct','worst_day','worst_day_pct','worst_trade_pct','trades'],
 '231 sessions from February 2 to December 22, 2026. Maximum drawdown measures the largest peak-to-trough decline in simulated equity.'],
 daily:[['days_below_floor','worst_day_pct','blocked_day','resized','worst_day'],
 'Days below floor counts closes with a realized loss greater than 2% of day-start capital, or 1.8% for Buffer. Base and Combined use 2% for comparison only. Daily skips and reduced sizes count entries affected by the daily rule.'],
 exposure:[['combined_pct','margin_pct','peak_open','blocked_open','trades'],
 'Peak risk combines the original stop budgets of open tickets as a percentage of capital at entry. Peak margin measures margin used relative to equity. Peak open counts simultaneous positions. Open skips count entries blocked by the combined risk cap.'],
 costs:[['stress_net','stress_dd','wide_net','omit_net','base_net'],
 'Double costs applies twice the usual slippage and fees. Stress drawdown belongs to that run. Separate replays widen the spread from $0.22 to $0.32 per ounce or skip March 18–19 entries.'],
 windows:[['median2','worst2','best2','losing2','doubled2'],
 '189 overlapping two-month windows start at $1,000 each. Losing counts endings below $1,000. Doubled counts endings at or above $2,000. Overlap prevents interpreting these counts as independent odds.'],
 ticks:[['tick_net','preflight_net'],
 'Both runs use 15 recorded sessions from December 4 to 24, 2026. The quote check requires an unchanged bid and ask after 150 ms, then adds 250 ms of simulated transmission time.']
};
const isCount=k=>['peak_open','trades','losing2','doubled2','blocked_day','blocked_open','resized','days_below_floor'].includes(k);
const isWindow=k=>['median2','worst2','best2'].includes(k);
const isPct=k=>k.endsWith('_pct')||k==='stress_dd';
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
function format(k,v){
 if(isCount(k))return String(v);
 if(isPct(k))return v.toFixed(2)+'%';
 return usd.format(v);
}
function compare(key){
 const current=policy.value;
 el('detail').textContent=policies[current];
 el('primary').textContent=current==='Both'?'Primary test':'';
 ['first','second'].forEach((id,i)=>{
  const control=rows[i],row=rows.find(r=>r.test===control.test&&r.policy===current);
  const diff=row[key]-control[key], sign=diff<0?'−':diff>0?'+':'';
  const value=isPct(key)?Math.abs(diff).toFixed(2)+' pp':format(key,Math.abs(diff));
  el(id).innerHTML='<small>'+control.test+' · '+labels[key]+'</small><b>'+sign+value+'</b><small>Base '+format(key,control[key])+'</small>';
 });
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
 let html='<div class="axis"><span>Policy</span><div class="scale"><span style="left:2%">'+format(key,low)+'</span><span style="right:2%">'+(high===low?'':format(key,high))+'</span></div><span>'+labels[key]+'</span></div>';
 for(let i=0;i<rows.length;i+=2){
  const a=rows[i],b=rows[i+1];
  html+='<div class="pair"><button data-policy="'+a.policy+'" aria-pressed="'+(a.policy===policy.value)+'">'+a.policy+'</button><div class="track" aria-hidden="true">'+bar(a)+bar(b)+guide+'</div><div class="values"><div>'+format(key,a[key])+'</div><div>'+format(key,b[key])+'</div></div></div>';
 }
 el('chart').innerHTML=html;
 compare(key);
 el('context').textContent=context;
 el('note').textContent=finish?'Bars start at $1,000. The dashed line marks the $2,000 target.':'Each pair shows L21 above WF1. The comparison below shows changes from Base. Percentage differences use percentage points (pp).';
 el('head').innerHTML='<tr><th scope="col">Policy · Rule</th>'+keys.map(k=>'<th scope="col"><button data-key="'+k+'" aria-pressed="'+(key===k)+'">'+labels[k]+'</button></th>').join('')+'</tr>';
 el('body').innerHTML=rows.map(r=>{
  const title='<th scope="row"><em>'+r.policy+'</em><i class="dot '+r.test+'"></i>'+r.test+'</th>';
  return '<tr class="'+(r.policy===policy.value?'emphasis':'')+'">'+title+keys.map(k=>{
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
policy.addEventListener('change',draw);
el('chart').addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button)return;
 policy.value=button.dataset.policy;
 draw();
 el('chart').querySelector('[data-policy="'+policy.value+'"]').focus({preventScroll:true});
});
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
