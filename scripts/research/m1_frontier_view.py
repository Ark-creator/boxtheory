"""Render the offline gold profit and drawdown comparison. No terminal access."""
import csv
import itertools
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-frontier-mt5-2026-12-27"
BASE = ("S06", "P12", "W6", "B02", "B18")
PHASES = ("older", "early", "late", "base", "stress", "wide")
QUOTES = ("main", "fast", "slow", "recheck", "stress", "instant")
TESTS = ("jitter", "extra", "omit")


def read(name):
    with (DOC / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def index(rows, fields, expected, codes, metrics):
    groups = {}
    for row in rows:
        key = "|".join(str(row[k]) for k in fields.split())
        code = row["code"]
        dest = groups.setdefault(key, {})
        if code in dest:
            raise ValueError(f"Duplicate {key} {code}")
        values = {k: float(row[k]) for k in metrics.split()}
        if not all(math.isfinite(v) for v in values.values()):
            raise ValueError(f"Missing observation for {key} {code}")
        dest[code] = values
    if set(groups) != set(expected) or any(set(group) != set(codes) for group in groups.values()):
        raise ValueError(f"Incomplete groups in {fields}")
    return groups


def render(selection, candles, quotes, timings, windows, scenarios, gaps, exits):
    variants = {f"{prefix}{n:02}": parent for prefix,parent in (("U","B02"),("T","B18"))
                for n in range(1,15)}
    all_codes = [*BASE, *variants]
    names = {r["code"]: r["description"] for r in selection}
    pick, = [r["code"] for r in selection if str(r["selected"]).lower()=="true"]
    if (pick not in variants or not set(variants) <= names.keys() or len(names)!=len(selection)
            or any(r["parent"] != variants.get(r["code"],r["code"]) for r in selection)):
        raise ValueError("Invalid comparison list")
    followups = ["U01", "T01"]
    exit_parents = {p+s:p for p in followups for s in ("","A","B","C","D","E","F")}
    if any(r["parent"] != exit_parents[r["code"]] for r in exits):
        raise ValueError("Unexpected exit comparison")
    core = [*BASE,pick]
    regimes = list(dict.fromkeys(r["regime"] for r in scenarios))
    if "All" not in regimes or any("|" in k for k in regimes):
        raise ValueError("Expected an All group and separate markets")
    regimes = ["All"] + [k for k in regimes if k != "All"]
    periods = [f"{p}|{m}" for p in ("older","full","late") for m in (1,2)]
    markets = [f"{t}|{c}|{k}" for t,c,k in itertools.product((21,42), ("base","stress"), regimes)]
    current = "sessions trades net dd_pct"
    totals = "median worst best max_dd profitable touched finished"

    def codes(rows):
        available = {r["code"] for r in rows}
        if not set(core)<=available:
            raise ValueError("Incomplete focus series")
        return [*core, *(k for k in followups if k in available), *sorted(available-set(core+followups))]

    joints = ("joint_b02", "joint_b18")
    have_joints = all(all(r.get(f) not in ("",None) for f in joints) for r in timings)
    data = dict(
        parents=variants, names=names, pick=pick, regimes=regimes,
        eligible=str(next(r["eligible"] for r in selection if r["code"]==pick)).lower()=="true",
        followups=followups, gapCodes=core+followups,
        gaps=index(gaps, "jump_pct", ("0.5","1.0","2.0"), core+followups,
                   "max_bid_exposure max_loss_pct"),
        exits=index(exits, "phase", ("base","late","combined","fast","main","slow"),
                    exit_parents, "sessions net dd_pct"),
        joints=have_joints,
        windowCodes=codes(windows), marketCodes=codes(scenarios), timeCodes=codes(timings),
        candles=index(candles,"phase", PHASES, all_codes, current),
        quotes=index(quotes,"scenario", QUOTES, all_codes, current+" pre wire extra cost"),
        timing=index(timings,"scenario", TESTS, codes(timings),
                     "runs positive negative flat worst median best worst_dd_pct " +
                     (" ".join(joints) if have_joints else "")),
        windows=index(windows,"period months", periods, codes(windows), totals+" windows"),
        markets=index(scenarios,"sessions cost regime", markets, codes(scenarios), totals+" paths"),
    )
    for key in ("windows", "markets", "timing"):
        for g in data[key].values():
            sizes = {r.get("windows",r.get("paths",r.get("runs"))) for r in g.values()}
            if len(sizes)!=1 or min(sizes)<1:
                raise ValueError(f"Unmatched samples in {key}")
            n = min(sizes)
            for r in g.values():
                if not r["worst"]<=r["median"]<=r["best"]:
                    raise ValueError(f"Bad range in {key}")
                if key=="timing":
                    if r["positive"]+r["negative"]+r["flat"] != n:
                        raise ValueError("Unmatched timing totals")
                elif not 0<=r["finished"]<=r["touched"]<=n or not 0<=r["profitable"]<=n:
                    raise ValueError("Unmatched outcomes")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return PAGE.replace("__DATA__", encoded)


def build():
    timings = read("quotes/summary") + read("quotes/additional-summary")
    page = render(read("selection"), read("candles"), read("quotes/controls"), timings,
                  read("windows-summary"), read("scenarios-summary"), read("gaps/summary"),
                  read("exits/recheck"))
    (DOC/"index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Net profit and drawdown</title>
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
@media(max-width:760px){main{padding:14px 10px}section{padding:12px}th,td{padding:6px 7px}table{font-size:13px}.scroll{border-right:1px solid var(--line)}.bar{gap:7px}.tabs button{font-size:13px}.fixed{min-width:760px}}

button{font-size:13px}
.check{cursor:pointer}
.check input{cursor:pointer;accent-color:var(--green);width:17px;height:17px;margin:0}
.grid{display:grid;grid-template-columns:1.48fr 1fr;gap:19px;margin-top:13px}
.grid>*{min-width:0}
.aside{background:#f7f9f7;padding:13px;border:1px solid var(--line);border-radius:10px}
.aside table{font-size:13px}
.aside td,.aside th{padding:7px 5px}
.aside tr>*:first-child{background:#f7f9f7}
.aside tr>*:nth-child(2){font-weight:650}
#plot{width:100%;display:block;overflow:visible}
#plot text{font:12px system-ui,sans-serif;fill:#46615f}
#plot g[role=button]{cursor:pointer}
#plot g[role=button]:focus-visible{outline:3px solid #9164df;outline-offset:4px}
#plot g[role=button]:hover>*{stroke-width:3}
#plot g[role=button]>:last-child{stroke:none}
.legend{font-size:12px;color:var(--sub);display:flex;flex-wrap:wrap;gap:9px;align-items:center}
.legend b{font-size:15px;line-height:1}
.legend i{font-style:normal}
#point{font-size:13px;margin:4px 0 0;color:var(--ink)}
#details{min-height:39px;font-size:13px;margin:6px 0}
#pair{font-size:18px}
#status{font-weight:650;color:var(--ink);font-size:14px}
#status.good,.good{color:var(--green)}
#list button{padding:4px 9px;font-weight:600}
.active>*{background:#edf2fc}
.active th{border-left:3px solid var(--accent)}
.pick th{color:var(--accent)}
.follow th{color:var(--gold);background:#fff7e6}
#exits th,#exits td{padding:5px 8px}
#exits .rule{white-space:normal;min-width:132px;text-align:left;font-size:13px}
#exits small{display:block;color:var(--sub);font-size:12px}
#exits .joint{background:#eaf5ee;color:var(--green);font-weight:650}
#exits .dev{color:var(--accent);font-weight:750}
#exits tbody tr:first-child>*{background:#f2f5f3;font-weight:600}
#gaps .gauge{width:22%}
#gaps .gauge span{background:#f7e2cf;border-color:#be7230}
#ranking{max-height:280px;margin-top:10px}
#ranking thead th{position:sticky;top:0;background:white;z-index:2}
#ranking thead th:first-child{z-index:3}
#list th,#list td{padding:4px 8px}
#list .up{color:var(--green);font-weight:650;background:#ebf6f0}
#list .active button{background:var(--accent);color:white}
#list .title{text-align:left;white-space:normal;font-size:13px;min-width:172px;max-width:300px}
#comparison{margin:10px 0 0}
#calendar,#marketTable,#timingTable{margin-top:5px}
.mark{background:#f4f0fe;color:#523891;padding:3px 9px;border-radius:6px;font-size:13px}
@media(max-width:950px){.grid{grid-template-columns:1fr}.aside{padding:9px}.aside table{font-size:14px}#details{min-height:0}}
@media(max-width:520px){.aside table{font-size:12px}.aside th,.aside td{padding:6px 4px}#list .title{min-width:150px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Selection rules</a><a href="gaps/GAPS.md">Gap analysis</a><a href="quotes/QUOTES.md">Quote tests</a></nav></header>
<h1>Higher profit with less drawdown?</h1>
<p>Offline simulations with $1,000 per account, modeled 1:500 leverage and trading costs. No live orders.</p>
<div class="callout"><b>No strategy passed all checks.</b> Earlier daily pauses helped in 2026. Every version lost money in the main December quote replay. <a href="REPORT.md">See the evidence</a></div>
<section>
<div class="bar"><h2>Historical comparison</h2>
<div class="controls">
<label>Sample <select id="phase"><option value="base">Feb–Dec 2026</option>
<option value="older">2025 sample</option><option value="early">Feb–Jun 2026</option>
<option value="late">July restart</option><option value="stress">Higher costs</option><option value="wide">Wider spread</option>
<option value="quote">December quotes</option></select></label>
<label>Parent <select id="family"><option value="all">Both</option><option>B02</option><option>B18</option></select></label>
<button id="preset"></button>
</div></div>
<p>Higher points mean more net profit. Farther left means less equity drawdown. Select a point or table code to compare it with its parent. Some points overlap.</p>
<div class="grid"><div>
<div class="legend"><i><b>●</b> U · B02 family</i><i><b>■</b> T · B18 family</i><i><b style="color:var(--gold)">◆</b> Parent</i><i class="s"><b>●</b> Better on both</i><i class="p"><b>◯</b> Selected</i></div>
<svg id="plot" role="group" aria-label="Net profit by maximum equity drawdown"></svg>
<p id="point"></p>
</div><div class="aside" aria-live="polite">
<div class="bar"><h3 id="pair"></h3><span class="mark" id="badge"></span></div>
<p id="details"></p>
<div class="scroll" tabindex="0" aria-label="Selected comparison"><table id="pairTable"></table></div>
<p id="status"></p>
<label>Quote test <select id="quote"><option value="main">Main · 150 ms check</option>
<option value="fast">50 ms check</option><option value="slow">300 ms check</option><option value="recheck">Extra check</option>
<option value="stress">Higher costs</option><option value="instant">Instant</option></select></label>
<p class="note" id="speed"></p>
</div></div>
<div class="bar" id="comparison"><h3 id="total"></h3>
<div class="controls"><label class="check"><input type="checkbox" id="strict">Table only · Show joint improvements</label>
<label>Sort <select id="sort"><option value="net">Highest net</option><option value="dd">Lowest drawdown</option>
<option value="gain">Largest profit gain</option><option value="drop">Largest drawdown reduction</option><option value="code">Strategy code</option>
</select></label></div></div>
<div class="scroll" id="ranking" tabindex="0" aria-label="Strategy ranking">
<table><thead><tr><th>Code</th><th class="label">Change</th><th>Parent</th><th>Trades</th><th>Net</th><th>Net change</th><th>Max DD</th><th>DD change</th><th>Both better</th></tr></thead>
<tbody id="list"></tbody></table></div>
<p class="note">Each change is measured against the row’s own parent. Drawdown (DD) changes are in percentage points (pp). A smaller loss counts as higher net. The quote and candle periods overlap and cannot be added.</p>
</section>
<section>
<div class="bar"><h2>Exit rules with exposure capped at 6×</h2>
<label>Exit test <select id="exitPhase"><option value="base">Feb–Dec 2026</option><option value="late">July restart</option>
<option value="combined">Combined cost stress</option><option value="fast">December · 50 ms check</option>
<option value="main">December · 150 ms check</option><option value="slow">December · 300 ms check</option></select></label></div>
<p>The development screen picked <b class="p">U01B</b>. After reviewing 2026 results, we also found higher net and lower drawdown for <b>U01A and T01A</b> than for their respective parents. <b>All 14 lost money on the main December quote replay.</b></p>
<div id="exits"></div>
<p class="note">Small figures show changes from U01 or T01. Green cells mark higher net and lower equity drawdown together. R is the distance from entry to the initial stop. A daily pause blocks new entries once the account is flat. <a href="FOLLOWUP.md">Read the exit test plan</a></p>
<div class="callout"><b>T01A earned money in 189 of 189 overlapping two-month starts in 2026.</b> It earned money in just 10 of 39 older 42-session starts, 108 of 256 simulated markets and 25 of 64 December timing tests. <a href="exits/windows-summary.csv">Window results</a> · <a href="exits/additional-summary.csv">Market tests</a> · <a href="exits/timing-summary.csv">Timing tests</a></div>
</section>
<section>
<div class="bar"><h2>How much equity could a sudden gap erase?</h2><a href="gaps/GAPS.md">Gap assumptions</a></div>
<p><b>U01 and T01 are exploratory follow-ups.</b> After reviewing the historical results, we tested whether capping exposure at six times the sizing basis could reduce gap losses. They appear in gold below.</p>
<div id="gaps"></div>
<p class="note">Each gap column shows the largest hypothetical loss as a share of equity immediately before a sudden adverse move. We applied each shock separately to the 2026 positions at each minute open. A gap can jump past a stop. Peak exposure uses current equity and can move above the limit set at order entry.</p>
</section>
<section>
<div class="bar"><h2>One- and two-month tests</h2><div class="tabs" role="group" aria-label="Horizon"><button data-month="1">One month</button><button data-month="2">Two months</button></div></div>
<p id="intro"></p><div class="callout" id="goal" aria-live="polite"></div>
<div class="block"><div class="bar">
<h3>Historical starts</h3><label>Period <select id="period">
<option value="full">2026 calendar starts</option><option value="late">From July 2026</option>
<option value="older">2025 eligible sessions</option></select></label></div>
<div id="calendar"></div><p class="note" id="sample"></p></div>
<div class="block"><div class="bar"><h3>Simulated gold markets</h3><div class="controls">
<label>Market <select id="market"></select></label><label>Costs <select id="cost">
<option value="base">Standard</option><option value="stress">Higher</option></select></label>
</div></div>
<div id="marketTable"></div><p class="note" id="stress"></p></div>
<p class="note">Profitable means finishing above $1,000. A hit requires at least $4,000 at a minute close with no open positions. The last column counts finishes of $4,000 or more.</p>
</section>
<section>
<div class="bar"><h2>December quote sensitivity</h2>
<label>Test <select id="timing"><option value="jitter">Variable delays</option>
<option value="extra">Add a refresh check</option><option value="omit">Omit one entry day</option></select></label></div>
<p id="timingHint"></p><div id="timingTable"></div>
<p class="note">These tests reuse the same December quotes. The results cannot establish future probabilities.</p></section>
<footer><a href="selection.csv">Selection data</a> · <a href="candles.csv">Candles</a> · <a href="quotes/controls.csv">Quotes</a> · <a href="windows-summary.csv">Historical starts</a> · <a href="scenarios-summary.csv">Simulations</a> · <a href="quotes/summary.csv">Timing</a></footer>
</main><script>
'use strict';
const d=__DATA__;
const $=id=>document.getElementById(id),val=id=>$(id).value;
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const usd=x=>money.format(x),pct=x=>x.toFixed(2)+'%',red=x=>x<0?'bad':'';
const sign=x=>x!==0&&Math.abs(x)<.005?(x<0?'−':'+')+'$'+Math.abs(x).toFixed(4):(x>0?'+':'')+usd(x);
const pp=x=>(x>0?'+':'')+x.toFixed(x!==0&&Math.abs(x)<.005?6:2)+' pp';
let month=2,selected=d.pick;
function compare(){
 const q=d.quotes[val('quote')],a=val('phase')==='quote'?q:d.candles[val('phase')];
 const codes=Object.keys(d.parents).filter(k=>val('family')==='all'||d.parents[k]===val('family'));
 const items=codes.map(k=>{
   const p=d.parents[k],r=a[k],gain=r.net-a[p].net,dd=r.dd_pct-a[p].dd_pct;
   return {k,p,r,gain,dd,win:gain>0&&dd<0};
 });
 return {a,q,items};
}
function plot(){
 const {a,items}=compare(),svg=$('plot'),W=Math.max(280,svg.clientWidth),H=292,L=63,R=W-17,T=16,B=H-41;
 const parents=Array.from(new Set(items.map(x=>x.p)));
 const pts=[...items,...parents.map(k=>({k,r:a[k]}))];
 const dots=pts.map(x=>x.r.dd_pct),net=pts.map(x=>x.r.net);
 const bounds=(arr,pad,min)=>{
   const low=Math.min(...arr),high=Math.max(...arr),margin=Math.max((high-low)*pad,min);
   return [low-margin,high+margin];
 };
 const [low,high]=bounds(net,.10,1);
 const [from,to]=bounds(dots,.08,.05),left=Math.max(from,0);
 const x=z=>L+(R-L)*(z-left)/(to-left),y=z=>B-(B-T)*(z-low)/(high-low);
 svg.setAttribute('viewBox','0 0 '+W+' '+H);
 let out='';
 const grid=(x1,y1,x2,y2,col='#dce5e1',dash='')=>'<path fill="none" stroke="'+col+'" stroke-dasharray="'+dash+'" d="M'+x1+' '+y1+'L'+x2+' '+y2+'"/>';
 const text=(u,v,z,anchor='middle')=>'<text x="'+u+'" y="'+v+'" text-anchor="'+anchor+'">'+z+'</text>';
 const ticks=W<455?3:5;
 for(let i=0;i<=ticks;i++){
   const p=left+(to-left)*i/ticks;
   out+=grid(x(p),T,x(p),B)+text(x(p),B+17,p.toFixed(to-left<2?2:1)+'%');
 }
 for(let j=0;j<=5;j++){
   const p=low+(high-low)*j/5;
   out+=grid(L,y(p),R,y(p))+text(L-7,y(p)+4,(p<0?'−':'')+'$'+Math.abs(p).toFixed(high-low<10?1:0),'end');
 }
 if(low<0&&high>0)out+=grid(L,y(0),R,y(0),'#9bafaa');
 out+=text((L+R)/2,H-3,'Maximum equity drawdown');
 const parent=a[d.parents[selected]];
 out+=grid(x(parent.dd_pct),T,x(parent.dd_pct),B,'#b27b1f','4 4')+grid(L,y(parent.net),R,y(parent.net),'#b27b1f','4 4');
 const pointInfo=k=>k+' · Net '+sign(a[k].net)+' · DD '+pct(a[k].dd_pct);
 const label=()=>{$('point').textContent='Net profit in USD · Dashed lines mark '+d.parents[selected]+'. Select overlapping points again to cycle.'};
 const groups={};
 for(const p of pts){
   const u=x(p.r.dd_pct),v=y(p.r.net),key=u.toFixed(4)+'|'+v.toFixed(4);
   (groups[key]??=[]).push({...p,u,v});
 }
 const series=Object.values(groups).sort((a,b)=>Number(a.some(t=>t.k===selected))-Number(b.some(t=>t.k===selected)));
 series.forEach((line,i)=>{
   const sel=line.find(t=>t.k===selected),rep=sel||line.find(t=>!t.p)||line[0];
   const {u,v,k}=rep,ink=rep.p?(rep.win?'#067064':'#687e84'):'#a86d10';
   const desc=line.map(t=>pointInfo(t.k)).join(' / ');
   out+='<g role="button" tabindex="0" aria-label="'+desc+'" data-group="'+i+'" transform="translate('+u+' '+v+')"><title>'+desc+'</title>';
   if(sel)out+='<circle fill="none" stroke="#704dc2" stroke-width="2.6" r="9"/>';
   const paint=' fill="'+ink+'" stroke="white" stroke-width="1.1"';
   out+=!rep.p?'<path d="M0 -7L7 0L0 7L-7 0Z"'+paint+'/>':k.startsWith('U')?'<circle r="5.4"'+paint+'/>':'<rect x="-5" y="-5" width="10" height="10"'+paint+'/>';
   out+='<circle r="8" fill="transparent"/></g>';
 });
 svg.innerHTML=out;
 label();
 svg.querySelectorAll('g[data-group]').forEach(g=>{
   const line=series[Number(g.dataset.group)],{u,v}=line[0];
   const overlap=pts.filter(p=>Math.hypot(x(p.r.dd_pct)-u,y(p.r.net)-v)<6);
   const ks=overlap.filter(p=>p.p).map(p=>p.k);
   const cycle=()=>{
      const at=ks.indexOf(selected);
      if(ks.length)selected=ks[(at+1)%ks.length];
      else{
         $('family').value=line[0].k;
         if(d.parents[selected]!==line[0].k)selected=items.find(i=>i.p===line[0].k).k;
      }
      show(true);
   };
   g.onmouseenter=g.onfocus=()=>{$('point').textContent=pointInfo(line[0].k)+(overlap.length>1?' · Nearby '+overlap.filter(t=>t.k!==line[0].k).map(z=>z.k).join(', '):!ks.length?' · Select to filter this family.':'')};
   g.onmouseleave=g.onblur=label;
   g.onclick=cycle;
   g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();cycle();$('plot').querySelector('g[aria-label*="'+selected+' ·"]').focus()}};
 });
}
function show(reveal=false){
 const {a,q,items}=compare();
 if(!items.some(z=>z.k===selected))selected=items[0].k;
 const chosen=items.find(z=>z.k===selected),p=chosen.p;
 const quoteOnly=val('phase')==='quote';
 $('pair').textContent=selected+' vs '+p;
 $('details').textContent=d.names[selected];
 $('badge').textContent=selected===d.pick?'Initial selection':d.followups.includes(selected)?'Gap follow-up':'Exploratory';
 const line=(name,data,key,fmt,delta)=>{
   const u=data[selected][key],v=data[p][key];
   return '<tr><td class="label">'+name+'</td><td>'+fmt(u)+'</td><td>'+fmt(v)+'</td><td>'+delta(u-v)+'</td></tr>';
 };
 $('pairTable').innerHTML='<thead><tr><th>'+a[p].sessions+' sessions</th><th>'+selected+'</th><th>'+p+'</th><th>Change</th></tr></thead><tbody>'+
 line('Net',a,'net',sign,sign)+line('Max DD',a,'dd_pct',pct,pp)+line('Trades',a,'trades',String,n=>n>0?'+'+n:n)+
 (quoteOnly?'':line('Quote net',q,'net',sign,sign)+line('Quote DD',q,'dd_pct',pct,pp))+'</tbody>';
 $('status').textContent=chosen.win?(Math.abs(chosen.dd)<.01?'Higher net. Drawdown fell by less than 0.01 percentage point.':'Higher net and lower drawdown.'):'No joint improvement for this sample.';
 $('status').className=chosen.win?'good':'';
 const timing=q[p];
 $('speed').textContent=timing.sessions+' sessions · '+timing.pre+' ms check · '+timing.wire+' ms transit'+(timing.extra?' · '+timing.extra+' ms extra check':'')+(timing.cost>1?' · Doubled fees and slippage':'');
 $('total').textContent=items.filter(z=>z.win).length+' of '+items.length+' improved both measures';
 const sortBy={net:(a,b)=>b.r.net-a.r.net,dd:(a,b)=>a.r.dd_pct-b.r.dd_pct,gain:(a,b)=>b.gain-a.gain,drop:(a,b)=>a.dd-b.dd,code:(a,b)=>a.k.localeCompare(b.k)};
 const visible=items.filter(z=>!$('strict').checked||z.win).sort(sortBy[val('sort')]);
 $('list').innerHTML=visible.map(z=>'<tr class="'+(z.k===selected?'active':'')+'"><th><button data-pick="'+z.k+'" aria-pressed="'+(z.k===selected)+'">'+z.k+'</button></th><td class="title">'+esc(d.names[z.k])+'</td><td>'+z.p+'</td><td>'+z.r.trades+'</td><td class="'+red(z.r.net)+'">'+sign(z.r.net)+'</td><td>'+sign(z.gain)+'</td><td>'+pct(z.r.dd_pct)+'</td><td>'+pp(z.dd)+'</td><td class="'+(z.win?'up':'')+'">'+(z.win?'Yes':'—')+'</td></tr>').join('')||'<tr><td colspan="9" class="label">No candidates meet both criteria on this sample.</td></tr>';
 $('list').querySelectorAll('button').forEach(b=>b.onclick=()=>{selected=b.dataset.pick;show();$('list').querySelector('.active button').focus({preventScroll:true})});
 if(reveal){
   const row=$('list').querySelector('.active'),holder=$('ranking');
   if(row)holder.scrollTop+=row.getBoundingClientRect().top-holder.getBoundingClientRect().top-65;
 }
 plot();
}
function gauge(w,n){
 const share=w/n;
 return '<td class="gauge"><span class="'+(share<.5?'loss':'')+'" style="width:calc((100% - 14px) * '+share+')"></span>'+w+' / '+n+'</td>';
}

function table(headers,content,name){
 return '<div class="scroll" tabindex="0" aria-label="'+name+'"><table><thead><tr>'+headers.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+content+'</tbody></table></div>';
}
const row=k=>'<tr class="'+(k===d.pick?'pick':d.followups.includes(k)?'follow':'')+'"><th scope="row">'+esc(k)+'</th>';
function exitTable(){
 const g=d.exits[val('exitPhase')];
 const rules=['Original exits','Daily pause at +0.50%','Daily pause at +0.75%','Cover costs at 1R',
              'Cover costs at 1.5R','Cover costs at 2R','Trail by 2 ATR after 1.5R'];
 const content=rules.map((rule,i)=>{
   const pair=d.followups.map(p=>{
      const k=p+' ABCDEF'.charAt(i).trim(),v=g[k];
      const gain=v.net-g[p].net,dd=v.dd_pct-g[p].dd_pct;
      const css=gain>0&&dd<0?'joint':'';
      return '<td class="sep '+(k==='U01B'?'dev':'')+'">'+k+'</td>'+
       '<td class="'+css+'"><span class="'+red(v.net)+'">'+sign(v.net)+'</span>'+(i?'<small>'+sign(gain)+'</small>':'')+'</td>'+
       '<td class="'+css+'">'+pct(v.dd_pct)+(i?'<small>'+pp(dd)+'</small>':'')+'</td>';
   }).join('');
   return '<tr><td class="rule">'+rule+'</td>'+pair+'</tr>';
 }).join('');
 $('exits').innerHTML=table([g.U01.sessions+' sessions','Code','Net','Max DD','Code','Net','Max DD'],content,'Exit rule comparisons');
}
function gapTable(){
 const content=d.gapCodes.map(k=>{
   const cells=['0.5','1.0','2.0'].map(h=>{
      const loss=d.gaps[h][k].max_loss_pct;
      return '<td class="gauge"><span style="width:calc((100% - 14px) * '+Math.min(loss/100,1)+')"></span>'+pct(loss)+'</td>';
   }).join('');
   return row(k)+'<td>'+d.gaps['2.0'][k].max_bid_exposure.toFixed(2)+'×</td>'+cells+'</tr>';
 }).join('');
 $('gaps').innerHTML=table(['Code','Peak exposure','0.5% gap','1% gap','2% gap'],content,'Worst hypothetical equity loss');
}
function results(g,source,codes){
 const title=['Code','Profitable','Median finish','Worst finish','Best finish','Worst DD','Hit $4k','Ended ≥ $4k'];
 const content=codes.map(k=>{
   const r=g[k];
   return row(k)+gauge(r.profitable,r.paths??r.windows)+[r.median,r.worst,r.best].map(x=>'<td class="'+red(x-1000)+'">'+usd(x)+'</td>').join('')+
     '<td>'+pct(r.max_dd)+'</td><td>'+r.touched+'</td><td>'+r.finished+'</td></tr>';
 }).join('');
 return table(title,content,source);
}
function update(){
 document.querySelectorAll('[data-month]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.month)===month));
 const t=month*21,p=$('period').value;
 const calendar=d.windows[p+'|'+month],sim=d.markets[t+'|'+$('cost').value+'|'+$('market').value];
 $('calendar').innerHTML=results(calendar,'Historical starts',d.windowCodes);
 $('marketTable').innerHTML=results(sim,'Simulated price paths',d.marketCodes);
 $('sample').textContent=(p==='older'?t+' eligible sessions per start, so actual calendar duration varies. ':'Each start covers '+(month===1?'one calendar month. ':'two calendar months. '))+'Overlapping starts reuse trades.';
 $('stress').textContent=t+' trading sessions per simulated path. The market mix is a design choice. Each strategy trades the same paths.';

 const any=[...Object.values(calendar),...Object.values(sim)].some(r=>r.touched>0);
 $('goal').innerHTML='<b>'+(any?'At least one account below reached $4,000.':'No account in these two tables reached $4,000.')+'</b> &nbsp; '+
   [calendar,sim].map((g,i)=>['Best historical finish','Best simulated finish'][i]+' '+usd(Math.max(...Object.values(g).map(r=>r.best)))).join(' · ');
}
function timing(){
 const mode=val('timing'),g=d.timing[mode];
 $('timingHint').textContent={
   jitter:'Randomized 50–300 ms order checks and 100–500 ms transmission times.',
   extra:'Variable delays plus a 150 ms recheck on refreshed orders.',
   omit:'Omit one day of entries per run at the main timing.'
 }[mode];
 if(d.joints)$('timingHint').textContent+=' The last two columns count runs with higher net and lower drawdown than each named strategy.';
 const content=d.timeCodes.map(k=>{
   const r=g[k];
   const both=d.joints?['B02','B18'].map(p=>'<td>'+(k===p?'—':r['joint_'+p.toLowerCase()]+' / '+r.runs)+'</td>').join(''):'';
   return row(k)+gauge(r.positive,r.runs)+[r.median,r.worst,r.best].map(x=>'<td class="'+red(x)+'">'+sign(x)+'</td>').join('')+'<td>'+pct(r.worst_dd_pct)+'</td>'+both+'</tr>';
 }).join('');
 const header=['Code','Profitable','Median net','Worst net','Best net','Worst DD'];
 if(d.joints)header.push('Both vs B02','Both vs B18');
 $('timingTable').innerHTML=table(header,content,'Timing outcomes');
}
for(const name of d.regimes)$('market').add(new Option(name==='All'?'All markets':name,name));
$('preset').textContent='Show '+d.pick;
$('intro').textContent=d.pick+(d.eligible?' passed':' failed')+' the initial 2025 and February–June 2026 screen. The tables below stay fixed when you change the chart. Bars show profitable starts, with red below half.';
$('preset').onclick=()=>{selected=d.pick;$('family').value='all';$('strict').checked=false;show(true)};
for(const id of ['phase','quote','family','sort','strict'])$(id).onchange=()=>{ $('ranking').scrollTop=0;show()};
for(const id of ['market','cost','period'])$(id).onchange=update;
$('timing').onchange=timing;
$('exitPhase').onchange=exitTable;
document.querySelectorAll('[data-month]').forEach(b=>b.onclick=()=>{month=Number(b.dataset.month);update()});
window.addEventListener('resize',plot);
show();exitTable();gapTable();update();timing();
</script></body></html>"""


if __name__ == "__main__":
    build()
