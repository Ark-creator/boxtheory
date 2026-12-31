"""Offline interactive MT5 risk profile comparison. Reads local study CSVs only."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-exposure4-mt5-2026-12-27"
PROFILES = {
    "P20": [2, 3, 3, "Original sizing"],
    "A40": [2, 4, 3, "Raise the combined limit only"],
    "D40": [2, 4, 4, "Raise the combined and daily limits"],
    "P25": [2.5, 4, 4, "Multiply all risk tiers by 1.25"],
    "P30": [3, 4, 4, "Multiply all risk tiers by 1.5"],
    "P35": [3.5, 4, 4, "Multiply all risk tiers by 1.75"],
    "P40": [4, 4, 4, "Double all risk tiers"],
    "S40": [4, 4, 4, "Double the strongest tier only"],
}
CODES = [m + "-" + p for m in ("B02", "U04") for p in PROFILES]
HISTORY = ("base", "older", "late", "stress")
RUNS = ("one", "two", "older", "costs", "sim21", "sim42", "harsh42")
FIXED = ("main", "fast", "slow", "recheck", "stress", "instant")
TIMINGS = ("jitter", "extra", "omit")
GAPS = ("0.5", "1.0", "2.0")


def read(name):
    with (DOC / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def group(rows, field, expected, metrics):
    data = {}
    for r in rows:
        key = str(float(r[field])) if field == "jump_pct" else r[field]
        code = r["code"]
        g = data.setdefault(key, {})
        if code in g:
            raise ValueError(f"Duplicate {key} {code}")
        g[code] = {k: float(r[k]) for k in metrics.split()}
        if not all(math.isfinite(v) for v in g[code].values()):
            raise ValueError(f"Nonfinite value for {key} {code}")
    if set(data) != set(expected) or any(set(g) != set(CODES) for g in data.values()):
        raise ValueError(f"Incomplete {field} groups")
    return data


def render(history, summary, fixed, timings, gaps):
    common = "net trades dd_pct"
    extra = ("max_ticket_loss", "runs_over4_ticket_loss")
    risk_fields = " ".join(extra) if all(set(extra) <= set(r) for r in timings) else ""
    data = dict(
        profiles=PROFILES,
        hist=group(history,"phase",HISTORY,common+" balance peak_risk peak_book peak_gross"),
        runs=group(summary,"test",RUNS,"runs profitable median worst best max_dd touched finished"),
        fixed=group(fixed,"scenario",FIXED,common),
        delays=group(timings,"scenario",TIMINGS,"positive runs median worst best worst_dd_pct "+risk_fields),
        gaps=group(gaps,"jump_pct",GAPS,"max_loss_pct nonpositive"),
    )
    for g in data["hist"].values():
        for r in g.values():
            if abs(r["balance"] - 1000 - r["net"]) > .011:
                raise ValueError("Historical profit does not reconcile")
    for kind, count in (("runs","profitable"), ("delays","positive")):
        for test,g in data[kind].items():
            if len({r["runs"] for r in g.values()}) != 1:
                raise ValueError(f"Unmatched samples in {test}")
            for r in g.values():
                if not (r["worst"] <= r["median"] <= r["best"]
                        and 0 <= r[count] <= r["runs"] and r["runs"] > 0):
                    raise ValueError(f"Invalid outcomes in {test}")
                if kind=="runs" and not 0 <= r["finished"] <= r["touched"] <= r["runs"]:
                    raise ValueError(f"Invalid target counts in {test}")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return PAGE.replace("__DATA__", encoded)


def build():
    html = render(*(read(k) for k in ("history", "summary", "quotes/fixed", "quotes/summary",
                                      "gaps/summary")))
    days = read("daily")
    balances = {}
    for t in days:
        balances.setdefault(t["code"],[]).append(round(float(t["balance"]),2))
    dates = [t["date"] for t in days if t["code"]=="B02-P20"]
    if len(dates)!=231 or any([t["date"] for t in days if t["code"]==c]!=dates for c in balances):
        raise ValueError("Unmatched dates")
    moves = {r["code"]:[r[k][:10] or "Unreached" for k in ("first_2x","first_3x","first_4x")]
             for r in read("milestones")}
    payload = json.dumps(dict(days=dates,balance=balances,moves=moves),separators=(",",":"))
    (DOC / "index.html").write_text(html.replace("__DAILY__",payload), encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · B02 and U04 exposure</title>
<style>
*{box-sizing:border-box}
:root{--ink:#163633;--sub:#4a6563;--line:#dee6e2;--green:#06685d;--accent:#6548a0;--gold:#96600c;--red:#a03528}
body{margin:0;color:var(--ink);background:#f3f5f1;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1230px;margin:auto;padding:20px 26px}
header,nav,.bar,.controls,.tabs{display:flex;flex-wrap:wrap;align-items:center;gap:11px}
header,.bar{justify-content:space-between}
header,footer{font-size:13px}
header b{font-size:12px;letter-spacing:.1em}
header b:before{content:"";display:inline-block;width:9px;height:14px;background:#ae7416;transform:skewX(-14deg);margin-right:9px;vertical-align:-2px}
a{color:var(--green);text-underline-offset:3px}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(26px,3.4vw,38px);line-height:1.14;letter-spacing:-.04em;margin:17px 0 6px}
h2{font-size:20px;letter-spacing:-.025em}
h3{font-size:16px;letter-spacing:-.015em}
p,footer{color:var(--sub);font-size:14px}
button,select{font:inherit;color:inherit;cursor:pointer;background:white;border:1px solid #bccdc6;border-radius:7px;padding:6px 9px}
button:hover{background:#eef5ef}
:is(button,select,a,.scroll):focus-visible{outline:3px solid #b57c21;outline-offset:1px}
.controls,label{font-size:13px}
label{display:flex;gap:5px;flex-wrap:wrap;align-items:center;color:var(--sub)}
select{color:var(--ink);font-weight:550;max-width:100%}
.tabs{gap:1px;padding:3px;background:#e2e9e4;border-radius:10px}
.tabs button{font-size:14px;border:0;background:transparent;font-weight:600;padding:6px 10px}
.tabs button[aria-pressed=true]{background:#183e3c;color:white}
section{padding:17px 19px;background:#fff;border:1px solid var(--line);border-radius:14px;min-width:0;margin-top:16px}
section p{margin:6px 0 9px}
.scroll{overflow-x:auto;margin:0 -4px}
table{width:100%;font-size:14px;border-collapse:collapse;text-align:right;white-space:nowrap}
th,td{border-bottom:1px solid var(--line);padding:6px 10px}
th{font-weight:600}
tbody th,thead tr:last-child th:first-child{position:sticky;left:0;background:white;text-align:left;z-index:1}
thead th{font-size:12px;color:var(--sub)}
th.col{color:var(--green);text-align:center;background:#f1f7f4;font-size:13px}
th.q{color:var(--accent);background:#f5f4fb}
tbody tr:hover>*{background:#f6f8f6}
tbody tr:last-child>*{border-bottom:0}
td.label,th.label{text-align:left}
b.base,.s{color:var(--green)}
b.full,.p{color:var(--accent)}
.bad{color:var(--red)}
td.sep{border-left:1px solid var(--line)}
.note{font-size:13px;margin:7px 0 0}
.callout{border-left:4px solid #b27b1f;background:#fff8e8;margin:11px 0;padding:10px 14px;color:#664210;font-size:14px}
.block{margin-top:17px}
.block .bar{margin-bottom:4px}
.block .scroll{border-radius:7px;border:1px solid var(--line);margin:6px 0}
.gauge{position:relative;isolation:isolate}
.gauge span{height:60%;display:block;position:absolute;top:20%;left:7px;background:#e0efea;border-left:2px solid #398778;z-index:-1}
.gauge span.loss{background:#f9e5df;border-left-color:#cc7765}
footer{padding:12px 4px;font-size:13px}
@media(max-width:760px){main{padding:14px 10px}section{padding:12px}th,td{padding:6px 7px}table{font-size:13px}.scroll{border-right:1px solid var(--line)}.bar{gap:7px}.tabs button{font-size:13px}}

#switch{margin-top:15px;padding:12px 16px;background:#193e3e;color:#fff;border-radius:12px}
#switch label{color:#d8e8e5}
#switch .tabs{background:#0e2d2c}
#switch .tabs button{color:#edf7f4;font-weight:650;padding:7px 17px}
#switch .tabs button[aria-pressed=true]{background:#fff;color:#193e3e}
#switch .tabs button:hover{box-shadow:inset 0 0 0 1px #75b1a6}
#modelHint{color:#d6e6e2;font-size:13px}
#profile{max-width:245px}
.grid{display:grid;grid-template-columns:1.68fr 1fr;gap:18px;align-items:start}
.grid>*{min-width:0}
aside{background:#f5f8f5;border:1px solid var(--line);border-radius:11px;padding:14px 15px}
aside h3{font-size:20px;letter-spacing:-.035em}
aside p{font-size:13px}
#limits{font-size:13px}
#metrics{margin-top:12px}
dl{display:grid;grid-template-columns:1fr auto;margin:6px 0;font-size:13px}
dt,dd{padding:5px 0;border-top:1px solid var(--line)}
dt{color:var(--sub)}dd{margin:0;font-weight:650;text-align:right}
.card{display:flex;gap:12px;flex-wrap:wrap;margin-top:8px}
.card div{flex:1;font-size:12px;color:var(--sub);white-space:nowrap}
.card strong{display:block;font-size:clamp(21px,2vw,26px);line-height:1.18;letter-spacing:-.035em;font-weight:680;padding-bottom:3px}
#limits{display:grid;grid-template-columns:repeat(3,1fr);gap:5px}
#limits div{background:white;border:1px solid var(--line);border-radius:7px;padding:6px 7px;font-size:12px;color:var(--sub)}
#limits b{display:block;font-size:17px;color:var(--ink)}
#chart{width:100%;display:block;overflow:visible}
#chart text{font:12px system-ui,sans-serif;fill:var(--sub);font-variant-numeric:tabular-nums}
#chart .caption{fill:var(--ink);font-weight:640;font-size:13px}
#chart .chartlabel{font-weight:650}
#chart g{cursor:pointer}
#chart g:focus-visible{outline:2px solid #b07211;outline-offset:1px}
#chart g:hover rect{fill:#386d6c;fill-opacity:.065}
#chart .selected{fill:var(--ink);font-weight:bold}
#chart .mark{fill:var(--accent)}
#chartHint{margin-top:3px}
#chartHead{margin-bottom:5px}
.legend{font-size:12px;color:var(--sub);display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.legend span:before{content:"";display:inline-block;width:17px;border-top:2px solid var(--green);vertical-align:middle;margin-right:5px}
.legend span:nth-child(2):before{border-color:#ab551c}
.legend span:nth-child(3):before{border-color:#7c8e88;border-top-style:dashed}
tbody button{padding:4px 9px;min-width:62px;font-size:13px;font-weight:630}
.active>*{background:#eef3f8}
.active th{border-left:3px solid var(--accent)}
.active th button{background:#624c9b;color:white;border-color:#624c9b}
.loss{color:var(--red)}
.win{color:var(--green)}
.warning{background:#ffefea;color:#972d1d;font-weight:650}
#all td,#all th{padding:4px 7px}
#riskTable .gauge{min-width:135px}
#riskTable .gauge span{background:#fae5d1;border-left-color:#be7230}
#riskTable .warning span{background:#f6dfd6}
#gapHint{margin-bottom:0;padding:7px 10px;background:#fff2e4;color:#784518;border-left:3px solid #b87a27}
#gapHint.severe{background:#ffefea;border-color:#b1422f;color:#8f2f20}
#focus{font-weight:640}
.scroll{margin-top:6px}
@media(max-width:940px){.grid{grid-template-columns:1fr}.card strong{font-size:24px}#switch{gap:8px}#modelHint{order:3;width:100%}}
@media(max-width:580px){main{padding:14px 9px}.bar{gap:7px}#switch{padding:10px}section{padding:13px 11px}aside{padding:10px 12px}#profile{max-width:100%}#switch label{width:100%}select{max-width:100%}.legend{font-size:11px}#chart text{font-size:11px}#chart .caption{font-size:12px}.card div{white-space:normal}#all .label{white-space:normal;min-width:150px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Risk rules</a><a href="gaps/GAPS.md">Gap tests</a><a href="quotes/QUOTES.md">Execution tests</a></nav></header>
<h1>What changes at 4% risk?</h1>
<p>Offline simulations · $1,000 starting balance · 1:500 modeled leverage · Costs included · No live trades</p>
<div class="bar" id="switch"><div class="tabs" role="group" aria-label="Strategy"><button data-model="B02">B02</button><button data-model="U04">U04</button></div>
<p id="modelHint"></p><label>Profile <select id="profile"></select></label></div>
<section>
<div class="grid"><div>
<div class="bar" id="chartHead"><h2>Risk, net profit and drawdown</h2><label>Sample <select id="sample"></select></label></div>
<p>Choose a point to change the ticket limit. The combined open risk and daily loss budgets stay at 4% along the lines.</p>
<div class="legend"><span>Net profit</span><span>Equity drawdown</span><span>P20 baseline</span></div>
<svg id="chart" role="group" aria-label="Net and maximum equity drawdown as the ticket ceiling rises from 2 to 4 percent"></svg>
<p class="note" id="chartHint"></p>
</div><aside aria-live="polite">
<h3 id="heading"></h3><p id="description"></p><div id="limits"></div>
<div id="metrics"></div><p id="focus"></p><p id="gapHint"></p></aside></div>
<div class="callout" id="target"></div>
</section>
<section>
<div class="bar"><h2>How long did the account take to grow?</h2><a href="daily.csv">Daily balances</a></div>
<p id="pathNote"></p>
<div class="scroll" tabindex="0" aria-label="Daily account balance and target">
<svg id="curve" style="width:100%;min-width:660px;display:block" viewBox="0 0 1060 226" role="img"></svg></div>
<p class="note" id="milestones"></p>
<p class="note">These lines show balances at session close in the continuous 2026 replay. The milestones record the first minute with no open trades and the target reached. Drawdown also includes open trades.</p>
</section>
<section>
<div class="bar"><h2>All eight profiles</h2><label>Sample <select id="sampleCopy"></select></label></div>
<p id="tableNote"></p>
<div class="scroll" tabindex="0" aria-label="Selected sample across all risk profiles"><table id="all"></table></div>
<p class="note">Choose a profile code to update the page. Limits show planned risk per ticket, across open trades and for the day. P20 risks 2% on strong signals, 1% on ordinary entries, 0.75% after one loss and 0.50% after more consecutive losses. S40 raises only the strong tier.</p>
</section>
<section>
<div class="bar"><h2>How much risk was actually used?</h2><label>Quote execution <select id="fixed"></select></label></div>
<p>Peak planned risk and gross exposure come from the February–December 2026 candle replay. Higher costs and December quotes are separate tests. Their net profits cannot be added.</p>
<div class="scroll" tabindex="0" aria-label="Exposure and execution"><table id="checks"></table></div>
<p id="overrun"></p>
<p class="note">Gross exposure compares position value with the sizing basis. U04 halves planned risk on low-volatility trend pullbacks after applying each tier. Gaps and execution delays can push losses beyond the planned amount.</p>
</section>
<section>
<div class="bar"><h2>What if gold jumps through the stop?</h2><a href="gaps/GAPS.md">Gap assumptions</a></div>
<p>Each column shows the largest hypothetical drop in equity immediately after an adverse price jump. Each minute with open positions is a separate test.</p>
<div class="scroll" tabindex="0" aria-label="Hypothetical gap losses"><table id="riskTable"></table></div>
<p class="note">A loss at or above 100% signals possible exhaustion of equity under the uncapped calculation. These are exposure estimates. They cannot establish how often a jump will occur or how a broker would liquidate positions.</p>
</section>
<footer>Calendar starts overlap. Simulated paths and timing tests reuse historical prices, so the counts cannot establish future probabilities. &nbsp;
<a href="history.csv">History</a> · <a href="summary.csv">Starts and paths</a> · <a href="quotes/fixed.csv">Quotes</a> · <a href="quotes/summary.csv">Delays</a> · <a href="gaps/summary.csv">Gaps</a></footer>
</main>
<script>
'use strict';
const data=__DATA__;
const daily=__DAILY__;
const $=id=>document.getElementById(id);
const profiles=Object.keys(data.profiles), levels=['D40','P25','P30','P35','P40'];
const currency=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const money=x=>currency.format(x),net=x=>x===0?'$0.00':(x>0?'+':'')+(Math.abs(x)<.005?(x<0?'−':'')+'$'+Math.abs(x).toFixed(4):money(x));
const pct=x=>x.toFixed(2)+'%',pp=x=>(x>0?'+':'')+x.toFixed(x!==0&&Math.abs(x)<.005?6:2)+' pp',tone=x=>x<0?'loss':x>0?'win':'';
const groups=[
 ['hist','Candle history',{base:'Feb–Dec 2026',older:'2025 sample',late:'July restart',stress:'Higher costs'}],
 ['runs','Historical starts and simulations',{one:'One month · 2026',two:'Two months · 2026',older:'42 sessions · 2025',costs:'Two months · Higher costs',sim21:'21 simulated sessions',sim42:'42 simulated sessions',harsh42:'42 simulated · Higher costs'}],
 ['fixed','December quotes',{main:'Main timing',fast:'Faster check',slow:'Slower check',recheck:'Extra check',stress:'Higher costs',instant:'Instant'}],
 ['delays','Repeated quote tests',{jitter:'Variable delays',extra:'Extra refresh check',omit:'Omit one entry day'}]
];
let model='B02',current='P40',key='hist.base';
const code=k=>model+'-'+k;
const values=k=>data.profiles[k];
const rowButton=k=>'<tr class="'+(k===current?'active':'')+'"><th scope="row"><button data-key="'+k+'" aria-pressed="'+(k===current)+'">'+k+'</button></th>';
const heads=items=>'<thead><tr>'+items.map(t=>'<th>'+t+'</th>').join('')+'</tr></thead>';
const cell=(v,css='')=>'<td class="'+css+'">'+v+'</td>';
const dollars=x=>cell(net(x),tone(x));
function sample(){
 const [s,k]=key.split('.'),group=data[s][k],multi=s==='runs'||s==='delays';
 const get=p=>{
    const r=group[code(p)];
    return {...r,value:multi?r.median:r.net,dd:r.dd_pct??r.max_dd??r.worst_dd_pct,wins:r.profitable??r.positive};
 };
 return {multi,s,k,get,selected:get(current),base:get('P20')};
}
function chart(){
 const {get,multi,base}=sample(),svg=$('chart'),W=Math.max(288,svg.clientWidth),H=315;
 const side=Math.max(30,W*.083),gap=(W-2*side)/4,x=i=>side+i*gap;
 svg.setAttribute('viewBox','0 0 '+W+' '+H);
 const label=(u,v,t,css='',anchor='middle',color='')=>'<text x="'+u+'" y="'+v+'" text-anchor="'+anchor+'" class="'+css+'"'+(color?' style="fill:'+color+'"':'')+'>'+t+'</text>';
 let out='';
 if(levels.includes(current))out+='<rect x="'+(x(levels.indexOf(current))-gap*.41)+'" y="22" width="'+gap*.82+'" height="284" rx="6" fill="#efebfa"/>';
 for(let i=0;i<levels.length;i++)out+='<path stroke="#d7e3df" d="M'+x(i)+' 30V132 M'+x(i)+' 171V269"/>';
 const compact=v=>Math.abs(v)<10?money(v):(v<0?'−':'')+'$'+Math.round(Math.abs(v)).toLocaleString('en-US');
 const panels=[['value',0,multi?'Median net profit':'Net profit','#086858',compact],
               ['dd',138,multi?'Worst equity drawdown':'Maximum equity drawdown','#ab551c',pct]];
 const marks=levels.map(()=>[]);
 for(const [metric,top,title,color,fmt] of panels){
    const vs=levels.map(p=>get(p)[metric]),b=base[metric],lo=Math.min(b,...vs),hi=Math.max(b,...vs);
    const y=v=>top+115-(hi===lo?34:68*(v-lo)/(hi-lo));
    out+=label(4,top+15,title,'caption','start')+label(W-4,top+15,'P20  '+fmt(b),'','end');
    out+='<path d="M6 '+y(b)+'H'+(W-6)+'" stroke="#879992" stroke-width="1.3" stroke-dasharray="5 4"/>';
    if(lo<0&&hi>0)out+='<path d="M6 '+y(0)+'H'+(W-6)+'" stroke="#6d8382" stroke-width=".8"/>';
    out+='<path d="M'+vs.map((v,i)=>x(i)+','+y(v)).join('L')+'" fill="none" stroke="'+color+'" stroke-width="2.4" stroke-linejoin="round"/>';
    vs.forEach((v,i)=>{
       const selected=levels[i]===current;
       marks[i].push('<circle cx="'+x(i)+'" cy="'+y(v)+'" r="'+(selected?6:4.5)+'" stroke="'+(selected?'#6548a0':color)+'" fill="'+(selected?'#6548a0':'white')+'" stroke-width="2.4"/>');
       marks[i].push(label(x(i),y(v)-12,fmt(v),'chartlabel','middle',color));
    });
 }
 levels.forEach((k,i)=>{
    const r=get(k),selected=k===current;
    const action='View '+k+' — '+net(r.value)+' net, '+pct(r.dd)+' drawdown';
    out+='<g tabindex="0" role="button" aria-label="'+action+'" aria-pressed="'+selected+'" data-level="'+k+'"><title>'+action+'</title>'+
      marks[i].join('')+label(x(i),285,k,selected?'mark':'')+label(x(i),302,values(k)[0]+'%',selected?'selected':'')+
      '<rect x="'+Math.max(0,x(i)-gap*.48)+'" y="21" width="'+Math.min(gap*.96,W-x(i)+gap*.48)+'" height="285" fill="transparent"/></g>';
 });
 svg.innerHTML=out;
 svg.querySelectorAll('[data-level]').forEach(g=>{
   g.onclick=()=>choose(g.dataset.level);
   g.onkeydown=e=>{
     if(e.key==='Enter'||e.key===' '){
       e.preventDefault();choose(g.dataset.level);svg.querySelector('[aria-pressed="true"]').focus();
     }
   };
 });
 $('chartHint').textContent='The X axis shows the maximum planned risk per trade. D40 keeps the original 2% tier. P25 through P40 scale all tiers. '+(levels.includes(current)?'The shaded column is the selected profile.':current+' is a separate comparison outside the lines.');
}
function detail(){
 const {multi,s,selected:r,base}=sample(),v=values(current);
 $('modelHint').textContent=model==='B02'?'B02 includes EMA25 trend pullbacks.':'U04 halves size on low-volatility EMA25 pullbacks.';
 $('heading').textContent=code(current);
 $('description').textContent=v[3];
 $('limits').innerHTML=['Per ticket','All open','Daily loss'].map((k,i)=>'<div><b>'+v[i]+'%</b>'+k+'</div>').join('');
 const list=[
    [multi?'Median ending balance':'Ending balance',money(1000+r.value)],
    multi?['Profitable runs',r.wins+' / '+r.runs]:['Completed trades',r.trades],
    ['Net change vs P20',net(r.value-base.value)],
    ['Drawdown change vs P20',pp(r.dd-base.dd)]
 ];
 if(multi)list.push(['Lowest net',net(r.worst)],['Highest net',net(r.best)]);
 $('metrics').innerHTML='<div class="card"><div><strong class="'+tone(r.value)+'">'+net(r.value)+'</strong>'+(multi?'Median net':'Net profit')+'</div><div><strong>'+pct(r.dd)+'</strong>'+(multi?'Worst drawdown':'Max drawdown')+'</div></div>'+
    '<dl>'+list.map(([k,x])=>'<dt>'+k+'</dt><dd>'+x+'</dd>').join('')+'</dl>';
 const p=$('focus');
 const msg=current==='P20'?'Original risk profile.':
   (r.value===base.value?'Same':r.value>base.value?'Higher':'Lower')+' net and '+
   (r.dd===base.dd?'the same':r.dd>base.dd?'higher':'lower')+' drawdown compared with P20.';
 p.textContent=msg+(r.value<0?' The '+(multi?'median ':'')+'result was a loss.':'');
 p.className=r.value<0?'loss':'';
 const loss=data.gaps['2.0'][code(current)].max_loss_pct;
 $('gapHint').textContent='Hypothetical 2% gold gap · Worst uncapped equity loss '+pct(loss)+'.'+(loss>=100?' This could exhaust the account.':'');
 $('gapHint').className=loss>=100?'severe':'';
 const goalTests=['one','two','older','costs','sim21','sim42','harsh42'].map(id=>data.runs[id][code(current)]);
 const target=s==='runs'?'Reached $4,000 in '+r.touched+' of '+r.runs+' runs. Finished there or higher in '+r.finished+'. Best finish '+money(1000+r.best)+'.':
   (goalTests.some(g=>g.touched)?'At least one short-period test reached $4,000.':'No historical or simulated one- or two-month start reached $4,000.')+
   ' Best finish across those tests '+money(1000+Math.max(...goalTests.map(g=>g.best)))+'.';
 $('target').innerHTML='<b>'+code(current)+' · $4,000 in one to two months</b> &nbsp; '+target+' A hit requires at least $4,000 at a minute close with no open positions. Each start uses $1,000.';
}
function paint(id,labels,rows){
 const t=$(id);
 t.innerHTML=heads(labels)+'<tbody>'+rows+'</tbody>';
 t.querySelectorAll('[data-key]').forEach(b=>b.onclick=()=>{
    choose(b.dataset.key);
    t.querySelector('.active button').focus({preventScroll:true});
 });
}
function comparison(){
 const {multi,s,k,get,base}=sample(),history=s==='hist',runs=s==='runs';
 const notes={hist:'Each account runs continuously on the selected candle sample.',fixed:'Each account replays the same December MT5 quotes with the selected execution setting.',
   delays:'Each test repeats the same December quote history with varied delays or omitted entry days.',
   runs:'Each start uses a fresh $1,000. The worst drawdown can occur on a different path from the lowest finish.'};
 const duration={one:'One calendar month.',two:'Two calendar months.',costs:'Two months with higher costs.',older:'42 eligible sessions from 2025.',sim21:'21 sessions, about one month.',sim42:'42 sessions, about two months.',harsh42:'42 sessions, about two months.'};
 $('tableNote').textContent=notes[s]+(runs?' '+duration[k]:'')+' DD means equity drawdown. Changes compare with P20 in percentage points (pp) or USD.';
 const cols=['Profile','Ticket / Open / Day',multi?'Profitable':'Trades',multi?'Median net':'Net','Net Δ',multi?'Worst DD':'Max DD','DD Δ'];
 if(multi)cols.push('Worst net','Best net');
 else cols.push('Ending balance');
 if(runs)cols.push('Hit $4k','End ≥ $4k');
 const rows=profiles.map(p=>{
   const r=get(p);
   return rowButton(p)+cell(values(p).slice(0,3).join('% / ')+'%')+cell(multi?r.wins+' / '+r.runs:r.trades)+
    dollars(r.value)+cell(p==='P20'?'—':net(r.value-base.value))+cell(pct(r.dd))+cell(p==='P20'?'—':pp(r.dd-base.dd))+
    (multi?dollars(r.worst)+dollars(r.best):cell(money(1000+r.value)))+
    (runs?cell(r.touched)+cell(r.finished):'')+'</tr>';
 }).join('');
 paint('all',cols,rows);
}
function exposure(){
 const cols=['Profile','Peak ticket','Peak open risk','Peak gross','2026 net','Higher costs','Quote net','Quote DD','Variable delay median'];
 paint('checks',cols,profiles.map(p=>{
    const k=code(p),b=data.hist.base[k],q=data.fixed[$('fixed').value][k];
    return rowButton(p)+cell(pct(b.peak_risk))+cell(pct(b.peak_book))+cell(b.peak_gross.toFixed(2)+'×')+
      dollars(b.net)+dollars(data.hist.stress[k].net)+dollars(q.net)+cell(pct(q.dd_pct))+dollars(data.delays.jitter[k].median)+'</tr>';
 }).join(''));
 const delay=data.delays.jitter[code(current)];
 $('overrun').hidden=delay.max_ticket_loss==null;
 if(!$('overrun').hidden)$('overrun').textContent=code(current)+' · With variable execution delays, '+delay.runs_over4_ticket_loss+' of '+delay.runs+' runs included a trade losing more than 4% of the sizing basis. Largest single loss '+pct(delay.max_ticket_loss)+'.';
 const shocks=['0.5','1.0','2.0'];
 paint('riskTable',['Profile','0.5% gap','1% gap','2% gap','Minutes at or below $0 · 2% gap'],profiles.map(p=>{
    const k=code(p),n=data.gaps['2.0'][k].nonpositive;
    const cells=shocks.map(h=>{
       const loss=data.gaps[h][k].max_loss_pct;
       return cell('<span style="width:calc((100% - 14px) * '+Math.min(loss/100,1)+')"></span>'+pct(loss),'gauge'+(loss>=100?' warning':''));
    }).join('');
    return rowButton(p)+cells+cell(n,n?'warning':'')+'</tr>';
 }).join(''));
}
function growth(){
 const k=code(current),ref=code('P20'),sel=daily.balance[k];
 const y=v=>204-v*0.037, x=i=>70+i*(895/daily.days.length);
 const chart=$('curve');
 let g='<g font-size="12" fill="#456464" font-family="system-ui">';
 for(let a=1000;a<=5000;a+=1000){
   const h=y(a);
   g+='<line x1="70" y1="'+h+'" x2="970" y2="'+h+'" stroke="'+(a===4000?'#aa6b18':'#dce6e4')+'" stroke-dasharray="'+(a===4000?'5 4':'0')+'"/><text x="58" y="'+(h+4)+'" text-anchor="end">$'+a/1000+'k</text>';
 }
 let last='';
 daily.days.forEach((d,i)=>{
  const m=d.slice(5,7);
  if(m!==last){
   last=m;
   g+='<text x="'+x(i+1)+'" y="220">'+['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][Number(m)-1]+'</text>';
  }
 });
 for(const id of (ref===k?[k]:[ref,k])){
   const series=[1000,...daily.balance[id]],color=id===k?'#0a7263':'#697f95';
   const end=series[series.length-1];
   g+='<polyline fill="none" stroke="'+color+'" stroke-width="2.5" points="'+series.map((v,i)=>x(i)+','+y(v)).join(' ')+'"/>';
   const adjust=id===ref&&ref!==k&&Math.abs(sel[sel.length-1]-end)<440?15:0;
   g+='<text x="975" fill="'+color+'" font-weight="bold" y="'+(y(end)+4+adjust)+'">'+money(end)+'</text>';
 }
 chart.innerHTML=g+'</g>';
 chart.setAttribute('aria-label',k+' closed at '+money(sel[sel.length-1])+' after 231 sessions.');
 $('pathNote').textContent=k+' in green'+(ref===k?'':', original P20 in gray')+'. The dashed line marks $4,000.';
 $('milestones').textContent=k+' first reached each balance on the following dates · '+daily.moves[k].map((d,i)=>'$'+(i+2)+',000  '+d).join('   ·   ');
}
function choose(p){
 current=p;
 $('profile').value=current;
 document.querySelectorAll('[data-model]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.model===model));
 chart();detail();comparison();exposure();growth();
}
function setSample(v){
 key=v;
 $('sample').value=key;$('sampleCopy').value=key;
 if(key.startsWith('fixed.'))$('fixed').value=key.split('.')[1];
 choose(current);
}
for(const id of ['sample','sampleCopy']){
 for(const [type,title,items] of groups){
   const group=document.createElement('optgroup');group.label=title;
   for(const [k,v] of Object.entries(items))group.append(new Option(v,type+'.'+k));
   $(id).append(group);
 }
 $(id).onchange=()=>setSample($(id).value);
}
for(const [k,v] of Object.entries(groups[2][2]))$('fixed').add(new Option(v,k));
$('fixed').value='main';
$('fixed').onchange=()=>key.startsWith('fixed.')?setSample('fixed.'+$('fixed').value):exposure();
for(const p of profiles)$('profile').add(new Option(p+' · '+values(p)[3],p));
$('profile').onchange=()=>choose($('profile').value);
document.querySelectorAll('[data-model]').forEach(b=>b.onclick=()=>{model=b.dataset.model;choose(current)});
window.addEventListener('resize',chart);
setSample(key);
</script></body></html>"""


if __name__ == "__main__":
    build()
