"""Build a self-contained G15D4 entry comparison from archived replay tables."""
import json
import math
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_entryguard import DOC, panel, read

MODELS = ("G15D4", "GJ4", "E01", "E02", "E03", "E04", "E05")
PHASES = ("base", "late", "early", "older")
COSTS = ("base", "stress")


def paired(rows, reference):
    """Differences within the same run. A tie counts as neither an improvement nor a loss."""
    change = [r["net"]-b["net"] for r,b in zip(rows,reference,strict=True)]
    risk = [r["dd_pct"]-b["dd_pct"] for r,b in zip(rows,reference,strict=True)]
    count = [r["trades"]-b["trades"] for r,b in zip(rows,reference,strict=True)]
    return dict(trade_change=median(count),delta=median(change), risk=median(risk), ahead=sum(v>0 for v in change),
                tied=sum(v==0 for v in change), lower=sum(v<0 for v in risk),
                joint=sum(v>0 and d<0 for v,d in zip(change,risk,strict=True)))


def describe(samples):
    """Each element is the complete seven-account result on a single price or delay sequence."""
    by_model = list(zip(*samples,strict=True))
    report = []
    for rows in by_model:
        net = [r["net"] for r in rows]
        dd = [r["dd_pct"] for r in rows]
        trades = [r["trades"] for r in rows]
        record = dict(runs=len(net),net=median(net),dd=median(dd),trades=median(trades),
                      positive=sum(x>0 for x in net),inactive=trades.count(0),
                      worst=min(net),best=max(net),max_dd=max(dd),**paired(rows,by_model[0]))
        if "first_net" in rows[0]:
            record["both"] = sum(min(r["first_net"],r["second_net"])>0 for r in rows)
        if "peak_flat" in rows[0]:
            record["peak"] = max(r["peak_flat"] for r in rows)
        if "sessions" in rows[0]:
            record["sessions"] = rows[0]["sessions"]
            record["blocked"] = [rows[0][k] for k in ("trend_veto","range_veto","turn_veto")]
        report.append(record)
    # Keep both entry comparisons available, including selective exits without any entry filter.
    return dict(rows=report, gj4=[paired(r,by_model[1]) for r in by_model],
                exits=paired(by_model[6],by_model[5]))


