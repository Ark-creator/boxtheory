"""Build a self-contained, offline comparison of restrictions on additional entries."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-adds-mt5-2026-12-26"
CONTROLS = ("L21", "E06", "L19", "L20")
ORDER = (*CONTROLS, *(f"A{i:02d}" for i in range(1, 11)))
FIELDS = ("base_net dd_pct trades adds peak_open risk_peak wide_net stress_net older_net jan_net "
          "without_march median2 best2 losing2 tick_net arrival250 arrival500 arrival1000 preflight_net").split()


def render(rows):
    cases = {}
    for row in rows:
        code = row["test"]
        if code not in ORDER or code in cases:
            raise ValueError(f"Unexpected strategy or duplicate {code}")
        nums = {k: float(row[k]) for k in FIELDS}
        passed = str(row["passed"]).lower()
        if not all(math.isfinite(n) for n in nums.values()) or passed not in ("true", "false"):
            raise ValueError(f"Invalid result for {code}")
        cases[code] = dict(test=code, description=row["description"], control=code in CONTROLS,
                           passed=passed == "true", **nums)
    if set(cases) != set(ORDER):
        raise ValueError(f"Missing strategies {sorted(set(ORDER) - set(cases))}")
    data = json.dumps([cases[code] for code in ORDER], ensure_ascii=False, separators=(",", ":"))
    return PAGE.replace("__DATA__", data.replace("<", r"\u003c"))


def build():
    with (DOC / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        page = render(csv.DictReader(stream))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Rules for adding gold trades</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f4f5f1;color:#172f32;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1220px;margin:auto;padding:26px 24px 36px}
header,nav,.row,.tabs,.scores{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.row{justify-content:space-between}
header{font-size:13px;font-weight:650}
header strong{font-size:12px;letter-spacing:.08em}
header strong:before{content:"";display:inline-block;width:8px;height:13px;background:#ae7416;transform:skewX(-15deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,38px);letter-spacing:-.04em;line-height:1.14;margin:20px 0 6px}
p{margin:6px 0;color:#465b5f}
.scores{gap:0;align-items:stretch;margin:18px 0;background:#153d40;color:white;border-radius:14px;overflow:hidden}
.scores div{flex:1 1 200px;padding:12px 18px;border-left:1px solid #ffffff30}
.scores div:first-child{border-left:0}
.scores b{font-size:22px;letter-spacing:-.025em}
.scores small{color:#d2e7e4;font-size:14px}
.scores span{display:block;font-size:13px;color:#e6efee}
.scores div:last-child b{color:#ffdc92}
button{cursor:pointer;border:0;background:transparent;color:inherit;font:inherit}
button:focus-visible,.scroll:focus-visible,a:focus-visible{outline:3px solid #c4881f;outline-offset:-2px}
.tabs{gap:2px;background:#e2e8e4;border-radius:11px;padding:4px}
.tabs button{font-size:14px;font-weight:600;padding:7px 13px;border-radius:8px}
.tabs button:hover{background:white}
.tabs button[aria-pressed=true]{color:white;background:#153d40}
section{margin-top:12px;background:white;border:1px solid #d7e0dc;border-radius:15px;overflow:hidden}
.intro{padding:13px 17px 11px}
#status,footer,.hint{color:#465e60;font-size:13px}
#context{font-size:14px;margin:5px 0 0}
.scroll{overflow:auto;max-height:75vh}
table{width:100%;min-width:800px;border-spacing:0;font-size:14px}
th,td{padding:9px;text-align:right;vertical-align:middle;border-bottom:1px solid #e4e9e6}
thead th{position:sticky;top:0;z-index:2;white-space:nowrap;font-size:12px;padding:0;background:#eef3f0}
thead button{padding:10px 9px;width:100%;text-align:inherit}
thead button:hover,thead th[aria-sort]:not([aria-sort=none]){background:#d6e9e3;color:#0a5044}
th:first-child{position:sticky;left:0;z-index:1;text-align:left;width:34%;min-width:245px;box-shadow:1px 0 #e5ebe8}
tbody th{background:#fff;font-size:13px;font-weight:400}
thead th:first-child{z-index:3}
tbody tr:hover>*,tbody tr:hover th{background:#f5f8f6}
tbody+tbody tr:first-child>*{border-top:2px solid #aec7bf}
td:last-child,thead th:last-child button{padding-right:17px}
.strategy{display:flex;align-items:center;gap:9px}
.id{flex:0 0 60px;text-align:center;background:#e2f1eb;color:#115a51;padding:4px;border-radius:7px;line-height:1.2}
.id b,.id small{display:block}
.id small{font-size:10px;margin-top:2px}
.ref .id{background:#f7ebd4;color:#774a0c}
.pos{color:#005e4e}.neg{color:#972a2d}
.money{min-width:82px;position:relative;isolation:isolate;white-space:nowrap;font-weight:620;padding:5px 4px}
.money:before,.money:after{content:"";position:absolute;inset:0 auto 0 50%;width:1px;background:#d6e0dd;z-index:-1}
.money:after{width:var(--w);background:#ceeee2;border-radius:4px}
.neg .money:after{background:#fce0d8;right:50%;left:auto}
.hint{margin:0;background:#fafbf9;padding:10px 16px}
footer{margin-top:15px}
@media(max-width:870px){
main{padding:16px 10px}.scores div{flex-basis:50%;padding:10px 12px}
.scores div:nth-child(n+3){border-top:1px solid #ffffff30}
.scores div:nth-child(3){border-left:0}
.scores span{font-size:12px}.tabs button{font-size:13px;padding:7px 8px}
.intro{padding:11px}.row{gap:6px}table{min-width:700px}
th:first-child{width:22%;min-width:155px}.strategy{display:block}
.id{display:inline-flex;align-items:center;gap:7px;padding:2px 6px;margin-bottom:3px}
.id small{margin:0}tbody th{font-size:12px}td,th{padding:6px}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="summary.csv">Results CSV</a></nav></header>
<h1>When to add another gold trade</h1>
<p>Ten proposed entry rules and four controls. Each simulation starts with $1,000 and deducts modeled trading costs.</p>
<noscript>Enable JavaScript to compare results or use the CSV above.</noscript>
<div class="scores" id="scores" aria-label="Results for the ten proposed rules"></div>
<div class="tabs" role="group" aria-label="Compare results">
<button data-view="main">Performance</button><button data-view="stress">Stress tests</button>
<button data-view="months">Two months</button><button data-view="ticks">Order delays</button>
</div>
<section>
<div class="intro"><div class="row"><strong id="title"></strong><span id="status" aria-live="polite"></span></div>
<p id="context"></p></div>
<div class="scroll" id="scroll" tabindex="0" role="region" aria-label="Scrollable results">
<table aria-labelledby="title"><thead id="head"></thead>
<tbody id="controls" class="ref" aria-label="Four controls"></tbody>
<tbody id="proposals" aria-label="Ten proposed rules"></tbody></table></div>
<p class="hint" id="hint"></p></section>
<footer>
<p>All results use historical MT5 prices and broker dates. The full run uses 231 sessions from February 2 to December 22, 2026. Profit and drawdown depend on the simulated fills and costs.</p>
<p>These offline replays do not establish live profitability. A gap through a stop can cause a larger loss than planned.</p>
</footer>
</main>
<script>
const rows=__DATA__;
const el=id=>document.getElementById(id), tabs=[...document.querySelectorAll('[data-view]')];
const controls=rows.filter(r=>r.control), proposals=rows.filter(r=>!r.control);
const scores=[
 ['Proposals with a positive full run',r=>r.base_net>0],
 ['Positive excluding March 18–19',r=>r.without_march>0],
 ['Positive at all four fixed delays',r=>[r.tick_net,r.arrival250,r.arrival500,r.arrival1000].every(v=>v>0)],
 ['Proposals passing all checks',r=>r.passed]
];
el('scores').innerHTML=scores.map(([label,fn])=>'<div><b>'+proposals.filter(fn).length+'</b><small> / 10</small><span>'+label+'</span></div>').join('');
const labels={
 test:'Strategy',base_net:'Net',dd_pct:'Max DD',trades:'Trades',adds:'Adds',peak_open:'Peak open',risk_peak:'Peak risk',passed:'Passed',
 wide_net:'Wide spread',stress_net:'Higher costs',older_net:'2025',jan_net:'Jan 2026',without_march:'Excl. Mar 18–19',
 median2:'Median end',best2:'Best end',losing2:'Losing windows',
 tick_net:'0 ms',arrival250:'250 ms',arrival500:'500 ms',arrival1000:'1,000 ms',preflight_net:'Quote check'
};
const views={
 main:['Full run · 231 sessions in 2026',
 'Max DD measures peak-to-trough equity drawdown. Adds count entries while another position is open. Peak risk sums the original planned risks on all open trades as a percentage of capital at entry.',
 ['base_net','dd_pct','trades','adds','peak_open','risk_peak','passed']],
 stress:['Net results under different costs and dates',
 'Wider spreads and higher costs apply separately to the full run. The earlier checks cover 80 sessions in 2025 and 17 from January 8–30, 2026. The final column skips only March 18–19 entries and recalculates later lot sizes.',
 ['base_net','wide_net','stress_net','older_net','jan_net','without_march']],
 months:['Two-month ending balances · 189 starting dates',
 'Each window starts with $1,000. A losing window finishes below $1,000. The windows overlap, so counts are descriptive and cannot establish independent probabilities.',
 ['median2','best2','losing2']],
 ticks:['Simulated order transmission · December 4–24, 2026',
 'Across 15 recorded tick sessions, each fixed delay starts at the first quote. Lot size, stop and target stay fixed. The model uses the last known bid and ask at arrival. The quote check requires an unchanged bid and ask after 150 ms, then applies a 250 ms transmission delay.',
 ['tick_net','arrival250','arrival500','arrival1000','preflight_net']]
};
const isMoney=k=>k.endsWith('_net')||k.startsWith('arrival')||['without_march','median2','best2'].includes(k);
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const safe=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
let view='main', sort='test', asc=true;
function draw(){
 const [title,context,keys]=views[view], origin=view==='months'?1000:0;
 const scale=Math.max(1,...rows.flatMap(r=>keys.filter(isMoney).map(k=>Math.abs(r[k]-origin))));
 function cell(r,k){
  const v=r[k];
  if(isMoney(k)){
   const diff=v-origin, color=diff<0?'neg':diff>0?'pos':'';
   return '<td class="'+color+'"><div class="money" style="--w:'+(50*Math.abs(diff)/scale)+'%">'+usd.format(v)+'</div></td>';
  }
  if(k==='passed')return '<td>'+(v?'Yes':'No')+'</td>';
  if(k==='losing2')return '<td>'+v+' / 189</td>';
  return '<td>'+(['dd_pct','risk_peak'].includes(k)?v.toFixed(2)+'%':v)+'</td>';
 }
 function group(list){
  const copy=[...list];
  copy.sort((a,b)=>(asc?1:-1)*(sort==='test'?rows.indexOf(a)-rows.indexOf(b):a[sort]-b[sort]));
  return copy.map(r=>'<tr><th scope="row"><div class="strategy"><div class="id"><b>'+r.test+'</b><small>'+(r.control?'Control':'Proposal')+'</small></div><span>'+safe(r.description)+'</span></div></th>'+keys.map(k=>cell(r,k)).join('')+'</tr>').join('');
 }
 tabs.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));
 el('title').textContent=title;
 el('context').textContent=context;
 el('status').textContent='Sorted within groups · '+labels[sort]+(asc?' ↑':' ↓');
 el('head').innerHTML='<tr>'+['test',...keys].map(k=>{
  const active=sort===k, direction=active?(asc?'ascending':'descending'):'none';
  return '<th scope="col" aria-sort="'+direction+'"><button data-key="'+k+'">'+labels[k]+(active?(asc?' ↑':' ↓'):' ↕')+'</button></th>';
 }).join('')+'</tr>';
 el('controls').innerHTML=group(controls);
 el('proposals').innerHTML=group(proposals);
 el('hint').textContent='Select a heading to sort controls and proposals separately. Dollar bars share a scale centered on '+(origin?'the $1,000 start.':'$0.');
 el('scroll').scrollTop=0;
}
tabs.forEach(b=>b.addEventListener('click',()=>{
 view=b.dataset.view;
 if(!views[view][2].includes(sort)){sort='test';asc=true;}
 draw();
 el('scroll').scrollLeft=0;
}));
el('head').addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button)return;
 const k=button.dataset.key;
 asc=k===sort?!asc:['test','dd_pct','risk_peak','losing2'].includes(k);
 sort=k;
 draw();
 el('head').querySelector('[data-key="'+k+'"]').focus({preventScroll:true});
});
draw();
</script></body></html>"""


if __name__ == "__main__":
    build()
