"""Create a single offline entry-filter comparison from the two study CSVs."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-entry-mt5-2026-12-26"
ORDER = ("L21", *(f"F{i:02}" for i in range(1, 11)), "WF1")
MONTHS = [f"2026-{i:02}" for i in range(2, 13)]
FIELDS = ("base_net dd_pct trades adds peak_open risk_peak wide_net stress_net older_net jan_net "
          "without_march median2 best2 losing2 tick_net arrival250 arrival500 arrival1000 preflight_net "
          "positive_splits per_day decision250 doubled2 buys sells tick_count prior_net recent_net worst2 "
          "late_net worst_day costs signals ahead behind tied median_delta avoided_loss new_loss").split()


def render(summary, monthly):
    records = {}
    for r in summary:
        code = r["test"]
        if code not in ORDER or code in records:
            raise ValueError(f"Unexpected strategy or duplicate {code}")
        fields = {}
        for key in FIELDS:
            if code == "WF1" and key in ("jan_net", "older_net") and not r[key]:
                fields[key] = None
                continue
            fields[key] = float(r[key])
            if not math.isfinite(fields[key]):
                raise ValueError(f"Nonfinite {key} in {code}")
        if str(r["passed"]).lower() not in ("true", "false"):
            raise ValueError(f"Invalid study decision for {code}")
        records[code] = dict(test=code, description=r["description"], failed=r["failed"],
                             passed=str(r["passed"]).lower() == "true", monthly={}, **fields)
    if set(ORDER) != set(records):
        raise ValueError(f"Missing cases {sorted(set(ORDER) - set(records))}")
    for r in monthly:
        values = records[r["test"]]["monthly"]
        month = r["month"]
        net = float(r["net"])
        if month not in MONTHS or month in values or not math.isfinite(net):
            raise ValueError(f"Invalid monthly result for {r['test']} in {month}")
        values[month] = net
    for r in records.values():
        values = r["monthly"]
        if set(values) != set(MONTHS) or abs(sum(values.values()) - r["base_net"]) > .06:
            raise ValueError(f"Monthly totals do not match the full run for {r['test']}")
        r["monthly"] = [values[m] for m in MONTHS]
    data = json.dumps([records[k] for k in ORDER], ensure_ascii=False, separators=(",", ":"))
    return PAGE.replace("__DATA__", data.replace("<", r"\u003c"))


def read(name):
    with (DOC / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def build():
    page = render(read("summary.csv"), read("monthly.csv"))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Which gold entries to keep?</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f4f5f1;color:#162f32;font:15px/1.42 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1220px;margin:auto;padding:24px 24px 36px}
header,nav,.line,.tabs,.legend,label{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.line{justify-content:space-between}
header{font-size:13px;font-weight:650}
header strong{font-size:12px;letter-spacing:.08em}
header strong:before{content:"";display:inline-block;width:8px;height:13px;background:#a77219;transform:skewX(-15deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,37px);letter-spacing:-.04em;line-height:1.12;margin:18px 0 6px}
p{margin:6px 0;color:#475c5e}
.alert{font-size:14px;color:#694619;border-left:3px solid #b98839;padding-left:9px}
button,select{cursor:pointer;color:inherit;font:inherit}
button{border:0;background:none}
select{background:white;color:#153d40;padding:4px 8px;font-weight:650;border:1px solid #dce5df;border-radius:6px}
button:focus-visible,.scroll:focus-visible,a:focus-visible,select:focus-visible{outline:3px solid #cf931e;outline-offset:-2px}
section{margin:12px 0 16px;background:white;border:1px solid #d6dfda;border-radius:14px;overflow:hidden}
.focus{background:#153d40;color:#fff;padding:13px 18px 15px}
label{gap:8px;font-size:14px;font-weight:600}
#description{font-size:14px;font-weight:400;flex:1}
.cards{display:grid;grid-template-columns:repeat(4,1fr);margin-top:12px;gap:12px}
.cards div{display:grid;border-left:1px solid #ffffff30;padding-left:16px}
.cards div:first-child{padding-left:0;border:0}
.cards span,.cards small{font-size:12px;color:#dcecea}
.cards b{font-size:23px;letter-spacing:-.02em}
.cards div:last-child b{color:#ffdf9d}
.legend{font-size:12px;color:#475c5e}
.legend span:before{content:"";display:inline-block;width:11px;height:9px;background:#148974;margin-right:5px}
.legend span:last-child:before{background:#b47512;height:3px;vertical-align:middle}
.chart{padding:10px 18px;font-size:13px}
.hscroll,.scroll{overflow:auto}
#months{display:grid;grid-template-columns:repeat(11,1fr);min-width:700px;text-align:center;font-size:12px;gap:5px;margin:7px 0 2px}
.plot{display:block;height:80px;position:relative;margin:2px 0;background:linear-gradient(transparent 49%,#d9e1df 49% 51%,transparent 51%)}
.plot b,.plot i{position:absolute;display:block;left:31%;width:38%;border-radius:2px;background:#148974}
.neg .plot b{background:#d77e65}
.plot i{left:22%;width:56%;background:#b47512;height:3px;box-shadow:0 0 0 1px white}
.tabs{gap:2px;background:#e2e8e4;border-radius:11px;padding:4px;width:fit-content}
.tabs button{padding:7px 13px;border-radius:8px;font-size:14px;font-weight:600}
.tabs button:hover{background:white}.tabs button[aria-pressed=true]{color:white;background:#153d40}
.intro{padding:13px 17px 11px}
#status,footer,.hint{font-size:13px;color:#465e60}
#context{font-size:14px;margin:5px 0 0}
.scroll{max-height:75vh}
table{width:100%;min-width:810px;border-spacing:0;font-size:14px}
th,td{text-align:right;vertical-align:middle;padding:8px 9px;border-bottom:1px solid #e4e9e6}
thead th{position:sticky;top:0;z-index:2;white-space:nowrap;font-size:12px;padding:0;background:#eef3f0}
thead button{padding:10px 9px;width:100%;text-align:inherit}
thead button:hover,thead th[aria-sort]:not([aria-sort=none]){background:#d6e9e3;color:#0a5044}
th:first-child{position:sticky;left:0;z-index:1;text-align:left;width:31%;min-width:240px;box-shadow:1px 0 #e5ebe8}
tbody th{background:#fff;font-size:13px;font-weight:400}
thead th:first-child{z-index:3}
tbody tr:hover>*,tbody tr.on>*{background:#f0f7f4}
tbody tr.on th{box-shadow:inset 3px 0 #148974}
tbody tr:first-child>*{border-bottom:2px solid #c1d6d0}
td:last-child,thead th:last-child button{padding-right:16px}
.strategy{display:flex;align-items:center;gap:9px;text-align:left;width:100%;padding:0}
.strategy b{flex:0 0 48px;text-align:center;background:#e3efe9;color:#10554d;padding:5px;border-radius:6px}
tr:first-child .strategy b{background:#faedcf;color:#704812}
.pos{color:#00614e}.neg{color:#9a342d}
.money{position:relative;isolation:isolate;min-width:80px;font-weight:620;white-space:nowrap;padding:5px 4px}
.money:before,.money:after{content:"";position:absolute;inset:0 auto 0 50%;width:1px;background:#d6e0dd;z-index:-1}
.money:after{width:var(--w);background:#ceeee2;border-radius:4px}
.neg .money:after{background:#fce0d8;right:50%;left:auto}
.hint{margin:0;background:#fafbf9;padding:10px 16px}
.small{font-size:12px;color:#536565}
@media(max-width:850px){
main{padding:16px 10px}.line{gap:8px}.cards{grid-template-columns:repeat(2,1fr)}
.cards div:nth-child(3){border-left:0;padding-left:0}
.cards b{font-size:20px}.cards small{font-size:11px}.tabs button{font-size:13px;padding:7px 8px}
.intro,.focus,.chart{padding:11px}table{min-width:725px}
th:first-child{width:20%;min-width:145px}.strategy{display:block}
.strategy b{display:inline-block;padding:2px 6px;margin:0 5px 3px 0}
tbody th{font-size:12px}td,th{padding:6px}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="summary.csv">Results CSV</a><a href="monthly.csv">Monthly CSV</a></nav></header>
<h1>Which gold entries held up?</h1>
<p>Ten entry filters and one monthly selection rule against L21. $1,000 start · 1:500 modeled leverage · 0.50% planned risk per ticket</p>
<p class="alert">All 12 versions missed the $2,000 target. Every version lost money with the simulated quote check and transmission delay. These tests reuse historical data.</p>
<noscript>Enable JavaScript to compare results or open the CSV files above.</noscript>
<section aria-label="Selected strategy">
<div class="focus"><div class="line"><label>Inspect <select id="pick"></select></label><strong id="description"></strong></div>
<div id="cards" class="cards" aria-live="polite"></div></div>
<div class="chart">
<div class="line"><strong>Monthly net · 2026 through December 22</strong><div class="legend"><span id="series"></span><span>L21 reference</span></div></div>
<div class="hscroll" tabindex="0" role="region" aria-label="Monthly net comparison"><div id="months"></div></div>
<span class="small" id="decision"></span>
</div></section>
<div class="tabs" role="group" aria-label="Compare results">
<button data-view="main">Performance</button><button data-view="entries">Activity &amp; risk</button>
<button data-view="checks">Stress tests</button><button data-view="months">Two-month goal</button><button data-view="paired">Same dates</button>
<button data-view="ticks">Tick periods</button><button data-view="latency">Order delays</button></div>
<section id="comparison">
<div class="intro"><div class="line"><strong id="title"></strong><span id="status" aria-live="polite"></span></div><p id="context"></p></div>
<div class="scroll" id="scroll" tabindex="0" role="region" aria-label="Scrollable comparison">
<table aria-labelledby="title"><thead id="head"></thead><tbody id="body"></tbody></table></div>
<p class="hint" id="hint"></p></section>
<footer>
<p>All dates use broker time. L21 stays first in each table. WF1 picks a rule each month using the preceding 60 sessions. It used earlier data for selection and chose F09 for December, so their quote results are identical.</p>
<p>All figures come from offline simulations with assumed costs. Stop losses may fill beyond their planned levels. The study does not observe real orders, broker acceptance or live returns.</p>
</footer>
</main>
<script>
const rows=__DATA__, ref=rows[0], byId=id=>document.getElementById(id);
const pick=byId('pick'), tabs=[...document.querySelectorAll('[data-view]')];
const titles={
 test:'Strategy',base_net:'Net',dd_pct:'Max DD',trades:'Trades',adds:'Adds',peak_open:'Peak open',risk_peak:'Peak risk',passed:'Passed',
 wide_net:'Wide spread',stress_net:'Higher costs',older_net:'2025',jan_net:'Jan 2026',without_march:'Excl. Mar 18–19',
 median2:'Median end',best2:'Best end',worst2:'Worst end',losing2:'Losing',doubled2:'Doubled',
 ahead:'Ahead',behind:'Behind',tied:'Tied',median_delta:'Median difference',avoided_loss:'Losses avoided',new_loss:'New losses',
 tick_net:'0 ms',arrival250:'250 ms',arrival500:'500 ms',arrival1000:'1,000 ms',preflight_net:'Check + send',
 per_day:'Per day',worst_day:'Worst day',costs:'Costs',signals:'Signals',buys:'Buys',sells:'Sells',tick_count:'Trades',
 prior_net:'Dec 4–15',recent_net:'Dec 16–24',positive_splits:'Positive',late_net:'Jul–Dec',decision250:'Check only'
};
const views={
 main:['Full run · 231 sessions from February 2 to December 22, 2026',
 'Net includes modeled costs. Max DD measures the largest equity decline from a peak. Trades per day include sessions without trades.',
 ['base_net','dd_pct','trades','per_day','worst_day','costs','passed']],
 entries:['Signals, fills and simultaneous positions',
 'Adds are entries while a trade is open. Peak risk sums the original planned risks on open positions as a percentage of capital at entry.',
 ['signals','trades','buys','sells','adds','peak_open','risk_peak']],
 checks:['Separate cost and date checks',
 'Wider spreads and higher costs apply separately. The date checks cover 80 earlier sessions in 2025, January 8–30 and July 1–December 22, 2026. The final run skips only March 18–19 entries and resizes later trades.',
 ['wide_net','stress_net','older_net','jan_net','late_net','without_march']],
 months:['Can $1,000 reach $2,000? · 189 two-month restarts',
 'Each window begins with $1,000. Losing counts finishes below $1,000. Doubled counts finishes of at least $2,000. These windows overlap and do not measure independent probabilities.',
 ['worst2','median2','best2','losing2','doubled2']],
 paired:['Matched two-month returns · 189 starting dates',
 'Each difference compares the ending balance with L21 for the same dates. An avoided loss finished at or above $1,000 when L21 lost money. A new loss finished below $1,000 when L21 broke even or gained.',
 ['ahead','behind','tied','median_delta','avoided_loss','new_loss']],
 ticks:['Recorded MT5 quotes · 15 sessions, December 4–24, 2026',
 'The first two columns show continuous net and trades at 0 ms. The two periods then restart separately at $1,000. Positive counts profitable runs out of eight across two periods and four transmission delays.',
 ['tick_net','tick_count','prior_net','recent_net','positive_splits']],
 latency:['Simulated order delays · All 15 quote sessions',
 'Fixed delays use the last known quote at arrival and keep size, stop and target unchanged. Check + send requires an unchanged bid and ask after 150 ms before a 250 ms transmission. Check only waits 250 ms for the same test and adds no transmission delay.',
 ['tick_net','arrival250','arrival500','arrival1000','preflight_net','decision250']]
};
const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}),usd=n=>money.format(n);
const safe=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const cash=k=>k.endsWith('_net')||k.startsWith('arrival')||['without_march','median2','best2','worst2','worst_day','decision250','median_delta'].includes(k);
const percent=v=>v.toFixed(2)+'%';
const months='Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const extent=Math.max(1,...rows.flatMap(r=>r.monthly.map(Math.abs)));
let sort='test',ascending=true,view='main';
function profile(){
 const r=rows.find(v=>v.test===pick.value);
 byId('description').textContent=r.description;
 const metrics=[
  ['Net after costs',usd(r.base_net),'L21 '+usd(ref.base_net)],
  ['Max equity drawdown',percent(r.dd_pct),'L21 '+percent(ref.dd_pct)],
  ['Trades per session',r.per_day.toFixed(2),r.buys+' buys · '+r.sells+' sells'],
  ['Best two-month finish',usd(r.best2),r.doubled2+' of 189 reached $2,000']
 ];
 byId('cards').innerHTML=metrics.map(([title,value,detail])=>'<div><span>'+title+'</span><b>'+value+'</b><small>'+detail+'</small></div>').join('');
 byId('series').textContent=r.test+' monthly net';
 byId('months').innerHTML=r.monthly.map((n,i)=>{
  const other=ref.monthly[i],height=46*Math.abs(n)/extent,base=50-46*other/extent;
  const info=months[i]+' · '+r.test+' '+usd(n)+' · L21 '+usd(other);
  return '<div class="'+(n<0?'neg':'pos')+'" title="'+info+'" aria-label="'+info+'" role="img">'+usd(n)+'<span class="plot"><b style="height:'+height+'%;top:'+(n<0?50:50-height)+'%"></b><i style="top:calc('+base+'% - 1px)"></i></span>'+months[i]+'</div>';
 }).join('');
 byId('decision').textContent=r.test==='L21'?'L21 is the reference. Compare other rules using the selector above.':
   r.ahead+' of 189 two-month periods beat L21 on the same dates. The median difference was '+usd(r.median_delta)+'.';
}
function draw(){
 const [title,context,keys]=views[view],origin=view==='months'?1000:0;
 const scale=Math.max(1,...rows.flatMap(r=>keys.filter(k=>cash(k)&&r[k]!==null).map(k=>Math.abs(r[k]-origin))));
 function cell(r,k){
  const v=r[k];
  if(v===null)return '<td class="small">Training</td>';
  if(cash(k)){
   const d=v-origin,color=d<0?'neg':d>0?'pos':'';
   return '<td class="'+color+'"><div class="money" style="--w:'+(50*Math.abs(d)/scale)+'%">'+usd(v)+'</div></td>';
  }
  const text={dd_pct:percent(+v),risk_peak:percent(+v),per_day:(+v).toFixed(2),costs:usd(v),passed:v?'Yes':'No',positive_splits:v+' / 8',losing2:v+' / 189',doubled2:v+' / 189'};
  return '<td>'+(text[k]??v)+'</td>';
 }
 const list=rows.slice(1).sort((a,b)=>{
  if(a[sort]===null||b[sort]===null)return Number(a[sort]===null)-Number(b[sort]===null);
  return (ascending?1:-1)*(sort==='test'?rows.indexOf(a)-rows.indexOf(b):a[sort]-b[sort]);
 });
 tabs.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));
 byId('title').textContent=title;
 byId('context').textContent=context;
 byId('status').textContent='L21 first · '+titles[sort]+(ascending?' ↑':' ↓');
 byId('head').innerHTML='<tr>'+['test',...keys].map(k=>{
  const active=sort===k,aria=active?(ascending?'ascending':'descending'):'none';
  return '<th scope="col" aria-sort="'+aria+'"><button data-key="'+k+'">'+titles[k]+(active?(ascending?' ↑':' ↓'):' ↕')+'</button></th>';
 }).join('')+'</tr>';
 byId('body').innerHTML=[ref,...list].map(r=>{
  const on=r.test===pick.value;
  return '<tr class="'+(on?'on':'')+'"><th scope="row"><button class="strategy" data-code="'+r.test+'" aria-pressed="'+on+'"><b>'+r.test+'</b><span>'+safe(r.description)+'</span></button></th>'+keys.map(k=>cell(r,k)).join('')+'</tr>';
 }).join('');
 byId('hint').textContent='Select a strategy for its monthly chart. Select a heading to sort.'+(keys.some(cash)?' Dollar bars share one scale centered on '+usd(origin)+'.':'');
 byId('scroll').scrollTop=0;
}
pick.innerHTML=rows.map(r=>'<option>'+r.test+'</option>').join('');
pick.value='WF1';
pick.addEventListener('change',()=>{profile();draw();});
byId('body').addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button)return;
 pick.value=button.dataset.code;
 profile();draw();pick.focus({preventScroll:true});pick.scrollIntoView({block:'center'});
});
tabs.forEach(tab=>tab.addEventListener('click',()=>{
 view=tab.dataset.view;
 if(!views[view][2].includes(sort)){sort='test';ascending=true;}
 draw();byId('scroll').scrollLeft=0;
}));
byId('head').addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button)return;
 const k=button.dataset.key;
 ascending=sort===k?!ascending:['test','dd_pct','risk_peak','losing2','costs'].includes(k);
 sort=k;
 draw();byId('head').querySelector('[data-key="'+k+'"]').focus({preventScroll:true});
});
profile();draw();
</script></body></html>"""


if __name__ == "__main__":
    build()
