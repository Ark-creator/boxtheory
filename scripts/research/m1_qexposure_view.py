"""Build a self-contained comparison of higher exposure ceilings from archived replay tables."""
import json
import math
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_qexposure import DOC, BENCH, panel, read

FAMILIES = tuple(BENCH)
MODELS = tuple(family+suffix for family in FAMILIES for suffix in ("","X48","X60","X80","C48"))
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
    """Each element is the complete fifteen-account result on a single price or delay sequence."""
    by_model = list(zip(*samples,strict=True))
    report = []
    for i,rows in enumerate(by_model):
        family = 5*(i//5)
        net = [r["net"] for r in rows]
        dd = [r["dd_pct"] for r in rows]
        trades = [r["trades"] for r in rows]
        record = dict(runs=len(net),net=median(net),dd=median(dd),trades=median(trades),
                      positive=sum(x>0 for x in net),inactive=trades.count(0),
                      worst=min(net),best=max(net),max_dd=max(dd),
                      comparisons=[paired(rows,by_model[family+j]) for j in range(4)])
        if "first_net" in rows[0]:
            record["both"] = sum(min(r["first_net"],r["second_net"])>0 for r in rows)
        if "peak_flat" in rows[0]:
            record["peak"] = max(r["peak_flat"] for r in rows)
        if "sessions" in rows[0]:
            record.update({key:rows[0][key] for key in ("sessions","median_lot","peak_gross","peak_risk","cost_usd","peak_fill","max_lot","above_four","over_original","clipped")})
        report.append(record)
    return report


def pack(codes, load):
    ordered = [name+"-P35" for name in MODELS]
    if sorted(codes) != sorted(ordered):
        raise ValueError("Unexpected fifteen-account sizing comparison")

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
                    "sessions net dd_pct trades peak_flat median_lot peak_gross peak_risk cost_usd peak_fill max_lot above_four over_original clipped")
    rolling = group("windows", ("cost","start","last"), "net dd_pct trades first_net second_net peak_flat")
    quotes = group("quotes/historical-summary", ("scenario",),
                   "runs positive median worst best median_dd_pct worst_dd_pct median_trades no_trades")
    schedules = group("quotes/delay", ("scenario","sample"), "net dd_pct trades")
    shocks = group("gaps/summary", ("jump_pct",),
                   "max_loss_pct max_loss_usd peak_exposure held_minutes margin_warning nonpositive")
    gaps = {str(j):shocks[(str(j),)] for j in (.5,1.,2.)}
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
        for actual, ref in zip(changes,quotes[variable,],strict=True):
            for a,b in (("runs","runs"),("positive","positive"),("net","median"),
                        ("dd","median_dd_pct"),("trades","median_trades"),("inactive","no_trades")):
                if abs(actual[a]-ref[b])>1.e-5:
                    raise ValueError(f"Quote schedule mismatch for {variable}: {b}")
        samples[cost+"|delays"] = changes
    regimes = []
    for batch, filename in (("new","results"),("previous","previous-results")):
        results = group(filename, ("design","cost","regime","draw"),
                        "net dd_pct trades first_net second_net peak_flat")
        markets = list(dict.fromkeys(k[2] for k in results))
        if not markets or "All" in markets or (regimes and set(markets)!=set(regimes)):
            raise ValueError(f"Unexpected market set in {batch}")
        regimes = markets
        prices = [(k,r,d) for k,c,r,d in results if c=="base"]
        if set(prices)!={(k,r,d) for k,c,r,d in results if c=="stress"}:
            raise ValueError(f"Prices are not paired across costs in {batch}")
        for block in ("all","short","long"):
            for market in ("All",*markets):
                keys = [(k,r,d) for k,r,d in prices if block in ("all",k) and market in ("All",r)]
                if not keys:
                    raise ValueError(f"No paths in {batch} {block} {market}")
                shared = []
                for i in range(len(ordered)):
                    paired_runs = [[results[k,c,r,d][i] for c in COSTS] for k,r,d in keys]
                    # Compare cash net on the exact same price path under both cost levels.
                    # A smaller loss counts as ahead but does not count as profitable.
                    start = i-i%5
                    ahead = [sum(all(results[k,c,r,d][i]["net"]>results[k,c,r,d][start+j]["net"]
                                     for c in COSTS) for k,r,d in keys) for j in range(4)]
                    shared.append(dict(ahead_both=ahead,
                        at_both=sum(all(t["net"]>0 for t in price) for price in paired_runs),
                        halves=sum(all(min(t["first_net"],t["second_net"])>0 for t in price)
                                   for price in paired_runs)))
                for cost in COSTS:
                    items = describe([results[k,cost,r,d] for k,r,d in keys])
                    for item, common in zip(items,shared,strict=True):
                        item.update(common)
                    samples["|".join((cost,batch,block,market))] = items
    fields = ("full_net","drawdown","july","rolling","quotes","jump","every_condition","paired")
    checks = {}
    for row in load("checks"):
        model = row["code"].removesuffix("-P35")
        if model in checks or any(row[f] not in ("True","False") for f in fields):
            raise ValueError("Unexpected sizing check row")
        checks[model] = [row[f]=="True" for f in fields]
        if sum(checks[model]) != int(row["hits"]):
            raise ValueError(f"Check count disagrees for {model}")
    if set(checks) != set(MODELS)-set(FAMILIES):
        raise ValueError("Incomplete checks for sizing variants")
    effects = {}
    for row in load("effects"):
        key = "|".join(row[k] for k in ("cost","phase","model","against"))
        r = {k:float(row[k]) for k in ("shared","bigger","smaller","added","removed","size_effect","other_fills")}
        history_rows = samples[row["cost"]+"|"+row["phase"]]
        a,b = (history_rows[MODELS.index(row[k])] for k in ("model","against"))
        if (key in effects or abs(a["net"]-b["net"]-r["size_effect"]-r["other_fills"])>.00001
                or a["trades"]!=r["shared"]+r["added"] or b["trades"]!=r["shared"]+r["removed"]):
            raise ValueError(f"Recheck historical exposure effects for {key}")
        effects[key] = r
    for row in load("comparisons"):
        if row["sample"]=="combined":
            continue
        label = "windows" if row["sample"]=="historical" else row["sample"]+"|all|All"
        a = samples[row["cost"]+"|"+label][MODELS.index(row["model"])]
        ref = MODELS.index(row["against"]) % 5
        delta = a["comparisons"][ref]
        if (delta["ahead"]!=int(row["higher_net"]) or delta["joint"]!=int(row["higher_and_lower_dd"])
                or (label!="windows" and int(row["higher_at_both"])!=a["ahead_both"][ref])):
            raise ValueError("Disagreement in matched exposure comparison")
        delta["at_both"] = int(row["higher_at_both"])
        delta["ahead_positive"] = int(row["positive_and_higher_both"])
    fills = {}
    for row in load("quotes/effects"):
        key = "|".join([row["scenario"],row["code"].removesuffix("-P35"),row["parent"].removesuffix("-P35")])
        n = int(row["same_trades"])
        if key in fills or not 0<=int(row["same_ahead"])<=n<=int(row["runs"]):
            raise ValueError(f"Check matched quote fills for {key}")
        fills[key] = dict(runs=int(row["runs"]),shared=n,ahead=int(row["same_ahead"]),
                          change=float(row["same_median_delta"]) if n else None)
    return dict(names=MODELS,checks=checks,samples=samples,regimes=regimes,rolling=curves,gaps=gaps,
                fills=fills,effects=effects)