def pack(codes, load):
    ordered = [name+"-P35" for name in MODELS]
    if sorted(codes) != sorted(ordered):
        raise ValueError("Unexpected seven-account G15D4 comparison")

    def group(table, keys, fields):
        output = {}
        for row in load(table):
            key = tuple(str(float(row[k])) if k=="jump_pct" else row[k] for k in keys)
            values = output.setdefault(key, [None]*len(ordered))
            pos = ordered.index(row["code"])
            if values[pos] is not None:
                raise ValueError(f"Duplicate {table} record for {key} and {ordered[pos]}")
            metrics = {k:float(row[k]) for k in fields.split()}
            if not all(math.isfinite(x) for x in metrics.values()):
                raise ValueError(f"Invalid number in {table} for {key}")
            values[pos] = metrics
        if not output or any(None in batch for batch in output.values()):
            raise ValueError(f"Incomplete {table} comparison")
        return output

    history = group("history", ("cost","phase"),
                    "sessions net dd_pct trades peak_flat trend_veto range_veto turn_veto")
    rolling = group("windows", ("cost","start","last"), "net dd_pct trades first_net second_net peak_flat")
    results = group("results", ("design","cost","regime","draw"), "net dd_pct trades first_net second_net peak_flat")
    quotes = group("quotes/historical-summary", ("scenario",),
                   "runs positive median worst best median_dd_pct worst_dd_pct median_trades no_trades")
    schedules = group("quotes/delay", ("scenario","sample"), "net dd_pct trades")
    shocks = group("gaps/summary", ("jump_pct",),
                   "max_loss_pct max_loss_usd peak_exposure held_minutes margin_warning nonpositive")
    gaps = {str(j):shocks[(str(j),)] for j in (.5,1.,2.)}
    regimes = list(dict.fromkeys(k[2] for k in results))
    if not regimes or "All" in regimes:
        raise ValueError("Check price scenario keys")

    # A path profitable at both costs uses the same draw and transformation.
    at_both = {}
    for design in ("short","long"):
        base = [(regime,draw) for k,c,regime,draw in results if k==design and c=="base"]
        if set(base)!={(regime,draw) for k,c,regime,draw in results if k==design and c=="stress"}:
            raise ValueError("Unmatched market at higher costs")
        at_both[design] = [sum(all(results[design,c,regime,draw][i]["net"]>0 for c in COSTS)
                               for regime,draw in base) for i in range(len(ordered))]
    halves = [sum(all(min(results[design,c,regime,draw][i][k] for k in ("first_net","second_net")) > 0
                      for c in COSTS)
                  for design, cost, regime, draw in results if cost=="base") for i in range(len(ordered))]
    targets = {}
    for name in ("Downward pressure", "Quiet range", "Random direction", "Rally then decline", "Decline then rally"):
        paths = [(k,draw) for k,c,r,draw in results if c=="base" and r==name]
        if not paths:
            raise ValueError(f"Missing target market {name}")
        counts = []
        for i in range(len(ordered)):
            pairs = [[results[k,c,name,draw][i] for c in COSTS] for k,draw in paths]
            counts.append(dict(runs=len(pairs),
                wins=sum(all(r["net"]>0 for r in pair) for pair in pairs),
                halves=sum(all(min(r["first_net"],r["second_net"])>0 for r in pair) for pair in pairs),
                base=median(rows[0]["net"] for rows in pairs),
                stress=median(rows[1]["net"] for rows in pairs)))
        targets[name] = counts
    at_both["targets"] = targets
    matched = {}
    for row in load("matched-costs"):
        key = row["design"], row["model"]
        if key in matched:
            raise ValueError("Duplicate cost comparison")
        matched[key] = dict(runs=int(row["runs"]),wins=int(row["both_costs"]),
                            base=float(row["median"]),stress=float(row["high_median"]))
    at_both["all"] = [a+b for a,b in zip(at_both["short"],at_both["long"],strict=True)]
    for design in ("short","long","all"):
        n = sum(c=="base" and (design=="all" or k==design) for k,c,_,_ in results)
        for i, model in enumerate(MODELS):
            reported = matched[design,model]
            if reported["wins"] != at_both[design][i] or reported["runs"] != n:
                raise ValueError("Matched-cost report disagrees with simulated paths")
    at_both["table"] = [{key:matched[key,model] for key in ("short","long","all")} for model in MODELS]
    at_both["halves"] = halves
    samples, curves = {}, {}
    for cost in COSTS:
        for phase in PHASES:
            saved = history[cost,phase]
            if len({r["sessions"] for r in saved})!=1:
                raise ValueError("Inconsistent historical coverage")
            samples[cost+"|"+phase] = describe([saved])
        dates = sorted((a,b) for c,a,b in rolling if c==cost)
        if not dates or len({a for a,b in dates})!=len(dates):
            raise ValueError("Unexpected 42-session start dates")
        windows = [rolling[cost,a,b] for a,b in dates]
        samples[cost+"|windows"] = describe(windows)
        curves[cost] = [[[a,b,r["net"],r["dd_pct"]] for (a,b),r in zip(dates,rows,strict=True)]
                        for rows in zip(*windows,strict=True)]
        main, variable = ("main","jitter") if cost=="base" else ("stress","jitter_stress")
        fixed = quotes[main,]
        if any(r["runs"]!=1 for r in fixed):
            raise ValueError("Expected one main quote tape")
        samples[cost+"|main"] = describe([[dict(net=r["median"],dd_pct=r["median_dd_pct"],
                                                     trades=r["median_trades"]) for r in fixed]])
        changes = describe([r for (label,_),r in schedules.items() if label==variable])
        for actual, ref in zip(changes["rows"],quotes[variable,],strict=True):
            for a,b in (("runs","runs"),("positive","positive"),("net","median"),
                        ("dd","median_dd_pct"),("trades","median_trades"),("inactive","no_trades")):
                if abs(actual[a]-ref[b])>1.e-5:
                    raise ValueError(f"Quote schedule mismatch for {variable}: {b}")
        samples[cost+"|delays"] = changes
        for design in ("short","long"):
            counts = []
            for name in ("All",*regimes):
                matched = [r for (k,c,regime,_),r in results.items()
                           if k==design and c==cost and name in ("All",regime)]
                counts.append(len(matched))
                samples["|".join((cost,design,name))] = describe(matched)
            if len(set(counts[1:]))!=1 or counts[0]!=sum(counts[1:]):
                raise ValueError("Inconsistent simulated path coverage")
    fields = ("full_net","drawdown","july","rolling","quotes","jump","every_condition","paired")
    checks = {}
    for row in load("checks"):
        model = row["code"].removesuffix("-P35")
        if model in checks or any(row[f] not in ("True","False") for f in fields):
            raise ValueError("Unexpected entry check row")
        checks[model] = [row[f]=="True" for f in fields]
        if sum(checks[model]) != int(row["hits"]):
            raise ValueError(f"Check count disagrees for {model}")
    if set(checks) != set(MODELS[2:]):
        raise ValueError("Incomplete checks for entry filters")
    return dict(names=MODELS,checks=checks,samples=samples,regimes=regimes,rolling=curves,gaps=gaps,at_both=at_both)


