"""Build the local J18 exposure comparison from completed MT5 replay tables."""
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_j18size import DOC, RULES, panel, read, chosen

COSTS = ("base", "stress")
DESIGNS = ("short", "long")
NAMES = ("U04", "J18", "JU", "F48", "F80", "F120", "A48", "A80", "A120")
JUMPS = (.5, 1., 2.)


def pack(codes, read_table, *, include_windows=True):
    codes = tuple(codes)
    if codes != tuple(name+"-P35" for name in NAMES):
        raise ValueError("Unexpected P35 panel")

    def group(name, keys, fields):
        """One record per model for every reported sample or condition."""
        out = {}
        for row in read_table(name):
            pos = codes.index(row["code"])
            label = "|".join(str(float(row[k])) if k=="jump_pct" else row[k] for k in keys)
            bucket = out.setdefault(label, [None]*len(codes))
            if bucket[pos] is not None:
                raise ValueError(f"Duplicate {name} record for {label} and {codes[pos]}")
            vals = {k:float(row[k]) for k in fields.split()}
            if not all(math.isfinite(x) for x in vals.values()):
                raise ValueError(f"Invalid value for {codes[pos]} in {name}")
            bucket[pos] = vals
        if not out or any(None in bucket for bucket in out.values()):
            raise ValueError(f"Incomplete {name} comparison")
        return out

    h = group("history", ("cost","phase"),
              "sessions net trades buys sells dd_pct peak_gross peak_risk peak_flat cost_usd low ordinary boosted above_four")
    w = group("window-summary", ("cost",),
              "runs positive both median worst best worst_dd disjoint separate_wins")
    s = group("summary", ("design","cost","regime"),
              "runs positive both inactive median worst best median_dd max_dd worst_trade over4 max_flat")
    q = group("quotes/historical-summary", ("scenario",),
              "runs positive median worst best median_dd_pct worst_dd_pct median_trades no_trades max_ticket_loss")
    g = group("gaps/summary", ("jump_pct",),
              "max_loss_pct max_loss_usd peak_exposure held_minutes margin_warning nonpositive")
    regimes = list(dict.fromkeys(k.split("|",2)[2] for k in s))
    if "All" not in regimes or len(regimes)<2 or any(str(j) not in g for j in JUMPS):
        raise ValueError("Expected all regimes and jump sizes")
    for cost in COSTS:
        main, delay = ("main","jitter") if cost=="base" else ("stress","jitter_stress")
        if any(t not in q for t in (main,delay)) or any(r["runs"]!=1 for r in q[main]):
            raise ValueError("Missing quote timing settings")
        for phase in ("base","late"):
            samples = h[cost+"|"+phase]
            if len({r["sessions"] for r in samples})!=1 or any(r["trades"]!=r["buys"]+r["sells"] for r in samples):
                raise ValueError("Inconsistent candle replay")
        for design in DESIGNS:
            per_market = [s["|".join((design,cost,r))] for r in regimes]
            for metric in ("runs","positive","both","inactive"):
                for values in zip(*per_market,strict=True):
                    total = sum(v[metric] for reg,v in zip(regimes,values) if reg!="All")
                    if total!=values[regimes.index("All")][metric]:
                        raise ValueError(f"Unreconciled {design} {cost} {metric}")
    rolling = {cost:[[] for _ in codes] for cost in COSTS}
    if include_windows:
        for row in read_table("windows"):
            rolling[row["cost"]][codes.index(row["code"])].append(
                [row["start"],row["last"],float(row["net"]),float(row["dd_pct"])])
        calendar = None
        for cost, groups in rolling.items():
            for rows,r in zip(groups,w[cost],strict=True):
                rows.sort()
                dates = [(t[0],t[1]) for t in rows]
                if calendar is None:
                    calendar = dates
                if (dates!=calendar or len(set(dates))!=len(dates) or len(rows)!=r["runs"]
                        or sum(t[2]>0 for t in rows)!=r["positive"]):
                    raise ValueError("Window history and summary disagree")
    return dict(names=NAMES, history=h, windows=w, rolling=rolling, sims=s, regimes=regimes, quotes=q, gaps=g)


