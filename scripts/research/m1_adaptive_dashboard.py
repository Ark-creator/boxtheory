"""Build a single offline HTML comparison of the adaptive risk studies."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-adaptive-mt5-2026-12-26"
CODES = ("Base", *(f"R{i:02}" for i in range(1, 11)))
FIELDS = ("base_net dd_pct trades buys sells per_day combined_pct worst_day_pct positive_weeks "
          "negative_weeks flat_weeks week_count worst_week_usd median_week_usd stress_net "
          "stress_dd wide_net omit_net late_net tick_net wire_net check_net preflight_net "
          "preflight_trades prior_net recent_net").split()


def render(rows):
    cases = {}
    for row in rows:
        key = row["code"], row["test"]
        numbers = {name: float(row[name]) for name in FIELDS}
        passed = str(row["passed"]).lower()
        if key in cases or passed not in ("true", "false") or not all(map(math.isfinite, numbers.values())):
            raise ValueError(f"Duplicate or invalid adaptive result for {key}")
        cases[key] = dict(code=row["code"], test=row["test"], description=row["description"],
                          passed=passed == "true", **numbers)
    keys = [(code, test) for code in CODES for test in ("L21", "WF1")]
    if set(cases) != set(keys):
        raise ValueError("Expected Base and R01–R10 for each of L21 and WF1")
    payload = json.dumps([cases[k] for k in keys], ensure_ascii=False, separators=(",", ":"))
    return HTML.replace("__RESULTS__", payload.replace("<", r"\u003c"))


def build():
    with (DOC / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        page = render(csv.DictReader(stream))
    (DOC / "index.html").write_text(page, encoding="utf-8")


HTML = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Adaptive risk and entries</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:#172f32;background:#f3f5f1;font:15px/1.44 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1230px;margin:auto;padding:24px}
header,nav,.line,.tabs,.legend,label{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.line{justify-content:space-between}
header{font-size:13px;font-weight:650}
header strong{font-size:12px;letter-spacing:.08em}
header strong:before{content:"";display:inline-block;width:8px;height:13px;background:#ae7416;transform:skewX(-15deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,37px);letter-spacing:-.04em;margin:18px 0 6px;line-height:1.14}
p{margin:6px 0;color:#465b5f}
.alert{font-size:14px;color:#704914;border-left:3px solid #bb852d;padding-left:10px;margin-top:9px}
button,select{cursor:pointer;color:inherit;font:inherit}
button{border:0;background:none}
select{background:white;padding:4px 7px;border:1px solid #c8d7d1;border-radius:7px;color:#163c3d;font-size:14px}
button:focus-visible,select:focus-visible,.scroll:focus-visible,a:focus-visible{outline:3px solid #ce911d;outline-offset:-2px}
.tabs{gap:2px;padding:4px;border-radius:11px;background:#e2e8e4}
.tabs button{padding:7px 12px;border-radius:8px;font-size:14px;font-weight:600}
.tabs button:hover{background:white}.tabs button[aria-pressed=true]{color:white;background:#153d40}
.toolbar{margin:16px 0 10px}
.focus{display:flex;align-items:center;gap:16px;color:white;background:#153f41;padding:14px 18px;border-radius:14px 14px 0 0}
.focus>div:first-child{flex:1}
label{gap:8px;font-weight:600;font-size:14px}
#primary{color:#ffde99;font-size:12px}
#description{font-size:13px;color:#e2efec;margin:5px 0 0}
.score{padding-left:16px;border-left:1px solid #ffffff40;min-width:190px}
.score b{display:block;font-size:21px}
.score span,.score small{font-size:12px;color:#e1efec}
.dot{display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:5px}
.L21{background:#0c8275}.WF1{background:#c7851e}
.focus .L21{background:#66d8c9}.focus .WF1{background:#ffc66e}
section{border:1px solid #d7e0dc;border-radius:0 0 14px 14px;background:white;overflow:hidden}
.intro{padding:12px 16px 9px}
.intro p{font-size:14px;margin:6px 0 0}
.legend,.hint,footer{font-size:13px;color:#465e60}
.scroll{overflow:auto;max-height:78vh}
table{width:100%;min-width:950px;border-spacing:0;font-size:14px}
th,td{padding:6px 9px;border-bottom:1px solid #e4e9e6;vertical-align:middle;text-align:right}
thead th{position:sticky;top:0;z-index:2;font-size:12px;white-space:nowrap;padding:0;background:#edf2f0}
thead button{padding:10px 9px;text-align:inherit;width:100%;font-weight:650;text-decoration:underline;text-decoration-style:dotted;text-underline-offset:3px}
thead button[aria-pressed=true],thead button:hover{background:#cde8df;color:#105246}
th:first-child{position:sticky;left:0;z-index:1;text-align:left;width:22%;min-width:185px;box-shadow:1px 0 #e5ebe8}
thead th:first-child{padding-left:15px;z-index:3}
tbody th{background:white;font-size:13px;font-weight:400}
tbody tr:hover>*,tr.current>*{background:#f0f7f4}
tr.current th{box-shadow:inset 4px 0 #118071}
td.selected{background:#edf7f3;font-weight:650}
td:last-child,thead th:last-child button{padding-right:15px}
.pick{display:flex;gap:8px;align-items:center;text-align:left;padding:3px;width:100%}
.pick b{padding:4px;border-radius:5px;background:#e0f0ea;color:#0a584a;min-width:43px;text-align:center}
tbody tr:first-child .pick b{background:#f8edd8;color:#774b10}
.graph{width:22%;min-width:158px;text-align:center}
.lane{height:20px;position:relative}
.lane:before{position:absolute;content:"";top:0;bottom:0;left:var(--zero);width:1px;background:#829a95}
.lane i{position:absolute;top:4px;height:12px;border-radius:3px}
td div{height:20px;line-height:20px;white-space:nowrap}
.tag{font-size:11px;text-align:left;color:#435d5c}
.loss{color:#97352d}.hint{padding:10px 15px;margin:0;background:#fafbf9}
footer{margin-top:14px}
@media(max-width:850px){
main{padding:16px 10px}.line{gap:8px}.tabs button{font-size:13px;padding:7px 8px}
.focus{flex-wrap:wrap;padding:12px;gap:10px}.focus>div:first-child{flex-basis:100%}
.score{flex:1;min-width:130px;padding-left:8px}.score b{font-size:18px}
.intro{padding:11px}th:first-child{min-width:136px;width:15%}
.pick{display:block;font-size:12px}.pick b{display:inline-block;min-width:0;margin-right:4px;padding:2px 4px}
th,td,thead button{padding:6px 7px}.graph{min-width:113px;width:17%}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Test plan</a><a href="summary.csv">Results CSV</a></nav></header>
<h1>Adaptive sizing and gold entries</h1>
<p>10 variations and a baseline · $1,000 starting balance · 1:500 modeled leverage · 231 sessions, February 2 to December 22, 2026</p>
<p class="alert">All historical periods have been used before. There is no independent holdout. These simulations do not establish live profitability.</p>
<noscript>Open the results CSV above or enable JavaScript to compare scenarios.</noscript>
<div class="line toolbar">
<div class="tabs" role="group" aria-label="Results to compare">
<button data-view="main">Performance</button><button data-view="activity">Activity</button>
<button data-view="weeks">Weeks</button><button data-view="stress">Stress tests</button>
<button data-view="quotes">Quote timing</button><button data-view="split">Quote periods</button>
</div>
<div class="tabs" role="group" aria-label="Strategies">
<button data-strategy="Both">Both</button><button data-strategy="L21">L21</button><button data-strategy="WF1">WF1</button>
</div></div>
<div class="focus">
<div><label>Inspect <select id="code"></select><span id="primary"></span></label><p id="description"></p></div>
<div id="L21" class="score"></div><div id="WF1" class="score"></div>
</div>
<section>
<div class="intro">
<div class="line"><label>Chart <select id="metric"></select></label>
<div class="legend"><span><i class="dot L21"></i>L21</span><span><i class="dot WF1"></i>WF1 monthly schedule</span><span id="status" aria-live="polite"></span></div></div>
<p id="context"></p></div>
<div class="scroll" id="scroll" tabindex="0" role="region" aria-label="Scrollable comparison table">
<table aria-label="Results by scenario and strategy"><thead id="head"></thead><tbody id="body"></tbody></table>
</div>
<p class="hint">Select a heading to chart it, or select a scenario to compare it with Base. Bars share one scale and start at zero. A positive difference means the selected value is higher.</p>
</section>
<footer>
<p>Base plans 2% stop risk per ticket without an extra combined or daily cap. Planned risk can be exceeded. Net results include simulated trading costs.</p>
<p>All dates follow the MT5 broker clock. Weekly and quote results use the same price histories as prior research. No live fills or forward performance were measured.</p>
</footer>
</main>
<script>
const data=__RESULTS__, el=id=>document.getElementById(id);
const code=el('code'), metric=el('metric'), tabs=[...document.querySelectorAll('[data-view]')];
const modes=[...document.querySelectorAll('[data-strategy]')];
const names={Base:'Fixed 2%',R01:'M30 buy confirmation',R02:'Buy retest',R03:'Conviction sizing',
 R04:'Loss reductions',R05:'3% limits',R06:'Quote refresh',R07:'ATR trailing',
 R08:'Risk, refresh & trail',R09:'R08 + M30',R10:'R08 + retest'};
const keys=Object.keys(names), tests=['L21','WF1'];
const labels={
 base_net:'Net profit',dd_pct:'Max DD',worst_day_pct:'Worst day',combined_pct:'Peak risk',passed:'Passed',
 trades:'Trades',buys:'Buys',sells:'Sells',per_day:'Per day',positive_weeks:'Positive',negative_weeks:'Negative',
 flat_weeks:'Flat',week_count:'Weeks',worst_week_usd:'Worst week',median_week_usd:'Median week',
 stress_net:'Double costs',stress_dd:'Stress DD',wide_net:'Wide spread',omit_net:'Skip Mar 18–19',late_net:'Jul–Dec',
 tick_net:'Immediate',wire_net:'Transit',check_net:'Check',preflight_net:'Check + send',
 preflight_trades:'Trades',prior_net:'Dec 4–15',recent_net:'Dec 16–24'
};
const views={
 main:[['base_net','dd_pct','combined_pct','worst_day_pct','passed'],
 'Max DD measures the largest peak-to-trough equity decline. Peak risk combines planned stop budgets across open trades. Passed refers to the historical study checks.'],
 activity:[['trades','buys','sells','per_day','combined_pct'],
 'Trades per day include all 231 broker sessions, including days with no entries.'],
 weeks:[['positive_weeks','negative_weeks','flat_weeks','week_count','median_week_usd','worst_week_usd'],
 'Monday through Sunday on the broker clock, including partial weeks. Counts group weeks by the sign of their net result.'],
 stress:[['stress_net','stress_dd','wide_net','omit_net','late_net'],
 'Double costs doubles slippage and fees. Stress DD belongs to that run. The other checks separately widen the spread, skip March 18–19 entries or restart in July.'],
 quotes:[['preflight_net','tick_net','wire_net','check_net','preflight_trades'],
 'December 4–24 recorded quotes. Compare immediate orders, 250 ms transit, a 150 ms price check and both delays together. Trades counts the combined check and transmission run.'],
 split:[['recent_net','prior_net','preflight_net','preflight_trades'],
 'Both separate periods use the 150 ms price check and 250 ms transit. Check + send and Trades show the continuous December 4–24 quote replay.']
};
const pct=k=>k.endsWith('_pct')||k==='stress_dd';
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
function format(k,v,delta=false){
 if(pct(k))return v.toFixed(2)+(delta?' pp':'%');
 if(k==='per_day')return v.toFixed(2);
 if(k.endsWith('_net')||k.endsWith('_usd'))return usd.format(v);
 return String(v);
}
const row=(c,t)=>data.find(r=>r.code===c&&r.test===t);
const visible=()=>tests.filter(t=>mode==='Both'||mode===t);
let view='main',mode='Both';
code.innerHTML=keys.map(c=>'<option>'+c+'</option>').join('');
code.value='R10';
function focusCase(){
 const k=metric.value,c=code.value;
 el('primary').textContent=c==='R10'?'Primary test':c==='Base'?'Reference':'';
 el('description').textContent=row(c,visible()[0]).description;
 for(const t of tests){
  const box=el(t),v=row(c,t)[k],base=row('Base',t)[k],d=v-base;
  box.hidden=!visible().includes(t);
  const change=d===0?'No change':(d>0?'+':'−')+format(k,Math.abs(d),true);
  box.innerHTML='<span><i class="dot '+t+'"></i>'+t+' · '+labels[k]+'</span><b>'+format(k,v)+'</b><small>'+change+' vs Base</small>';
 }
}
function draw(){
 const [columns,context]=views[view], k=metric.value,shown=visible();
 const values=data.map(r=>r[k]), low=Math.min(0,...values), high=Math.max(0,...values);
 const scale=x=>100*x/(high-low||1),zero=scale(-low);
 el('context').textContent=context;
 el('status').textContent=data.filter(r=>shown.includes(r.test)&&r.passed).length+' of '+keys.length*shown.length+' passed';
 tabs.forEach(t=>t.setAttribute('aria-pressed',String(t.dataset.view===view)));
 modes.forEach(t=>t.setAttribute('aria-pressed',String(t.dataset.strategy===mode)));
 el('head').innerHTML='<tr><th scope="col">Scenario</th><th>Rule</th><th class="graph">'+labels[k]+'</th>'+columns.map(a=>{
  const text=a==='passed'?labels[a]:'<button data-key="'+a+'" aria-pressed="'+(a===k)+'">'+labels[a]+'</button>';
  return '<th scope="col">'+text+'</th>';
 }).join('')+'</tr>';
 el('body').innerHTML=keys.map(c=>{
  const active=code.value===c,series=shown.map(t=>row(c,t));
  const tag=series.map(r=>'<div><i class="dot '+r.test+'"></i>'+r.test+'</div>').join('');
  const chart=series.map(r=>{
   const width=scale(Math.abs(r[k])),left=zero+Math.min(0,scale(r[k]));
   return '<div class="lane" style="--zero:'+zero+'%"><i class="'+r.test+'" style="left:'+left+'%;width:'+width+'%"></i></div>';
  }).join('');
  const result=columns.map(a=>{
   const text=series.map(r=>'<div class="'+(r[a]<0?'loss':'')+'">'+(a==='passed'?(r[a]?'Yes':'No'):format(a,r[a]))+'</div>').join('');
   return '<td class="'+(a===k?'selected':'')+'">'+text+'</td>';
  }).join('');
  return '<tr class="'+(active?'current':'')+'"><th scope="row"><button class="pick" data-code="'+c+'" aria-pressed="'+active+'"><b>'+c+'</b>'+names[c]+'</button></th><td class="tag">'+tag+'</td><td class="graph" aria-hidden="true">'+chart+'</td>'+result+'</tr>';
 }).join('');
 focusCase();
}
function switchView(name){
 view=name;
 const options=views[view][0].filter(k=>k!=='passed');
 metric.innerHTML=options.map(k=>'<option value="'+k+'">'+labels[k]+'</option>').join('');
 metric.value=options[0];
 draw();el('scroll').scrollLeft=0;el('scroll').scrollTop=0;
}
tabs.forEach(t=>t.addEventListener('click',()=>switchView(t.dataset.view)));
modes.forEach(t=>t.addEventListener('click',()=>{mode=t.dataset.strategy;draw();}));
code.addEventListener('change',draw);
metric.addEventListener('change',draw);
el('head').addEventListener('click',event=>{
 const b=event.target.closest('button');
 if(!b)return;
 metric.value=b.dataset.key;draw();
 el('head').querySelector('[data-key="'+metric.value+'"]').focus({preventScroll:true});
});
el('body').addEventListener('click',event=>{
 const b=event.target.closest('button');
 if(!b)return;
 code.value=b.dataset.code;draw();code.focus({preventScroll:true});code.scrollIntoView({block:'center'});
});
switchView('main');
</script>
</body></html>"""


if __name__ == "__main__":
    build()
