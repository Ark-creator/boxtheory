"""Assemble the offline comparison of switching between M1 exposure rules."""
import json
import math
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_faswitch import DOC, panel, read

MODELS = ("F120", "A120", "J18", "M12", "M48", "D1", "D2", "D3")
PHASES = ("base", "late", "early", "older")
COSTS = ("base", "stress")
ROUTES = ("swing", "adaptive", "trend", "guard")


def summarize_routes(trades, history):
    """The 2× guard can take precedence over the extra breakout's normal sizing."""
    routes = {k:[{name:dict(count=0,net=0.,breakouts=0,breakout_net=0.)
                  for name in ROUTES} for _ in MODELS[3:]] for k in history}
    for trade in trades:
        idx = MODELS.index(trade["code"].removesuffix("-P35"))
        if idx < 3:
            continue
        key = trade["cost"]+"|"+trade["phase"]
        group = routes[key][idx-3][trade["pattern"]]
        group["count"] += 1
        group["net"] += float(trade["usd"])
        if trade["kind"] == "breakout":
            group["breakouts"] += 1
            group["breakout_net"] += float(trade["usd"])
    for key, sample in routes.items():
        for groups, record in zip(sample,history[key][3:],strict=True):
            if (sum(v["count"] for v in groups.values()) != record["trades"] or
                    abs(sum(v["net"] for v in groups.values())-record["net"]) > .001):
                raise ValueError(f"Exposure assignments do not reconcile in {key}")
    return routes


def retest_summary(load, history, quotes):
    """Keep the later entry test apart from the eight original checks."""
    table = {}
    for row in load("retest-summary"):
        key = "|".join(row[k] for k in ("cost","phase","model","rule"))
        if key in table:
            raise ValueError(f"Duplicate retest {key}")
        table[key] = {k:float(row[k]) for k in ("net","dd_pct","entries","entry_net")}
    for cost in COSTS:
        main, variable = ("main","jitter") if cost=="base" else ("stress","jitter_stress")
        for phase in (*PHASES,"quotes","variable"):
            for i in (3,4):
                base = "|".join((cost,phase,MODELS[i],""))
                direct, skip, retest = [table[base+k] for k in ("direct","skip","retest")]
                net = (history[cost+"|"+phase][i]["net"] if phase in PHASES else
                       quotes[main if phase=="quotes" else variable][i]["median"])
                if abs(net-direct["net"]) > .001 or skip["entries"]:
                    raise ValueError(f"Unexpected control in retest {base}")
                if not all(math.isfinite(x) for x in retest.values()):
                    raise ValueError(f"Invalid retest metric {base}")
    # A median of zero entries would not establish that all schedules were inactive.
    outcomes = {"skip":{}, "retest":{}}
    for row in load("retest"):
        if row["phase"] in ("quotes","variable") and row["rule"] in outcomes:
            key = tuple(row[k] for k in ("cost","phase","model","sample"))
            outcomes[row["rule"]][key] = tuple(float(row[k]) for k in ("entries","net","dd_pct","trades"))
    if (not outcomes["skip"] or outcomes["skip"] != outcomes["retest"]
            or any(record[0] for record in outcomes["retest"].values())):
        raise ValueError("Revisit the note about retest entries on quotes")
    return table