def render():
    if chosen() != RULES["R03"]:
        raise ValueError("The exposure description requires rule R03")
    data = pack(panel(),read,include_windows=(DOC/"windows.csv").exists())
    payload = json.dumps(data, ensure_ascii=False, separators=(",",":"), allow_nan=False).replace("<",r"\u003c")
    return PAGE.replace("__DATA__",payload)


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · J18 exposure study</title>
<style>
*{box-sizing:border-box}
:root{--ink:#153839;--sub:#476164;--line:#dce4e0;--good:#066f5f;--bad:#aa412a;--adaptive:#00796b;--fixed:#7853ae;--control:#9b631c}
body{margin:0;font:15px/1.45 "Segoe UI",system-ui,sans-serif;color:var(--ink);background:#f4f5f0;font-variant-numeric:tabular-nums}
main{max-width:1290px;margin:auto;padding:22px 28px 38px}
header,nav,.line,.group,.toolbar,.tabs,.legend,.edges{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
header,.line,.edges{justify-content:space-between}
header b{font-size:12px;letter-spacing:.1em}
header b:before{content:"";display:inline-block;width:9px;height:14px;background:#b37b24;transform:skew(-14deg);margin-right:8px;vertical-align:-2px}
a{color:#09645e;text-underline-offset:3px}nav{font-size:14px;gap:15px}
h1,h2,p{margin:0}h1{margin:17px 0 6px;font-size:clamp(26px,3vw,38px);line-height:1.12;letter-spacing:-.04em}
h2{font-size:18px;line-height:1.2;letter-spacing:-.024em}
p,footer,.legend,.edges{color:var(--sub);font-size:14px}
section,aside{padding:16px 19px;background:#fff;border:1px solid var(--line);border-radius:14px;min-width:0}
section p,aside p{margin-top:6px}
section+section{margin-top:14px}
small,.fine,footer,.edges{font-size:13px}
select,button{font:inherit;color:inherit;padding:6px 10px;background:white;border:1px solid #cad8d3;border-radius:7px;cursor:pointer}
button:hover{background:#e7f0eb}
:focus-visible{outline:3px solid #bf8734;outline-offset:1px}
label{font-weight:600;display:flex;gap:8px;align-items:center;flex-wrap:wrap;color:var(--sub);font-size:14px}
select{font-weight:400;max-width:100%;font-size:14px}
.toolbar{margin:15px 0;gap:18px;font-size:14px}
.group{display:inline-flex;border-radius:9px;background:#e2eae6;padding:3px;gap:3px}
.group button,.tabs button{border:0;background:transparent;font-weight:600}
.group button[aria-pressed=true],.tabs button[aria-pressed=true]{background:#193f3e;color:#fff}
.split{display:grid;grid-template-columns:1.52fr 1fr;gap:14px;margin-bottom:14px}
.legend{gap:15px;font-size:13px}.legend b{font-weight:600}.adaptive,.pos{color:var(--adaptive)}.fixed{color:var(--fixed)}.control{color:var(--control)}.neg{color:var(--bad)}
svg{display:block;width:100%;touch-action:pan-y}svg text{font:12px "Segoe UI",system-ui,sans-serif;fill:#456164}
#plot{cursor:crosshair}#plot .mark{font-weight:700;paint-order:stroke;stroke:#fff;stroke-width:4;stroke-linejoin:round}
aside{background:#173d3e;color:#fff;border:0}
aside p{color:#d9e9e6;font-size:13px}aside h2{font-size:19px}aside .muted{font-weight:450;color:#c5dcdb}
#summary{display:grid;grid-template-columns:1fr 1fr;margin:12px 0;gap:10px 16px}
#summary div{border-top:1px solid #3e6464;padding-top:8px;color:#d4e6e5;font-size:13px}
#summary b{display:block;font-size:clamp(18px,2vw,24px);color:#fff;letter-spacing:-.03em;font-weight:650}
#summary em{font-style:normal;color:#d8e8e6}
#summary em.gain{color:#9ae7cf}#summary em.loss{color:#ffc3aa}
#context{background:#244b4b;border-radius:7px;padding:8px 10px;color:#f0f8f5}
.wrap{overflow:auto;margin:8px -5px 0}
table{width:100%;white-space:nowrap;font-size:14px;text-align:right;border-collapse:collapse}
th,td{padding:6px 9px;border-bottom:1px solid #e4ebe7}
thead th{font-size:12px;font-weight:600;color:var(--sub)}
tr>:first-child{text-align:left;position:sticky;left:0;background:#fff}
tbody th{font-weight:650}tr:last-child>*{border-bottom:0}
tbody tr{cursor:pointer}tbody tr:hover>*{background:#f4f7f4}
tbody tr.selected>*{background:#e3f3ec}tbody tr.compared>*{background:#f6f1e5}
tbody tr.selected th{box-shadow:inset 3px 0 #007468}tbody tr.compared th{box-shadow:inset 3px 0 #be8a34}
tbody button{border:0;padding:2px 4px;background:transparent;font-weight:660}
td.warn{background:#fef1e6;color:#943d20;font-weight:620}
td.band{border-left:1px solid var(--line)}
.key{font-weight:600;color:#194d4a}
.real{border-left:3px solid #bd8231;background:#fff7e6;color:#775216;padding:7px 10px;font-size:14px;margin:10px 0 0}
.tabs{gap:3px;font-size:14px;margin:14px 0 10px}
.tabs button:hover{background:#e5ece7}
[hidden]{display:none!important}
#range{width:100%;accent-color:#096959}
#rolling{cursor:crosshair}
#windowCaption{font-size:14px;color:#244b4b}
footer{margin:15px 4px 0}
@media(max-width:930px){main{padding:18px 14px}.split{grid-template-columns:1fr}.toolbar{gap:9px}#summary{grid-template-columns:repeat(4,1fr)}}
@media(max-width:640px){main{padding:14px 9px}section,aside{padding:14px 12px}table{font-size:13px}th,td{padding:6px}nav{font-size:13px;gap:11px}.tabs button{padding:6px 8px}#summary{grid-template-columns:1fr 1fr}.legend{gap:8px}.toolbar select{padding:5px 7px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</b>
<nav><a href="REPORT.md">Full report</a><a href="PLAN.md">Rules</a><a href="quotes/QUOTES.md">Quote tests</a><a href="gaps/GAPS.md">Gap risk</a></nav></header>
<h1>How much profit did higher exposure add?</h1>
<p>MT5 replay · $1,000 simulated accounts · 1:500 modeled leverage · 3.5% maximum planned risk per trade · 4% combined and daily budgets</p>
<div class="toolbar">
<label>Strategy <select id="pick"></select></label>
<label>Compare with <select id="ref"></select></label>
<div class="group" role="group" aria-label="Trading costs"><button data-cost="base" aria-pressed="true">Standard costs</button><button data-cost="stress" aria-pressed="false">Higher costs</button></div>
</div>
<div class="split">
<section>
<div class="line"><h2>Historical net versus risk</h2>
<select id="risk" aria-label="Risk measure on horizontal axis"><option value="gap">2% jump loss</option><option value="dd">Max equity drawdown</option></select>
</div>
<p id="plotHint" class="fine"></p>
<svg id="plot" role="img" aria-label="Historical net profit by strategy and selected loss measure"></svg>
<div class="line">
<div class="legend"><b class="adaptive">● Adaptive</b><b class="fixed">■ Fixed</b><b class="control">◆ Controls</b></div>
<label><input type="checkbox" id="zoom"> Capped only</label><button id="match">Compare with fixed limit</button></div>
</section>
<aside aria-live="polite">
<h2><span id="model"></span> <span class="muted" id="against"></span></h2>
<p id="verdict"></p>
<div id="summary"></div>
<p id="context"></p>
<p id="guide"></p>
</aside>
</div>
<section>
<div class="line"><h2>All nine accounts</h2><label>Sort by <select id="sort"><option value="group">Exposure limit</option><option value="net">Highest historical net</option><option value="dd">Lowest drawdown</option><option value="gap">Lowest 2% jump loss</option><option value="quote">Highest quote net</option></select></label></div>
<div class="wrap" tabindex="0"><table><thead id="mainHead"></thead><tbody id="mainRows"></tbody></table></div>
<p id="quoteAlert" class="real"></p>
<p class="fine" id="costInfo"></p>
<details class="fine"><summary>When the adaptive limit changes</summary><p>Rule R03 compares gross position value with the smaller of balance and equity. It counts four votes from completed candles and directional movement. A 4% decline from peak closed balance, no votes, or an average true range below 1.5 times trading cost or at least twice its reference limits a new order to 2× gross exposure. Otherwise, the maximum requires two or more votes, average true range of at least three times cost and at most 1.5 times its reference, and a last candle below 2.4 times average range. The other orders use 4×. A lower limit leaves existing trades open.</p></details><p class="fine">Select a strategy row to update the comparison. F holds a fixed maximum. A adjusts the limit at submission to 2×, 4× or the stated maximum. U04 uses original sizing. JU keeps original sizing and uses J18’s exits. J18 limits gross exposure to 4×. DD means equity drawdown.</p>
</section>
<nav class="tabs" aria-label="Detailed results">
<button data-tab="jumps" aria-pressed="true">Adverse jumps</button><button data-tab="timings">Recorded quotes</button><button data-tab="starts">42-session restarts</button><button data-tab="markets">Simulated markets</button>
</nav>
<section id="jumps"><div class="line"><h2>Loss if gold jumped through a stop</h2>
<label>Adverse movement <select id="jump"><option value="0.5">0.5%</option><option value="1.0">1%</option><option value="2.0" selected>2%</option></select></label></div>
<p class="fine">Each exposed minute is a separate hypothetical shock to the historical holdings at standard costs. Dollar loss and percentage loss can peak at different times.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Peak while held</th><th>Worst loss</th><th>Dollar loss</th><th>Minutes held</th><th>Margin warnings</th><th>Equity ≤ $0</th></tr></thead><tbody id="gapRows"></tbody></table></div>
<p class="fine" id="gapInfo"></p>
</section>
<section id="timings" hidden><h2>Recorded bid and ask quotes</h2><p class="fine" id="delayInfo"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Main net</th><th>Trades</th><th>Main DD</th><th>Profitable delays</th><th>Median net</th><th>Worst net</th><th>Worst DD</th><th>No trades</th></tr></thead><tbody id="quoteRows"></tbody></table></div>
<p class="fine">Variable schedules replay the same dates. They test timing sensitivity and share the same price history.</p>
</section>
<section id="starts" hidden><div class="line"><h2>Starting later in 2026</h2><span id="windowKey" class="key"></span></div>
<p class="fine">Each overlapping 42-session account starts at $1,000. Adjacent windows share 41 sessions. Positive halves require a gain in each half on the same continuous account.</p>
<div id="timeline">
<svg id="rolling" role="img" aria-label="Rolling 42-session net profit by start date"></svg>
<input type="range" min="0" value="0" id="range" aria-label="Rolling start date">
<div class="edges"><span id="first"></span><span>Choose a starting date</span><span id="last"></span></div>
<p id="windowCaption" aria-live="polite"></p></div>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Median net</th><th>Worst net</th><th>Best net</th><th>Worst DD</th><th>Non-overlapping wins</th></tr></thead><tbody id="windowRows"></tbody></table></div>
</section>
<section id="markets" hidden><div class="line"><h2>Simulated prices over 42 sessions</h2><div class="line">
<select id="design" aria-label="Simulated price design"><option value="short">5-session blocks</option><option value="long">21-session blocks</option></select><select id="regime" aria-label="Price condition"></select></div></div>
<p class="fine" id="simNote"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Median net</th><th>Lowest net</th><th>Median DD</th><th>Worst DD</th><th>Peak flat balance</th><th>No trades</th></tr></thead><tbody id="simRows"></tbody></table></div>
<p id="target" class="fine"></p>
</section>
<footer>Offline research on existing archives. These samples overlap and cannot establish future odds. A limit on position value at submission cannot guarantee a maximum loss. No orders were placed.</footer>
</main>
<script>
'use strict';
const data=__DATA__;
const {names,history:hist,quotes,gaps,windows:roll,rolling,sims,regimes}=data;
const $=id=>document.getElementById(id),each=(sel,f)=>document.querySelectorAll(sel).forEach(f);
const category=i=>i>=6?'adaptive':i>=3?'fixed':'control';
const color=i=>i>=6?'#00796b':i>=3?'#7853ae':'#9b631c';
const cap=i=>[null,4,null,4.8,8,12,4.8,8,12][i];
const label=i=>names[i]+(cap(i)?' · '+cap(i)+'×':' · original size');
const fmt=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const money=v=>(v>0?'+':'')+fmt.format(v),dollar=v=>fmt.format(v);
const pct=v=>v.toFixed(2)+'%',pp=v=>(v>0?'+':'')+v.toFixed(2)+' pp';
const td=(x,style='')=>'<td class="'+style+'">'+x+'</td>';
const cash=v=>td(money(v),v<0?'neg':v>0?'pos':'');
const ratio=(a,b)=>a+' / '+b;
const range=(n)=>Array.from({length:n},(_,i)=>i);
let cost='base',pick=6,ref=1,points=[],ticks=null;
const h=(i,phase='base')=>hist[cost+'|'+phase][i];
const q=(i,variable=false)=>quotes[cost==='base'?(variable?'jitter':'main'):(variable?'jitter_stress':'stress')][i];
const w=i=>roll[cost][i],gap=(i,key='2.0')=>gaps[key][i],loss=i=>gap(i).max_loss_pct;
const indices=()=>range(names.length);
function ordering(){
 const by=$('sort').value;
 const score={net:i=>-h(i).net,dd:i=>h(i).dd_pct,gap:loss,quote:i=>-q(i).median};
 return by==='group'?[0,1,2,3,6,4,7,5,8]:indices().sort((a,b)=>score[by](a)-score[by](b));
}
function rows(id,fn){
 $(id).innerHTML=ordering().map(i=>'<tr data-row="'+i+'" class="'+(i===pick?'selected':i===ref?'compared':'')+'"><th><button class="'+category(i)+'" aria-pressed="'+(pick===i)+'">'+names[i]+'</button></th>'+fn(i)+'</tr>').join('');
 $(id).querySelectorAll('tr').forEach(tr=>tr.onclick=()=>{
    change(Number(tr.dataset.row));
    $(id).querySelector('.selected button').focus({preventScroll:true});
 });
}
function change(i){
 if(i===ref)ref=pick;
 pick=i;
 if(cap(i)===null)$('zoom').checked=false;
 refresh();
}
function compare(){
 const a=h(pick),b=h(ref),delta=a.net-b.net;
 const card=(label,value,difference,formatter,low=false)=>{
   const state=difference===0?'':(difference>0)!==low?'gain':'loss';
   return '<div>'+label+'<b>'+value+'</b><em class="'+state+'">'+formatter(difference)+'</em> vs '+names[ref]+'</div>';
 };
 $('model').textContent=names[pick];
 $('against').textContent='vs '+names[ref]+' · '+(cost==='base'?'standard':'higher')+' costs';
 $('verdict').textContent='Net in the '+a.sessions+'-session candle replay was '+(delta?dollar(Math.abs(delta))+(delta>0?' higher.':' lower.'):'unchanged.');
 $('summary').innerHTML=card('Historical net',money(a.net),delta,money)+card('Max equity DD',pct(a.dd_pct),a.dd_pct-b.dd_pct,pp,true)+
   card('Loss on a 2% jump',pct(loss(pick)),loss(pick)-loss(ref),pp,true)+card('Recorded quote net',money(q(pick).median),q(pick).median-q(ref).median,money);
 $('context').textContent=(loss(pick)<=10?'The modeled jump loss stayed within the 10% research limit.':'The modeled jump loss exceeded the 10% research limit.')+' Quote net was positive on '+q(pick,true).positive+' of '+q(pick,true).runs+' delay schedules.';
 const mix=category(pick)==='adaptive'?'The 2×, 4× and '+cap(pick)+'× limits applied to '+a.low+', '+a.ordinary+' and '+a.boosted+' filled orders respectively. '+a.above_four+' exceeded 4× at submission.':
   names[pick]+' used '+(cap(pick)?'a fixed '+cap(pick)+'× maximum.':'original U04 sizing.')+' Peak exposure at submission was '+a.peak_gross.toFixed(2)+'×.';
 $('guide').textContent=mix;
 $('match').hidden=pick<3;
 $('match').textContent=pick>=6?'Compare with '+names[pick-3]+' fixed':'Compare with '+names[pick+3]+' adaptive';
}
function table(){
 $('mainHead').innerHTML='<tr><th>Strategy</th><th>Gross limit</th><th>Trades</th><th>'+h(0).sessions+'-session net</th><th>Max DD</th><th>July restart</th><th>Positive windows</th><th>Quote net</th><th>Delay median</th><th>2% jump loss</th></tr>';
 rows('mainRows',i=>td(cap(i)?(i>=6?'Up to ':'')+cap(i)+'×':'Original')+td(h(i).trades)+cash(h(i).net)+td(pct(h(i).dd_pct))+
   cash(h(i,'late').net)+td(ratio(w(i).positive,w(i).runs))+cash(q(i).median)+cash(q(i,true).median)+td(pct(loss(i)),loss(i)>10?'warn':''));
 const main=indices().filter(i=>q(i).median>0).length,delay=indices().filter(i=>q(i,true).median>0).length;
 $('quoteAlert').textContent='On the 15 recorded December sessions, '+main+' of 9 strategies earned a profit at main timing. '+delay+' of 9 had a positive median with variable delays.';
 $('costInfo').textContent=(cost==='base'?'Candle spread $0.22, slippage $0.10 per fill and round-trip fee $0.07.':'Candle spread $0.32, slippage $0.20 per fill and round-trip fee $0.14.')+' Amounts per ounce. Quote replays use recorded spreads. Jump tests always use standard-cost holdings. The samples overlap.';
}
function stress(){
 const key=$('jump').value;
 rows('gapRows',i=>{
   const g=gap(i,key);
   return td(g.peak_exposure.toFixed(2)+'×')+td(pct(g.max_loss_pct),g.max_loss_pct>10?'warn':'')+td(dollar(g.max_loss_usd))+
       td(g.held_minutes)+td(g.margin_warning)+td(g.nonpositive);
 });
 $('gapInfo').textContent='Margin warnings count stressed minutes with equity at or below 20% of held margin. The same position may appear many times. Losses exceeding 100% indicate possible exhaustion of equity. The tests do not estimate jump frequency.';
}
function executions(){
 rows('quoteRows',i=>{
   const m=q(i),v=q(i,true);
   return cash(m.median)+td(m.median_trades)+td(pct(m.median_dd_pct))+td(ratio(v.positive,v.runs))+cash(v.median)+cash(v.worst)+td(pct(v.worst_dd_pct))+td(v.no_trades);
 });
 $('delayInfo').textContent='The main replay uses a 150 ms check and 250 ms transmission. The '+q(0,true).runs+' alternate schedules vary checks from 50–300 ms and transmission from 100–500 ms. All strategies use the same December 4–24, 2026 quotes.';
}
function markets(){
 const design=$('design').value,regime=$('regime').value;
 const bucket=sims[design+'|'+cost+'|'+regime];
 rows('simRows',i=>{
   const s=bucket[i];
   return td(ratio(s.positive,s.runs))+td(ratio(s.both,s.runs))+cash(s.median)+cash(s.worst)+td(pct(s.median_dd))+td(pct(s.max_dd))+td(dollar(s.max_flat))+td(s.inactive);
 });
 $('simNote').textContent=(design==='short'?'Five-session blocks use the full archive.':'Pairs of 21-session blocks use prices from July onward.')+' Each transformation reuses the same source draws. Both halves positive means net profit in each 21-session half on one account.';
 const result=Math.max(...bucket.map(r=>r.max_flat));
 $('target').textContent='The highest balance with no open positions in this group was '+dollar(result)+'. '+(result>=4000?'At least one path touched the $4,000 goal.':'No path in this group touched the $4,000 goal.');
}
function restarts(){
 rows('windowRows',i=>{
   const v=w(i);
   return td(ratio(v.positive,v.runs))+td(ratio(v.both,v.runs))+cash(v.median)+cash(v.worst)+cash(v.best)+td(pct(v.worst_dd))+td(ratio(v.separate_wins,v.disjoint));
 });
 const a=rolling[cost][pick],b=rolling[cost][ref];
 $('timeline').hidden=!a.length;
 if(!a.length)return;
 $('range').max=a.length-1;$('first').textContent=a[0][0];$('last').textContent=a.at(-1)[0];
 $('windowKey').innerHTML='<span class="adaptive">● '+names[pick]+'</span> &nbsp; <span class="fixed">● '+names[ref]+'</span>';
 windowChart();
}
const line=(x1,y1,x2,y2,c='#dce7e1',more='')=>'<path fill="none" stroke="'+c+'" d="M'+x1+' '+y1+'L'+x2+' '+y2+'" '+more+'/>';
const text=(x,y,s,a='middle',more='')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+a+'" '+more+'>'+s+'</text>';
function scale(values,n){
 const low=Math.min(0,...values),high=Math.max(0,...values),span=Math.max(.1,high-low);
 const m=10**Math.floor(Math.log10(span/n));
 const step=[1,2,2.5,5,10].find(v=>v*m>=span/n)*m;
 const lo=Math.floor(low/step)*step,hi=Math.ceil(high/step)*step||(!lo?step:0);
 return {lo,hi,values:range(Math.round((hi-lo)/step)+1).map(i=>lo+i*step)};
}
function windowChart(){
 const a=rolling[cost][pick],b=rolling[cost][ref];if(!a.length)return;
 const svg=$('rolling'),W=Math.max(320,svg.clientWidth),H=180,L=66,R=W-10,T=15,B=160;
 const yaxis=scale([...a,...b].map(t=>t[2]),4),pos=+$('range').value;
 const x=i=>L+i*(R-L)/Math.max(1,a.length-1),y=v=>B-(v-yaxis.lo)/(yaxis.hi-yaxis.lo)*(B-T);
 svg.setAttribute('viewBox','0 0 '+W+' '+H);
 let out=yaxis.values.map(v=>line(L,y(v),R,y(v),v?'#e0e8e5':'#78928a')+text(L-6,y(v)+4,'$'+Math.round(v),'end')).join('');
 out+=line(x(pos),T,x(pos),B,'#4b6763','stroke-dasharray="3 3"');
 for(const [g,c] of [[b,'#7853ae'],[a,'#00796b']]){
   out+='<polyline fill="none" stroke-width="2" stroke="'+c+'" points="'+g.map((r,i)=>x(i)+','+y(r[2])).join(' ')+'"/>';
   out+='<circle cx="'+x(pos)+'" cy="'+y(g[pos][2])+'" r="5" fill="'+c+'" stroke="white"/>';
 }
 svg.innerHTML=out;
 $('windowCaption').textContent=a[pos][0]+' to '+a[pos][1]+' · '+names[pick]+' '+money(a[pos][2])+' / '+pct(a[pos][3])+' DD · '+names[ref]+' '+money(b[pos][2])+' / '+pct(b[pos][3])+' DD';
 ticks={L,R,W,n:a.length};
}
function plot(){
 const svg=$('plot'),W=Math.max(335,svg.clientWidth),H=256,L=62,R=W-23,T=14,B=219;
 const isGap=$('risk').value==='gap',xValue=i=>isGap?loss(i):h(i).dd_pct;
 const visible=indices().filter(i=>!$('zoom').checked||cap(i));
 const xaxis=scale(visible.map(xValue),W>475?6:4),yaxis=scale(visible.map(i=>h(i).net),5);
 const x=v=>L+(R-L)*v/xaxis.hi,y=v=>B-(B-T)*(v-yaxis.lo)/(yaxis.hi-yaxis.lo);
 svg.setAttribute('viewBox','0 0 '+W+' '+H);
 let out='';
 if(isGap)out+='<rect x="'+L+'" y="'+T+'" width="'+(x(Math.min(10,xaxis.hi))-L)+'" height="'+(B-T)+'" fill="#e5f5eb"/>';
 for(const v of xaxis.values)out+=line(x(v),T,x(v),B)+text(x(v),B+17,Number(v.toFixed(1))+'%');
 for(const v of yaxis.values)out+=line(L,y(v),R,y(v),v?'#dce7e1':'#91a49f')+text(L-7,y(v)+4,'$'+Math.round(v),'end');
 out+=text((L+R)/2,H-2,isGap?'Worst loss on a 2% jump':'Maximum equity drawdown');
 if(isGap&&xaxis.hi>10)out+=line(x(10),T,x(10),B,'#188368','stroke-dasharray="3 3"');
 const dots=visible.map(i=>({i,X:x(xValue(i)),Y:y(h(i).net)}));
 const labels=[],placed=[];
 for(const p of dots.sort((a,b)=>Number(b.i===pick)-Number(a.i===pick)||Number(b.i===ref)-Number(a.i===ref))){
   const {i,X,Y}=p,c=color(i),width=names[i].length*7.8+5;
   let best;
   for(const level of [0,-1,1,-2,2,-3,3])for(const side of [1,-1]){
     const u=Math.max(L+1,Math.min(R-width,X+(side===1?11:-width-11)));
     const v=Math.max(T+7,Math.min(B-7,Y+level*17));
     const overlap=placed.filter(t=>u<t.x+t.w+3&&t.x<u+width+3&&Math.abs(v-t.y)<17).length;
     const near=dots.filter(t=>t.X>=u-8&&t.X<=u+width+8&&Math.abs(t.Y-v)<14).length;
     const distance=Math.hypot(v-Y,Math.min(Math.abs(u-X),Math.abs(u+width-X)));
     const score=overlap*1000+near*500+distance;
     if(!best||score<best.score)best={x:u,y:v,w:width,score};
   }
   placed.push(best);
   const anchor=Math.max(best.x,Math.min(X,best.x+width));
   if(Math.abs(best.y-Y)>9)out+=line(X,Y,anchor,best.y,c,'opacity=".55"');
   labels.push(text(best.x,best.y+4,names[i],'start','style="fill:'+c+'" class="mark"'));
   p.label=best;
 }
 for(const {i,X,Y} of dots.reverse()){
   const c=color(i);
   if(i===pick||i===ref)out+='<circle cx="'+X+'" cy="'+Y+'" r="9" fill="none" stroke="'+(i===pick?'#193f3e':'#8c651d')+'" stroke-width="2" '+(i===ref?'stroke-dasharray="3 2"':'')+'/>';
   out+='<g fill="'+c+'" stroke="white" stroke-width="1.1"><title>'+names[i]+' · '+money(h(i).net)+' · '+pct(xValue(i))+'</title>';
   out+=(i>=6?'<circle cx="'+X+'" cy="'+Y+'" r="5.7"/>':'<rect x="'+(X-5)+'" y="'+(Y-5)+'" width="10" height="10" '+(i<3?'transform="rotate(45 '+X+' '+Y+')"':'')+'/>')+'</g>';
 }
 svg.innerHTML=out+labels.join('');
 points=dots;
 $('plotHint').textContent='Select a label or point. Higher means more net profit in USD. '+(isGap?'Shading marks jump losses up to 10%.':'Further left means a smaller drawdown.');
}
function refresh(){
 $('pick').value=String(pick);$('ref').value=String(ref);
 each('[data-cost]',b=>b.setAttribute('aria-pressed',b.dataset.cost===cost));
 compare();table();stress();executions();restarts();markets();plot();
}
for(const i of indices())for(const id of ['pick','ref'])$(id).add(new Option(label(i),String(i)));
for(const name of regimes)$('regime').add(new Option(name==='All'?'All markets':name,name));
$('regime').value='All';
$('pick').onchange=()=>change(+$('pick').value);
$('ref').onchange=()=>{const v=+$('ref').value;if(v===pick)pick=ref;ref=v;if(!cap(pick)||!cap(ref))$('zoom').checked=false;refresh()};
$('match').onclick=()=>{ref=pick>=6?pick-3:pick+3;refresh()};
$('zoom').onchange=plot;$('risk').onchange=plot;$('sort').onchange=refresh;
$('jump').onchange=stress;$('design').onchange=markets;$('regime').onchange=markets;
$('range').oninput=windowChart;
$('rolling').onclick=e=>{
 if(!ticks)return;
 const {L,R,W,n}=ticks,b=$('rolling').getBoundingClientRect();
 $('range').value=Math.max(0,Math.min(n-1,Math.round(((e.clientX-b.left)*W/b.width-L)*(n-1)/(R-L))));windowChart();
};
$('plot').onclick=e=>{
 const r=$('plot').getBoundingClientRect(),x=(e.clientX-r.left)*Math.max(335,r.width)/r.width,y=(e.clientY-r.top)*256/r.height;
 const dist=p=>Math.min(Math.hypot(p.X-x,p.Y-y),Math.hypot(Math.max(0,p.label.x-x,x-p.label.x-p.label.w),p.label.y-y));
 const nearest=points.reduce((a,b)=>dist(a)<=dist(b)?a:b);
 if(dist(nearest)<24)change(nearest.i);
};
each('[data-cost]',b=>b.onclick=()=>{cost=b.dataset.cost;refresh()});
each('[data-tab]',b=>b.onclick=()=>{
 each('[data-tab]',t=>{const chosen=t===b;t.setAttribute('aria-pressed',chosen);$(t.dataset.tab).hidden=!chosen});windowChart();
});
window.addEventListener('resize',()=>{plot();windowChart()});
refresh();
</script></body></html>"""


if __name__ == "__main__":
    (DOC/"index.html").write_text(render(),encoding="utf-8")
