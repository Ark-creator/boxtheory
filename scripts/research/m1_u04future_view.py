"""Build the self-contained U04 scenario explorer from local simulation results."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-u04future-mt5-2026-12-27"
PROFILES = ("P20", "P35", "P40")
COSTS = ("base", "stress")
COLUMNS = [f"{p}_{c}" for c in COSTS for p in PROFILES]
STATS = ("runs profitable first_positive second_positive both_positive median average "
         "p05 p95 worst best median_dd max_dd dd20 dd30 hit_4x").split()


def index(r):
    return COLUMNS.index(r["profile"]+"_"+r["cost"])


def numeric(r, keys):
    vals = [float(r[k]) for k in keys]
    if not all(map(math.isfinite, vals)):
        raise ValueError("Nonfinite result")
    return vals


def render(results, daily, summary):
    paths, groups, table = {}, {}, {}
    for r in results:
        n, draw = int(r["path"]), int(r["draw"])
        name = r["regime"]
        p = paths.setdefault(n, dict(id=n, draw=draw, name=name, r=[None]*6, d=[None]*43))
        series = groups.setdefault(name, {})
        j = index(r)
        if (name=="All" or n < 1 or p["name"]!=name or p["draw"]!=draw
                or series.setdefault(draw,n)!=n or p["r"][j] is not None):
            raise ValueError(f"Unmatched or duplicate path {n}")
        net, dd, count, first, second, high, end, gold = numeric(
            r, "net dd_pct trades first_net second_net peak_flat balance gold_pct".split())
        if (abs(1000+net-end)>.011 or abs(net-first-second)>.011 or dd<0 or count<0
                or high+.011<max(1000,end) or abs(p.setdefault("gold",gold)-gold)>.011):
            raise ValueError(f"Check account values for {n}")
        p["r"][j] = dict(net=net, dd=dd, count=count, first=first, second=second, high=high,stop=int(r.get("stop_session") or 0))
    if not paths or any(g.keys()!=next(iter(groups.values())).keys() for g in groups.values()):
        raise ValueError("The same source draws must be available in every market")

    for r in daily:
        n, day = int(r["path"]), int(r["session"])
        curve = paths[n]["d"]
        if not 1<=day<=42 or curve[day] is not None:
            raise ValueError(f"Check daily series on {n}")
        curve[day] = numeric(r, ["gold",*COLUMNS])
    for n,p in paths.items():
        curve = p["d"]
        curve[0] = [100,*([1000]*6)]
        if None in curve or None in p["r"] or abs(curve[42][0]-100-p["gold"])>.011:
            raise ValueError(f"Missing daily records for {n}")
        for j,r in enumerate(p["r"],1):
            if (abs(curve[21][j]-1000-r["first"])>.011 or abs(curve[42][j]-1000-r["net"])>.011
                    or max(day[j] for day in curve)>r["high"]+.011):
                raise ValueError(f"Daily balances do not reconcile on {n}")

    for row in summary:
        name = row["regime"]
        slots = table.setdefault(name,[None]*6)
        j = index(row)
        if slots[j] is not None:
            raise ValueError(f"Duplicate summary for {name}")
        v = dict(zip(STATS,numeric(row, STATS)))
        ids = paths.keys() if name=="All" else groups[name].values()
        n = len(ids)
        if (v["runs"]!=n or not 0<=v["both_positive"]<=v["profitable"]<=n
                or not v["worst"]<=v["p05"]<=v["median"]<=v["p95"]<=v["best"]
                or not 0<=v["dd30"]<=v["dd20"]<=n or not 0<=v["hit_4x"]<=n):
            raise ValueError(f"Invalid totals for {name}")
        for field,attr in (("profitable","net"),("first_positive","first"),("second_positive","second")):
            if sum(paths[i]["r"][j][attr]>0 for i in ids)!=v[field]:
                raise ValueError(f"Check {field} for {name}")
        if sum(min(paths[i]["r"][j]["first"],paths[i]["r"][j]["second"])>0 for i in ids)!=v["both_positive"]:
            raise ValueError(f"Check both periods for {name}")
        slots[j] = v
    if set(table)!={"All",*groups} or any(None in v for v in table.values()):
        raise ValueError("Missing market summaries")
    data = dict(paths=[paths[n] for n in sorted(paths)], names=["All",*groups], table=table)
    encoded = json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    return PAGE.replace("__DATA__",encoded)


def build():
    with (DOC/"results.csv").open(encoding="utf-8-sig",newline="") as r, \
            (DOC/"daily.csv").open(encoding="utf-8-sig",newline="") as d, \
            (DOC/"summary.csv").open(encoding="utf-8-sig",newline="") as s:
        page = render(csv.DictReader(r),csv.DictReader(d),csv.DictReader(s))
    (DOC/"index.html").write_text(page,encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · U04 across simulated markets</title><style>
*{box-sizing:border-box}
:root{--ink:#163633;--sub:#4a6563;--line:#dee6e2;--green:#067064;--violet:#664db1;--gold:#99610c}
body{margin:0;color:var(--ink);background:#f3f5f1;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1360px;margin:auto;padding:22px 28px}
header,nav,.bar,.controls,.row,.legend{display:flex;flex-wrap:wrap;align-items:center;gap:12px}
header,.bar{justify-content:space-between}
header{font-size:13px}header b{font-size:12px;letter-spacing:.1em}
header b:before{content:"";display:inline-block;width:9px;height:14px;background:#ae7416;transform:skewX(-14deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1,h2,p{margin:0}
h1{font-size:clamp(26px,3vw,39px);line-height:1.14;letter-spacing:-.04em;margin:18px 0 6px}
h2{font-size:18px;letter-spacing:-.025em}
p,.legend{color:var(--sub);font-size:14px}
button,select{font:inherit;color:inherit;cursor:pointer;background:white;border:1px solid #ccd9d4;border-radius:7px;padding:5px 9px}
button:hover{background:#eef5ef}
:is(button,select,input,a,div):focus-visible{outline:3px solid #b57c21;outline-offset:1px}
.controls{margin:16px 0;gap:8px;font-size:14px}
.controls div{display:flex;padding:3px;background:#e2e9e4;border-radius:10px}
.controls button{border:0;background:transparent;font-weight:600;padding:6px 10px}
.controls button[aria-pressed=true]{background:#183e3c;color:white}
#costHint{margin-left:auto;font-size:13px}
.grid{display:grid;grid-template-columns:1.19fr 1fr;gap:15px;align-items:start}
section{padding:17px;background:#fff;border:1px solid var(--line);border-radius:14px;min-width:0}
section p{margin:4px 0 8px}
.wrap{overflow-x:auto;margin:0 -4px}
table{width:100%;font-size:14px;border-collapse:collapse;text-align:right;white-space:nowrap}
td,th{border-bottom:1px solid var(--line);padding:5px 6px}
th{font-weight:600}
tr>:first-child{text-align:left}
thead th{font-size:12px;color:var(--sub)}
.list button{padding:4px 6px;font-weight:600;font-size:14px;white-space:normal;text-align:left;background:transparent;border-color:transparent}
.list tbody tr{cursor:pointer}
.list tbody tr:hover{background:#eff6f3}
.list tr.chosen{background:#e5f1ea;box-shadow:inset 3px 0 var(--green)}
.list tr.chosen button{color:var(--green)}
.s{color:var(--green)}.p{color:var(--violet)}.g{color:var(--gold)}
.bad{color:#a03b32}
#subset{padding:15px 0 4px;font-size:16px}
.tight td,.tight th{padding:5px 6px}
.note{font-size:12px;margin-top:9px}
.row{margin:9px 0 4px;gap:6px;font-size:13px}
select{max-width:100%}
.legend{gap:16px;font-size:13px;margin-top:10px}
.legend b:before{content:"";display:inline-block;margin-right:6px;width:20px;border-bottom:3px solid;vertical-align:middle}
.legend b.p:before{border-bottom-style:dashed}
svg{display:block;width:100%;touch-action:pan-y;cursor:crosshair}
text{font:12px system-ui,sans-serif;fill:#546d69}
#cursor{display:flex;flex-wrap:wrap;justify-content:space-between;gap:5px;font-size:14px}
#day{margin:10px 0 3px;width:100%;accent-color:#047468;cursor:pointer}
footer{padding:12px 4px;font-size:13px;color:var(--sub)}
@media(max-width:1140px){.grid{grid-template-columns:1fr}main{max-width:820px}#costHint{margin:0}}
@media(max-width:580px){main{padding:13px 9px}section{padding:12px}table,.list button{font-size:13px}.controls{font-size:13px}.controls button{padding:6px}.legend{gap:10px}td,th{padding:6px 4px}#cursor{font-size:12px}}

#day{cursor:pointer;accent-color:var(--green)}
#lock{display:flex;gap:6px;align-items:center;font-size:13px;cursor:pointer}
input[type=checkbox]{accent-color:var(--green);cursor:pointer;margin:0}
#score{border-radius:13px;background:#173c3b;color:white;margin-bottom:14px;padding:14px 18px}
#score .bar{gap:6px;margin-bottom:10px;color:#d8e5de;font-size:13px}
#score h2{color:white}
#cards{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px}
#cards div{font-size:12px;color:#e0ebe8}
#cards b{display:block;color:white;font-size:clamp(18px,1.8vw,23px);font-weight:640;letter-spacing:-.025em}
#cards b.negative{color:#ffc3b3}
#cards b.positive{color:#a2eed9}
#markets td,#markets th{padding:4px 5px}
#markets td.gauge{position:relative;isolation:isolate;min-width:85px}
.gauge span{position:absolute;left:4px;top:5px;height:calc(100% - 10px);background:#c7e8e1;z-index:-1;border-radius:3px;border-left:2px solid var(--green)}
.gauge span.double{background:#e6dff6;border-left-color:var(--violet)}
#markets th{white-space:normal}
#markets tr.chosen th,#markets tr.chosen td{font-weight:650}
#score strong{color:#fddca3}
#cursor{align-items:center}
#cursor b{min-width:16%}
#costHint{font-size:12px}
.em{color:#2756ae}
.legend b.em:before{border-bottom-style:dotted}
#account .active>*{background:#e9f3ef;font-weight:650}
#compare{margin-top:14px}
#costs .chosen>*{background:#eef5f1}
#costs button{font-weight:650;font-size:13px;min-width:56px}
#costs .chosen button{background:#193e3b;color:white}
#costs .split{border-left:1px solid var(--line)}
#costs th.group{text-align:center;color:var(--green);background:#edf6f1}
#costs th.higher{background:#f8f0e7;color:#875412}
#costs td,#costs th{padding:6px 8px}
#costs td:first-child{text-align:left}
th .small{font-size:11px}
#sample{font-size:13px}
@media(max-width:1140px){#cards{grid-template-columns:repeat(3,minmax(0,1fr))}.row{gap:9px}}
@media(max-width:620px){#cards{grid-template-columns:repeat(2,minmax(0,1fr))}#score{padding:11px 13px}#cards{gap:8px}#markets td.gauge{min-width:70px}#markets th{min-width:116px}.legend b:before{width:14px;margin-right:3px}.legend{gap:8px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b>
<nav><a href="REPORT.md">Report</a><a href="PLAN.md">Test plan</a><a href="quotes/QUOTES.md">Quote tests</a>
<a href="results.csv">All results</a><a href="summary.csv">Summaries</a></nav></header>
<h1>How often did U04 earn money in both months?</h1>
<p>Simulated gold prices · $1,000 starting balance · 1:500 modeled leverage · 42 sessions · No live trades</p>
<div class="controls"><b>Maximum risk per trade</b>
<div role="group" aria-label="Maximum planned risk per trade"><button data-profile="0">2%</button><button data-profile="1">3.5%</button><button data-profile="2">4%</button></div>
<div role="group" aria-label="Trading costs"><button data-cost="0">Base costs</button><button data-cost="1">Higher costs</button></div>
<p id="costHint"></p></div>
<div id="score" aria-live="polite"><div class="bar"><h2 id="heading"></h2><span id="budgets"></span></div><div id="cards"></div></div>
<div class="grid">
<section>
<h2>Which markets were more consistent?</h2>
<p>Choose a row. “Profitable” counts paths ending above $1,000. “Both” requires gains in each 21-session period, carrying the first period’s balance into the second.</p>
<div class="wrap" tabindex="0" aria-label="Results by simulated market">
<table class="list"><thead><tr><th>Market</th><th class="s">Profitable</th><th class="p">Both</th><th>5th pct.</th><th>Median</th><th>95th pct.</th></tr></thead><tbody id="markets"></tbody></table></div>
<p class="note">Dollar columns show the 5th, 50th and 95th percentiles of net profit. Bars show each count as a share of the row’s paths. The market mix is a test design. These shares cannot establish future probabilities.</p>
</section>
<section>
<div class="bar"><h2>Follow one price path</h2><select id="path" aria-label="Path number"></select></div>
<p id="sample"></p>
<label id="lock"><input type="checkbox" id="pair" checked>Keep the same source draw when changing markets</label>
<div class="row"><span>Find a path</span><button data-find="low">Lowest net</button><button data-find="mid">Middle</button><button data-find="high">Highest net</button><button data-find="dd">Worst drawdown</button></div>
<div class="legend"><b class="s">2%</b><b class="p">3.5%</b><b class="em">4%</b><b class="g">Gold · start 100</b></div>
<svg id="plot" role="img" aria-label="Daily USD account balances above, gold price index below"></svg>
<input id="day" type="range" min="0" max="42" value="42" aria-label="Session on the chart">
<div id="cursor"></div>
<div class="wrap" tabindex="0" aria-label="Selected path by risk setting">
<table class="tight" style="margin-top:9px"><thead><tr><th>Risk</th><th>Month 1</th><th>Month 2</th><th>Net</th><th>Max DD</th><th>Trades</th></tr></thead><tbody id="account"></tbody></table></div>
<p id="riskNote" class="bad note"></p><p class="note">The chart shows closing balances. Maximum equity drawdown (DD) includes positions still open during each session. The two periods approximate months.</p>
</section>
</div>
<section id="compare">
<div class="bar"><h2 id="groupTitle"></h2><a href="daily.csv">Daily paths</a></div>
<p>Compare all three risk limits on the same prices. Each cost setting includes a spread, adverse fills and a round-trip fee.</p>
<div class="wrap" tabindex="0" aria-label="Risk and cost comparison">
<table id="costs"><thead><tr><th></th><th colspan="5" class="group">Base costs</th><th colspan="5" class="group higher">Higher costs</th></tr>
<tr><th>Risk</th><th>Both</th><th>Median net</th><th>Worst net</th><th>Worst DD</th><th>Hit $4k</th>
<th>Both</th><th>Median net</th><th>Worst net</th><th>Worst DD</th><th>Hit $4k</th></tr></thead><tbody id="tiers"></tbody></table></div>
<p id="impact"></p><p class="note">A $4,000 hit requires a minute ending at or above the target with all positions closed. Position sizes can fall after losses. A sharp gap can push actual losses beyond a planned limit.</p>
</section>
<footer>Each source draw is reused across market designs, risk levels and costs. The paths share historical prices. Results are dependent and hypothetical. Real execution can differ from a simulation.</footer>
</main>
<script>
'use strict';
const {paths,names,table}=__DATA__;
const $=id=>document.getElementById(id),each=(q,fn)=>document.querySelectorAll(q).forEach(fn);
const escapeText=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const cash=x=>usd.format(x),pct=x=>x.toFixed(2)+'%',sign=x=>(x>0?'+':'')+cash(x);
const tiers=['2%','3.5%','4%'],inks=['#067064','#664db1','#2756ae'],classes=['s','p','em'];
const shown=i=>i===0?'All markets':names[i];
const sets=names.map((n,i)=>i?paths.filter(p=>p.name===n):paths);
let profile=1,cost=0,group=0,active,day=42;
const slot=()=>profile+3*cost;
const money=x=>'<td class="'+(x<0?'bad':'s')+'">'+sign(x)+'</td>';
const gauge=(x,n,c='')=>'<td class="gauge"><span class="'+c+'" style="width:calc((100% - 8px) * '+(x/n)+')"></span>'+x+' / '+n+'</td>';
function refresh(){
 each('[data-profile]',b=>b.setAttribute('aria-pressed',Number(b.dataset.profile)===profile));
 each('[data-cost]',b=>b.setAttribute('aria-pressed',Number(b.dataset.cost)===cost));
 $('costHint').textContent=(cost?'$0.32 spread · $0.20 slippage per fill · $0.14':'$0.22 spread · $0.10 slippage per fill · $0.07')+' round-trip fee per ounce';
 const slotID=slot(), rows=names.map(n=>table[n][slotID]),r=rows[group];
 $('heading').textContent=shown(group)+' · '+tiers[profile]+' maximum · '+r.runs+' paths';
 $('budgets').textContent='Open and daily risk limits of '+(profile===0?'3%':'4%')+' each';
 const card=(label,x,t='')=>'<div><b class="'+t+'">'+x+'</b>'+label+'</div>';
 $('cards').innerHTML=card('Profitable after 42 sessions',r.profitable+' / '+r.runs)+card('Profitable in both months',r.both_positive+' / '+r.runs)+
   card('Month 1 profitable',r.first_positive+' / '+r.runs)+card('Month 2 profitable',r.second_positive+' / '+r.runs)+
   card('Median net profit',sign(r.median),r.median<0?'negative':'positive')+card('Median drawdown',pct(r.median_dd));
 $('markets').innerHTML=rows.map((v,i)=>'<tr data-i="'+i+'" class="'+(i===group?'chosen':'')+'"><th><button aria-pressed="'+(i===group)+'">'+escapeText(shown(i))+'</button></th>'+
    gauge(v.profitable,v.runs)+gauge(v.both_positive,v.runs,'double')+money(v.p05)+money(v.median)+money(v.p95)+'</tr>').join('');
 each('[data-i]',r=>r.onclick=()=>{
   group=Number(r.dataset.i);
   if(!$('pair').checked)active=null;
   else if(group)active=sets[group].find(p=>p.draw===active.draw);
   refresh();
   $('markets').querySelector('.chosen button').focus({preventScroll:true});
 });
 const change=table[names[group]][profile+3].median-table[names[group]][profile].median;
 const failures=sets[group].filter(p=>p.r[slotID].stop>0).length;
 $('impact').textContent='At '+tiers[profile]+' risk, higher costs changed the median by '+sign(change)+'. With '+(cost?'higher costs':'base costs')+', '+r.dd20+' of '+r.runs+' runs had a drawdown of at least 20% and '+r.dd30+' reached 30%.'+(failures?' '+failures+' accounts hit the simulated margin stop-out and were valued at zero.':'');
 $('groupTitle').textContent='Risk and cost comparison · '+shown(group);
 $('tiers').innerHTML=tiers.map((label,i)=>'<tr class="'+(profile===i?'chosen':'')+'"><td><button data-risk="'+i+'" aria-pressed="'+(profile===i)+'">'+label+'</button></td>'+
   [0,1].map(c=>{const a=table[names[group]][c*3+i];
     return '<td class="split">'+a.both_positive+' / '+a.runs+'</td>'+money(a.median)+money(a.worst)+'<td>'+pct(a.max_dd)+'</td><td>'+a.hit_4x+'</td>';
   }).join('')+'</tr>').join('');
 $('tiers').querySelectorAll('button').forEach(b=>b.onclick=()=>{profile=Number(b.dataset.risk);refresh();$('tiers').querySelector('.chosen button').focus({preventScroll:true})});
 $('path').innerHTML=sets[group].map(p=>'<option value="'+p.id+'">Path '+p.id+'</option>').join('');
 if(!active)find('mid');else show();
}
function find(kind){
 const ix=slot(),a=sets[group].slice(),key=kind==='dd'?'dd':'net';
 a.sort((p,q)=>p.r[ix][key]-q.r[ix][key]);
 active=a[kind==='low'?0:kind==='mid'?(a.length-1)>>1:a.length-1];
 show();
}
function show(){
 $('path').value=active.id;
 $('sample').textContent=active.name+' · Draw '+active.draw+' · Gold '+(active.gold>0?'+':'')+pct(active.gold);
 const stops=tiers.map((v,i)=>[v,active.r[cost*3+i].stop]).filter(pair=>pair[1]);
 $('riskNote').textContent=stops.length?'Simulated margin stop-out. Equity counted as zero for '+stops.map(([v,at])=>v+' from session '+at).join(', ')+'.':'';
 $('riskNote').hidden=!stops.length;
 $('account').innerHTML=tiers.map((v,i)=>{
  const r=active.r[cost*3+i];
  return '<tr class="'+(profile===i?'active':'')+'"><th class="'+classes[i]+'">'+v+'</th>'+money(r.first)+money(r.second)+money(r.net)+'<td>'+pct(r.dd)+'</td><td>'+r.count+'</td></tr>';
 }).join('');
 draw();
}
function draw(){
 const D=active.d,ix=cost*3+1;
 const plot=$('plot'),W=Math.max(275,plot.clientWidth),x=i=>66+(W-82)*i/42;
 plot.setAttribute('viewBox','0 0 '+W+' 312');
 let out='<path stroke="#b0bbb7" stroke-dasharray="4 4" d="M'+x(21)+' 21V283"/>';
 out+='<text text-anchor="middle" x="'+x(10)+'" y="14">Month 1</text><text text-anchor="middle" x="'+x(32)+'" y="14">Month 2</text>';
 let dots='';
 function panel(columns,top,h,base){
   const v=D.flatMap(d=>columns.map(c=>d[c])),hi=Math.max(...v),lo=Math.min(...v);
   const pad=Math.max((hi-lo)*.09,base*.001),y=n=>top+h*(hi+pad-n)/(hi-lo+2*pad);
   const format=n=>base===100?n.toFixed(1):'$'+n.toFixed(hi-lo<4?2:0);
   for(const z of [hi,base,lo]){
     if(z===base)continue;
     if(Math.abs(y(z)-y(base))<16)continue;
     out+='<path stroke="#dfe8e3" stroke-dasharray="4 3" d="M66 '+y(z)+'H'+x(42)+'"/><text x="59" y="'+(y(z)+4)+'" text-anchor="end">'+format(z)+'</text>';
   }
   out+='<path stroke="#98afa8" d="M66 '+y(base)+'H'+x(42)+'"/><text x="59" y="'+(y(base)+4)+'" text-anchor="end">'+format(base)+'</text>';
   for(const c of columns){
     const i=c-ix,ink=c===0?'#99610c':inks[i],bold=i===profile;
     const dash=c===0||i===0?'':i===1?'stroke-dasharray="6 3"':'stroke-dasharray="2 3"';
     out+='<path fill="none" stroke-linejoin="round" stroke-linecap="round" stroke-width="'+(bold?'2.8':'1.8')+'" stroke="'+ink+'" '+dash+' d="M'+D.map((d,j)=>x(j)+','+y(d[c])).join(' L')+'"/>';
     dots+='<circle cx="'+x(day)+'" cy="'+y(D[day][c])+'" r="'+(bold?4.4:3.6)+'" fill="'+ink+'" stroke="white"/>';
   }
 }
 panel([ix,ix+1,ix+2].filter(i=>i!==ix+profile).concat(ix+profile),24,151,1000);
 panel([0],198,79,100);
 for(let i=0;i<=42;i+=7)out+='<text x="'+x(i)+'" y="301" text-anchor="middle">'+i+'</text>';
 plot.innerHTML=out+'<path stroke="#455e5b" d="M'+x(day)+' 21V282"/>'+dots;
 $('day').value=day;
 $('cursor').innerHTML='<b>Session '+day+'</b>'+tiers.map((v,i)=>'<b class="'+classes[i]+'">'+cash(D[day][ix+i])+'</b>').join('')+
    '<b class="g">'+D[day][0].toFixed(2)+'</b>';
 $('day').setAttribute('aria-valuetext','Session '+day+'. '+tiers.map((v,i)=>v+' risk '+cash(D[day][ix+i])).join(', ')+'. Gold index '+D[day][0].toFixed(2));
}
function point(e){
 const box=$('plot').getBoundingClientRect();
 day=Math.max(0,Math.min(42,Math.round((e.clientX-box.left-66)*42/(box.width-82))));
 draw();
}
$('plot').onpointerdown=point;
$('plot').onpointermove=e=>{if(e.buttons)point(e)};
$('day').oninput=e=>{day=Number(e.target.value);draw()};
$('path').onchange=e=>{active=sets[group].find(p=>p.id===Number(e.target.value));show()};
each('[data-profile]',b=>b.onclick=()=>{profile=Number(b.dataset.profile);refresh()});
each('[data-cost]',b=>b.onclick=()=>{cost=Number(b.dataset.cost);refresh()});
each('[data-find]',b=>b.onclick=()=>find(b.dataset.find));
window.addEventListener('resize',draw);
refresh();
</script></body></html>"""


if __name__ == "__main__":
    build()
