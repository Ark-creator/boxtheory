"""Build the self-contained GoldLogic research table from summary.csv only."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-lab-mt5-2026-12-26"
CASES = ["Trial07", "Momentum09", "E06", "E09"] + [f"L{i:02}" for i in range(1, 31)]
FAMILIES = ("Control", "Sweep", "Expansion", "Session", "Management", "Regime")
NUMBERS = ("dev_net validation_net final_net base_net dd_pct trades per_day buys sells peak_open "
           "wide_net stress_net older_net tick0 tick250 tick500 tick1000 prior0 recent0 "
           "median2 best2 losing2 doubled2").split()


def render(rows):
    results = {}
    for row in rows:
        code = row["test"]
        if code in results or code not in CASES or row["family"] not in FAMILIES:
            raise ValueError(f"Unexpected strategy or group for {code}")
        if row["passed"] not in ("True", "False"):
            raise ValueError(f"Invalid qualification result for {code}")
        numbers = {k: float(row[k]) for k in NUMBERS}
        if not all(math.isfinite(n) for n in numbers.values()):
            raise ValueError(f"Nonfinite data for {code}")
        results[code] = dict(test=code, family=row["family"], description=row["description"],
                             passed=row["passed"] == "True", failures=row["failures"], **numbers)
    if set(results) != set(CASES):
        raise ValueError(f"Missing cases {sorted(set(CASES) - set(results))}")
    data = json.dumps([results[k] for k in CASES], ensure_ascii=False, separators=(",", ":"))
    return PAGE.replace("__RESULTS__", data.replace("<", r"\u003c"))


def build():
    with (DOC / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        page = render(csv.DictReader(stream))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · 30 gold scalping experiments</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f4f5f1;color:#172f32;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1232px;margin:auto;padding:28px 24px 42px}
header,nav,.row,.views,.filters,.id{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.row{justify-content:space-between}
header{font-size:13px;font-weight:650}
header strong{letter-spacing:.08em;font-size:12px}
header strong::before{content:"";display:inline-block;background:#ae7416;width:8px;height:13px;transform:skewX(-16deg);vertical-align:-2px;margin-right:8px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,40px);letter-spacing:-.04em;margin:23px 0 5px;line-height:1.12}
p{margin:6px 0;color:#465b5f}
.scores{display:grid;grid-template-columns:repeat(4,1fr);border-radius:14px;overflow:hidden;background:#163e40;color:white;margin:20px 0;gap:1px}
.scores>div{padding:16px 20px;border-left:1px solid #ffffff30}
.scores>div:first-child{border:0}
.scores span{display:block;font-size:13px;color:#deeae8}
.scores b{font-size:26px;font-weight:650;letter-spacing:-.025em}
.scores small{color:#c2d7d5;font-size:14px}
.scores>div:last-child b{color:#ffda8f}
button,select{color:inherit;cursor:pointer;font:inherit}
button{background:transparent;border:0}
select{background:white;border:1px solid #bbc9c6;border-radius:8px;padding:7px 10px}
button:focus-visible,select:focus-visible,input:focus-visible,.scroll:focus-visible,a:focus-visible{outline:3px solid #b78125;outline-offset:-2px}
.views{gap:2px;background:#e2e8e4;border-radius:11px;padding:4px}
.views button{padding:7px 12px;border-radius:8px;font-size:14px;font-weight:600}
.views button:hover{background:white}
.views button[aria-pressed=true]{background:#163e40;color:white}
.filters{gap:9px;font-size:14px}
label{display:flex;align-items:center;gap:6px}
input{accent-color:#12615e;margin:0;width:16px;height:16px}
.filters label:has(:disabled){opacity:.55}
section{margin-top:12px;background:white;border:1px solid #d7e0dc;border-radius:15px;overflow:hidden}
.intro{padding:14px 18px 10px}
.intro span,.note,footer{font-size:13px;color:#455e60}
.intro p{font-size:14px;margin-bottom:0}
.scroll{overflow:auto;max-height:72vh}
table{width:100%;border-collapse:separate;border-spacing:0;font-size:14px;min-width:820px}
td,th{border-bottom:1px solid #e5ebe8;text-align:right;vertical-align:middle;padding:9px 10px}
thead th{position:sticky;top:0;z-index:2;background:#eef3f0;padding:0;white-space:nowrap}
thead button{width:100%;padding:10px;font-size:12px;font-weight:650;text-align:inherit;border-radius:0}
thead button:hover,thead th[aria-sort]:not([aria-sort=none]){background:#d6e9e3;color:#0a5044}
th:first-child{position:sticky;left:0;width:32%;min-width:240px;text-align:left;padding-left:18px;background:#fff;z-index:1;box-shadow:1px 0 #e5ebe8}
thead th:first-child{z-index:3;background:#eef3f0}
th:first-child button{padding-left:0}
td:last-child,thead th:last-child button{padding-right:18px}
tbody tr:hover>*{background-color:#f4f8f6}
tbody th{font-weight:400;font-size:13px}
.id{gap:8px;margin-bottom:2px}
.id b{font-size:13px}
.id span{font-size:11px;font-weight:600;color:#4c6364}
.ref .id span{color:#875919}
.ref th{border-left:3px solid #c5923c;padding-left:15px}
.pos{color:#006150}.neg{color:#972a2d}
.money{position:relative;padding:5px 4px;isolation:isolate;min-width:82px;font-weight:620;white-space:nowrap}
.money::before,.money::after{position:absolute;content:"";inset:0 auto 0 50%;width:1px;background:#d6e0dd;z-index:-1}
.money::after{width:var(--width);background:#d8f2e9;border-radius:3px}
.neg .money::after{left:auto;right:50%;background:#fce0d8}
.notes{text-align:left;font-size:13px;max-width:310px;overflow-wrap:anywhere}
.note{margin:0;padding:10px 18px;background:#fafbf9}
footer{margin-top:15px}
@media(max-width:850px){
main{padding:16px 10px}.scores{grid-template-columns:1fr 1fr}.scores>div{padding:10px 14px}
.scores>div:nth-child(n+3){border-top:1px solid #ffffff30}
.scores>div:nth-child(3){border-left:0}.scores b{font-size:22px}.scores span{font-size:12px}
.views button{font-size:13px;padding:7px 8px}
.row{gap:8px}.intro{padding:12px}.intro p{font-size:13px}
table{min-width:745px}th:first-child{min-width:155px;width:22%;padding-left:9px}.ref th{padding-left:6px}
tbody th{font-size:12px}.id{gap:4px}td{padding:7px 6px}.note{padding:10px}
}
</style>
</head>
<body>
<main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Test plan</a><a href="summary.csv">Results CSV</a></nav></header>
<h1>30 gold scalping experiments</h1>
<p>Each simulation starts with $1,000. The counts below cover the 30 new tests. The table also includes four reference strategies.</p>
<noscript>Enable JavaScript to sort the results or open the results CSV above.</noscript>
<div class="scores" id="scores" aria-label="30 new tests"></div>
<div class="row">
<div class="views" role="group" aria-label="Results to compare">
<button data-view="overview">Overview</button><button data-view="periods">Periods</button>
<button data-view="timing">Tick timing</button><button data-view="windows">Two months</button>
<button data-view="checks">Costs &amp; checks</button>
</div>
<div class="filters">
<label>Group <select id="family">
<option value="">All strategies</option><option value="Control">Controls only</option>
<option>Sweep</option><option>Expansion</option><option>Session</option>
<option>Management</option><option>Regime</option>
</select></label>
<label><input type="checkbox" id="controls" checked>Include controls</label>
</div>
</div>
<section>
<div class="intro"><div class="row"><strong id="title"></strong><span id="status" aria-live="polite"></span></div>
<p id="context"></p></div>
<div class="scroll" tabindex="0" role="region" aria-label="Scrollable results">
<table aria-labelledby="title"><thead id="head"></thead><tbody id="body"></tbody></table>
</div>
<p class="note" id="tip"></p>
</section>
<footer>
<p>All results are retrospective simulations using MT5 data and broker dates. Entry offsets measure timing sensitivity. They do not measure broker execution latency.</p>
<p>Native MT5 and forward demo tests remain pending. Historical returns and drawdowns cannot predict future profits or cap losses.</p>
</footer>
</main>
<script>
const rows=__RESULTS__;
const el=id=>document.getElementById(id);
const escapeText=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const labels={
 test:'Strategy',base_net:'Net',dd_pct:'Max DD',trades:'Trades',per_day:'Per day',buys:'Buys',sells:'Sells',peak_open:'Peak open',
 dev_net:'Feb–Jun',validation_net:'Jul–Oct',final_net:'Nov–Dec 22',older_net:'2025',
 tick0:'0 ms',tick250:'250 ms',tick500:'500 ms',tick1000:'1,000 ms',prior0:'Dec 4–15',recent0:'Dec 16–24',
 median2:'Median end',best2:'Best end',losing2:'Losing',doubled2:'Doubled',
 wide_net:'Wide spread',stress_net:'Higher costs',passed:'Passed',failures:'Unmet checks'
};
const views={
 overview:['231 sessions · February 2 to December 22, 2026',
 'Net profit uses minute candles after modeled costs. Max DD is the largest drop from an equity peak. Per day includes sessions with no trades.',
 ['base_net','dd_pct','trades','per_day','buys','sells','peak_open']],
 periods:['Net profit by period · Minute candles',
 'The 2026 development, validation and final periods each restart at $1,000. The 2025 comparison covers 80 earlier sessions. Separate runs do not sum to the continuous result.',
 ['dev_net','validation_net','final_net','older_net','base_net']],
 timing:['15 MT5 tick sessions · December 4 to 24, 2026',
 'The first four columns show continuous net profit at each entry offset from the minute boundary. The last two show separate 0 ms runs over eight and seven sessions.',
 ['tick0','tick250','tick500','tick1000','prior0','recent0']],
 windows:['189 two-month restarts · Minute candles',
 'Median and best are ending balances. Losing counts finishes below $1,000. Doubled counts runs reaching $2,000 in closed balance. The windows overlap, so the counts cannot estimate independent odds.',
 ['median2','best2','losing2','doubled2']],
 checks:['Cost sensitivity and qualification',
 'Compare 2026 net profit under three cost assumptions. Qualification also uses the historical checks in the test plan.',
 ['base_net','wide_net','stress_net','passed','failures']]
};
const heads=[
 ['Positive 2026 net',r=>r.base_net>0],
 ['Positive in all three 2026 periods',r=>[r.dev_net,r.validation_net,r.final_net].every(v=>v>0)],
 ['Positive at all four tick offsets',r=>[r.tick0,r.tick250,r.tick500,r.tick1000].every(v=>v>0)],
 ['Passed all checks',r=>r.passed]
];
const trials=rows.filter(r=>r.family!=='Control');
el('scores').innerHTML=heads.map(([label,filter])=>'<div><b>'+trials.filter(filter).length+'</b><small> / '+trials.length+'</small><span>'+label+'</span></div>').join('');
const tabs=[...document.querySelectorAll('[data-view]')], family=el('family'), controls=el('controls');
let view='overview', sort='base_net', ascending=false;
const isMoney=k=>k.endsWith('_net')||k.startsWith('tick')||['prior0','recent0','median2','best2'].includes(k);
const delta=(k,v)=>v-(['median2','best2'].includes(k)?1000:0);
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const order=new Map(rows.map((r,i)=>[r.test,i]));
function cell(r,k,scale){
 const v=r[k];
 if(isMoney(k)){
  const d=delta(k,v),color=d<0?'neg':d>0?'pos':'';
  return '<td class="'+color+'"><div class="money" style="--width:'+ (50*Math.abs(d)/scale)+'%">'+usd.format(v)+'</div></td>';
 }
 if(k==='failures')return '<td class="notes">'+escapeText(v.replaceAll(' ', ', ').replaceAll('_',' ' )||'—')+'</td>';
 if(k==='passed')return '<td>'+(v?'Yes':'No')+'</td>';
 const text=k==='dd_pct'?v.toFixed(2)+'%':k==='per_day'?v.toFixed(2):v;
 return '<td>'+text+'</td>';
}
function compare(a,b){
 if(sort==='test')return order.get(a.test)-order.get(b.test);
 if(sort==='failures')return a.failures.localeCompare(b.failures);
 return a[sort]-b[sort];
}
function draw(){
 const [title,context,keys]=views[view];
 const selected=family.value;
 controls.disabled=!selected||selected==='Control';
 const visible=rows.filter(r=>!selected||r.family===selected||controls.checked&&r.family==='Control');
 visible.sort((a,b)=>(ascending?1:-1)*compare(a,b)||order.get(a.test)-order.get(b.test));
 const scale=Math.max(1,...rows.flatMap(r=>keys.filter(isMoney).map(k=>Math.abs(delta(k,r[k])))));
 tabs.forEach(t=>t.setAttribute('aria-pressed',String(t.dataset.view===view)));
 el('title').textContent=title;
 el('context').textContent=context;
 el('status').textContent=visible.length+' strategies · '+labels[sort]+(ascending?' ↑':' ↓');
 el('head').innerHTML='<tr>'+['test',...keys].map(k=>{
  const active=k===sort, aria=active?(ascending?'ascending':'descending'):'none';
  return '<th scope="col" aria-sort="'+aria+'"><button data-key="'+k+'">'+labels[k]+(active?(ascending?' ↑':' ↓'):' ↕')+'</button></th>';
 }).join('')+'</tr>';
 el('body').innerHTML=visible.map(r=>{
  const cls=r.family==='Control'?'ref':'';
  return '<tr class="'+cls+'"><th scope="row"><div class="id"><b>'+r.test+'</b><span>'+r.family+'</span></div>'+escapeText(r.description)+'</th>'+keys.map(k=>cell(r,k,scale)).join('')+'</tr>';
 }).join('');
 el('tip').textContent='Select a heading to sort. The dollar bars use a shared scale centered on '+(view==='windows'?'the $1,000 start.':'$0.')+' Gold lines mark the four controls.';
 el('body').closest('.scroll').scrollTop=0;
}
el('head').addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button)return;
 const k=button.dataset.key;
 ascending=sort===k?!ascending:['test','dd_pct','losing2','failures'].includes(k);
 sort=k;
 draw();
 el('head').querySelector('[data-key="'+k+'"]').focus({preventScroll:true});
});
tabs.forEach(tab=>tab.addEventListener('click',()=>{
 view=tab.dataset.view;
 if(!views[view][2].includes(sort)){sort='test';ascending=true;}
 draw();
 el('body').closest('.scroll').scrollLeft=0;
}));
family.addEventListener('change',draw);
controls.addEventListener('change',draw);
draw();
</script>
</body>
</html>"""


if __name__ == "__main__":
    build()
