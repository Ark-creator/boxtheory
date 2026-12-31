"""Build the offline W6 rule explorer. No broker connection or live settings."""
import csv
import itertools
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-robust-mt5-2026-12-27"
MASKS = ["S06", *(f"B{i:02}" for i in range(1,31)), "W6"]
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


def render(selection, candles, quotes, timings, windows, scenarios):
    picked = [r for r in selection if str(r["selected"]).lower() == "true"]
    if len(picked) != 1 or picked[0]["code"] not in MASKS[1:-1]:
        raise ValueError("Expected one selected challenger")
    for r in selection:
        if r["code"] in MASKS and int(r["mask"]) != MASKS.index(r["code"]):
            raise ValueError("Inconsistent rule mask")
    candidate = picked[0]["code"]
    core = ["S06", "P12", "W6", candidate, "B02", "B18"]
    all_codes = [*MASKS, "P12"]
    regimes = list(dict.fromkeys(r["regime"] for r in scenarios))
    if "All" not in regimes or any("|" in k for k in regimes):
        raise ValueError("Expected an All group and separate market names")
    regimes = ["All"] + [k for k in regimes if k != "All"]
    periods = [f"{p}|{m}" for p in ("older","full","late") for m in (1,2)]
    markets = [f"{t}|{c}|{k}" for t,c,k in itertools.product((21,42), ("base","stress"), regimes)]
    current = "sessions trades net dd_pct"
    totals = "median worst best max_dd profitable touched finished"
    data = dict(
        codes=MASKS, core=core, pick=candidate, regimes=regimes,
        eligible=str(picked[0]["eligible"]).lower()=="true",
        candles=index(candles, "phase", PHASES, all_codes, current+" partials reduced filtered"),
        quotes=index(quotes, "scenario", QUOTES, all_codes, current),
        timing=index(timings, "scenario", TESTS, core,
                     "runs positive negative flat worst median best worst_dd_pct median_trades "
                     "ahead_w6 tied_w6 behind_w6 median_delta_w6"),
        windows=index(windows,"period months", periods, core, totals+" windows"),
        markets=index(scenarios,"sessions cost regime", markets, core, totals+" paths"),
    )
    for key in ("windows", "markets", "timing"):
        for g in data[key].values():
            sizes = {r.get("windows",r.get("paths",r.get("runs"))) for r in g.values()}
            if len(sizes)!=1 or min(sizes)<1:
                raise ValueError(f"Unmatched samples in {key}")
            n = min(sizes)
            for r in g.values():
                if not r["worst"]<=r["median"]<=r["best"]:
                    raise ValueError(f"Bad balance range in {key}")
                if key=="timing":
                    if r["positive"]+r["negative"]+r["flat"] != n:
                        raise ValueError("Unmatched timing totals")
                elif not 0<=r["finished"]<=r["touched"]<=n or not 0<=r["profitable"]<=n:
                    raise ValueError("Unmatched outcomes")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return PAGE.replace("__DATA__", encoded)