def pack(codes, load):
    codes = tuple(codes)
    if codes != tuple(name+"-P35" for name in MODELS):
        raise ValueError("Unexpected switch comparison panel")

    def group(table, keys, fields):
        """Read a matched sample and verify each strategy appears exactly once."""
        output = {}
        for row in load(table):
            key = "|".join(str(float(row[k])) if k=="jump_pct" else row[k] for k in keys)
            values = output.setdefault(key, [None]*len(codes))
            pos = codes.index(row["code"])
            if values[pos] is not None:
                raise ValueError(f"Duplicate {table} record for {key} and {codes[pos]}")
            metrics = {k:float(row[k]) for k in fields.split()}
            if not all(math.isfinite(x) for x in metrics.values()):
                raise ValueError(f"Invalid number in {table} for {key}")
            values[pos] = metrics
        if not output or any(None in bucket for bucket in output.values()):
            raise ValueError(f"Incomplete {table} comparison")
        return output

    history = group("history", ("cost","phase"), "sessions net trades buys sells dd_pct peak_gross")
    quotes = group("quotes/historical-summary", ("scenario",),
                   "runs positive median worst best median_dd_pct worst_dd_pct median_trades no_trades")
    gaps = group("gaps/summary", ("jump_pct",),
                 "max_loss_pct max_loss_usd peak_exposure held_minutes margin_warning nonpositive")
    sims = group("summary", ("design","cost","regime"),
                 "runs positive both inactive median worst best median_dd max_dd max_flat")
    regimes = list(dict.fromkeys(k.split("|",2)[2] for k in sims))
    if "All" not in regimes or len(regimes)<2 or not {"0.5","1.0","2.0"} <= gaps.keys():
        raise ValueError("Missing simulated price or shock summary")
    # Count strict wins on the same simulated path, including ties in the denominator.
    prices = group("results", ("design","cost","regime","draw"), "net dd_pct")
    for records in sims.values():
        for row in records:
            row.update(beats_both=0, ahead=[0]*len(codes), joint=[0]*len(codes),
                       observations=0, gains=0)
    for key, path in prices.items():
        design, cost, regime, _ = key.split("|")
        for label in (regime,"All"):
            records = sims["|".join((design,cost,label))]
            for row, result in zip(records,path,strict=True):
                row["observations"] += 1
                row["gains"] += result["net"] > 0
                row["beats_both"] += result["net"] > max(path[0]["net"],path[1]["net"])
                for j, ref in enumerate(path):
                    better = result["net"] > ref["net"]
                    row["ahead"][j] += better
                    row["joint"][j] += better and result["dd_pct"] < ref["dd_pct"]
    for records in sims.values():
        if any(r["observations"]!=r["runs"] or r["gains"]!=r["positive"] for r in records):
            raise ValueError("Simulation summary disagrees with paired results")
    raw = group("windows", ("cost","start","last"), "net dd_pct first_net second_net")
    windows = {cost:[[] for _ in codes] for cost in COSTS}
    for key, rows in sorted(raw.items()):
        cost, start, last = key.split("|")
        for curve, r in zip(windows[cost], rows, strict=True):
            curve.append([start,last,r["net"],r["dd_pct"],min(r["first_net"],r["second_net"])>0])
    roll = {}
    for cost in COSTS:
        fixed, variable = ("main","jitter") if cost=="base" else ("stress","jitter_stress")
        if any(r["runs"]!=1 for r in quotes[fixed]) or len({r["runs"] for r in quotes[variable]})!=1:
            raise ValueError("Inconsistent timing runs")
        for phase in PHASES:
            sample = history[cost+"|"+phase]
            if len({r["sessions"] for r in sample})!=1 or any(r["trades"]!=r["buys"]+r["sells"] for r in sample):
                raise ValueError("Inconsistent candle replay")
        roll[cost] = []
        for curve in windows[cost]:
            net = [r[2] for r in curve]
            if not net or len({r[0] for r in curve})!=len(curve):
                raise ValueError("Unexpected 42-session window dates")
            roll[cost].append(dict(runs=len(net),positive=sum(x>0 for x in net),both=sum(r[4] for r in curve),
                                   median=median(net),worst=min(net),best=max(net),max_dd=max(r[3] for r in curve)))
        for design in ("short","long"):
            groups = [sims["|".join((design,cost,k))] for k in regimes]
            for values in zip(*groups,strict=True):
                for metric in ("runs","positive","both","inactive"):
                    total = sum(v[metric] for reg,v in zip(regimes,values) if reg!="All")
                    if total != values[regimes.index("All")][metric]:
                        raise ValueError(f"Unreconciled {design} {cost} {metric}")
    return dict(names=MODELS, history=history, quotes=quotes, gaps=gaps, sims=sims, regimes=regimes,
                rolling=windows, roll=roll, routes=summarize_routes(load("trades"),history),
                retest=retest_summary(load,history,quotes))