def render():
    data = pack(panel(),read)
    # Confirm the path counts against the study's independently produced stability table.
    archive = {(r["batch"],r["model"]):r for r in read("stability")
               if r["design"]=="all" and r["regime"]=="All"}
    for i, name in enumerate(MODELS):
        for batch in ("new","previous","combined"):
            keys = ("new","previous") if batch=="combined" else (batch,)
            rows = [data["samples"][f"base|{key}|all|All"] for key in keys]
            wins = sum(x[i]["at_both"] for x in rows)
            expected = dict(runs=sum(x[i]["runs"] for x in rows), both_costs=wins,
                            halves_both_costs=sum(x[i]["halves"] for x in rows),
                            delta=wins-sum(x[i-i%5]["at_both"] for x in rows))
            if any(int(archive[batch,name][k])!=v for k,v in expected.items()):
                raise ValueError(f"Unreconciled stability data for {name} in {batch}")
    payload = json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    return PAGE.replace("__DATA__",payload.replace("<",r"\u003c"))


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Gross exposure comparison</title>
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
#matrix button{display:grid;grid-template-columns:minmax(155px,205px) minmax(32px,1fr) 94px;align-items:center;gap:8px;font-size:14px;text-align:left;line-height:1.2;border-color:transparent;width:100%;padding:6px 8px}
#matrix button[aria-pressed=true]{background:#e3f3ec;border-color:#b5d9d1}
#matrix button:hover{background:#f0f5ee}
#matrix small{display:block;color:var(--sub);font-size:12px;margin-top:1px}
#matrix strong{text-align:right}
#matrix .track{height:21px}
#matrix .track i{top:4px;height:13px}
#conditions{margin-top:5px}
#performance td:nth-child(2),#checks th:first-child{text-align:left;color:var(--sub)}
#checks table{width:auto}#checks th:first-child{font-weight:500;white-space:normal;min-width:155px}
.track{display:block;height:12px;position:relative;background:#f1f5f3;border-radius:4px}
.track:before{position:absolute;left:50%;top:0;bottom:0;border-left:1px solid #77928f;content:""}
.track i{position:absolute;top:1px;height:10px;background:currentColor;border-radius:2px}
#scenario select{max-width:220px}
#windowKey{font-weight:600;color:var(--sub)}
#paired tr{cursor:pointer}#paired th button{font-weight:500}#paired th button[aria-pressed=true]{font-weight:700;color:var(--good)}
#controls{gap:10px 14px}
#finding{font-size:15px;line-height:1.5;color:var(--ink);margin:8px 0}
@media(max-width:500px){#matrix button{grid-template-columns:124px minmax(28px,1fr) 72px;font-size:12px;gap:6px;padding:5px 6px}#matrix small{font-size:11px}#summary b{font-size:18px}}
#families button[aria-pressed=true]{background:#00796b;color:#fff}
#finding{margin-top:9px;color:#153839;font-size:15px}
#rules{padding:3px 0 0}
#rules p{margin-top:6px}
#rules summary{margin-top:5px}
#filters{margin:10px 0;gap:13px}
#top{margin-bottom:14px}
#performance button{font-size:14px}
#pathLabel{font-size:13px}
#checks table{width:100%}
#checks th:first-child{white-space:normal}
#windowKey{font-weight:600}
@media(max-width:560px){.group{flex-wrap:wrap}#matrix strong{font-size:12px}#top{margin-bottom:10px}}
#amounts th:first-child{font-weight:600}
#formula th,#formula td{padding:4px 7px}
#formula{width:auto;font-size:13px}
#formula th:first-child{position:static}
#performance th,#performance td{padding:6px 7px}
#performance td:nth-child(2){text-align:right}
#conditionsHead{font-size:13px}
#amounts{margin-bottom:5px}
#matrix button b{overflow-wrap:anywhere}
@media(max-width:620px){#matrix button{grid-template-columns:124px minmax(34px,1fr) 72px}#matrix button b{font-size:12px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</b>
<nav><a href="REPORT.md">Full report</a><a href="PLAN.md">Rules</a><a href="quotes/QUOTES.md">Quote tests</a><a href="gaps/GAPS.md">Gap risk</a></nav></header>
<h1>Did higher exposure improve profit and consistency?</h1>
<p id="finding"></p>
<p>Archived MT5 gold replays · $1,000 start · 1:500 modeled leverage · 3.5% maximum planned risk per trade · 4% combined and daily budgets</p>
<div class="toolbar line">
<div class="group" id="families" role="group" aria-label="Original strategy">
<button data-family="0" aria-pressed="false">G15D4Q · Quality</button>
<button data-family="1" aria-pressed="true">E03Q · Reversal</button>
<button data-family="2" aria-pressed="false">E02 · Range</button>
</div>
<div class="group" role="group" aria-label="Cost assumption"><button data-cost="base" aria-pressed="true">Standard costs</button><button data-cost="stress" aria-pressed="false">Higher costs</button></div>
</div>
<section id="top">
<div class="line"><h2 id="overview"></h2><span id="costLabel" class="fine"></span></div>
<p class="fine" id="setup"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Limit</th><th>Peak used</th><th>Trades</th><th>Full net</th><th>Max DD</th><th>July net</th><th>42-session median</th><th>Quote net</th><th>2% jump loss</th><th>Checks</th></tr></thead><tbody id="performance"></tbody></table></div>
<p id="caution" class="real"></p>
<p class="fine">Select a variant to compare it with the original. Full history covers February–December 2026. July restarts the account. Peak used is the highest gross exposure at order time. DD is maximum equity drawdown. Jumps use standard-cost holdings.</p>
<details id="rules"><summary>Why can C48 and X48 trade different sizes at the same 4.8× limit?</summary>
<p>Every strategy starts with its original sizing factor. X48 multiplies it by 4.8. C48 multiplies it by 8, then caps the result at 4.8. This allows more exposure on some reduced orders. The table illustrates the maximum multiple of account value before deducting open positions.</p>
<div class="wrap" tabindex="0"><table id="formula"><thead><tr><th>Original factor</th><th>Original</th><th>X48</th><th>X60</th><th>X80</th><th>C48</th></tr></thead><tbody id="factors"></tbody></table></div>
<p>Gross exposure divides the value of existing positions plus the proposed order by the smaller of balance and equity. At $1,000 a 4× multiple permits up to $4,000 of gross position value. The stop budget and lot rounding may further reduce the order.</p>
</details>
<details><summary>Actual sizes and trading costs</summary><p class="fine">The full replay counts each order that exceeded the original limit after that order’s sizing reductions. The 4× column uses an absolute threshold before those reductions.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Median lots</th><th>Max lots</th><th>Above original</th><th>Above 4×</th><th>Peak trade risk</th><th>Total costs</th><th>Cost per trade</th></tr></thead><tbody id="amounts"></tbody></table></div>
<p class="fine">Modeled costs include spread, slippage and fees. Net results already include these costs.</p></details>
<details id="checks"><summary>Which research checks passed?</summary>
<div class="wrap" tabindex="0"><table><thead id="checkHead"></thead><tbody id="checkRows"></tbody></table></div>
<p class="fine">Checks compare each variant with its original family across both costs. Only the new simulated batch contributes to scoring. The previous batch is a separate consistency test.</p>
</details>
</section>
<div class="line" id="filters">
<label>Matched sample <select id="sample"></select></label>
<label>Measure <select id="metric"><option value="delta">Net profit</option><option value="risk">Max drawdown</option><option value="trade_change">Trades</option></select></label>
</div>
<div class="split">
<section>
<div class="line"><h2>What did each change add?</h2><span id="scope" class="fine"></span></div>
<p id="axis" class="fine"></p>
<div id="matrix"></div>
<p class="fine">The first four rows compare each exposure policy with its original. The last two isolate the effect of using C48 in place of X48 or X80.</p>
</section>
<aside aria-live="polite">
<h2><span id="model"></span> <span class="muted" id="against"></span></h2>
<p id="verdict"></p>
<div id="summary"></div>
<p id="context"></p><p id="trades"></p>
</aside></div>
<section>
<div class="line"><h2 id="compare"></h2><span class="fine" id="costName"></span></div>
<p class="fine">Select a sample to update the chart above. Repeated tests show medians. Changes are measured within matching runs before taking the median. Both better counts higher profit and lower drawdown in the same run.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Sample</th><th>Net</th><th>Net change</th><th>DD</th><th>DD change</th><th>Higher net</th><th>Both better</th><th>Profitable</th><th>Both halves</th><th>Worst net</th></tr></thead><tbody id="paired"></tbody></table></div>
<p class="real" id="edge"></p>
<p class="fine" id="costNote"></p>
<details open><summary>Did the change come from larger trades or different entries?</summary>
<p class="fine" id="cause"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Period</th><th>Matched trades</th><th>Larger</th><th>Smaller</th><th>Added</th><th>Skipped</th><th>Size effect</th><th>Entry effect</th><th>Total change</th></tr></thead><tbody id="sources"></tbody></table></div>
<p class="fine">Matched trades share entry and exit prices and timing. Their net difference comes from position size. The entry effect adds the net on additional trades and subtracts the net on skipped trades.</p></details>
<details><summary>When the same trades filled, did sizing alone help?</summary>
<p class="fine">This comparison uses the recorded quote schedules with matching trades and exits. A higher net can mean a smaller loss. Selecting a row updates the chart comparison.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Comparison</th><th>Main timing</th><th>Matched delays</th><th>Higher net</th><th>Matched median change</th><th>All delays · median change</th></tr></thead><tbody id="same"></tbody></table></div></details></section>
<section>
<div class="line"><h2>Was profit repeatable at both costs?</h2><a class="fine" href="stability.csv">Paired counts</a></div>
<p class="fine">A path counts only if the same prices produced a profit under standard and higher costs. Each path lasts 42 sessions. The stricter measure requires a gain in both halves under both costs.</p>
<div class="line" id="pathFilters"><label>Blocks <select id="block"><option value="all">All blocks</option><option value="short">5 sessions</option><option value="long">21 sessions</option></select></label>
<label>Market <select id="regime"></select></label></div>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>New paths</th><th>Earlier paths</th><th>Combined</th><th>Change vs original</th><th>Both halves</th><th>Beat original at both costs</th><th>New median</th><th>Earlier median</th></tr></thead><tbody id="stability"></tbody></table></div>
<p id="pathLabel"></p>
<p class="fine">Beating the original means higher net at both cost levels on the same path. It can include a smaller loss. Block and market filters apply to this table only. Medians use your selected cost. Related paths reuse historical movements, so counts cannot establish future odds.</p>
</section>
<section>
<div class="line"><h2>42-session restarts</h2><span id="windowKey"></span></div>
<p class="fine">Each account starts at $1,000. Adjacent windows share 41 sessions. Choose a starting date to compare the ending net profit and drawdown.</p>
<svg id="rolling" role="img" aria-label="Rolling 42-session net profit by start date"></svg>
<input type="range" min="0" value="0" id="range" aria-label="Rolling start date">
<div class="edges"><span id="first"></span><span>Starting date</span><span id="last"></span></div>
<p id="windowCaption" aria-live="polite"></p>
</section>
<section>
<div class="line"><h2>Exposure to a jump through the stop</h2><label>Adverse move <select id="jump"><option value="0.5">0.5%</option><option value="1.0">1%</option><option value="2.0" selected>2%</option></select></label></div>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Peak held</th><th>Worst loss</th><th>Dollar loss</th><th>Minutes held</th><th>Margin warnings</th><th>Equity ≤ $0</th></tr></thead><tbody id="gapRows"></tbody></table></div>
<p class="fine">Each exposed minute is a separate hypothetical shock to historical holdings at standard costs. Warnings count stressed minutes at or below 20% of held margin. These tests cannot establish a maximum loss.</p>
</section>
<footer>Offline research using archived MT5 prices. No orders were placed. Live profitability remains unverified.</footer>
</main><script>
'use strict';
const {names,checks,samples,regimes,rolling,gaps,fills,effects}=__DATA__;
const $=id=>document.getElementById(id),each=(sel,f)=>document.querySelectorAll(sel).forEach(f);
const fmt=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const decimal=new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const cents=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',minimumFractionDigits:2,maximumFractionDigits:7});
// Normalize subtraction noise before rounding half-cent differences for display.
const exact=v=>Number(v.toFixed(8))||0;
const small=v=>exact(v)!==0&&Math.abs(exact(v))<.005;
const precise=v=>small(v)?String(exact(v)):decimal.format(exact(v));
const dollar=v=>(small(v)?cents:fmt).format(exact(v)),money=v=>(exact(v)>0?'+':'')+dollar(v);
const pct=v=>precise(v)+'%',pp=v=>(exact(v)>0?'+':'')+precise(v)+' pp';
const td=(x,c='')=>'<td class="'+c+'">'+x+'</td>',tone=(x,low=false)=>!x?'':(x>0)!==low?'pos':'neg';
const cash=v=>td(money(v),tone(v)),ratio=(a,b)=>a+' / '+b,range=n=>Array.from({length:n},(_,i)=>i);
const labels={base:'February–December 2026',late:'July 2026 restart',early:'February–June 2026',older:'2025 sample',
  windows:'42-session restarts',main:'Recorded quotes',delays:'Variable delays',new:'New simulations',previous:'Earlier simulations'};
const descriptions=['G15D4 entries with quality-based size cuts.','Quality-based size cuts and a reversal confirmation filter.','The original range filter with G15D4 size reductions.'];
const sizes=['4×','4.8×','6×','8×','4.8× cap'];
const pairs=[[1,0],[2,0],[3,0],[4,0],[4,1],[4,3]];
const captions=['20% more capacity','50% more capacity','Double capacity','Double with a cap','Same maximum','Effect of the cap'];
const criteria=['Higher full net than original','Full drawdown at most 10%','Positive July net above original','Positive median 42-session restart','Positive quote net and median delay','At most 10% loss on a 2% jump','Positive median in all simulated markets','More paths profitable at both costs in each block test'];
let family=1,cost='base',choice=0,pick=6,ref=5,ticks=null;
const rowsForFamily=()=>range(5).map(i=>family*5+i);
const get=(label=$('sample').value,c=cost,block='all',market='All')=>
   samples[[c,label,...(['new','previous'].includes(label)?[block,market]:[])].join('|')];
const selected=(label=$('sample').value)=>{
 const r=get(label)[pick];
 return {...r,...r.comparisons[ref%5]};
};
const hits=i=>checks[names[i]].filter(Boolean).length;
function modelRows(id,fn){
 $(id).innerHTML=rowsForFamily().map(i=>'<tr data-i="'+i+'" class="'+(i===pick?'selected':i===ref?'compared':'')+'"><th><button aria-pressed="'+(pick===i)+'" class="'+(i%5?'adaptive':'control')+'">'+names[i]+'</button></th>'+fn(i)+'</tr>').join('');
 $(id).querySelectorAll('tr').forEach(row=>row.onclick=()=>{
   const i=+row.dataset.i%5;
   choice=i?i-1:pick%5-1;
   refresh();$(id).querySelector('.selected button').focus({preventScroll:true});
 });
}
function overview(){
 const group=rowsForFamily(),parent=group[0],full=get('base'),late=get('late'),roll=get('windows'),quotes=get('main'),delays=get('delays');
 $('overview').textContent=names[parent]+' · Five exposure limits';
 $('costLabel').textContent=cost==='base'?'Standard costs':'Higher costs';
 $('setup').textContent=descriptions[family]+' Only the gross limit changes. The risk, stop and target rules stay fixed.';
 modelRows('performance',i=>{
   const shock=gaps['2.0'][i].max_loss_pct;
   return td(sizes[i%5])+td(decimal.format(full[i].peak_gross)+'×')+td(full[i].trades)+cash(full[i].net)+td(pct(full[i].dd))+cash(late[i].net)+cash(roll[i].net)+
     cash(quotes[i].net)+td(pct(shock),shock>10?'warn':'')+td(i===parent?'Reference':ratio(hits(i),8));
 });
 modelRows('amounts',i=>{
   const r=full[i];
   return td(decimal.format(r.median_lot))+td(decimal.format(r.max_lot))+td(ratio(r.over_original,r.trades))+
     td(ratio(r.above_four,r.trades))+td(pct(r.peak_risk))+td(dollar(r.cost_usd))+td(r.trades?dollar(r.cost_usd/r.trades):'—');
 });
 const msg=group.every(i=>quotes[i].net<0)?'All five versions lost money at main timing.':
   group.filter(i=>quotes[i].net>0).length+' of five versions earned a profit at main timing.';
 $('caution').textContent='December quotes · '+msg+' '+names[pick]+' made a profit on '+delays[pick].positive+
    ' of '+delays[pick].runs+' delay schedules. Replaying the same dates measures timing sensitivity.';
 $('checkHead').innerHTML='<tr><th>Criterion</th>'+group.slice(1).map(i=>'<th>'+names[i]+'</th>').join('')+'</tr>';
 $('checkRows').innerHTML=criteria.map((label,k)=>'<tr><th>'+label+'</th>'+group.slice(1).map(i=>checks[names[i]][k]?td('Pass','pos'):td('Fail','neg')).join('')+'</tr>').join('');
}
function contrast(){
 const rows=get(),a=selected(),many=a.runs>1,metric=$('metric').value;
 const format=metric==='delta'?money:metric==='risk'?pp:v=>(v>0?'+':'')+v;
 const diffs=pairs.map(([i,j])=>rows[5*family+i].comparisons[j][metric]);
 const span=Math.max(.0001,...diffs.map(Math.abs));
 $('scope').textContent=many?'Medians of '+a.runs+' paired runs':(a.sessions||15)+' sessions';
 $('axis').textContent=(metric==='delta'?'Right means higher net profit.':metric==='risk'?'Left means a smaller drawdown in percentage points.':'Left means fewer trades.')+' Choose a row to compare.';
 $('matrix').innerHTML=pairs.map(([i,j],idx)=>{
   const v=diffs[idx],cls=metric==='trade_change'?'fixed':tone(v,metric==='risk');
   return '<button aria-pressed="'+(choice===idx)+'"><span><b>'+names[5*family+i]+' vs '+names[5*family+j]+'</b><small>'+captions[idx]+'</small></span>'+
    '<span class="track"><i class="'+cls+'" style="'+(v>=0?'left':'right')+':50%;width:'+Math.abs(50*v/span)+'%"></i></span>'+
    '<strong class="'+cls+'">'+format(v)+'</strong></button>';
 }).join('');
 $('matrix').querySelectorAll('button').forEach((button,i)=>button.onclick=()=>{
   choice=i;refresh();$('matrix').querySelector('[aria-pressed=true]').focus({preventScroll:true});
 });
 $('model').textContent=names[pick];
 $('against').textContent='vs '+names[ref]+' · '+(cost==='base'?'standard':'higher')+' costs';
 $('verdict').textContent=many?'Higher net in '+a.ahead+' of '+a.runs+' runs, tied in '+a.tied+' and lower in '+(a.runs-a.ahead-a.tied)+'.':
   'Net was '+(a.delta?dollar(Math.abs(a.delta))+(a.delta>0?' higher.':' lower.'):'unchanged.')+' Drawdown was '+(a.risk?precise(Math.abs(a.risk))+' percentage points '+(a.risk<0?'lower.':'higher.'):'unchanged.');
 const card=(title,value,diff,f,low=false)=>'<div>'+title+'<b>'+value+'</b><em class="'+(!diff?'':(diff>0)!==low?'gain':'loss')+'">'+f(diff)+'</em> vs '+names[ref]+'</div>';
 const prefix=many?'Median ':'';
 $('summary').innerHTML=card(prefix+'net',money(a.net),a.delta,money)+card(prefix+'max DD',pct(a.dd),a.risk,pp,true)+
   card('Recorded quote net',money(selected('main').net),selected('main').delta,money)+
   card('Loss on a 2% jump',pct(gaps['2.0'][pick].max_loss_pct),gaps['2.0'][pick].max_loss_pct-gaps['2.0'][ref].max_loss_pct,pp,true);
 $('context').textContent=many?'Higher net and lower drawdown together in '+a.joint+' of '+a.runs+' matching runs. Changes are medians of paired differences.':
    'Account finished at '+dollar(1000+a.net)+' after '+a.trades+' trades. The reference finished at '+dollar(1000+rows[ref].net)+'.';
 $('trades').textContent=a.sessions?'Peak exposure at submission was '+decimal.format(a.peak_gross)+'×. '+a.over_original+' of '+a.trades+' orders exceeded the corresponding original limit.'+(pick%5===4?' The 4.8× cap reduced available capacity on '+a.clipped+' orders.':''):
   'Changing order size can change later trade eligibility. The quote and jump tests use separate samples.';
}
function comparison(){
 $('compare').textContent=names[pick]+' vs '+names[ref];
 $('costName').textContent=cost==='base'?'Standard costs':'Higher costs';
 $('paired').innerHTML=Object.keys(labels).map(key=>{
   const a=selected(key);
   return '<tr data-select="'+key+'"><th><button aria-pressed="'+(key===$('sample').value)+'">'+labels[key]+'</button></th>'+cash(a.net)+cash(a.delta)+td(pct(a.dd))+td(pp(a.risk),tone(a.risk,true))+
     td(ratio(a.ahead,a.runs))+td(ratio(a.joint,a.runs))+td(ratio(a.positive,a.runs))+td(a.both===undefined?'—':ratio(a.both,a.runs))+cash(a.worst)+'</tr>';
 }).join('');
 $('paired').querySelectorAll('tr').forEach(tr=>tr.onclick=()=>{
   $('sample').value=tr.dataset.select;refresh();$('paired').querySelector('[aria-pressed=true]').focus({preventScroll:true});
 });
 const a=selected('new'),b=selected('previous');
 $('edge').textContent=names[pick]+' earned more than '+names[ref]+' at both costs on '+a.at_both+' of '+a.runs+
    ' new paths and '+b.at_both+' of '+b.runs+' earlier paths. It also made a profit at both costs on '+
    a.ahead_positive+' and '+b.ahead_positive+' of those paths, respectively.';
 $('costNote').textContent=(cost==='base'?'Candle spread $0.22, slippage $0.10 per fill and round-trip fee $0.07.':'Candle spread $0.32, slippage $0.20 per fill and round-trip fee $0.14.')+' Amounts are per ounce. Quote tests preserve the recorded spread.';
}
function matched(){
 $('cause').textContent=names[pick]+' vs '+names[ref]+' at '+(cost==='base'?'standard':'higher')+' costs. A change in position size can affect which later orders fit the account limits.';
 $('sources').innerHTML=['base','late','early','older'].map(phase=>{
   const r=effects[[cost,phase,names[pick],names[ref]].join('|')];
   return '<tr><th>'+labels[phase]+'</th>'+td(r.shared)+td(r.bigger)+td(r.smaller)+td(r.added)+td(r.removed)+
     cash(r.size_effect)+cash(r.other_fills)+cash(selected(phase).delta)+'</tr>';
 }).join('');
 const [fixed,variable]=cost==='base'?['main','jitter']:['stress','jitter_stress'];
 $('same').innerHTML=pairs.map(([left,right],idx)=>{
   const i=family*5+left,j=family*5+right,key='|'+names[i]+'|'+names[j];
   const a=fills[fixed+key],b=fills[variable+key];
   return '<tr data-i="'+idx+'" class="'+(idx===choice?'selected':'')+'"><th><button>'+names[i]+' vs '+names[j]+'</button></th>'+
      (a.shared?cash(a.change):td('Different trades'))+td(ratio(b.shared,b.runs))+
      (b.shared?td(ratio(b.ahead,b.shared))+cash(b.change):td('—')+td('—'))+
      cash(get('delays')[i].comparisons[right].delta)+'</tr>';
 }).join('');
 $('same').querySelectorAll('tr').forEach(tr=>tr.onclick=()=>{
   choice=+tr.dataset.i;$('sample').value='delays';refresh();$('same').querySelector('.selected button').focus({preventScroll:true});
 });
}
function stability(){
 const block=$('block').value,regime=$('regime').value;
 const fresh=get('new',cost,block,regime),old=get('previous',cost,block,regime);
 const score=i=>fresh[i].at_both+old[i].at_both;
 modelRows('stability',i=>{
   const a=fresh[i],b=old[i],total=a.runs+b.runs,delta=score(i)-score(family*5);
   return td(ratio(a.at_both,a.runs))+td(ratio(b.at_both,b.runs))+td(ratio(score(i),total))+
     td(i%5?(delta>0?'+':'')+delta:'Reference',tone(delta))+td(ratio(a.halves+b.halves,total))+
     td(i%5?ratio(a.ahead_both[0]+b.ahead_both[0],total):'—')+cash(a.net)+cash(b.net);
 });
 const a=fresh[pick],b=old[pick],ahead=a.ahead_both[ref%5]+b.ahead_both[ref%5],max=Math.max(a.peak,b.peak);
 $('pathLabel').textContent=names[pick]+' earned more than '+names[ref]+' at both cost levels on '+ahead+' of '+(a.runs+b.runs)+' paired paths. Its highest balance with no positions open at the selected cost was '+dollar(max)+'.';
}
function jumps(){
 const key=$('jump').value;
 modelRows('gapRows',i=>{
   const g=gaps[key][i];
   return td(decimal.format(g.peak_exposure)+'×')+td(pct(g.max_loss_pct),g.max_loss_pct>10?'warn':'')+
     td(dollar(g.max_loss_usd))+td(g.held_minutes)+td(g.margin_warning)+td(g.nonpositive);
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
 [pick,ref]=pairs[choice].map(i=>5*family+i);
 each('[data-family]',b=>b.setAttribute('aria-pressed',+b.dataset.family===family));
 each('[data-cost]',b=>b.setAttribute('aria-pressed',b.dataset.cost===cost));
 overview();contrast();comparison();matched();stability();jumps();
 const list=rolling[cost][pick];
 $('range').max=list.length-1;$('first').textContent=list[0][0];$('last').textContent=list.at(-1)[0];
 $('windowKey').innerHTML='<span class="adaptive">● '+names[pick]+'</span> &nbsp; <span class="fixed">● '+names[ref]+'</span>';
 windowChart();
}
for(const [key,label] of Object.entries(labels))$('sample').add(new Option(label,key));
for(const name of ['All',...regimes])$('regime').add(new Option(name==='All'?'All markets':name,name));
$('sample').value='base';$('regime').value='All';
$('sample').onchange=refresh;$('metric').onchange=contrast;
$('regime').onchange=stability;$('block').onchange=stability;$('jump').onchange=jumps;
$('range').oninput=windowChart;
$('rolling').onclick=e=>{
 if(!ticks)return;
 const {L,R,W,n}=ticks,b=$('rolling').getBoundingClientRect();
 $('range').value=Math.max(0,Math.min(n-1,Math.round(((e.clientX-b.left)*W/b.width-L)*(n-1)/(R-L))));windowChart();
};
each('[data-cost]',b=>b.onclick=()=>{cost=b.dataset.cost;refresh()});
each('[data-family]',b=>b.onclick=()=>{family=+b.dataset.family;refresh()});
window.addEventListener('resize',windowChart);
$('factors').innerHTML=[1,.75,.5,.25,.125].map(f=>'<tr><th>'+precise(100*f)+'%</th>'+[4*f,4.8*f,6*f,8*f,Math.min(8*f,4.8)].map(value=>td(decimal.format(value)+'×')).join('')+'</tr>').join('');
const variants=range(names.length).filter(i=>i%5!==0);
const successful=variants.filter(i=>hits(i)===criteria.length);
const wins=i=>get('new','base')[i].at_both+get('previous','base')[i].at_both;
const declined=variants.filter(i=>wins(i)<wins(i-i%5));
const earned=variants.filter(i=>['base','stress'].every(c=>get('base',c)[i].comparisons[0].delta>0));
const lead=variants.reduce((a,b)=>hits(b)>hits(a)?b:a);
$('finding').textContent=earned.length+' of 12 changes earned more than their originals over the full history at both costs. '+
   (declined.length===variants.length?'All 12':declined.length+' of 12')+' had fewer paths profitable at both costs across the two simulation batches. '+
   (successful.length?successful.map(i=>names[i]).join(', ')+' passed all eight checks.':names[lead]+' led with '+hits(lead)+' of 8 research checks passed.');
refresh();
</script></body></html>"""


if __name__ == "__main__":
    (DOC/"index.html").write_text(render(),encoding="utf-8")
