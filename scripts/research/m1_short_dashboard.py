"""Build an offline comparison of rolling MT5 simulations and their downside."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-short-mt5-2026-12-26"
CODES = ("R02", "L10", "W10", *(f"S{i:02}" for i in range(1, 11)))
SUMMARY = ("base_net dd_pct trades positive_weeks week_count stress_net stress_dd late_net "
           "matched_net tick_net preflight_net second_net fills").split()
HORIZON = ("windows profitable losing flat median_end worst_end best_end loss10 positive_pct "
           "median_delta ahead").split()


def numbers(row, keys):
    values = {k: float(row[k]) for k in keys}
    if not all(math.isfinite(v) for v in values.values()):
        raise ValueError(f"Nonfinite metric for {row['code']}")
    return values


def dataset(summary, horizons):
    cases = {}
    for row in summary:
        code = row["code"]
        if code not in CODES or code in cases:
            raise ValueError(f"Duplicate or unknown case {code}")
        flags = {k: str(row[k]).lower() for k in ("passed", "selected")}
        if not set(flags.values()) <= {"true", "false"}:
            raise ValueError(f"Invalid selection flag for {code}")
        cases[code] = dict(code=code, description=row["description"], horizons={},
                           **{k: v == "true" for k, v in flags.items()}, **numbers(row, SUMMARY))
    if set(cases) != set(CODES):
        raise ValueError(f"Missing cases {sorted(set(CODES) - set(cases))}")
    for row in horizons:
        key = int(row["sessions"])
        windows = cases[row["code"]]["horizons"]
        if key not in (5, 10, 20) or key in windows:
            raise ValueError(f"Duplicate or invalid horizon for {row['code']}")
        data = numbers(row, HORIZON)
        if (data["windows"] <= 0 or sum(data[k] for k in ("profitable", "losing", "flat")) != data["windows"]
                or not 0 <= data["positive_pct"] <= 100 or not 0 <= data["loss10"] <= data["losing"]
                or not data["worst_end"] <= data["median_end"] <= data["best_end"]):
            raise ValueError(f"Inconsistent {key}-session result for {row['code']}")
        windows[key] = data
    for n in (5, 10, 20):
        if any(n not in r["horizons"] for r in cases.values()) or len({
                r["horizons"][n]["windows"] for r in cases.values()}) != 1:
            raise ValueError(f"Missing or unmatched {n}-session windows")
    return [cases[k] for k in CODES]


def render(summary, horizons, splits):
    groups = {phase:dataset(summary,[r for r in splits if r["phase"]==phase])
              for phase in ("early","late","disjoint")}
    groups["all"] = dataset(summary,horizons)
    data = json.dumps(groups, ensure_ascii=False, separators=(",", ":"))
    return HTML.replace("__DATA__", data.replace("<", r"\u003c"))


def read(filename):
    with (DOC / filename).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def build():
    page = render(read("summary.csv"), read("horizons.csv"), read("split-summary.csv"))
    (DOC / "index.html").write_text(page, encoding="utf-8")


HTML = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Short-term results and downside</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:#173336;background:#f3f5f1;font:15px/1.44 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1240px;margin:auto;padding:23px 24px 34px}
header,nav,.line,.tabs,.legend,label{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.line{justify-content:space-between}
header{font-size:13px;font-weight:650}header strong{font-size:12px;letter-spacing:.08em}
header strong:before{content:"";display:inline-block;width:8px;height:13px;background:#ae7416;transform:skewX(-14deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,38px);letter-spacing:-.04em;line-height:1.12;margin:19px 0 6px}
p{margin:6px 0;color:#445e60}
.alert{font-size:14px;color:#714917;border-left:3px solid #bb852d;padding-left:10px}
button,select{cursor:pointer;color:inherit;font:inherit}button{border:0;background:transparent}
button:focus-visible,a:focus-visible,select:focus-visible,.scroll:focus-visible{outline:3px solid #cc8c1c;outline-offset:-2px}
.profile{display:grid;grid-template-columns:1.25fr repeat(3,1fr);gap:9px;align-items:stretch;padding:12px;margin:18px 0 14px;background:#153d40;color:white;border-radius:15px}
.profile>div:first-child{padding:5px 9px;align-self:center}
label{font-size:13px;font-weight:650;gap:7px}
select{font-size:15px;background:white;color:#113b3d;padding:4px 8px;border:0;border-radius:7px}
#description{font-size:13px;color:#e0efec;margin:7px 0 2px}
#badge{color:#ffdc99;font-size:12px}
.card{display:block;border:1px solid #ffffff30;padding:10px 12px;border-radius:10px;text-align:left}
.card:hover{background:#ffffff0c}.card[aria-pressed=true]{border-color:#a8ded2;background:#ffffff12}
.card b{font-size:23px;letter-spacing:-.02em}
.card span{font-size:13px;color:#e5f1ee}.card small{display:block;color:#d8eae6}
.bar{display:flex;overflow:hidden;height:12px;border-radius:4px;background:#e2e7e5}
.card .bar{height:7px;margin:6px 0}
.up{background:#138472}.flat{background:#bfc9c6}.down{background:#d77c62}
.card .up{background:#54c6ad}.card .down{background:#f3a086}
.tabs{gap:2px;padding:4px;border-radius:11px;background:#e2e8e4;max-width:100%}
.tabs button{font-size:14px;font-weight:600;padding:7px 11px;border-radius:8px}
.tabs button:hover{background:white}.tabs button[aria-pressed=true]{background:#153d40;color:white}
section{margin-top:12px;border:1px solid #d6dfda;border-radius:15px;background:white;overflow:hidden}
.intro{padding:13px 16px 10px}
.intro p{font-size:14px;margin:6px 0 0}.legend,.hint,footer{color:#475f60;font-size:13px}
.legend i{display:inline-block;margin-right:5px;width:10px;height:9px;border-radius:2px}
.scroll{overflow:auto;max-height:76vh}
table{border-spacing:0;width:100%;min-width:890px;font-size:14px}
th,td{border-bottom:1px solid #e3eae6;padding:8px 10px;text-align:right;vertical-align:middle}
td{white-space:nowrap}
thead th{position:sticky;top:0;z-index:2;background:#ebf1ee;font-size:12px;padding:0;white-space:nowrap}
thead button{width:100%;text-align:inherit;padding:10px 9px;font-weight:650}
thead button:hover,thead th[aria-sort]:not([aria-sort=none]){background:#d2e8e1;color:#0b5145}
th:first-child{position:sticky;left:0;z-index:1;text-align:left;width:27%;min-width:230px;box-shadow:1px 0 #e3eae6}
thead th:first-child{z-index:3}
tbody th{background:white;font-size:13px;font-weight:400}
tbody tr:first-child>*{border-bottom:2px solid #b6cdc5}
tbody tr:hover>*,tr.current>*{background:#edf6f2}
tr.current th{box-shadow:inset 4px 0 #15816c}
td:last-child,thead th:last-child button{padding-right:17px}
.inspect{display:flex;align-items:center;gap:8px;text-align:left;width:100%;padding:2px}
.inspect b{background:#e2f1eb;color:#12554c;padding:4px;min-width:43px;text-align:center;border-radius:5px}
.control b{background:#f6ead2;color:#734a12}
.graph{text-align:center;min-width:140px;width:20%}
.range{height:22px;position:relative;background:#f4f6f2;border-radius:4px}
.range i{position:absolute;top:9px;height:4px;background:#6c9c91}
.range b{position:absolute;top:0;height:100%;border-left:1px dashed #956009}
.range em{position:absolute;top:5px;height:12px;width:12px;background:#104f48;transform:translateX(-50%);border:1px solid white;border-radius:50%}
.neg{color:#99312d}.pos{color:#00614e}
.hint{padding:10px 16px;margin:0;background:#fafbf9}
footer{margin-top:14px}
@media(max-width:870px){
main{padding:16px 10px}.profile{grid-template-columns:repeat(3,1fr);gap:5px;padding:8px}
.profile>div:first-child{grid-column:1/-1}.card{padding:7px}.card span,.card small{font-size:11px}
.card b{font-size:19px}.tabs button{font-size:13px;padding:7px 8px}
.line{gap:8px}.intro{padding:11px}th:first-child{min-width:140px;width:17%}
.inspect{display:block;font-size:12px}.inspect b{display:inline-block;min-width:0;margin-right:4px;padding:2px 4px}
th,td,thead button{padding:6px 7px}.graph{width:15%;min-width:108px}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Test plan</a><a href="summary.csv">Summary CSV</a><a href="horizons.csv">Windows CSV</a></nav></header>
<h1>How often did $1,000 finish ahead?</h1>
<p>13 strategies · 231 MT5 sessions from February 2 to December 22, 2026 · 1:500 modeled leverage</p>
<div class="line"><p class="alert">Historical research only. All 13 lost money with delayed quote fills. These dates were used in earlier research.</p>
<label>Windows <select id="scope"><option value="all">All starts</option><option value="early">Feb–Jun selection</option><option value="late">Jul–Dec evaluation</option><option value="disjoint">Nonoverlapping</option></select></label></div>
<noscript>Open the CSV files above or enable JavaScript to compare results.</noscript>
<div class="profile" id="profile">
<div><label>Inspect <select id="code"></select></label><p id="description"></p><span id="badge"></span></div>
<button class="card" data-n="5"></button><button class="card" data-n="10"></button><button class="card" data-n="20"></button>
</div>
<div class="line">
<div class="tabs" role="group" aria-label="Comparison">
<button data-view="outcomes">Consistency</button><button data-view="ranges">Balances &amp; R02</button>
<button data-view="full">Full run</button><button data-view="quotes">Recorded quotes</button>
</div>
<div class="tabs" role="group" aria-label="Window length">
<button data-size="5">5 sessions</button><button data-size="10">10 sessions</button><button data-size="20">20 sessions</button>
</div>
</div>
<section>
<div class="intro"><div class="line"><strong id="title" aria-live="polite"></strong><div id="legend" class="legend"></div></div><p id="context"></p></div>
<div class="scroll" id="scroll" tabindex="0" role="region" aria-label="Scrollable comparison">
<table aria-labelledby="title"><thead id="head"></thead><tbody id="body"></tbody></table>
</div>
<p class="hint">Select a scenario to see all three durations above. Select a heading to sort. R02 stays first as the reference.</p>
</section>
<footer>
<p>Every rolling window starts fresh at $1,000. A profitable window ends above $1,000 after modeled costs. The observed shares cannot be interpreted as independent probabilities of future gains.</p>
<p>All dates use the MT5 broker clock. Simulated fills and drawdowns may differ from live execution. No forward results are shown.</p>
</footer>
</main>
<script>
const groups=__DATA__, el=id=>document.getElementById(id), code=el('code'), scope=el('scope');
let rows=groups.all;
const cards=[...document.querySelectorAll('[data-n]')], sizes=[...document.querySelectorAll('[data-size]')], tabs=[...document.querySelectorAll('[data-view]')];
const labels={
 code:'Scenario',positive_pct:'Profitable %',profitable:'Profitable',losing:'Losing',flat:'Flat',loss10:'Loss ≥10%',
 median_end:'Median end',worst_end:'Worst end',best_end:'Best end',median_delta:'Median Δ',ahead:'Beat R02',
 base_net:'Net profit',dd_pct:'Max DD',trades:'Trades',positive_weeks:'Positive weeks',stress_net:'Double costs',
 stress_dd:'Stress DD',late_net:'Jul–Dec',passed:'Passed',matched_net:'Same-date candles',tick_net:'Immediate',preflight_net:'Check + send',second_net:'Recheck',fills:'Check + send fills'
};
const views={
 outcomes:['positive_pct','profitable','losing','flat','median_end','worst_end','loss10'],
 ranges:['worst_end','median_end','best_end','median_delta','ahead'],
 full:['base_net','dd_pct','trades','positive_weeks','stress_net','stress_dd','late_net','passed'],
 quotes:['matched_net','tick_net','preflight_net','fills','second_net']
};
const safe=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const currency=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}), usd=n=>currency.format(n);
const pct=n=>n.toFixed(1)+'%';
let n=5,view='outcomes',sort='code',asc=true;
const rolling=()=>view==='outcomes'||view==='ranges';
const get=(r,k)=>k==='code'?rows.indexOf(r):(rolling()?r.horizons[n][k]:r[k]);
function bar(h){
 return '<div class="bar" aria-hidden="true">'+['profitable','flat','losing'].map((k,i)=>'<i class="'+['up','flat','down'][i]+'" style="width:'+100*h[k]/h.windows+'%"></i>').join('')+'</div>';
}
function inspect(){
 const r=rows.find(t=>t.code===code.value);
 el('description').textContent=r.description;
 el('badge').textContent=(r.selected?'Study selection · ':'')+(r.passed?'Passed historical checks':'Did not pass all historical checks');
 for(const b of cards){
  const h=r.horizons[b.dataset.n];
  b.setAttribute('aria-pressed',String(rolling()&&+b.dataset.n===n));
  b.innerHTML='<span>'+b.dataset.n+' sessions</span><div><b>'+pct(h.positive_pct)+'</b> <span>profitable</span></div>'+bar(h)+'<small>Median '+usd(h.median_end)+'</small><small>Worst '+usd(h.worst_end)+'</small>';
 }
}
function cell(r,k){
 const v=get(r,k);
 if(r.code==='R02'&&['median_delta','ahead'].includes(k))return '<td>—</td>';
 if(k==='passed')return '<td>'+(v?'Yes':'No')+'</td>';
 if(k==='positive_weeks')return '<td>'+v+' / '+r.week_count+'</td>';
 if(k==='positive_pct')return '<td><strong>'+pct(v)+'</strong></td>';
 if(k==='dd_pct'||k==='stress_dd')return '<td>'+v.toFixed(2)+'%</td>';
 if(k==='ahead')return '<td>'+v+' / '+r.horizons[n].windows+'</td>';
 if(k.endsWith('_net')||k.endsWith('_end')||k==='median_delta'){
  const base=k.endsWith('_end')?1000:0;
  return '<td class="'+(v<base?'neg':v>base?'pos':'')+'">'+usd(v)+'</td>';
 }
 return '<td>'+v+'</td>';
}
function draw(){
 inspect();
 const count=rows[0].horizons[n].windows, keys=['code',...views[view]];
 const title=rolling()?scope.options[scope.selectedIndex].text+' · '+count+' windows of '+n+' sessions':view==='full'?'231 sessions · Continuous account':'15 quote sessions · December 4–24, 2026';
 const notes={
  outcomes:'Each bar shows the share of profitable, flat and losing windows. Loss ≥10% counts finishes at or below $900, a subset of losing windows.',
  ranges:'The line spans the worst to best balance. The dot marks the median and the dashed line marks $1,000. Median Δ uses paired differences on identical dates. Beat R02 counts higher finishes.',
  full:'Maximum equity drawdown (DD) includes open positions. Stress doubles slippage and fees. Jul–Dec restarts in July. Passed covers the study checks.',
  quotes:'Net results on the same dates. Check + send applies a 150 ms quote check and 250 ms transit. Recheck adds 150 ms on a refreshed request. Delays are simulated.'
 };
 el('title').textContent=title;
 el('legend').innerHTML=view==='outcomes'?'<span><i class="up"></i>Profitable</span><span><i class="flat"></i>Flat</span><span><i class="down"></i>Losing</span>':rows.filter(r=>r.passed).length+' of 13 passed the study checks';
 el('context').textContent=notes[view];
 tabs.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));
 sizes.forEach(b=>b.setAttribute('aria-pressed',String(rolling()&&+b.dataset.size===n)));
 const low=Math.min(1000,...rows.map(r=>r.horizons[n].worst_end));
 const high=Math.max(1000,...rows.map(r=>r.horizons[n].best_end));
 const x=v=>4+92*(v-low)/(high-low||1);
 function chart(h){
  if(!rolling())return '';
  const range='<div class="range" aria-hidden="true"><i style="left:'+x(h.worst_end)+'%;width:'+(x(h.best_end)-x(h.worst_end))+'%"></i><b style="left:'+x(1000)+'%"></b><em style="left:'+x(h.median_end)+'%"></em></div>';
  return '<td class="graph">'+(view==='outcomes'?bar(h):range)+'</td>';
 }
 el('head').innerHTML='<tr>'+keys.map(k=>{
  const active=sort===k,aria=active?(asc?'ascending':'descending'):'none';
  const header='<th scope="col" aria-sort="'+aria+'"><button data-key="'+k+'">'+labels[k]+(active?(asc?' ↑':' ↓'):' ↕')+'</button></th>';
  return header+(rolling()&&k==='code'?'<th scope="col" class="graph">'+(view==='outcomes'?'Window outcomes':'Ending balances')+'</th>':'');
 }).join('')+'</tr>';
 const ordered=rows.slice(1).sort((a,b)=>(asc?1:-1)*(get(a,sort)-get(b,sort)));
 el('body').innerHTML=[rows[0],...ordered].map(r=>{
  const current=code.value===r.code,control=rows.indexOf(r)<3;
  const pick='<button class="inspect '+(control?'control':'')+'" data-code="'+r.code+'" aria-pressed="'+current+'"><b>'+r.code+'</b>'+safe(r.description)+'</button>';
  return '<tr class="'+(current?'current':'')+'"><th scope="row">'+pick+'</th>'+chart(r.horizons[n])+views[view].map(k=>cell(r,k)).join('')+'</tr>';
 }).join('');
 el('scroll').scrollTop=0;
}
function changeView(name){
 view=name;
 if(!views[view].includes(sort)){sort='code';asc=true;}
 draw();el('scroll').scrollLeft=0;
}
function duration(value){
 n=+value;changeView(rolling()?view:'outcomes');
}
code.innerHTML=rows.map(r=>'<option>'+r.code+'</option>').join('');
code.value=(rows.find(r=>r.selected)||{code:'S03'}).code;
code.addEventListener('change',draw);
scope.addEventListener('change',()=>{rows=groups[scope.value];changeView(rolling()?view:'outcomes');});
cards.forEach(b=>b.addEventListener('click',()=>duration(b.dataset.n)));
sizes.forEach(b=>b.addEventListener('click',()=>duration(b.dataset.size)));
tabs.forEach(b=>b.addEventListener('click',()=>changeView(b.dataset.view)));
el('head').addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b)return;
 const k=b.dataset.key;
 asc=sort===k?!asc:['code','loss10','losing','dd_pct','stress_dd'].includes(k);
 sort=k;draw();el('head').querySelector('[data-key="'+k+'"]').focus({preventScroll:true});
});
el('body').addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b)return;
 code.value=b.dataset.code;draw();code.focus({preventScroll:true});code.scrollIntoView({block:'center'});
});
draw();
</script></body></html>"""


if __name__ == "__main__":
    build()
