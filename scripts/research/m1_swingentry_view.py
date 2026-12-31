"""Build an offline comparison of the original hybrid, swing control and timing rule."""
import csv
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_swingentry as model

DOC = model.DOC
PROFILES = ("P20", "P35", "P40")
COSTS = ("base", "stress")
PHASES = ("older", "early", "late", "base", "stress")
STATS = ("runs profitable both_positive median average p05 p95 worst best "
         "median_dd max_dd dd20 dd30 hit_4x").split()


def values(row, keys):
    result = {k: float(row[k]) for k in keys}
    if not all(math.isfinite(x) for x in result.values()):
        raise ValueError("A required measurement is missing or nonfinite")
    return result


def render(history, summary, results, selected, *, fixed=(), quotes=(), gaps=(), windows=(), rule=None):
    summary = list(summary)
    models = ["H01", "H01D2", selected]
    if not re.fullmatch(r"W[0-9]+",selected) or {r["model"] for r in summary} != set(models):
        raise ValueError("Expected H01, H01D2 and the selected W model")
    codes = [m+"-"+p for p in PROFILES for m in models]
    regimes = list(dict.fromkeys(r["regime"] for r in summary if r["regime"]!="All"))

    def column(r):
        code = r["model"]+"-"+r["profile"]
        if code!=r["code"]:
            raise ValueError("Inconsistent model and profile")
        return codes.index(code)

    def index(rows, keys, groups, metrics):
        out = {k:[None]*len(codes) for k in groups}
        for r in rows:
            g = out["|".join(r[k] for k in keys)]
            j = column(r)
            if g[j] is not None:
                raise ValueError(f"Duplicate record for {r['code']}")
            g[j] = values(r, metrics)
        if any(None in g for g in out.values()):
            raise ValueError(f"Incomplete records for {keys}")
        return out

    archive = index(history,["phase"],PHASES,
                    "sessions trades buys sells balance net dd_pct peak_gross peak_risk trail_updates".split())
    for g in archive.values():
        if len({r["sessions"] for r in g})!=1 or any(abs(1000+r["net"]-r["balance"])>.011
                or r["buys"]+r["sells"]!=r["trades"] for r in g):
            raise ValueError("Check historical sessions, trades and balances")
    groups = [name+"|"+cost for name in ["All",*regimes] for cost in COSTS]
    stats = index(summary,["regime","cost"],groups,STATS)
    paths, draws = {}, {}
    for r in results:
        n, draw, name = int(r["path"]), int(r["draw"]), r["regime"]
        if name not in regimes or draws.setdefault(name,{}).setdefault(draw,n)!=n:
            raise ValueError("Unexpected group or draw")
        p = paths.setdefault(n, dict(id=n, name=name, draw=draw, data=[None]*(len(codes)*len(COSTS))))
        if r.get("gold_pct") not in (None,""):
            gold = float(r["gold_pct"])
            if not math.isfinite(gold) or abs(p.setdefault("gold",gold)-gold)>.001:
                raise ValueError(f"Unmatched gold return for {n}")
        j = column(r)+len(codes)*COSTS.index(r["cost"])
        if (p["name"],p["draw"])!=(name,draw) or p["data"][j] is not None:
            raise ValueError(f"Inconsistent or duplicate path {n}")
        a = values(r, "net dd_pct first_net second_net peak_flat trades".split())
        if abs(a["net"]-a["first_net"]-a["second_net"])>.011 or a["dd_pct"]<0:
            raise ValueError("Check the two halves of the account")
        p["data"][j] = list(a.values())
    if (not paths or any(None in p["data"] for p in paths.values()) or not regimes or
            any(draws[k].keys()!=draws[regimes[0]].keys() for k in regimes)):
        raise ValueError("Missing paired path results")
    for name in ["All",*regimes]:
        items = [p["data"] for p in paths.values() if name in ("All",p["name"])]
        for ci,cost in enumerate(COSTS):
            for j,r in enumerate(stats[name+"|"+cost]):
                runs = [p[j+len(codes)*ci] for p in items]
                if (len(runs)!=r["runs"] or sum(v[0]>0 for v in runs)!=r["profitable"]
                        or sum(min(v[2:4])>0 for v in runs)!=r["both_positive"]
                        or not r["worst"]<=r["p05"]<=r["median"]<=r["p95"]<=r["best"]
                        or not 0<=r["dd30"]<=r["dd20"]<=r["runs"]):
                    raise ValueError(f"Check totals for {name} {cost} {codes[j]}")
    def replay(rows, fields, predicate):
        data = {}
        for row in rows:
            if row["code"] in codes and predicate(row):
                if row["code"] in data:
                    raise ValueError("Duplicate quote or gap record")
                data[row["code"]] = values(row, fields.split())
        if data and set(data)!=set(codes):
            raise ValueError("Partial quote or gap results")
        return [data[k] for k in codes] if data else []

    samples = dict(
        history=replay(fixed, "sessions net dd_pct trades", lambda r:r["scenario"]=="main"),
        gap=replay(gaps, "max_loss_pct", lambda r:float(r["jump_pct"])==2.0))
    quotes = list(quotes)
    for timing in ("main","jitter"):
        samples[timing] = replay(quotes, "paths median positive both_positive median_dd_pct median_trades no_trades",
                                 lambda r:r["scenario"]==timing and int(r.get("block",0))==0)
    samples["restarts"] = {}
    for phase in ("older","early","late"):
        for cost in COSTS:
            group = replay(windows, "runs profitable median separate separate_wins",
                           lambda r:r["phase"]==phase and r["cost"]==cost)
            if group:
                samples["restarts"][phase+"|"+cost] = group
    payload = dict(models=models, rule=rule, samples=samples, markets=["All",*regimes],
                   history=archive, stats=stats, paths=[paths[n] for n in sorted(paths)])
    encoded = json.dumps(payload,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    return PAGE.replace("__DATA__",encoded)


def read(name, *, optional=False):
    path = DOC/(name+".csv")
    if optional and not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def build():
    selected = model.chosen()
    rule, = [r for r in read("selection") if r["model"]==selected]
    page = render(read("history"),read("summary"),read("results"),selected,
                  fixed=read("quotes/fixed",optional=True),
                  quotes=read("quotes/summary",optional=True),
                  gaps=read("gaps/summary",optional=True),windows=read("window-summary",optional=True),rule=rule)
    (DOC/"index.html").write_text(page,encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Swing entry timing</title>
<style>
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
.grid{display:grid;grid-template-columns:1.1fr 1fr;gap:15px;align-items:start}
section{padding:17px;background:#fff;border:1px solid var(--line);border-radius:14px;min-width:0}
section p{margin:4px 0 8px}
.wrap{overflow-x:auto;margin:0 -4px}
table{width:100%;font-size:14px;border-collapse:collapse;text-align:right;white-space:nowrap}
td,th{border-bottom:1px solid var(--line);padding:6px 7px}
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
footer{padding:12px 4px;font-size:13px;color:var(--sub)}
@media(max-width:1140px){.grid{grid-template-columns:1fr}main{max-width:820px}#costHint{margin:0}}
@media(max-width:580px){main{padding:13px 9px}section{padding:12px}table,.list button{font-size:13px}.controls{font-size:13px}.controls button{padding:6px}.legend{gap:10px}td,th{padding:6px 4px}#cursor{font-size:12px}}

.controls{margin:14px 0 10px}
#riskHint{font-size:13px;margin-left:auto}
#headlines{background:#183d3b;border-radius:11px;margin-bottom:14px;padding:14px 17px;color:white}
#headlines h2{font-size:16px}
#headlines .bar{font-size:13px;color:#deeee8}
#metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-top:9px}
#metrics div{font-size:12px;color:#deeee8}
#metrics b{display:block;color:white;font-size:clamp(17px,1.8vw,23px);letter-spacing:-.025em;font-weight:640}
#metrics i{font-style:normal;color:#b4ceca;font-weight:400}
.label{display:flex;align-items:center;gap:5px;color:var(--sub);font-size:13px;flex-wrap:wrap}
#history{margin-bottom:14px}
#history td,#history th{padding:5px 8px}
#history .wrap{margin-top:7px}
#history .base{background:#f4f7f1}
#history .changes{background:#e7f4eb;color:#086553}
#history th.together{background:#eef6f3;text-align:center;color:var(--green)}
#history th.new{background:#f4f1fa;color:var(--violet)}
td.split{border-left:1px solid var(--line)}
td.old{color:var(--green)}
td.new{color:var(--violet)}
#regimes .flag{display:inline-block;padding:1px 6px;border-radius:6px}
.up{color:#0c6554;background:#e7f4eb}
.down{color:#9c3a2b;background:#fceee6}
#regimes td,#regimes th{padding:4px 5px}
#regimes th{white-space:normal}
#regimes td.spark{width:26%;min-width:62px;padding:0 4px}
.spark svg{display:block;width:100%;height:26px;overflow:visible}
#compare{margin-top:14px}
#compare th,#compare td{padding:5px 8px}
#tiers .focus>*{background:#f0f6f3}
#tiers button{font-size:13px;font-weight:640}
#tiers .focus button{background:#173d3c;color:white}
#tiers .base th{border-left:3px solid #0b7f69}
#tiers .alternative th{border-left:3px solid #9a661d}
#tiers .updated th{border-left:3px solid var(--violet)}
#regimes td.spark{width:14%;min-width:56px}
#history .together.control{color:#865618;background:#faf4e9}
#history td,#history th{padding:6px 6px}
#history th.sel{box-shadow:inset 0 -2px var(--green)}
.list th.selected{box-shadow:inset 0 -2px var(--green)}
#regimes td.other{color:var(--sub)}
#regimes td.control{color:#865618}
#point{margin:6px 0}
#screen{margin:0 0 14px;padding:8px 14px;background:white;border:1px solid var(--line);border-radius:10px}
#screen .groups{display:flex;flex-wrap:wrap;gap:5px;margin-top:6px}
#screen .groups span{padding:3px 7px;border-radius:5px;font-size:13px}
#screen p{font-size:13px}
#evidence{margin-bottom:14px}
#evidence th,#evidence td{padding:5px 10px}
#evidence tr:last-child th,#evidence tr:last-child td{background:#f4f1fa}
#evidence .bad{font-weight:650}
#evidence p{margin-bottom:0}
#evidence #idle{font-size:14px;color:#805112;margin-top:7px;font-weight:600}
#transitions{margin-top:12px;padding:10px;background:#f5f6f3;border-radius:8px}
#transitions strong{font-size:14px}
#transitions .switches{display:flex;gap:3px;height:12px;margin:8px 0}
#transitions .switches i{display:block;border-radius:3px}
#counts{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px}
#counts i{display:inline-block;margin-right:5px;width:8px;height:8px;border-radius:3px}
#direction{font-size:13px;margin-bottom:0}
#regimes .flag{padding:1px 4px}
@media (min-width:1141px) { .grid{grid-template-columns:1.23fr 1fr} }

.note{font-size:13px}
details{color:var(--sub);font-size:13px;margin-top:5px}
summary{cursor:pointer;color:var(--green);font-weight:600}
details p{margin:5px 0 0}
#details th,#details td{padding:4px 7px}
#diag{width:100%;display:block;touch-action:pan-y;cursor:crosshair}
#diag text{font-size:12px;fill:#46625d;font-family:system-ui,sans-serif}
#diag text.title{font-weight:650;fill:var(--ink)}
#paired{font-size:14px;font-weight:550;color:var(--ink);min-height:40px}
#point{font-size:13px}
#quote{border-left:3px solid #bc872d;background:#fff7e6;padding:8px 12px;color:#6e4717}
button[aria-pressed=true]{font-weight:660}
@media(max-width:1140px){#riskHint{margin:0}#metrics{grid-template-columns:1fr 1fr}#diag{max-width:570px;margin:auto}}
@media(max-width:620px){#headlines{padding:10px 12px}#metrics{gap:8px}#metrics b{font-size:16px}#regimes th{min-width:125px}#regimes td.spark{min-width:55px}.list button{padding:4px 0}#regimes td{font-size:13px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b><nav>
<a href="REPORT.md">Report</a><a href="PLAN.md">Rule changes</a><a href="quotes/QUOTES.md">Quote tests</a><a href="gaps/GAPS.md">Gap risk</a>
</nav></header>
<h1>Does stricter swing timing improve results?</h1>
<p id="intro"></p>
<details><summary>How the strategies differ</summary>
<p>H01 takes reversals and directional trades. H01D2 keeps only reversals. The selected W rule adds entry filters to H01D2. Use H01D2 to isolate timing changes and H01 to assess the combined effect of dropping directional trades and filtering entries. <a href="PLAN.md">See the rules</a>.</p><p id="policy"></p></details>
<div class="controls">
<b>Compare with</b>
<div role="group" aria-label="Benchmark"><button data-ref="0">H01</button><button data-ref="1">H01D2</button></div>
<b>Max risk per trade</b>
<div role="group" aria-label="Maximum planned risk per ticket"><button data-risk="0">2%</button><button data-risk="1">3.5%</button><button data-risk="2">4%</button></div>
<b>Path costs</b>
<div role="group" aria-label="Simulated path trading costs"><button data-cost="0">Base</button><button data-cost="1">Higher</button></div>
<p id="riskHint"></p></div>
<div id="headlines" aria-live="polite"><div class="bar"><h2 id="hTitle"></h2><span id="hOrder"></span></div><div id="metrics"></div></div>
<details id="screen"><summary id="pass"></summary><div id="criteria" class="groups"></div><p>The screen always uses all markets and both price cost levels, with H01D2 as the control. A pass still needs validation on fresh quotes.</p></details>
<section id="history"><div class="bar"><h2>Historical MT5 candles</h2><label class="label">Show <select id="hMetric">
<option value="net">Net profit and drawdown</option><option value="size">Trades and exposure</option></select></label></div>
<div class="wrap" tabindex="0" aria-label="Historical samples by strategy"><table id="archive"></table></div>
<p class="note" id="hInfo"></p>
</section>
<section id="evidence" hidden><div class="bar"><h2>Quote replay and gap losses</h2><label class="label">Resampled quote timing <select id="timing"><option value="main">Main</option><option value="jitter">Variable delays</option></select></label></div>
<div class="wrap" tabindex="0" aria-label="Execution evidence"><table id="replays"></table></div>
<p id="idle" hidden></p>
<p class="note"><strong>Day order changes the result.</strong> With a 3.5% ceiling and main timing, 443 of 461 W02 trades came on days preceded by a different session than in the recording. Keeping the five-day sequences together produced no trades in any of the six possible orders. <a href="order-summary.csv">Order tests</a> · <a href="quotes/QUOTES.md">Source dates</a></p>
<p class="note" id="sampleNote"></p></section>
<div class="grid">
<section>
<div class="bar"><h2>Simulated markets</h2>
<label class="label">Compare <select id="metric"><option value="both_positive">Both halves profitable</option>
<option value="profitable">Profitable at end</option><option value="median">Median net</option><option value="average">Average net</option>
<option value="p05">5th percentile net</option><option value="worst">Lowest net</option><option value="median_dd">Median drawdown</option>
<option value="max_dd">Worst drawdown</option><option value="dd20">Drawdown ≥ 20%</option></select></label></div>
<p>Choose a market. Each path spans 42 sessions, roughly two months. Consistency requires a profit in each 21-session half of one continuous account.</p>
<div class="wrap" tabindex="0" aria-label="Comparison across market designs"><table class="list">
<thead><tr><th>Market</th><th id="original" class="s">H01</th><th id="adaptive" class="g">H01D2</th><th id="newTitle" class="p"></th><th>Change</th><th id="dTitle">Net</th></tr></thead>
<tbody id="regimes"></tbody></table></div>
<p class="note" id="rInfo"></p>
<div id="transitions"><strong>Which paths earned a profit in both halves?</strong>
<div id="shares" class="switches" aria-hidden="true"></div>
<div id="counts"></div>
<p id="direction"></p></div>
</section>
<section>
<div class="bar"><h2 id="market"></h2>
<label class="label">Plot <select id="axis"><option value="net">Net profit</option><option value="dd">Drawdown</option></select></label></div>
<p id="gold" class="note"></p>
<p id="paired"></p>
<svg id="diag" role="img" aria-label="Matched results on the same simulated price paths"></svg>
<p class="note" id="axisHint"></p>
<div class="bar"><select id="path" aria-label="Price path"></select>
<div class="row"><button data-find="loss">Lowest net</button><button data-find="gain">Highest net</button><button data-find="dd">Worst DD</button></div></div>
<p id="point"></p>
<div class="wrap" tabindex="0" aria-label="Details of matched accounts"><table id="details" class="tight"></table></div>
</section>
</div>
<section id="compare"><div class="bar"><h2 id="compareTitle"></h2><a href="summary.csv">All summaries</a></div>
<p>Compare all models on the same market paths. The lower tail is the 5th percentile of net profit. Drawdown includes open trades. Trades are the average count per path.</p>
<div class="wrap" tabindex="0" aria-label="Outcomes by risk setting"><table>
<thead><tr><th>Max risk</th><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Median net</th><th>Lower tail</th><th>Best net</th><th>Avg trades</th><th>No trades</th><th>Worst DD</th><th>DD ≥ 20%</th><th>Hit $4k</th></tr></thead>
<tbody id="tiers"></tbody></table></div>
<p id="quote"></p>
</section>
<footer>Simulated outcomes share source data. They cannot establish future probabilities. The strategy was developed on these archives. No live trades. &nbsp;
<a href="history.csv">Historical replays</a> · <a href="results.csv">Paired results</a> · <a href="quotes/QUOTES.md">Separate quote tests</a></footer>
</main>
<script>
'use strict';
const {models,rule,samples,markets,history:archive,stats,paths}=__DATA__;
const model=models[2];
const $=id=>document.getElementById(id),each=(q,fn)=>document.querySelectorAll(q).forEach(fn);
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const formatter=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}),money=x=>formatter.format(x);
const sign=x=>(x>0?'+':'')+money(x),pct=x=>x.toFixed(2)+'%',pp=x=>(x>0?'+':'')+x.toFixed(2)+' pp';
const tone=x=>x<0?'bad':x>0?'s':'',td=(x,c='')=>'<td class="'+c+'">'+x+'</td>';
const dollars=x=>td(sign(x),tone(x)),fmt=(v,n)=>v+' / '+n;
const profiles=['2%','3.5%','4%'],costs=['base','stress'];
const groups=markets.map((name,i)=>i?paths.filter(p=>p.name===name):paths);
let risk=1,cost=0,market=0,ref=1,current=null,points=[];
const title=i=>i===0?'All markets':markets[i];
const set=i=>stats[markets[i]+'|'+costs[cost]];
const trio=(g,i=risk)=>g.slice(i*3,i*3+3);
const compare=(g,i=risk)=>[g[i*3+ref],g[i*3+2]];
const pair=p=>compare(p.data,cost*3+risk);
const accounts=p=>trio(p.data,cost*3+risk);
const means=(rows,index)=>rows.reduce((sum,r)=>sum+r[index],0)/rows.length;
const diff=(x,low=false)=>x===0?'':(x>0)!==low?'up':'down';
function historyTable(){
 const size=$('hMetric').value==='size';
 const labels={older:'2025 · Development',early:'Feb–Jun · Development',late:'Jul–Dec · Restart',base:'Feb–Dec 2026',stress:'2026 · Higher costs'};
 if($('hMetric').value==='windows'){
   const header='<thead><tr><th>Period</th><th>Costs</th>'+models.map((m,i)=>'<th colspan="3" class="together '+['','control','new'][i]+'">'+m+'</th>').join('')+'</tr>'+
     '<tr><th></th><th></th>'+'<th>Median net</th><th>Profitable</th><th>Separate wins</th>'.repeat(3)+'</tr></thead>';
   $('archive').innerHTML=header+'<tbody>'+Object.entries(samples.restarts).map(([name,rows])=>{
     const [phase,rate]=name.split('|');
     return '<tr><th>'+labels[phase]+'</th>'+td(rate==='base'?'Base':'Higher')+trio(rows).map(r=>td(sign(r.median),'split '+tone(r.median))+td(fmt(r.profitable,r.runs))+td(fmt(r.separate_wins,r.separate))).join('')+'</tr>';
   }).join('')+'</tbody>';
   $('hInfo').textContent='Each 42-session account starts at $1,000. Profitable counts all overlapping starts. Separate wins counts only starts spaced 42 sessions apart. The three periods use the same archives as the continuous replays.';
   return;
 }
 const title=size?'<th>Trades</th><th>Peak risk</th><th>Peak gross</th>':'<th>Net</th><th>Max DD</th><th>Trades</th>';
 const head='<thead><tr><th colspan="2"></th>'+models.map((k,i)=>'<th class="together '+(i===ref?'sel ':'')+['','control','new'][i]+'" colspan="3">'+k+'</th>').join('')+'<th class="together" colspan="2">vs '+models[ref]+'</th></tr><tr><th>Sample</th><th>Sessions</th>'+title.repeat(3)+(size?'<th>Trades</th><th>Gross</th>':'<th>Net</th><th>DD</th>')+'</tr></thead>';
 const x=v=>v.toFixed(2)+'×';
 $('archive').innerHTML=head+'<tbody>'+Object.entries(labels).map(([phase,label])=>{
   const [a,b]=compare(archive[phase]),n=b.net-a.net,dd=b.dd_pct-a.dd_pct;
   const cells=trio(archive[phase]).map(r=>size?td(r.trades,'split')+td(pct(r.peak_risk))+td(x(r.peak_gross)):td(sign(r.net),'split '+tone(r.net))+td(pct(r.dd_pct))+td(r.trades)).join('');
   const cls=n>0&&dd<0?'changes':'';
   return '<tr class="'+(phase==='base'?'base':'')+'"><th>'+label+'</th>'+td(a.sessions)+cells+
     (size?td(b.trades-a.trades,'split')+td(x(b.peak_gross-a.peak_gross)):td(sign(n),'split '+cls)+td(pp(dd),cls))+'</tr>';
 }).join('')+'</tbody>';
 $('hInfo').textContent=size?'Peak risk is planned risk per order. Peak gross compares position value with the sizing basis at entry. Changes compare '+model+' with '+models[ref]+'.':
 'DD means maximum equity drawdown, including open trades. Changes compare '+model+' with '+models[ref]+' in dollars and percentage points. Green cells mark higher profit with lower drawdown. These dates overlap and have informed earlier research.';
}
function highlights(){
 const [a,b]=compare(set(market));
 $('hTitle').textContent=title(market)+' · '+a.runs+' paths · '+profiles[risk]+' planned maximum';
 $('hOrder').textContent=models[ref]+' → '+model+' · '+(cost?'Higher':'Base')+' costs';
 const card=(label,k,f)=>'<div>'+label+'<b><i>'+f(a[k])+' → </i>'+f(b[k])+'</b></div>';
 $('metrics').innerHTML=card('Median net profit','median',sign)+card('Profitable in both halves','both_positive',x=>fmt(x,a.runs))+card('Median drawdown','median_dd',pct)+card('Profitable at end','profitable',x=>fmt(x,a.runs));
 $('riskHint').textContent=(risk?'4%':'3%')+' combined and daily budgets · '+(cost?'$0.32 spread, double fees and slippage':'$0.22 spread, standard fees and slippage');
 each('[data-ref]',b=>b.setAttribute('aria-pressed',Number(b.dataset.ref)===ref));
 each('[data-risk]',b=>b.setAttribute('aria-pressed',Number(b.dataset.risk)===risk));
 each('[data-cost]',b=>b.setAttribute('aria-pressed',Number(b.dataset.cost)===cost));
}
function scenarios(){
 const k=$('metric').value,count=['profitable','both_positive','dd20'].includes(k),dd=k.endsWith('_dd'),low=dd||k==='dd20';
 $('original').className='s'+(ref===0?' selected':'');
 $('adaptive').className='g'+(ref===1?' selected':'');
 $('dTitle').textContent='vs '+models[ref];
 const pairs=markets.map((m,i)=>compare(set(i)));
 const max=Math.max(.001,...pairs.map(([a,b])=>Math.abs(b[k]-a[k])/(count?a.runs:1)));
 const delta=x=>dd?pp(x):count?(x>0?'+':'')+x:sign(x);
 $('regimes').innerHTML=pairs.map(([a,b],i)=>{
   const change=b[k]-a[k],z=change/(count?a.runs:1)/max*46;
   const fg=diff(change,low)==='up'?'#067064':'#ad5436';
   const v=r=>count?fmt(r[k],r.runs):dd?pct(r[k]):sign(r[k]);
   const spark='<svg aria-hidden="true" viewBox="0 0 100 22" preserveAspectRatio="none"><path stroke="#acb9ad" d="M50 1V21"/><rect x="'+(50+Math.min(z,0))+'" y="5" width="'+Math.abs(z)+'" height="12" fill="'+fg+'" rx="2"/></svg>';
   return '<tr class="'+(market===i?'chosen':'')+'" data-index="'+i+'"><th><button aria-pressed="'+(market===i)+'">'+esc(title(i))+'</button></th>'+trio(set(i)).map((r,j)=>td(v(r),j===2?'new':j===ref?(j===1?'control':'old'):'other')).join('')+td(spark,'spark')+
     td('<span class="flag '+diff(change,low)+'">'+delta(change)+'</span>')+'</tr>';
 }).join('');
 each('[data-index]',r=>r.onclick=()=>{
    const next=Number(r.dataset.index);
    if(next)current=groups[next].find(p=>p.draw===current.draw)||null;
    market=next;refresh();
    $('regimes').querySelector('.chosen button').focus({preventScroll:true});
 });
 $('rInfo').textContent='Right of center means a larger value for '+model+' than '+models[ref]+'. Green shows improvement. '+(count?'Bar lengths use differences in shares so markets of different sizes are comparable.':dd?'Lower drawdown is better.':'Dollar values are net of costs.')+' Each source draw is reused across the market designs.';
}
function tierTable(){
 const group=set(market);
 $('compareTitle').textContent='Risk comparison · '+title(market)+' · '+(cost?'Higher costs':'Base costs');
 $('tiers').innerHTML=group.map((v,i)=>{
    const j=Math.floor(i/3),rows=groups[market].map(p=>p.data[cost*9+i]),avg=means(rows,5);
    return '<tr class="'+(j===risk?'focus ':'')+['base','alternative','updated'][i%3]+'"><th><button data-tier="'+j+'" aria-pressed="'+(j===risk)+'">'+profiles[j]+'</button></th>'+
    td(models[i%3])+td(fmt(v.profitable,v.runs))+td(fmt(v.both_positive,v.runs))+dollars(v.median)+dollars(v.p05)+dollars(v.best)+td(avg.toFixed(1))+td(rows.filter(r=>!r[5]).length)+td(pct(v.max_dd))+td(v.dd20)+td(v.hit_4x)+'</tr>';
 }).join('');
 each('[data-tier]',b=>b.onclick=()=>{
    risk=Number(b.dataset.tier);refresh();$('tiers').querySelector('.focus button').focus({preventScroll:true});
 });
 const count=group.filter(r=>r.hit_4x>0).length;
 $('quote').textContent=(count?'At least one displayed path reached $4,000.':'No displayed path reached $4,000.')+
 ' A hit requires a minute ending flat at or above $4,000. Each strategy starts at $1,000. Gaps and execution delays can push losses beyond planned limits.';
}
function find(which){
 const ix=which==='dd'?1:0;
 const list=groups[market].slice().sort((p,q)=>pair(p)[1][ix]-pair(q)[1][ix]);
 current=list[which==='loss'?0:which==='mid'?(list.length-1)>>1:list.length-1];show();
}
function evidence(){
 const i=3*risk+2, timing=$('timing').value, path=samples[timing];
 const tape=!!samples.history.length,quotes=!!path.length,gap=!!samples.gap.length;
 $('evidence').hidden=!tape&&!quotes&&!gap;
 $('timing').disabled=!quotes;
 const head=['Strategy'];
 if(tape)head.push('Replay net','Trades','Max DD');
 if(quotes)head.push('Median net','Median DD','Profitable','Both halves','Median trades','No trades');
 if(gap)head.push('2% gap loss');
 $('replays').innerHTML='<thead><tr>'+head.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+
  models.map((name,j)=>{
    const n=risk*3+j,h=samples.history[n],q=path[n],g=samples.gap[n];
    return '<tr><th>'+name+'</th>'+(h?dollars(h.net)+td(h.trades)+td(pct(h.dd_pct)):'')+
       (q?dollars(q.median)+td(pct(q.median_dd_pct))+td(fmt(q.positive,q.paths))+td(fmt(q.both_positive,q.paths))+
         td(q.median_trades)+td(fmt(q.no_trades,q.paths)):'')+(g?td(pct(g.max_loss_pct)):'')+'</tr>';
  }).join('')+'</tbody>';
 const inactive=[];
 if(tape&&samples.history[i].trades===0)inactive.push(model+' placed no trades in the recorded quote replay.');
 if(quotes&&path[i].no_trades>0)inactive.push('It skipped every trade on '+path[i].no_trades+' of '+path[i].paths+' resampled paths at this timing.');
 $('idle').hidden=!inactive.length;
 $('idle').textContent=inactive.join(' ')+' Inactive accounts count as neither wins nor losses.';
 $('sampleNote').textContent=(tape?'Replay uses '+samples.history[i].sessions+' recorded sessions at main timing. ':'')+
 (quotes?'Medians and path counts use 42-session resamples from the same archive. ':'')+
 (gap?'Gap loss is the largest hypothetical equity drop after a sudden 2% adverse price move. ':'')+'These tests are separate from the simulated market controls.';
 const all=costs.map(c=>stats['All|'+c]), delays=[samples.main[i],samples.jitter[i]];
 const checks=[
   ['Development activity',rule?rule.eligible==='True':null],
   ['July restart',archive.late[i].net>0],
   ['Recorded quotes',tape?samples.history[i].net>0:null],
   ['Positive quote medians',delays.every(Boolean)?delays.every(r=>r.median>0):null],
   ['Positive market medians',all.every(g=>g[i].median>0)],
   ['More paths profitable in both halves',all.every(g=>g[i].both_positive>g[i-1].both_positive)],
   ['No higher median drawdown',all.every(g=>g[i].median_dd<=g[i-1].median_dd)]
 ];
 const status=checks.some(x=>x[1]===false)?'Failed':checks.some(x=>x[1]==null)?'Pending':'Passed';
 $('pass').className=status==='Failed'?'bad':'s';
 $('pass').textContent=model+' · '+profiles[risk]+' · '+status+' research screen · '+checks.filter(x=>x[1]).length+' of '+checks.length+' checks passed';
 $('criteria').innerHTML=checks.map(([key,v])=>'<span class="'+(v==null?'':v?'up':'down')+'">'+(v==null?'Pending':v?'Pass':'Fail')+' · '+key+'</span>').join('');
}
function transitions(group){
 const wins=r=>r[2]>0&&r[3]>0;
 const hist=[0,0,0,0],counts=[0,0],inactive=[0,0];
 for(const p of group){
   const ab=pair(p);
   hist[Number(wins(ab[0]))+2*Number(wins(ab[1]))]++;
   ab.forEach((r,i)=>{counts[i]+=r[5];inactive[i]+=Number(r[5]===0)});
 }
 const colors=['#c7d3d1','#b95d45','#087366','#7260ae'];
 const labels=['Neither',models[ref]+' only',model+' only','Both strategies'];
 $('shares').innerHTML=hist.map((n,i)=>n?'<i style="background:'+colors[i]+';flex:'+n+'"></i>':'').join('');
 $('counts').innerHTML=hist.map((n,i)=>'<span><i style="background:'+colors[i]+'"></i>'+labels[i]+' '+n+'</span>').join('');
 $('direction').textContent=[models[ref],model].map((m,i)=>m+' averaged '+(counts[i]/group.length).toFixed(1)+' trades with '+inactive[i]+' inactive paths.').join(' ');
}
function refresh(){
 highlights();historyTable();scenarios();tierTable();evidence();
 const group=groups[market];
 transitions(group);
 let ahead=0,improved=0,safer=0;
 for(const p of group){
    const [a,b]=pair(p);
    ahead+=b[0]>a[0];safer+=b[1]<a[1];improved+=b[0]>a[0]&&b[1]<a[1];
 }
 $('market').textContent=title(market);
 const moves=group.map(t=>t.gold).sort((x,y)=>x-y),mid=(moves.length-1)/2;
 $('gold').textContent=moves.every(Number.isFinite)?'Gold over 42 sessions · Median '+pct((moves[Math.floor(mid)]+moves[Math.ceil(mid)])/2)+' · Range '+pct(moves[0])+' to '+pct(moves[moves.length-1]):'';
 $('paired').textContent='Compared with '+models[ref]+' on '+group.length+' paths, '+model+' earned more on '+ahead+', had lower drawdown on '+safer+' and did both on '+improved+'.';
 $('path').innerHTML=group.map(p=>'<option value="'+p.id+'">Path '+p.id+'</option>').join('');
 if(!current)find('mid');else show();
}
function show(){
 const [a,b]=pair(current);
 $('path').value=current.id;
 $('point').textContent=current.name+' · Draw '+current.draw+(current.gold==null?'':' · Gold '+(current.gold>0?'+':'')+pct(current.gold))+' · '+model+' vs '+models[ref]+' '+sign(b[0]-a[0])+' net, '+pp(b[1]-a[1])+' DD';
 $('details').innerHTML='<thead><tr><th>Strategy</th><th>First half</th><th>Second</th><th>Net</th><th>Max DD</th><th>Trades</th></tr></thead><tbody>'+
   accounts(current).map((r,i)=>'<tr><th>'+models[i]+'</th>'+dollars(r[2])+dollars(r[3])+dollars(r[0])+td(pct(r[1]))+td(r[5])+'</tr>').join('')+'</tbody>';
 scatter();
}
function scatter(){
 const svg=$('diag'),W=Math.max(280,svg.clientWidth),H=284,L=59,R=W-18,T=17,B=H-43;
 const ix=$('axis').value==='net'?0:1,series=groups[market].map(p=>({p,a:pair(p)[0][ix],b:pair(p)[1][ix]}));
 const v=series.flatMap(p=>[p.a,p.b]),small=Math.min(...v,0),big=Math.max(...v,0);
 const pad=Math.max(.1,.045*(big-small)),lo=small-pad,hi=big+pad;
 const x=n=>L+(R-L)*(n-lo)/(hi-lo),y=n=>B-(B-T)*(n-lo)/(hi-lo);
 const format=n=>ix?n.toFixed(1)+'%':(n<0?'−':'')+'$'+Math.abs(n).toFixed(0);
 const label=(u,v,s,anchor='middle',css='')=>'<text x="'+u+'" y="'+v+'" text-anchor="'+anchor+'" class="'+css+'">'+s+'</text>';
 svg.setAttribute('viewBox','0 0 '+W+' '+H);
 let html='<path d="M'+L+' '+B+'L'+R+' '+T+'L'+(ix?R+' '+B:L+' '+T)+'Z" fill="#edf6f2"/>';
 const step=ix?Math.max(.1,Math.ceil(big/4*10)/10):Math.max(1,Math.ceil((big-small)/5/5)*5);
 for(let k=Math.ceil(lo/step);k<=Math.floor(hi/step);k++){
   const z=k*step;
   html+='<path stroke="'+(k?'#d7e4dd':'#96afa5')+'" fill="none" d="M'+L+' '+y(z)+'H'+R+'M'+x(z)+' '+T+'V'+B+'"/>';
   html+=label(L-6,y(z)+4,format(z),'end')+label(x(z),B+17,format(z));
 }
 const metric=ix?'drawdown':'net profit';
 html+='<path stroke="#9d7e3b" stroke-width="1.4" stroke-dasharray="5 4" d="M'+L+' '+B+'L'+R+' '+T+'"/>';
 html+=label(L,12,model+' '+metric,'start','title')+label((L+R)/2,H-2,models[ref]+' '+metric,'middle','title');
 points=series.map(t=>({...t,x:x(t.a),y:y(t.b)}));
 let marker='';
 for(const t of points){
   const color=(ix?t.b<t.a:t.b>t.a)?'#08705d':t.b===t.a?'#826831':'#b64f34';
   html+='<circle cx="'+t.x+'" cy="'+t.y+'" r="'+(market?3.2:2.35)+'" fill="'+color+'" opacity="'+(market ? .72 : .44)+'"/>';
   if(t.p===current)marker='<circle cx="'+t.x+'" cy="'+t.y+'" r="6.8" fill="#6446a3" stroke="white" stroke-width="2"/>';
 }
 svg.innerHTML=html+marker;
 $('axisHint').textContent='One dot per path. The diagonal means equal results. '+(ix?'Below it, '+model+' had less drawdown.':'Above it, '+model+' earned more.')+' Select a point or path number. Market changes keep the same source draw.';
}
$('diag').onpointerdown=e=>{
 const r=$('diag').getBoundingClientRect();
 const x=(e.clientX-r.left)*Math.max(280,r.width)/r.width,y=(e.clientY-r.top)*284/r.height;
 const dist=t=>Math.hypot(t.x-x,t.y-y);
 const near=points.reduce((a,b)=>dist(a)<dist(b)?a:b);
 current=near.p;show();
};
$('intro').textContent=model+' filtered swings · H01D2 swing control · H01 original hybrid · Simulated $1,000 accounts · 1:500 modeled leverage · Costs included';
if(rule){
 const filters={veto:'',close:'It also requires a supportive reversal or a strong candle closing in the top 30% for buys or bottom 30% for sells. ',room:'It also requires a supportive reversal or at least half an ATR of room to the opposite range edge. '};
 $('policy').textContent=model+' rejects failed breakouts in the trade direction over the last three minutes against the prior 12-minute range. '+
 filters[rule.mode]+'It skips trades when the three-minute move in the entry direction exceeds '+Number(rule.chase)+'× the 14-minute average true range or estimated costs exceed '+Math.round(100*Number(rule.cost))+'% of the initial stop distance. Both swing-only rules keep fixed stops.';
}
$('timing').onchange=evidence;
if(Object.keys(samples.restarts).length)$('hMetric').insertAdjacentHTML('beforeend','<option value="windows">42-session restarts</option>');
$('newTitle').textContent=model;
$('path').onchange=e=>{current=groups[market].find(p=>p.id===Number(e.target.value));show()};
$('axis').onchange=scatter;
$('metric').onchange=scenarios;
$('hMetric').onchange=historyTable;
each('[data-ref]',b=>b.onclick=()=>{ref=Number(b.dataset.ref);refresh()});
each('[data-risk]',b=>b.onclick=()=>{risk=Number(b.dataset.risk);refresh()});
each('[data-cost]',b=>b.onclick=()=>{cost=Number(b.dataset.cost);refresh()});
each('[data-find]',b=>b.onclick=()=>find(b.dataset.find));
window.addEventListener('resize',scatter);
refresh();
</script></body></html>"""


if __name__ == "__main__":
    build()