def render():
    data = pack(panel(),read)
    payload = json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    return PAGE.replace("__DATA__",payload.replace("<",r"\u003c"))


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Switching exposure rules</title>
<style>
*{box-sizing:border-box}
:root{--ink:#153839;--sub:#476164;--line:#dce4e0;--good:#066f5f;--bad:#aa412a;--adaptive:#00796b;--fixed:#7853ae;--control:#9b631c}
body{margin:0;font:15px/1.45 "Segoe UI",system-ui,sans-serif;color:var(--ink);background:#f4f5f0;font-variant-numeric:tabular-nums}
main{max-width:1290px;margin:auto;padding:18px 28px 38px}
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
.split{display:grid;grid-template-columns:1.12fr 1fr;gap:14px;margin-bottom:14px}
.adaptive,.pos{color:var(--adaptive)}.fixed{color:var(--fixed)}.control{color:var(--control)}.neg{color:var(--bad)}
svg{display:block;width:100%;touch-action:pan-y}svg text{font:12px "Segoe UI",system-ui,sans-serif;fill:#456164}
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
tbody tr[data-row]{cursor:pointer}tbody tr:hover>*{background:#f4f7f4}
tbody tr.selected>*{background:#e3f3ec}tbody tr.compared>*{background:#f6f1e5}
tbody tr.selected th{box-shadow:inset 3px 0 #007468}tbody tr.compared th{box-shadow:inset 3px 0 #be8a34}
tbody button{border:0;padding:2px 4px;background:transparent;font-weight:660}
td.warn{background:#fef1e6;color:#943d20;font-weight:620}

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
summary{cursor:pointer;color:#09645e;margin-top:9px;font-size:14px;font-weight:600}
#comparison{margin:10px 0;display:grid;gap:6px}
#comparison button{display:grid;text-align:left;grid-template-columns:1.1fr 1fr 1fr 1fr;align-items:center;gap:8px;font-size:14px}
#comparison button[aria-pressed=true]{background:#e3f3ec;border-color:#afcfc5}
#comparison small{font-weight:450;display:block;color:var(--sub);font-size:12px}
#comparison b{white-space:nowrap}
#comparison b:not(:first-child){text-align:right}
#checks table{width:auto}#checks th:first-child{font-weight:500;white-space:normal;min-width:155px}
.band{display:inline-grid;align-items:center;grid-template-columns:90px 80px;gap:12px}
.track{display:block;height:12px;position:relative;background:#f1f5f3;border-radius:4px}
.track:before{position:absolute;left:50%;top:0;bottom:0;border-left:1px solid #77928f;content:""}
.track i{position:absolute;top:1px;height:10px;background:currentColor;border-radius:2px}
#criteria{font-weight:600}
#diagnostics .real{max-width:100%}
#mainRows td:nth-child(2){text-align:left;color:var(--sub)}
#quoteAlert{margin-top:5px}
@media(max-width:460px){#comparison button{gap:4px;font-size:12px;padding:6px 4px}#comparison small{font-size:11px}#comparison b{white-space:normal}#summary b{font-size:19px}#summary{gap:6px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</b>
<nav><a href="REPORT.md">Full report</a><a href="PLAN.md">Test plan</a><a href="quotes/QUOTES.md">Quote tests</a><a href="gaps/GAPS.md">Gap risk</a></nav></header>
<h1>Did switching between F120 and A120 help?</h1>
<p>Archived MT5 replays · $1,000 starting balance · 1:500 modeled leverage · 3.5% maximum planned trade risk · 4% combined and daily budgets</p>
<div class="toolbar">
<label>Strategy <select id="pick"></select></label><label>Compare with <select id="ref"></select></label>
<label>Candle history <select id="phase"><option value="base">Feb–Dec 2026</option><option value="late">July 2026 restart</option><option value="early">Feb–Jun 2026</option><option value="older">2025 sample</option></select></label>
<div class="group" role="group" aria-label="Trading costs"><button data-cost="base" aria-pressed="true">Standard costs</button><button data-cost="stress" aria-pressed="false">Higher costs</button></div>
</div>
<div class="split">
<section>
<h2 id="decision"></h2>
<p class="fine">Each row shows the change from the benchmark to the selected strategy. Windows ahead counts higher net on matching July-onward restarts. Select a benchmark for details.</p>
<div id="comparison"></div>
<p class="fine">M12 uses F120 sizing on qualifying swings and A120 sizing otherwise, subject to a protective 2× cap when risk rises. M48 caps the same rules at 4.8× gross exposure. Both add confirmed breakouts and adjust trailing stops by entry type.</p>
<details><summary>When does the switch happen?</summary>
<p class="fine">F120 sizing requires at least ten changes of direction in 30 minutes, net movement no greater than 20% of total absolute movement, average true range at least three times trading cost and a final candle pointing with the trade. Added breakouts use A120 sizing. Separate rules reject extreme conditions or cap exposure at 2× when risk rises. Limits apply at order time and leave existing positions open.</p></details>
</section>
<aside aria-live="polite">
<h2><span id="model"></span> <span class="muted" id="against"></span></h2>
<p id="verdict"></p>
<div id="summary"></div>
<p id="context"></p><p id="trades"></p>
</aside>
</div>
<section>
<div class="line"><h2 id="sample"></h2><label>Sort by <select id="sort"><option value="group">Strategy type</option><option value="net">Highest net</option><option value="dd">Lowest drawdown</option><option value="gap">Lowest 2% jump loss</option><option value="quote">Highest quote net</option></select></label></div>
<div class="wrap" tabindex="0"><table><thead id="mainHead"></thead><tbody id="mainRows"></tbody></table></div>
<p id="quoteAlert" class="real"></p>
<p class="fine">Select any row to make it the active strategy. DD is the maximum equity drawdown. A change in DD is in percentage points. The history selector changes the candle replay only. Recorded quotes always cover 15 December 2026 sessions. Jumps use historical holdings at standard costs.</p>
<p class="fine" id="costInfo"></p>
<p id="assignment" class="real"></p>
<details><summary>Which sizing rules did the orders actually use?</summary>
<p class="fine">The protective 2× cap takes priority when triggered. Extra breakouts can therefore use either the protective cap or A120 sizing. Their results are included in total net. These are observed trade contributions. Changing a rule can also affect later trades.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Sizing rule</th><th>Orders</th><th>Share</th><th>Net</th><th>Extra breakouts</th><th>Extra breakout net</th></tr></thead><tbody id="routeRows"></tbody></table></div>
</details>
<details id="diagnostics"><summary>Which M12 decisions made a difference?</summary><p class="fine">Each comparison removes one element of M12 and restarts the account. Changes include any later effect on trades and account size. These results cannot be added together.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Comparison</th><th>Effect of including</th><th>Candle net change</th><th>DD change</th><th>Quote net change</th><th>Median 42-session net change</th></tr></thead><tbody id="removeRows"></tbody></table></div></details>
<details id="checks"><summary id="criteria"></summary><p class="fine">These tests always include both cost levels, both simulation designs and all relevant samples. The checks are research criteria. They cannot establish profitability on future prices.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Criterion</th><th>M12</th><th>M48</th></tr></thead><tbody id="checkRows"></tbody></table></div></details>
<details id="followup"><summary>Separate follow-up · Wait for a breakout retest or skip the extra entries?</summary>
<p class="fine">After seeing the main results, a separate replay waited up to ten minutes for the first return to the breakout level and a confirming close. These results do not affect the eight checks above.</p>
<p class="fine" id="retestPeriod"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Entry rule</th><th>Candle net</th><th>Net vs skip</th><th>DD</th><th>Extra trades</th><th>Extra trades net</th><th>Quote net</th><th>Delay median</th></tr></thead><tbody id="retestRows"></tbody></table></div>
<p class="fine">The net change includes later effects on account size and trade selection. No retest entries filled on recorded quotes under any tested delay. Skipping and waiting produced the same quote results.</p>
</details>
</section>
<nav class="tabs" aria-label="Detailed results">
<button data-tab="markets" aria-pressed="true">Simulated markets</button><button data-tab="starts" aria-pressed="false">42-session restarts</button><button data-tab="timings" aria-pressed="false">Recorded quotes</button><button data-tab="jumps" aria-pressed="false">Adverse jumps</button>
</nav>
<section id="markets"><div class="line"><h2>Simulated prices over 42 sessions</h2><div class="line">
<select id="design" aria-label="Simulated price design"><option value="short">5-session blocks</option><option value="long">21-session blocks</option></select><select id="regime" aria-label="Price condition"></select></div></div>
<p class="fine" id="simNote"></p><p class="real" id="matching"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Beat F120 and A120</th><th>Median net</th><th>Lowest net</th><th>Median DD</th><th>Worst DD</th><th>Peak flat balance</th><th>No trades</th></tr></thead><tbody id="simRows"></tbody></table></div>
<p id="target" class="fine"></p>
</section>
<section id="jumps" hidden><div class="line"><h2>Loss if gold jumped through a stop</h2>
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
<p id="paired" class="real"></p><div id="timeline">
<svg id="rolling" role="img" aria-label="Rolling 42-session net profit by start date"></svg>
<input type="range" min="0" value="0" id="range" aria-label="Rolling start date">
<div class="edges"><span id="first"></span><span>Choose a starting date</span><span id="last"></span></div>
<p id="windowCaption" aria-live="polite"></p></div>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Median net</th><th>Worst net</th><th>Best net</th><th>Worst DD</th><th>Beat F120 and A120</th></tr></thead><tbody id="windowRows"></tbody></table></div>
</section>
<footer>Offline research only. Previous results informed the design. Simulated paths reuse the same historical archives, and overlapping samples cannot establish future odds. No live performance has been verified. No orders were placed.</footer>
</main><script>
'use strict';
const data=__DATA__;
const {names,history:hist,quotes,gaps,roll,rolling,sims,regimes}=data;
const $=id=>document.getElementById(id),each=(sel,f)=>document.querySelectorAll(sel).forEach(f);
const category=i=>i<3?'control':i<5?'adaptive':'fixed';
const types=['Fixed 12×','Adaptive 12×','Fixed 4×','Switch 12×','Switch 4.8×','No added entries','A120 swing sizing','J18 trailing only'];
const label=i=>names[i]+' · '+types[i];
const phaseName={base:'February–December 2026',older:'2025 sample',early:'February–June 2026',late:'July 2026 restart'};
const tone=(v,low=false)=>!v?'':(v>0)!==low?'pos':'neg';
const fmt=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const money=v=>(v>0?'+':'')+fmt.format(v),dollar=v=>fmt.format(v);
const pct=v=>v.toFixed(2)+'%',pp=v=>(v>0?'+':'')+v.toFixed(2)+' pp';
const td=(x,style='')=>'<td class="'+style+'">'+x+'</td>';
const cash=v=>td(money(v),v<0?'neg':v>0?'pos':'');
const ratio=(a,b)=>a+' / '+b;
const range=(n)=>Array.from({length:n},(_,i)=>i);
let cost='base',pick=3,ref=0,ticks=null;
const h=(i,phase=$('phase').value)=>hist[cost+'|'+phase][i];
const q=(i,variable=false)=>quotes[cost==='base'?(variable?'jitter':'main'):(variable?'jitter_stress':'stress')][i];
const w=i=>roll[cost][i],gap=(i,key='2.0')=>gaps[key][i],loss=i=>gap(i).max_loss_pct;
const indices=()=>range(names.length);
function ordering(){
 const by=$('sort').value;
 const score={net:i=>-h(i).net,dd:i=>h(i).dd_pct,gap:loss,quote:i=>-q(i).median};
 return by==='group'?[3,4,0,1,2,5,6,7]:indices().sort((a,b)=>score[by](a)-score[by](b));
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
 $('trades').textContent=names[pick]+' filled '+a.trades+' orders ('+a.buys+' buys and '+a.sells+' sells). Its largest gross exposure at submission was '+a.peak_gross.toFixed(2)+'×.';
 $('decision').textContent=names[pick]+' vs the three benchmarks';
 $('comparison').innerHTML=[0,1,2].map(i=>{
   const r=h(i),n=a.net-r.net,d=a.dd_pct-r.dd_pct;
   const wins=rolling[cost][pick].filter((t,j)=>t[2]>rolling[cost][i][j][2]).length;
   const cell=(v,l,c='')=>'<b class="'+c+'">'+v+'<small>'+l+'</small></b>';
   return '<button aria-pressed="'+(i===ref)+'" '+(i===pick?'disabled':'')+'>'+
     cell(names[i],types[i])+cell(i===pick?'—':money(n),'Net change',tone(n))+
     cell(i===pick?'—':pp(d),'DD change',tone(d,true))+cell(i===pick?'—':ratio(wins,w(i).runs),'Windows ahead')+'</button>';
 }).join('');
 $('comparison').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
   if(i!==pick){ref=i;refresh();$('comparison').querySelector('[aria-pressed=true]').focus({preventScroll:true})}
 });
}
function table(){
 $('sample').textContent=phaseName[$('phase').value]+' · '+h(0).sessions+' sessions';
 $('mainHead').innerHTML='<tr><th>Strategy</th><th>Rule</th><th>Trades</th><th>Net</th><th>Net vs '+names[ref]+'</th><th>DD</th><th>Median 42 sessions</th><th>Quote net</th><th>Delay median</th><th>2% jump loss</th></tr>';
 const span=Math.max(.01,...indices().map(i=>Math.abs(h(i).net-h(ref).net)));
 const bar=i=>{
   const v=h(i).net-h(ref).net;
   if(i===ref)return td('Reference');
   return td('<span class="band"><span class="track"><i style="'+(v>0?'left':'right')+':50%;width:'+Math.abs(50*v/span)+'%"></i></span>'+money(v)+'</span>',tone(v));
 };
 rows('mainRows',i=>td(types[i])+td(h(i).trades)+cash(h(i).net)+bar(i)+td(pct(h(i).dd_pct))+
    cash(w(i).median)+cash(q(i).median)+cash(q(i,true).median)+td(pct(loss(i)),loss(i)>10?'warn':''));
 $('quoteAlert').textContent='On recorded December quotes at main timing, M12 finished at '+money(q(3).median)+' net and M48 at '+money(q(4).median)+'. With variable delays, M12 was profitable on '+ratio(q(3,true).positive,q(3,true).runs)+' schedules and M48 on '+ratio(q(4,true).positive,q(4,true).runs)+'.';
 $('costInfo').textContent=(cost==='base'?'Candle spread $0.22, slippage $0.10 per fill and round-trip fee $0.07.':'Candle spread $0.32, slippage $0.20 per fill and round-trip fee $0.14.')+' Amounts are per ounce. Quote replays preserve the recorded spread.';
 $('removeRows').innerHTML=[5,6,7].map(i=>{
   const v=h(3).dd_pct-h(i).dd_pct;
   return '<tr><th>M12 vs '+names[i]+'</th>'+td(['Extra breakout entries','F120 swing sizing','Entry-specific trailing'][i-5])+
     cash(h(3).net-h(i).net)+td(pp(v),tone(v,true))+cash(q(3).median-q(i).median)+cash(w(3).median-w(i).median)+'</tr>';
 }).join('');
}
function routes(){
 const results=data.routes[cost+'|'+$('phase').value];
 const share=(n,total)=>total?(100*n/total).toFixed(1)+'%':'—';
 const labels={swing:'F120 swing',adaptive:'A120 original signal',trend:'A120 extra breakout',guard:'Protective 2× cap'};
 $('assignment').textContent=[3,4].map(i=>{
   const r=results[i-3],n=h(i).trades;
   return names[i]+' used F120 sizing on '+r.swing.count+' of '+n+' orders ('+share(r.swing.count,n)+'). The 2× guard applied to '+r.guard.count+' ('+share(r.guard.count,n)+').';
 }).join(' ');
 $('routeRows').innerHTML=[3,4].map(i=>Object.keys(labels).map(k=>{
   const r=results[i-3][k];
   return '<tr><th>'+names[i]+'</th>'+td(labels[k])+td(r.count)+td(share(r.count,h(i).trades))+
      (r.count?cash(r.net):td('—'))+td(r.breakouts)+(r.breakouts?cash(r.breakout_net):td('—'))+'</tr>';
 }).join('')).join('');
}
function retests(){
 const phase=$('phase').value;
 $('retestPeriod').textContent='Candle results cover '+phaseName[phase]+' at '+(cost==='base'?'standard':'higher')+' costs. Quote results cover December only.';
 $('retestRows').innerHTML=['M12','M48'].map(model=>{
   const v=(period,rule)=>data.retest[[cost,period,model,rule].join('|')];
   const skip=v(phase,'skip');
   return [['direct','Immediate'],['skip','Skip'],['retest','Wait for retest']].map(([rule,label])=>{
     const r=v(phase,rule);
     return '<tr><th>'+model+'</th>'+td(label)+cash(r.net)+(rule==='skip'?td('—'):cash(r.net-skip.net))+
       td(pct(r.dd_pct))+td(r.entries)+(r.entries?cash(r.entry_net):td('—'))+
       cash(v('quotes',rule).net)+cash(v('variable',rule).net)+'</tr>';
   }).join('');
 }).join('');
}
function checks(){
 const both=fn=>['base','stress'].every(fn),view=(i,s)=>hist[s+'|base'][i];
 const criteria=[
  ['Full-history net above J18',i=>both(s=>view(i,s).net>view(2,s).net)],
  ['Full-history drawdown at most 10%',i=>both(s=>view(i,s).dd_pct<=10)],
  ['Profitable July restart',i=>both(s=>hist[s+'|late'][i].net>0)],
  ['Positive median 42-session restart',i=>both(s=>roll[s][i].median>0)],
  ['Positive main and median variable quote results',i=>['main','stress','jitter','jitter_stress'].every(k=>quotes[k][i].median>0)],
  ['Worst 2% jump loss at most 10%',i=>loss(i)<=10],
  ['Positive median in every simulated market',i=>Object.entries(sims).every(([k,g])=>k.endsWith('|All')||g[i].median>0)],
  ['Higher net than both F120 and A120 on more than half of each set of paired paths',i=>Object.entries(sims).every(([k,g])=>!k.endsWith('|All')||g[i].beats_both>g[i].runs/2)]
 ];
 const count=i=>criteria.filter(([title,fn])=>fn(i)).length;
 $('criteria').textContent='Research checks passed · M12 '+ratio(count(3),criteria.length)+' · M48 '+ratio(count(4),criteria.length);
 $('checkRows').innerHTML=criteria.map(([label,test])=>'<tr><th>'+label+'</th>'+[3,4].map(i=>test(i)?td('Pass','pos'):td('Fail','neg')).join('')+'</tr>').join('');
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
   return td(ratio(s.positive,s.runs))+td(ratio(s.both,s.runs))+td(i<2?'—':ratio(s.beats_both,s.runs))+
     cash(s.median)+cash(s.worst)+td(pct(s.median_dd))+td(pct(s.max_dd))+td(dollar(s.max_flat))+td(s.inactive);
 });
 $('simNote').textContent=(design==='short'?'Five-session blocks use the full archive.':'Pairs of 21-session blocks use prices from July onward.')+' Each transformation reuses the same source draws. Both halves positive means net profit in each 21-session half on one account. Beating both requires a higher net than F120 and A120 on the same path. This can include a smaller loss.';
 const a=bucket[pick],b=bucket[ref];
 $('matching').textContent=names[pick]+' finished ahead of '+names[ref]+' on '+a.ahead[ref]+' of '+a.runs+' paired paths, behind on '+b.ahead[pick]+' and tied on '+(a.runs-a.ahead[ref]-b.ahead[pick])+'. It earned more with smaller drawdown on '+a.joint[ref]+'.';
 const result=Math.max(...bucket.map(r=>r.max_flat));
 $('target').textContent='The highest balance with no open positions in this group was '+dollar(result)+'. '+(result>=4000?'At least one path touched the $4,000 goal.':'No path in this group touched the $4,000 goal.');
}
function restarts(){
 rows('windowRows',i=>{
   const v=w(i);
   const n=rolling[cost][i].filter((r,j)=>r[2]>Math.max(rolling[cost][0][j][2],rolling[cost][1][j][2])).length;
   return td(ratio(v.positive,v.runs))+td(ratio(v.both,v.runs))+cash(v.median)+cash(v.worst)+cash(v.best)+td(pct(v.max_dd))+td(i<2?'—':ratio(n,v.runs));
 });
 const a=rolling[cost][pick],b=rolling[cost][ref];
 const behind=a.filter((t,j)=>t[2]<b[j][2]).length;
 const ahead=a.filter((t,j)=>t[2]>b[j][2]).length, both=a.filter((t,j)=>t[2]>b[j][2]&&t[3]<b[j][3]).length;
 $('paired').textContent=names[pick]+' earned more than '+names[ref]+' in '+ahead+' of '+a.length+' matching windows and less in '+behind+'. It had higher net and a smaller drawdown in '+both+'.';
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
function refresh(){
 $('pick').value=String(pick);$('ref').value=String(ref);
 each('[data-cost]',b=>b.setAttribute('aria-pressed',b.dataset.cost===cost));
 compare();table();routes();retests();stress();executions();restarts();markets();
}

for(const i of indices())for(const id of ['pick','ref'])$(id).add(new Option(label(i),String(i)));
for(const name of regimes)$('regime').add(new Option(name==='All'?'All markets':name,name));
$('regime').value='All';
$('pick').onchange=()=>change(+$('pick').value);
$('ref').onchange=()=>{const v=+$('ref').value;if(v===pick)pick=ref;ref=v;refresh()};
$('phase').onchange=refresh;$('sort').onchange=refresh;
$('jump').onchange=stress;$('design').onchange=markets;$('regime').onchange=markets;
$('range').oninput=windowChart;
$('rolling').onclick=e=>{
 if(!ticks)return;
 const {L,R,W,n}=ticks,b=$('rolling').getBoundingClientRect();
 $('range').value=Math.max(0,Math.min(n-1,Math.round(((e.clientX-b.left)*W/b.width-L)*(n-1)/(R-L))));windowChart();
};
each('[data-cost]',b=>b.onclick=()=>{cost=b.dataset.cost;refresh()});
each('[data-tab]',b=>b.onclick=()=>{
 each('[data-tab]',t=>{const chosen=t===b;t.setAttribute('aria-pressed',chosen);$(t.dataset.tab).hidden=!chosen});windowChart();
});
window.addEventListener('resize',windowChart);
checks();refresh();
</script></body></html>"""


if __name__ == "__main__":
    (DOC/"index.html").write_text(render(),encoding="utf-8")