def build():
    extra = [t for t in read("quotes/additional-summary") if t["code"]!="W6"]
    page = render(read("selection"),read("candles"),read("quotes/controls"),
                  read("quotes/summary")+extra,read("windows-summary")+read("additional-windows-summary"),
                  read("scenarios-summary")+read("additional-scenarios-summary"))
    (DOC/"index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · W6 rule explorer</title>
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
.fixed{min-width:810px;table-layout:fixed}
.fixed th:first-child{width:10%}
.fixed th:nth-child(2){width:15%}
.fixed th:nth-child(6){width:14%}
.gauge{position:relative;isolation:isolate}
.gauge span{height:60%;display:block;position:absolute;top:20%;left:7px;background:#e0efea;border-left:2px solid #398778;z-index:-1}
.gauge span.loss{background:#f9e5df;border-left-color:#cc7765}
footer{padding:12px 4px;font-size:13px}
@media(max-width:760px){main{padding:14px 10px}section{padding:12px}th,td{padding:6px 7px}table{font-size:13px}.scroll{border-right:1px solid var(--line)}.bar{gap:7px}.tabs button{font-size:13px}.fixed{min-width:760px}}

button{font-size:13px}
.switches{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:9px;margin:13px 0 8px}
.switches label{flex-direction:column;align-items:stretch;gap:5px;cursor:pointer;padding:11px;border:1px solid #c8d7d1;background:#fafbf9;border-radius:10px}
.switches label:has(:checked){background:#eaf4ee;border-color:#a0c7bd}
.switches label:hover{border-color:var(--green)}
.switches b{display:flex;align-items:center;gap:6px;color:var(--ink);font-size:14px}
.switches small{font-size:12px;color:var(--sub);flex:1}
.switches em{font-style:normal;font-weight:600;font-size:12px}
.switches .impact{font-size:12px;color:var(--sub);border-top:1px solid #cadbd4;padding-top:5px}
input{cursor:pointer;accent-color:var(--green);width:17px;height:17px;margin:0;flex-shrink:0}
.active>*{background:#edf6f2;font-weight:600}
.active th{color:var(--green);border-left:3px solid var(--green)}
.pick th{color:var(--accent)}
#current{display:inline-block;font-size:15px;padding:3px 8px;background:#153e3a;color:white;border-radius:6px;vertical-align:2px}
#metrics{margin:8px 0;color:var(--ink)}
.tablebar{margin:13px 0 6px}
#hyp{font-size:13px}
@media(max-width:980px){.switches{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:580px){.switches{grid-template-columns:1fr 1fr}.switches label{padding:8px}.switches b{font-size:13px}.switches small{font-size:11px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Selection rules</a><a href="diagnosis/FINDINGS.md">Trade analysis</a><a href="quotes/QUOTES.md">Quote tests</a></nav></header>
<h1>Which W6 rules helped?</h1>
<p>Exploratory simulations with $1,000 per account, modeled 1:500 leverage and trading costs. No live settings change here.</p>
<section>
<div class="bar"><h2>Explore all 32 combinations &nbsp; <span id="current" aria-live="polite"></span></h2>
<div class="controls"><button id="off">S06 · All off</button><button id="on">W6 · All on</button><button id="winner"></button></div></div>
<p>Each card shows how flipping that switch alone changes candle net profit. It also counts how often enabling the rule helped across all 16 matched pairs. The dollar changes cannot be added.</p>
<div class="switches" id="switches">
<label><b><input type="checkbox" value="1">Extreme moves</b><small>Skip entries after unusually large moves.</small><em></em></label>
<label><b><input type="checkbox" value="2">Pullbacks</b><small>Add trend entries when price recrosses the 25-period EMA.</small><em></em></label>
<label><b><input type="checkbox" value="4">Position size</b><small>Reduce risk as volatility rises.</small><em></em></label>
<label><b><input type="checkbox" value="8">Partial exits</b><small>Take half off at 1.5 times the initial stop distance.</small><em></em></label>
<label><b><input type="checkbox" value="16">Order checks</b><small>Limit spreads, price drift and quote refreshes.</small><em></em></label>
</div>
<div class="bar tablebar">
<h3>Historical replays</h3>
<div class="controls">
<label>Candles <select id="phase"><option value="base">Feb–Dec 2026</option>
<option value="older">2025 sample</option><option value="early">Feb–Jun 2026</option>
<option value="late">July restart</option><option value="stress">Higher costs</option><option value="wide">Wider spread</option></select></label>
<label>December quotes <select id="quote"><option value="main">Main · 150 ms check</option>
<option value="fast">50 ms check</option><option value="slow">300 ms check</option><option value="recheck">Extra check</option>
<option value="stress">Higher costs</option><option value="instant">Instant</option></select></label>
</div></div>
<div class="scroll" tabindex="0" aria-label="Historical strategy replays">
<table><thead><tr><th colspan="2"></th><th class="col" id="candles" colspan="4"></th><th class="col q" id="quotes" colspan="4"></th></tr>
<tr><th>Code</th><th class="label">Strategy</th><th>Trades</th><th>Net</th><th>Net vs W6</th><th>Max DD</th>
<th>Trades</th><th>Net</th><th>Net vs W6</th><th>Max DD</th></tr></thead><tbody id="history"></tbody></table></div>
<p class="note" id="metrics" aria-live="polite"></p>
<p class="note">DD means equity drawdown, including open trades. Each combination replays the full account, so changes can affect later trades. The samples can overlap. Keep their profits separate. <a href="effects.csv">All rule effects</a></p>
</section>
<section>
<div class="bar"><h2>How did the strategies hold up?</h2>
<div class="tabs" role="group" aria-label="Horizon"><button data-month="1">One month</button><button data-month="2">Two months</button></div></div>
<p id="hyp"></p>
<div class="callout" id="goal" aria-live="polite"></div>
<div class="block"><div class="bar">
<h3>Historical starts</h3><label>Period <select id="period">
<option value="full">2026 calendar starts</option><option value="late">From July 2026</option>
<option value="older">2025 eligible sessions</option></select></label></div>
<div id="calendar"></div>
<p class="note" id="sample"></p>
<p class="note">Only five consecutive two-month windows fit without overlap in 2026. <a href="disjoint.csv">See those five starts</a> · <a href="calendar-check.csv">Check higher costs</a></p>
</div>
<div class="block"><div class="bar"><h3>Simulated gold markets</h3><div class="controls">
<label>Market <select id="market"></select></label><label>Costs <select id="cost">
<option value="base">Standard</option><option value="stress">Higher</option></select></label>
</div></div>
<div id="sim"></div>
<p class="note" id="stress"></p>
</div>
<p class="note">Profitable means finishing above $1,000. A hit requires at least $4,000 at a minute close with no open positions. The final column counts accounts that ended at or above $4,000.</p>
</section>
<section>
<div class="bar"><h2>How sensitive were the results to execution?</h2>
<label>Test <select id="timing"><option value="jitter">Variable delays</option>
<option value="extra">Add a refresh check</option><option value="omit">Omit one entry day</option></select></label>
</div>
<p id="detail"></p>
<div class="scroll" tabindex="0" aria-label="Repeated December quote tests"><table>
<thead><tr><th>Code</th><th>Profitable</th><th>Median net</th><th>Worst net</th><th>Best net</th><th>Worst DD</th><th>Ahead of W6</th><th>Median gap vs W6</th></tr></thead>
<tbody id="times"></tbody></table></div>
<p class="note">The same December quotes are reused. The gap is the median net difference on paired runs. Counts describe the selected tests and cannot establish future probabilities.</p>
</section>
<footer><a href="selection.csv">Selection data</a> · <a href="candles.csv">Candle results</a> · <a href="windows-summary.csv">Historical starts</a> · <a href="scenarios-summary.csv">Simulations</a> · <a href="quotes/summary.csv">Execution results</a></footer>
</main>
<script>
'use strict';
const d=__DATA__;
const $=id=>document.getElementById(id);
const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const usd=x=>money.format(x),pct=x=>x.toFixed(2)+'%',red=x=>x<0?'bad':'';
const sign=x=>Math.abs(x)<.005?'$0.00':(x>0?'+':'')+usd(x);
const inputs=Array.from(document.querySelectorAll('#switches input'));
const labels={S06:'Original · All off',W6:'All rules on',P12:'Carry one loss at most',[d.pick]:'Selected challenger',B02:'Pullbacks only',B18:'Pullbacks + order checks'};
const row=(k,selected=false)=>'<tr class="'+(selected?'active':k===d.pick?'pick':'')+'"><th scope="row">'+k+'</th>';
let month=2;
function historyTable(){
 const mask=inputs.reduce((a,e)=>a|(e.checked?Number(e.value):0),0),code=d.codes[mask];
 const a=d.candles[$('phase').value],b=d.quotes[$('quote').value],r=a[code];
 $('current').textContent=code;
 for(const e of inputs){
    const bit=Number(e.value),diff=a[d.codes[mask^bit]].net-r.net;
    const gains=d.codes.filter((k,i)=>!(i&bit)&&a[d.codes[i|bit]].net>a[k].net).length;
    const note=e.closest('label').querySelector('em');
    note.textContent=(e.checked?'Turn off  ':'Turn on  ')+sign(diff);
    note.className=diff<0?'bad':'s';
    e.impact.textContent='Helped in '+gains+' of 16 pairs';
 }
 $('candles').textContent='Candles · '+a.S06.sessions+' sessions';
 $('quotes').textContent='Quotes · '+b.S06.sessions+' sessions';
 const codes=d.core.includes(code)?d.core:[...d.core,code];
 $('history').innerHTML=codes.map(k=>row(k,k===code)+'<td class="label">'+(labels[k]||'Current switches')+'</td>'+
 [a,b].map(g=>{
   const x=g[k];
   return '<td class="sep">'+x.trades+'</td><td class="'+red(x.net)+'">'+sign(x.net)+'</td><td>'+(k==='W6'?'—':sign(x.net-g.W6.net))+'</td><td>'+pct(x.dd_pct)+'</td>';
 }).join('')+'</tr>').join('');
 $('metrics').textContent=code+' on candles · '+r.reduced+' reduced positions · '+r.partials+' partial exits · '+r.filtered+' entries blocked by order checks';
}
function setMask(n){
 for(const e of inputs)e.checked=Boolean(n&Number(e.value));
 historyTable();
}
function gauge(w,n){
 const share=w/n;
 return '<td class="gauge"><span class="'+(share<.5?'loss':'')+'" style="width:calc((100% - 14px) * '+share+')"></span>'+w+' / '+n+'</td>';
}
function results(g,source){
 const title=['Code','Profitable','Median finish','Worst finish','Best finish','Worst DD','Hit $4k','Ended ≥ $4k'];
 const content=d.core.map(k=>{
   const r=g[k];
   return row(k)+gauge(r.profitable,r.paths??r.windows)+[r.median,r.worst,r.best].map(x=>'<td class="'+red(x-1000)+'">'+usd(x)+'</td>').join('')+
     '<td>'+pct(r.max_dd)+'</td><td>'+r.touched+'</td><td>'+r.finished+'</td></tr>';
 }).join('');
 return '<div class="scroll" tabindex="0" aria-label="'+source+'"><table class="fixed"><thead><tr>'+title.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+content+'</tbody></table></div>';
}
function update(){
 document.querySelectorAll('[data-month]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.month)===month));
 const t=month*21,p=$('period').value;
 const calendar=d.windows[p+'|'+month],sim=d.markets[t+'|'+$('cost').value+'|'+$('market').value];
 $('calendar').innerHTML=results(calendar,'Historical starts');
 $('sim').innerHTML=results(sim,'Simulated price paths');
 $('sample').textContent=(p==='older'?t+' eligible sessions per start, so actual calendar duration varies. ':'Each start covers '+(month===1?'one calendar month. ':'two calendar months. '))+'Overlapping starts reuse trades.';
 $('stress').textContent=t+' trading sessions per simulated path. The market mix is a design choice. Each strategy trades the same paths.';
 const any=[...Object.values(calendar),...Object.values(sim)].some(r=>r.touched>0);
 $('goal').innerHTML='<b>'+(any?'At least one account below reached $4,000.':'No account in these two tables reached $4,000.')+'</b> &nbsp; '+
   [calendar,sim].map((g,i)=>['Best historical finish','Best simulated finish'][i]+' '+usd(Math.max(...Object.values(g).map(r=>r.best)))).join(' · ');
}
function timing(){
 const mode=$('timing').value,g=d.timing[mode];
 $('detail').textContent={
   jitter:'Randomized checks take 50–300 ms and transmission takes 100–500 ms.',
   extra:'Variable delays plus a 150 ms recheck on refreshed orders.',
   omit:'Omit one day of entries per run with a 150 ms check and 250 ms transmission.'
 }[mode];
 $('times').innerHTML=d.core.map(k=>{
   const r=g[k];
   return row(k)+gauge(r.positive,r.runs)+[r.median,r.worst,r.best].map(x=>'<td class="'+red(x)+'">'+sign(x)+'</td>').join('')+
    '<td>'+pct(r.worst_dd_pct)+'</td><td>'+(k==='W6'?'—':r.ahead_w6+' / '+r.runs)+'</td><td>'+(k==='W6'?'—':sign(r.median_delta_w6))+'</td></tr>';
 }).join('');
}
for(const name of d.regimes)$('market').add(new Option(name==='All'?'All markets':name,name));
$('winner').textContent=d.pick+' · Challenger';
$('hyp').textContent=d.pick+(d.eligible?' passed':' failed')+' the initial screen on 2025 and February–June 2026 data. B02 and B18 were added after inspecting the full 2026 results. The six strategies below stay fixed. Red bars indicate fewer than half the starts were profitable.';
$('winner').onclick=()=>setMask(d.codes.indexOf(d.pick));
$('on').onclick=()=>setMask(31);
$('off').onclick=()=>setMask(0);
for(const e of inputs){
 e.onchange=historyTable;
 e.impact=document.createElement('span');
 e.impact.className='impact';
 e.closest('label').append(e.impact);
}
for(const id of ['phase','quote'])$(id).onchange=historyTable;
for(const id of ['market','cost','period'])$(id).onchange=update;
$('timing').onchange=timing;
document.querySelectorAll('[data-month]').forEach(b=>b.onclick=()=>{month=Number(b.dataset.month);update()});
setMask(d.codes.indexOf(d.pick));update();timing();
</script></body></html>"""


if __name__ == "__main__":
    build()
