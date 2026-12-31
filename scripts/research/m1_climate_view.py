"""Build an offline comparison of gold strategy changes and cost scenarios."""
import csv
import itertools
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-climate-mt5-2026-12-27"
CORE = ("S06", "P12", "V6", "V7", "W6", "W7")
CODES = ("S06", "P12", "V1", "V2", "V3", "V4", "V5", "P12E3", "V6", "V7", "W6", "W7")
NAMES = ("Full loss streak", "Carry one loss at most", "Skip extreme moves",
         "Adapt entries to the market", "Size by volatility", "Take partial profits",
         "Filter wide spreads and jumps", "P12 with tighter quote refresh", "All changes on S06",
         "All changes on P12", "Restore S06 range entries", "Restore P12 range entries")
HORIZONS = (21, 42)
TIMING = ("main", "fast", "slow", "recheck", "stress", "instant")
PHASES = ("base", "wide", "stress", "late", "older")


def read(name):
    with (DOC / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def index(rows, fields, expected, metrics):
    """Check every displayed group has exactly one observation per strategy."""
    groups = {}
    for row in rows:
        key = "|".join(str(row[k]) for k in fields.split())
        code = row["code"]
        group = groups.setdefault(key, {})
        if code in group:
            raise ValueError(f"Duplicate {key} {code}")
        item = {k: float(row[k]) for k in metrics.split()}
        if not all(math.isfinite(x) for x in item.values()):
            raise ValueError(f"Nonfinite {key} {code}")
        group[code] = item
    if groups.keys() != expected.keys():
        raise ValueError(f"Unexpected sections {groups.keys() ^ expected.keys()}")
    for key, group in groups.items():
        if group.keys() != set(expected[key]):
            raise ValueError(f"Unexpected codes in {key}")
    return groups


def render(candles, quotes, windows, scenarios, timings):
    common = "sessions trades net dd_pct"
    horizon = "median worst best max_dd profitable touched finished"
    regimes = list(dict.fromkeys(r["regime"] for r in scenarios))
    if "All" not in regimes or any("|" in k for k in regimes):
        raise ValueError("Expected an All group and separate market names")
    regimes = ["All"] + [k for k in regimes if k != "All"]
    grids = {f"{t}|{c}|{k}": CORE for t,c,k in itertools.product(HORIZONS, ("base", "stress"), regimes)}
    sizes = {f"{t}|{s}": (*CORE, "P12E3") for t in HORIZONS
             for s in (("main",) if t == 21 else ("main", "fast", "slow", "stress"))}
    tape = []
    for row in timings:
        tape.append(dict(row, max_dd=row["worst_dd_pct"], profitable=row["positive"],
                         touched=row["flat_4x"], finished=row["finished_4x"]))
    data = dict(
        codes=CODES, names=dict(zip(CODES, NAMES)), core=CORE, regimes=regimes,
        candles=index(candles, "phase", dict.fromkeys(PHASES, CODES), common),
        quotes=index(quotes, "scenario", dict.fromkeys(TIMING, CODES), common),
        windows=index(windows, "months", {"1": CORE, "2": CORE}, horizon + " windows"),
        scenarios=index(scenarios, "sessions cost regime", grids, horizon + " paths"),
        timings=index(tape, "sessions scenario", sizes, horizon + " paths pre wire extra cost"),
    )
    for source in ("windows", "scenarios", "timings"):
        for key, group in data[source].items():
            totals = {r.get("windows", r.get("paths")) for r in group.values()}
            if len(totals) != 1 or min(totals) < 1:
                raise ValueError(f"Unmatched samples at {source} {key}")
            n = min(totals)
            for r in group.values():
                if not (r["worst"] <= r["median"] <= r["best"] and
                        0 <= r["finished"] <= r["touched"] <= n and 0 <= r["profitable"] <= n):
                    raise ValueError(f"Check totals at {source} {key}")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return PAGE.replace("__DATA__", encoded)


def build():
    follow = read("restored")
    candles = read("candles") + [r for r in follow if r["phase"] in PHASES]
    quotes = read("quotes/controls") + [dict(r,scenario=r["phase"][7:]) for r in follow
                                       if r["phase"].startswith("quotes_")]
    tape = read("quotes/summary")
    for r in read("restored-quote-summary"):
        # The two exploratory strategies used the same quote schedules and timing.
        config = next(t for t in tape if t["scenario"]==r["scenario"] and t["sessions"]==r["sessions"])
        tape.append(dict(r,pre=config["pre"],wire=config["wire"],extra=config["extra"],
                         cost=config["cost"],positive=r["profitable"],worst_dd_pct=r["max_dd"],
                         flat_4x=r["touched"],finished_4x=r["finished"]))
    page = render(candles,quotes,read("windows-summary")+read("restored-calendar"),
                  read("scenarios-summary")+read("restored-scenarios-summary"),tape)
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Strategy changes under stress</title>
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
tr.combo>*{background:#f7f6fc}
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
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b><nav>
<a href="REPORT.md">Study report</a><a href="quotes/QUOTES.md">Quote tests</a><a href="candles.csv">Candle results</a></nav></header>
<h1>Which strategy changes hold up under stress?</h1>
<p>Offline simulations with $1,000 per account, 1:500 modeled leverage and trading costs. All dollar amounts are in USD.</p>
<section><div class="bar">
<h2>Historical results by strategy</h2>
<div class="controls">
<label>Candles <select id="phase">
<option value="base">Standard costs</option><option value="wide">Wider spread</option><option value="stress">Higher costs</option>
<option value="late">July restart</option><option value="older">2025 sample</option></select></label>
<label>Quotes <select id="quote">
<option value="main">Main · 150 ms check</option><option value="fast">50 ms check</option><option value="slow">300 ms check</option>
<option value="recheck">Extra check</option><option value="stress">Higher costs</option><option value="instant">Instant</option>
</select></label></div></div>
<p>V1 through V5 modify S06. V2 includes V1’s filter. V6 and V7 combine the changes. W6 and W7 restore the original range entries after inspection. Net change compares each strategy with its S06 or P12 starting model.</p>
<div class="scroll" tabindex="0" aria-label="Historical results">
<table><thead><tr><th colspan="2"></th><th class="col" id="candles" colspan="4"></th><th class="col q" id="quotes" colspan="4"></th></tr>
<tr><th>Code</th><th class="label">Strategy</th><th>Trades</th><th>Net</th><th>Net change</th><th>Max DD</th>
<th>Trades</th><th>Net</th><th>Net change</th><th>Max DD</th></tr></thead><tbody id="history"></tbody></table></div>
<p class="note">DD means equity drawdown, including open trades. V5 also tightens quote refreshes. The candle and quote samples cover different periods and their profits cannot be added.</p>
</section>
<section>
<div class="bar"><h2>Can the combined strategies reach $4,000?</h2>
<div class="tabs" role="group" aria-label="Horizon"><button data-month="1">One month</button><button data-month="2">Two months</button></div></div>
<p>The bars show how often the ending balance exceeded $1,000. Red bars indicate fewer than half. Each table uses its own sample.</p>
<div class="callout" id="goal" aria-live="polite"></div>
<div class="block">
<div class="bar"><h3>Historical calendar starts</h3><a href="windows-summary.csv">Calendar data</a></div>
<div id="calendar"></div>
<p class="note">Calendar starts overlap. Many windows reuse trades. W6 and W7 were designed after inspecting these data.</p>
<div class="callout" id="check">Only five two-month windows fit back to back. W6 was profitable in 169 of 189 starts at higher costs and 9 of 39 overlapping 42-session starts in 2025. <a href="verification-summary.csv">Check the comparison</a></div>
</div>
<div class="block">
<div class="bar"><h3>Simulated markets from minute candles</h3>
<div class="controls">
<label>Market <select id="market"></select></label>
<label>Costs <select id="cost"><option value="base">Standard</option><option value="stress">Higher</option></select></label>
</div></div>
<div id="sim"></div>
<p class="note" id="sample"></p>
</div>
<div class="block">
<div class="bar"><h3>Simulated markets from recorded quotes</h3>
<label>Execution <select id="timing"><option value="main">Main timing</option><option value="fast">Faster check</option>
<option value="slow">Slower check</option><option value="stress">Higher costs</option></select></label></div>
<div id="tape"></div>
<p class="note" id="speed"></p>
</div>
<p class="note">A hit requires at least $4,000 at the end of a minute with all positions closed. A finish requires at least $4,000 at the end of the test. The worst drawdown can occur on a different path from the lowest finish.</p>
</section>
<footer>These scenarios reuse historical data. Counts describe the selected tests and cannot establish future probabilities. No live trading. &nbsp;
<a href="restored.csv">Exploratory follow-up</a> ·
<a href="scenarios-summary.csv">Synthetic candle data</a> · <a href="quotes/summary.csv">Synthetic quote data</a></footer>
</main><script>
'use strict';
const d=__DATA__;
const $=id=>document.getElementById(id);
const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const usd=x=>money.format(x),pct=x=>x.toFixed(2)+'%',red=x=>x<0?'bad':'';
const sign=x=>Math.abs(x)<.005?'$0.00':(x>0?'+':'')+usd(x);
const start=k=>['P12','P12E3','V7','W7'].includes(k)?'P12':'S06';
const row=k=>'<tr class="'+(k==='V6'||k==='V7'?'combo':'')+'"><th scope="row"><b class="'+(k===start(k)?'base':'full')+'">'+k+'</b></th>';
let month=2;
function historyTable(){
 const a=d.candles[$('phase').value],b=d.quotes[$('quote').value];
 $('candles').textContent='Candles · '+a.S06.sessions+' sessions';
 $('quotes').textContent='Quotes · '+b.S06.sessions+' sessions';
 $('history').innerHTML=d.codes.map(k=>row(k)+'<td class="label">'+d.names[k]+'</td>'+
 [a,b].map(g=>{
   const r=g[k],delta=r.net-g[start(k)].net;
   return '<td class="sep">'+r.trades+'</td><td class="'+red(r.net)+'">'+sign(r.net)+'</td><td>'+(start(k)===k?'—':sign(delta))+'</td><td>'+pct(r.dd_pct)+'</td>';
 }).join('')+'</tr>').join('');
}
function results(g,source){
 const codes=[...d.core];
 if(g.P12E3)codes.push('P12E3');
 const title=['Code','Profitable','Median finish','Worst finish','Best finish','Worst DD','Hit $4k','Ended ≥ $4k'];
 const content=codes.map(k=>{
   const r=g[k],n=r.paths??r.windows,share=r.profitable/n;
   return row(k)+'<td class="gauge"><span class="'+(share<.5?'loss':'')+'" style="width:calc((100% - 14px) * '+share+')"></span>'+r.profitable+' / '+n+'</td>'+
     [r.median,r.worst,r.best].map(x=>'<td class="'+red(x-1000)+'">'+usd(x)+'</td>').join('')+
     '<td>'+pct(r.max_dd)+'</td><td>'+r.touched+'</td><td>'+r.finished+'</td></tr>';
 }).join('');
 return '<div class="scroll" tabindex="0" aria-label="'+source+'"><table class="fixed"><thead><tr>'+title.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+content+'</tbody></table></div>';
}
function update(){
 $('check').hidden=month!==2;
 document.querySelectorAll('[data-month]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.month)===month));
 const t=month*21;
 $('timing').disabled=month===1;
 if(month===1)$('timing').value='main';
 const calendar=d.windows[month],sim=d.scenarios[t+'|'+$('cost').value+'|'+$('market').value],tape=d.timings[t+'|'+$('timing').value];
 for(const [target,group,label] of [['calendar',calendar,'Calendar starts'],['sim',sim,'Synthetic candles'],['tape',tape,'Resampled quotes']]){
   $(target).innerHTML=results(group,label);
 }
 const r=tape.S06;
 $('sample').textContent=t+' sessions approximate '+(month===1?'one month.':'two months.')+' All strategies in this table trade the same generated markets. The selection above applies only to this table.';
 $('speed').textContent=t+' sessions · '+r.pre+' ms price check · '+r.wire+' ms transmission. '+(month===1?'Only the main timing was tested at this horizon. ':'')+'Reusing quote days limits the evidence for new markets.';
 const records=[calendar,sim,tape].flatMap(g=>Object.values(g));
 const any=records.some(r=>r.touched>0);
 $('goal').innerHTML='<b>'+(any?'At least one account below reached $4,000.':'No account below reached $4,000.')+'</b> &nbsp; '+
   [calendar,sim,tape].map((g,i)=>['Best calendar finish','Best candle path','Best quote path'][i]+' '+usd(Math.max(...Object.values(g).map(r=>r.best)))).join(' · ');
}
for(const name of d.regimes)$('market').add(new Option(name==='All'?'All markets':name,name));
for(const id of ['phase','quote'])$(id).onchange=historyTable;
for(const id of ['market','cost','timing'])$(id).onchange=update;
document.querySelectorAll('[data-month]').forEach(b=>b.onclick=()=>{month=Number(b.dataset.month);update()});
historyTable();update();
</script></body></html>"""


if __name__ == "__main__":
    build()