def render():
    payload = json.dumps(pack(panel(),read),ensure_ascii=False,separators=(",",":"),allow_nan=False)
    batches = {(t["batch"],t["model"]):t for t in read("stability") if t["design"]=="all"}
    rows = []
    for name in MODELS:
        trial,prior,both = (batches[k,name] for k in ("new","previous","combined"))
        if int(trial["both_costs"])+int(prior["both_costs"])!=int(both["both_costs"]):
            raise ValueError("Unmatched stability samples")
        rows.append(f'<tr><th>{name}</th>'+''.join(
            f'<td>{int(t["both_costs"])} / {int(t["runs"]):,}</td>' for t in (trial,prior,both))+
            f'<td>{int(both["delta"]):+d}</td><td>{int(both["halves_both_costs"])}</td></tr>')
    return PAGE.replace("__RECHECK__","".join(rows)).replace("__DATA__",payload.replace("<",r"\u003c"))


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Entry filters for G15D4</title>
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
tbody tr[data-i]{cursor:pointer}tbody tr:hover>*{background:#f4f7f4}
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

#matrix{margin:10px -6px}
#matrix button{display:grid;grid-template-columns:138px 1fr 88px;align-items:center;gap:8px;font-size:14px;text-align:left;line-height:1.2;border-color:transparent;width:100%;padding:6px 8px}
#matrix button[aria-pressed=true]{background:#e3f3ec;border-color:#b5d9d1}
#matrix button:hover{background:#f0f5ee}
#matrix small{display:block;color:var(--sub);font-size:12px;margin-top:1px}
#matrix strong{text-align:right}
#matrix .track{height:21px}
#matrix .track i{top:4px;height:13px}
#conditions{margin-top:5px}
#evidence td:nth-child(2),#changes td:nth-child(2){text-align:left;color:var(--sub)}
#checks table{width:auto}#checks th:first-child{font-weight:500;white-space:normal;min-width:155px}
.band{display:inline-grid;align-items:center;grid-template-columns:74px 82px;gap:8px}
.track{display:block;height:12px;position:relative;background:#f1f5f3;border-radius:4px}
.track:before{position:absolute;left:50%;top:0;bottom:0;border-left:1px solid #77928f;content:""}
.track i{position:absolute;top:1px;height:10px;background:currentColor;border-radius:2px}
#scenario select{max-width:220px}
#windowKey{font-weight:600;color:var(--sub)}
#paired tr{cursor:pointer}#paired th button{font-weight:500}#paired th button[aria-pressed=true]{font-weight:700;color:var(--good)}
#controls{gap:10px 14px}
#finding{font-size:15px;line-height:1.5;color:var(--ink);margin:8px 0}
@media(max-width:500px){#matrix button{grid-template-columns:106px minmax(36px,1fr) 70px;font-size:12px;gap:6px;padding:5px 6px}#matrix small{font-size:11px}#summary b{font-size:18px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</b>
<nav><a href="REPORT.md">Full report</a><a href="PLAN.md">Test plan</a><a href="quotes/QUOTES.md">Quote tests</a><a href="gaps/GAPS.md">Gap risk</a></nav></header>
<h1>Did stricter gold entries help G15D4?</h1>
<p id="finding"></p>
<p>Archived MT5 replay · $1,000 starting balance · 1:500 modeled leverage · 3.5% maximum planned trade risk · 4% combined and daily budgets</p>
<div class="toolbar" id="controls">
<label>Strategy <select id="pick"></select></label>
<label>Compare with <select id="ref"><option value="0">G15D4</option><option value="1">GJ4</option></select></label>
<label>Sample <select id="sample"></select></label>
<label id="scenario" hidden>Market <select id="regime"></select></label>
<div class="group" role="group" aria-label="Trading costs"><button data-cost="base" aria-pressed="true">Standard costs</button><button data-cost="stress" aria-pressed="false">Higher costs</button></div>
</div>
<div class="split">
<section>
<div class="line"><h2 id="chartTitle"></h2><select id="metric" aria-label="Displayed change"><option value="delta">Net profit</option><option value="risk">Drawdown</option><option value="trades">Trade count</option></select></div>
<p id="scope" class="fine"></p><div id="matrix"></div>
<p id="conditions" class="fine">Each strategy has the same 4× gross limit and G15D4 size reductions. GJ4 and E05 use J18 exits, keeping the original stop on directional moves except during shocks.</p>
<details><summary>What did the filters check?</summary><p class="fine">E01 blocks a trade against a strong hour-long move confirmed by the 15- and 30-minute candles. E02 avoids buying in the upper half or selling in the lower half of a sideways range, while allowing a breakout. E03 requires a recent reversal to match the trade and close past the prior candle’s extreme. Only completed candles count. E04 and E05 combine all three filters.</p></details>
</section>
<aside aria-live="polite">
<h2><span id="model"></span> <span class="muted" id="against"></span></h2>
<p id="verdict"></p>
<div id="summary"></div>
<p id="context"></p><p id="trades"></p>
</aside>
</div>
<section>
<div class="line"><h2 id="tableTitle"></h2>
<label>Sort by <select id="sort"><option value="group">Strategy type</option><option value="net">Highest net</option><option value="dd">Lowest drawdown</option><option value="delta">Largest net change</option></select></label></div>
<div class="wrap" tabindex="0"><table><thead id="mainHead"></thead><tbody id="evidence"></tbody></table></div>
<p class="fine" id="guide"></p>
<p class="real" id="quotes"></p>
<details open><summary>What changed when the three entry filters were combined?</summary>
<p id="effects" class="fine"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>From → to</th><th>Change</th><th>Net change</th><th>DD change</th><th>Higher net</th><th>Smaller DD</th><th>Both better</th></tr></thead><tbody id="changes"></tbody></table></div>
<p class="fine">These comparisons keep one element fixed at a time. In repeated runs each change is the median of paired differences. A different entry can affect subsequent trading opportunities.</p></details>
<details id="checks"><summary id="criteria"></summary><div class="wrap" tabindex="0"><table><thead><tr><th>Research criterion</th><th>E01</th><th>E02</th><th>E03</th><th>E04</th><th>E05</th></tr></thead><tbody id="checkRows"></tbody></table></div>
<p class="fine">All checks use G15D4 as the original reference. They use both cost levels, all market conditions and both block lengths. They are independent of your current filters.</p></details>
</section>
<section>
<div class="line"><h2 id="pairsTitle"></h2><div class="line"><span class="fine" id="costLabel"></span>
<button id="direct" class="fine">Compare E05 with GJ4</button></div></div>
<p class="fine">Select a sample to update the comparison above. For repeated runs, changes are the medians of differences on matching dates, delay schedules or price paths.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Sample</th><th>Profitable</th><th>Both halves</th><th>Net change</th><th>DD change</th><th>Higher net</th><th>Tied net</th><th>Both better</th><th>Worst net</th><th>Worst DD</th></tr></thead><tbody id="paired"></tbody></table></div>
<p class="fine" id="sampleNote"></p>
<p class="fine" id="costNote"></p>
<p class="fine" id="marketNote"></p>
</section>
<section>
<div class="line"><h2>Primary test · Paths profitable at both costs</h2><a class="fine" href="matched-costs.csv">Paired results</a></div>
<p class="fine">A path counts only if the strategy earned a profit at both cost levels on the same prices. Short and long blocks each form 42-session paths. The stricter column requires both 21-session halves to gain under both cost levels. The counts include all market conditions, regardless of the selected filters.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Short · 5 sessions</th><th>Long · 21 sessions</th><th>Total</th><th>Both halves at both costs</th><th>Standard median net</th><th>Higher-cost median net</th></tr></thead><tbody id="matched"></tbody></table></div>
<p class="fine">These scenarios reuse historical price movements and are related. Their counts cannot estimate the probability of future profits.</p>
<details open><summary id="targetTitle"></summary><p class="fine">Each row combines short and long blocks for one market. The first three are the main tests. The last two test changes of direction. Both halves requires gains in each half at both cost levels.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Condition</th><th id="activeBoth"></th><th id="controlBoth"></th><th>Both halves</th><th>Standard median net</th><th>Higher-cost median net</th></tr></thead><tbody id="targets"></tbody></table></div>
<p class="fine">Median results and profitable halves are for the selected strategy.</p></details>
</section>
<section>
<div class="line"><h2>Did the results hold on the previous 576 paths?</h2><a class="fine" href="stability.csv">Comparison by sample</a></div>
<p class="fine">We repeated all seven strategies on the previous study’s prices. Each count requires a profit at both costs. The last two columns use all 1,152 paths. This additional check leaves the eight original scores unchanged.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Primary</th><th>Previous</th><th>Combined</th><th>Difference vs G15D4</th><th>Both halves at both costs</th></tr></thead><tbody>__RECHECK__</tbody></table></div>
</section>
<section>
<div class="line"><h2>42-session restarts</h2><span id="windowKey"></span></div>
<p class="fine">Each simulated account starts at $1,000. Adjacent windows share 41 sessions. Select a date to compare the ending net and equity drawdown.</p>
<svg id="rolling" role="img" aria-label="Net in rolling 42-session windows by start date"></svg>
<input type="range" min="0" value="0" id="range" aria-label="Rolling start date">
<div class="edges"><span id="first"></span><span>Starting date</span><span id="last"></span></div>
<p id="windowCaption" aria-live="polite"></p>
</section>
<section>
<div class="line"><h2>What if gold jumped through a stop?</h2><label>Adverse movement <select id="jump"><option value="0.5">0.5%</option><option value="1.0">1%</option><option value="2.0" selected>2%</option></select></label></div>
<p class="fine">Each exposed minute is a separate hypothetical shock to standard-cost historical holdings. The same trade can appear many times. Dollar loss and percentage loss can peak at different times.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Peak held</th><th>Worst loss</th><th id="gapTitle"></th><th>Dollar loss</th><th>Minutes held</th><th>Margin warnings</th><th>Equity ≤ $0</th></tr></thead><tbody id="gapRows"></tbody></table></div>
<p class="fine">Margin warnings count stressed minutes at or below 20% of held margin. A loss over 100% signals possible exhaustion of equity. These tests do not estimate the frequency of jumps.</p>
</section>
<footer>Offline research only. The samples overlap and reuse archived prices. Their results cannot establish future odds or prove live profitability. No orders were placed.</footer>
</main><script>
'use strict';
const {names,samples,regimes,rolling,gaps,at_both,checks:passed}=__DATA__;
const $=id=>document.getElementById(id),each=(sel,f)=>document.querySelectorAll(sel).forEach(f);
const fmt=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const precise=v=>v!==0&&Math.abs(v)<.005?v.toPrecision(2):v.toFixed(2);
const dollar=v=>fmt.format(Number(v.toFixed(8))),money=v=>(v>0?'+':'')+dollar(v),pct=v=>v.toFixed(2)+'%',pp=v=>(v>0?'+':'')+precise(v)+' pp';
const td=(x,c='')=>'<td class="'+c+'">'+x+'</td>',tone=(x,low=false)=>!x?'':(x>0)!==low?'pos':'neg';
const cash=v=>td(money(v),tone(v)),ratio=(a,b)=>a+' / '+b,range=n=>Array.from({length:n},(_,i)=>i);
const labels={base:'February–December 2026',late:'July 2026 restart',early:'February–June 2026',older:'2025 sample',
  windows:'42-session restarts',main:'Recorded quotes',delays:'Variable delays',short:'5-session blocks',long:'21-session blocks'};
const types=['Original','J18 exits','Trend veto','Range filter','Reversal filter','All three filters','All three + J18 exits'];
const sim=t=>t==='short'||t==='long';
let cost='base',pick=4,ref=0,ticks=null;
const raw=(t=$('sample').value,c=cost,r=$('regime').value)=>samples[c+'|'+t+(sim(t)?'|'+r:'')];
const get=(...args)=>{
 const source=raw(...args);
 if(!ref)return source;
 return {...source,rows:source.rows.map((r,i)=>({...r,...source.gj4[i]}))};
};
const gap=(i,key='2.0')=>gaps[key][i].max_loss_pct;
function order(){
 const list=range(names.length),by=$('sort').value,r=get().rows;
 if(by!=='group')list.sort((i,j)=>(by==='dd'?1:-1)*(r[i][by]-r[j][by]));
 return list;
}
function rows(id,cells){
 $(id).innerHTML=order().map(i=>'<tr data-i="'+i+'" class="'+(i===pick?'selected':i===ref?'compared':'')+'"><th><button aria-pressed="'+(pick===i)+'" class="'+(i<2?'control':i<5?'adaptive':'fixed')+'">'+names[i]+'</button></th>'+cells(i)+'</tr>').join('');
 $(id).querySelectorAll('tr').forEach(tr=>tr.onclick=()=>{
   pick=+tr.dataset.i;refresh();$(id).querySelector('.selected button').focus({preventScroll:true});
 });
}
function matrix(){
 const r=get().rows,a=r[pick],many=a.runs>1;
 const metric=$('metric').value,measure=metric==='delta'?money:metric==='risk'?pp:n=>(n>0?'+':'')+n;
 const ids=[2,3,4,5,6],value=i=>metric==='trades'?r[i].trade_change:r[i][metric];
 const maximum=Math.max(.01,...ids.map(i=>Math.abs(value(i))));
 $('chartTitle').textContent='Change vs '+names[ref];
 $('scope').textContent=(many?'Median paired differences across '+a.runs+' runs.':(a.sessions||15)+' sessions.')+
   (metric==='delta'?' Right means higher net profit.':metric==='risk'?' Left means lower drawdown, in percentage points.':' Left means fewer trades.')+' Select a row for details.';
 $('matrix').innerHTML=ids.map(i=>{
   const n=value(i),color=metric==='trades'?'fixed':tone(n,metric==='risk');
   return '<button aria-pressed="'+(pick===i)+'"><span><b>'+names[i]+'</b><small>'+types[i]+'</small></span>'+
     '<span class="track"><i class="'+color+'" style="'+(n>=0?'left':'right')+':50%;width:'+Math.abs(50*n/maximum)+'%"></i></span>'+
     '<strong class="'+color+'">'+measure(n)+'</strong></button>';
 }).join('');
 $('matrix').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
   pick=ids[i];refresh();$('matrix').querySelector('[aria-pressed=true]').focus({preventScroll:true});
 });
 $('model').textContent=names[pick];
 $('against').textContent=(pick!==ref?'vs '+names[ref]:'reference')+' · '+(cost==='base'?'standard':'higher')+' costs';
 const card=(key,value,diff,format,low=false)=>'<div>'+key+'<b>'+value+'</b>'+(pick!==ref?
    '<em class="'+(!diff?'':(diff>0)!==low?'gain':'loss')+'">'+format(diff)+'</em> vs '+names[ref]:'Reference')+'</div>';
 $('summary').innerHTML=card(many?'Median net':'Net profit',money(a.net),a.delta,money)+
    card(many?'Median max DD':'Max equity DD',pct(a.dd),a.risk,pp,true)+
    card('Loss on a 2% jump',pct(gap(pick)),gap(pick)-gap(ref),pp,true)+
    card('Recorded quote net',money(get('main').rows[pick].net),get('main').rows[pick].delta,money);
 $('verdict').textContent=pick!==ref?(many?
    'Higher net in '+a.ahead+' of '+a.runs+' paired runs. Higher net and lower drawdown in '+a.joint+'.':
    'Net was '+(a.delta?dollar(Math.abs(a.delta))+(a.delta>0?' higher.':' lower.'):'unchanged.')+' Drawdown was '+(a.risk?precise(Math.abs(a.risk))+' percentage points '+(a.risk>0?'higher.':'lower.'):'unchanged.')):
    names[ref]+' is the selected comparison strategy.';
 const delay=get('delays').rows[pick];
 $('context').textContent='Positive net on '+delay.positive+' of '+delay.runs+' quote delay schedules. The worst modeled jump loss was '+(gap(pick)<=10?'within':'above')+' the 10% research limit.';
 const blocked=a.blocked&&pick>=2?'Before other order checks, the filters blocked '+a.blocked[0]+' proposals for trend, '+a.blocked[1]+' for range and '+a.blocked[2]+' for reversal.':'';
 $('trades').textContent=(many?'Median trade count was ':'Trades filled · ')+a.trades+'. '+(blocked||(many?'Net and DD changes are medians of paired differences.':'The quote and jump tests are separate from the candle replay.'));
}
function table(){
 const view=get(),r=view.rows,many=r[0].runs>1,prefix=many?'Median ':'';
 const span=Math.max(.01,...r.map(t=>Math.abs(t.delta)));
 $('tableTitle').textContent=labels[$('sample').value];
 $('mainHead').innerHTML='<tr><th>Strategy</th><th>Rule</th><th>'+prefix+'trades</th><th>'+prefix+'net</th><th>Change vs '+names[ref]+'</th><th>'+prefix+'DD</th><th>DD change</th><th>Profitable</th><th>Higher net</th><th>Both better</th></tr>';
 rows('evidence',i=>{
   const v=r[i];
   const bar='<span class="band"><span class="track"><i style="'+(v.delta>0?'left':'right')+':50%;width:'+Math.abs(50*v.delta/span)+'%"></i></span>'+money(v.delta)+'</span>';
   return td(types[i])+td(v.trades)+cash(v.net)+td(i!==ref?bar:'Reference',tone(v.delta))+td(pct(v.dd))+
      td(i!==ref?pp(v.risk):'—',tone(v.risk,true))+td(ratio(v.positive,v.runs))+
      td(i!==ref?ratio(v.ahead,v.runs):'—')+td(i!==ref?ratio(v.joint,v.runs):'—');
 });
 $('guide').textContent='Select any row to see its detailed results. DD means maximum equity drawdown. Changes in DD are in percentage points. Both better means higher net and lower drawdown in the same run. Higher net can mean a smaller loss.';
 const q=get('main').rows;
 $('quotes').textContent='December quote replay · '+names[pick]+' '+money(q[pick].net)+(pick===ref?'':' vs '+names[ref]+' '+money(q[ref].net))+'. All seven strategies traded the same recorded prices.';
 const v=raw(),pairs=[['G15D4 → E04','Filters with original exits',v.rows[5]],['GJ4 → E05','Filters with J18 exits',v.gj4[6]],['E04 → E05','J18 exits with filters',v.exits],['G15D4 → GJ4','J18 exits alone',v.rows[1]]];
 $('effects').textContent='With J18 exits held fixed, the three filters changed '+(many?'paired median net':'net')+' by '+money(v.gj4[6].delta)+' and drawdown by '+pp(v.gj4[6].risk)+'.';
 $('changes').innerHTML=pairs.map(([key,label,t])=>'<tr><th>'+key+'</th>'+td(label)+cash(t.delta)+td(pp(t.risk),tone(t.risk,true))+
    td(ratio(t.ahead,r[0].runs))+td(ratio(t.lower,r[0].runs))+td(ratio(t.joint,r[0].runs))+'</tr>').join('');
}
function checks(){
 const criteria=['Full-history net above G15D4','Full drawdown of 10% or less','Positive July restart above G15D4','Positive median 42-session restart','Positive main and median variable quote results','Loss of 10% or less on a 2% jump','Positive median in every simulated condition','More profitable paths at both costs in each design'];
 const ids=[2,3,4,5,6],count=i=>passed[names[i]].filter(Boolean).length;
 $('criteria').textContent='Research checks passed · '+ids.map(i=>names[i]+' '+ratio(count(i),criteria.length)).join(' · ');
 $('checkRows').innerHTML=criteria.map((title,k)=>'<tr><th>'+title+'</th>'+ids.map(i=>passed[names[i]][k]?td('Pass','pos'):td('Fail','neg')).join('')+'</tr>').join('');
 const leaders=range(names.length).sort((a,b)=>at_both.all[b]-at_both.all[a]);
 const first=leaders[0],top=at_both.table[first].all;
 const ahead=ids.filter(i=>at_both.short[i]>at_both.short[0]&&at_both.long[i]>at_both.long[0]);
 const losses=ids.every(i=>['base','stress'].every(c=>raw('main',c).rows[i].net<0&&raw('delays',c).rows[i].best<0));
 $('finding').textContent=(ahead.length===1&&ahead[0]===first?
   names[first]+' made money at both cost levels on '+top.wins+' of '+top.runs+' simulated paths, compared with '+at_both.all[0]+' for G15D4. Only '+names[first]+' improved that count in both block tests.':
   names[first]+' had the highest count of paths profitable at both costs ('+top.wins+' of '+top.runs+').')+
   (losses?' All five candidates lost money on recorded quotes.':'')+
   (ids.every(i=>count(i)<criteria.length)?' None passed all eight checks.':'');
 $('matched').innerHTML=leaders.map(i=>{
   const r=at_both.table[i];
   return '<tr><th>'+names[i]+'</th>'+['short','long','all'].map(k=>td(ratio(r[k].wins,r[k].runs))).join('')+
      td(ratio(at_both.halves[i],r.all.runs))+cash(r.all.base)+cash(r.all.stress)+'</tr>';
 }).join('');
}
function paired(){
 const isSim=sim($('sample').value),market=isSim?$('regime').value:'All';
 $('pairsTitle').textContent=names[pick]+(pick!==ref?' vs '+names[ref]:' across samples');
 $('costLabel').textContent=(cost==='base'?'Standard':'Higher')+' costs';
 $('direct').textContent=pick===6&&ref===1?'Compare E05 with G15D4':'Compare E05 with GJ4';
 $('paired').innerHTML=Object.keys(labels).map(k=>{
   const a=get(k,cost,market).rows[pick];
   return '<tr data-select="'+k+'"><th><button aria-pressed="'+(k===$('sample').value)+'">'+labels[k]+'</button></th>'+td(ratio(a.positive,a.runs))+
     td(a.both===undefined?'—':ratio(a.both,a.runs))+(pick!==ref?cash(a.delta):td('—'))+td(pick!==ref?pp(a.risk):'—',tone(a.risk,true))+
     td(pick!==ref?ratio(a.ahead,a.runs):'—')+td(pick!==ref?ratio(a.tied,a.runs):'—')+td(pick!==ref?ratio(a.joint,a.runs):'—')+cash(a.worst)+td(pct(a.max_dd))+'</tr>';
 }).join('');
 $('paired').querySelectorAll('tr').forEach(tr=>tr.onclick=()=>{
   if(!isSim)$('regime').value='All';
   $('sample').value=tr.dataset.select;refresh();$('paired').querySelector('[aria-pressed=true]').focus({preventScroll:true});
 });
 $('sampleNote').textContent='Both halves means positive net in each 21-session half on a continuous account. Every delay schedule replays the same December quotes. A delay count measures sensitivity to timing.';
 $('costNote').textContent=(cost==='base'?'Candle spread $0.22, slippage $0.10 per fill and round-trip fee $0.07.':'Candle spread $0.32, slippage $0.20 per fill and round-trip fee $0.14.')+' Amounts are per ounce. Quote tests use the recorded spread.';
 const peak=Math.max(...['short','long'].map(k=>get(k,cost,market).rows[pick].peak));
 $('marketNote').textContent='Simulated market · '+(market==='All'?'All conditions':market)+'. The 5- and 21-session block tests reuse archived movements in 42-session paths. The highest '+names[pick]+' balance with no open position across these paths was '+dollar(peak)+'. '+(peak>=4000?'At least one touched $4,000.':'None reached $4,000 with all trades closed.');
}
function targets(){
 $('targetTitle').textContent=names[pick]+' in three target markets and two reversals';
 $('activeBoth').textContent=names[pick]+' at both costs';
 $('controlBoth').textContent=names[ref]+' reference';
 $('targets').innerHTML=Object.entries(at_both.targets).map(([name,r])=>{
   const a=r[pick],b=r[ref];
   return '<tr><th>'+name+'</th>'+td(ratio(a.wins,a.runs),tone(a.wins-b.wins))+
      td(pick===ref?'—':ratio(b.wins,b.runs))+td(ratio(a.halves,a.runs))+cash(a.base)+cash(a.stress)+'</tr>';
 }).join('');
}
function jumps(){
 $('gapTitle').textContent='Change vs '+names[ref];
 const key=$('jump').value;
 rows('gapRows',i=>{
   const g=gaps[key][i],diff=g.max_loss_pct-gap(ref,key);
   return td(g.peak_exposure.toFixed(2)+'×')+td(pct(g.max_loss_pct),g.max_loss_pct>10?'warn':'')+
     td(i!==ref?pp(diff):'—',tone(diff,true))+td(dollar(g.max_loss_usd))+td(g.held_minutes)+td(g.margin_warning)+td(g.nonpositive);
 });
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
 for(const [g,c] of (pick!==ref?[[b,'#7853ae'],[a,'#00796b']]:[[a,'#00796b']])){
   out+='<polyline fill="none" stroke-width="2" stroke="'+c+'" points="'+g.map((r,i)=>x(i)+','+y(r[2])).join(' ')+'"/>';
   out+='<circle cx="'+x(pos)+'" cy="'+y(g[pos][2])+'" r="5" fill="'+c+'" stroke="white"/>';
 }
 svg.innerHTML=out;
 $('windowCaption').textContent=a[pos][0]+' to '+a[pos][1]+' · '+names[pick]+' '+money(a[pos][2])+' / '+pct(a[pos][3])+' DD'+(pick!==ref?' · '+names[ref]+' '+money(b[pos][2])+' / '+pct(b[pos][3])+' DD':'');
 ticks={L,R,W,n:a.length};
}

function refresh(){
 $('pick').value=String(pick);
 $('scenario').hidden=!sim($('sample').value);
 each('[data-cost]',b=>b.setAttribute('aria-pressed',b.dataset.cost===cost));
 matrix();table();paired();targets();jumps();
 const list=rolling[cost][pick];
 $('range').max=list.length-1;$('first').textContent=list[0][0];$('last').textContent=list.at(-1)[0];
 $('windowKey').innerHTML='<span class="adaptive">● '+names[pick]+'</span>'+(pick!==ref?' &nbsp; <span class="fixed">● '+names[ref]+'</span>':'');
 windowChart();
}
names.forEach((name,i)=>$('pick').add(new Option(name+' · '+types[i],String(i))));
$('ref').value='0';$('ref').onchange=()=>{ref=+$('ref').value;refresh()};
$('direct').onclick=()=>{ref=pick===6&&ref===1?0:1;pick=6;$('ref').value=String(ref);refresh()};
$('metric').onchange=matrix;
for(const [key,label] of Object.entries(labels))$('sample').add(new Option(label,key));
for(const name of ['All',...regimes])$('regime').add(new Option(name==='All'?'All markets':name,name));
$('regime').value='All';$('sample').value='base';
$('pick').onchange=()=>{pick=+$('pick').value;refresh()};
$('regime').onchange=refresh;$('sample').onchange=refresh;$('sort').onchange=refresh;
$('jump').onchange=jumps;$('range').oninput=windowChart;
$('rolling').onclick=e=>{
 if(!ticks)return;
 const {L,R,W,n}=ticks,b=$('rolling').getBoundingClientRect();
 $('range').value=Math.max(0,Math.min(n-1,Math.round(((e.clientX-b.left)*W/b.width-L)*(n-1)/(R-L))));windowChart();
};
each('[data-cost]',b=>b.onclick=()=>{cost=b.dataset.cost;refresh()});
window.addEventListener('resize',windowChart);
checks();refresh();
</script></body></html>"""


if __name__ == "__main__":
    (DOC/"index.html").write_text(render(),encoding="utf-8")
