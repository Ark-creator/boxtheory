"""Build the offline J18 reversal comparison from completed MT5 replay tables."""
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_j18turn import DOC, RULES, panel, read, chosen

COSTS = ("base", "stress")
DESIGNS = ("short", "long")
NAMES = ("J18", "F48", "A120", "F120", "C04", "T48", "T120")
JUMPS = (.5, 1., 2.)


def explain(trades, history):
    """Reconcile total net change with shared and account-specific fills."""
    periods = {}
    for row in trades:
        if row["phase"] not in ("base","late") or row["code"][:-4] not in NAMES[4:]:
            continue
        sample = row["cost"]+"|"+row["phase"]
        model = row["code"][:-4]
        tradeset = periods.setdefault(sample, {}).setdefault(model,{})
        key = (row["opened"], row["side"], row["kind"])
        if key in tradeset:
            raise ValueError("Duplicate exposure comparison entry")
        tradeset[key] = row
    parts = {}
    for cost in COSTS:
        for phase in ("base","late"):
            sample = cost+"|"+phase
            period = periods[sample]
            control = period["C04"]
            parts[sample] = []
            for i, name in enumerate(NAMES[5:], 5):
                active = period[name]
                totals = {label:[0,0.] for label in ("break","spike","turn","other","removed","added")}
                for key in sorted(active.keys() | control.keys()):
                    a, b = active.get(key), control.get(key)
                    if a and b:
                        if any(float(a[k]) != float(b[k]) for k in ("entry","exit")):
                            raise ValueError("Unmatched trade prices")
                        label = a["pattern"] if a["pattern"] in ("break","spike","turn") else "other"
                    else:
                        label = "added" if a else "removed"
                    totals[label][0] += 1
                    totals[label][1] += (float(a["usd"]) if a else 0) - (float(b["usd"]) if b else 0)
                delta = history[sample][i]["net"] - history[sample][4]["net"]
                if abs(sum(v[1] for v in totals.values())-delta) > .001:
                    raise ValueError("Matched trades do not reconcile with net")
                parts[sample].append(totals)
    return parts


def pack(codes, read_table):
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
              "sessions net trades buys sells dd_pct peak_gross above_four")
    w = group("window-summary", ("cost",),
              "runs positive both median worst best worst_dd disjoint separate_wins")
    s = group("summary", ("design","cost","regime"),
              "runs positive both inactive median worst best median_dd max_dd max_flat joint ahead_c04")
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
    # Aggregate by matched draw, regime and cost. A tie must never count as a loss.
    for entries in s.values():
        for record in entries:
            record["ahead"] = [0] * len(codes)
    prices = group("results", ("design","cost","regime","draw"), "net")
    for key, path in prices.items():
        design, cost, regime, _ = key.split("|")
        for label in (regime, "All"):
            entries = s["|".join((design,cost,label))]
            for entry, result in zip(entries, path, strict=True):
                for j, other in enumerate(path):
                    entry["ahead"][j] += result["net"] > other["net"]
    for entries in s.values():
        for item in entries:
            if item["ahead"][NAMES.index("C04")] != item["ahead_c04"]:
                raise ValueError("C04 path comparisons disagree")
    rolling = {cost:[[] for _ in codes] for cost in COSTS}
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
    timing = {cost:[None, None] for cost in COSTS}
    for row in read_table("timing"):
        i = codes.index(row["code"])
        cost = row["cost"]
        if i < 5 or timing[cost][i-5] is not None:
            raise ValueError("Expect T48 and T120 once per cost in timing")
        fields = ("runs actual median worst best actual_ahead actual_boosted median_boosted "
                  "rate actual_dd_pct median_dd_pct")
        values = {k:float(row[k]) for k in fields.split()}
        if abs(values["actual"]-h[cost+"|late"][i]["net"])>.001:
            raise ValueError("July timing result and history disagree")
        if not 0 <= values["actual_ahead"] <= values["runs"]:
            raise ValueError("Invalid timing comparison")
        timing[cost][i-5] = values
    if any(None in group for group in timing.values()):
        raise ValueError("Incomplete timing results")
    exposure = {"main":[[],[]], "stress":[[],[]]}
    for row in read_table("quotes/exposure"):
        if row["scenario"] in exposure and row["above4"] == "True":
            account = codes.index(row["code"])-5
            if account not in (0,1):
                raise ValueError("Unexpected raised-exposure strategy")
            inc = float(row["increment"]) if row["same_prices"] == "True" else None
            exposure[row["scenario"]][account].append(
                [row["label"], float(row["usd"]), inc])
    parts = explain(read_table("trades"), h)
    return dict(names=NAMES, history=h, windows=w, rolling=rolling, sims=s, regimes=regimes, parts=parts,
                quotes=q, gaps=g, timing=timing, exposure=exposure)



def gradual():
    from statistics import median
    rows = read("gradual-paths")
    smaller = sum(float(t["drawdown_change"])<0 for t in rows)
    quotes = read("gradual-quotes")
    gains = sum(float(t["net"])>0 for t in quotes)
    anchors = [t for t in read("gradual-spread") if t["phase"]=="base" and
               float(t["spread"])==(.22 if t["cost"]=="base" else .32)]
    if len(rows)!=1152 or len(quotes)!=130 or len(anchors)!=2:
        raise ValueError("Incomplete gradual comparison")
    output = [f'<p>Gradually cutting the limit between 2% and 4% drawdown reduced drawdown in '
              f'{smaller:,} of {len(rows):,} paired simulations. It earned a profit in {gains} of '
              f'{len(quotes)} recorded quote replays. These extra tests compare only T48 with its gradual version.</p>']
    for t in anchors:
        label = "Standard" if t["cost"]=="base" else "Higher"
        pnl = [median(float(r["net"])for r in rows if r["cost"]==t["cost"] and r["design"]==d)
               for d in DESIGNS]
        output.append(f'<p><b>{label} costs</b> · Full historical net moved from '
                      f'${float(t["original_net"]):.2f} to ${float(t["net"]):.2f} and drawdown from '
                      f'{float(t["original_dd"]):.2f}% to {float(t["dd_pct"]):.2f}%. The gradual version’s median net '
                      f'in dollars was {pnl[0]:+.2f} on short blocks and {pnl[1]:+.2f} on long blocks.</p>')
    return "".join(output)


def render():
    data = pack(panel(),read)
    rule = chosen()
    model = next(key for key, setting in RULES.items() if setting == rule)
    pattern = {"turn":"a reversal or spike resolution", "break":"a breakout or spike resolution",
               "both":"a reversal, breakout or spike resolution"}[rule.mode]
    exception = "A reversal alone cannot raise the limit. " if rule.mode=="break" else ""
    data["rule"] = (
        f"Rule {model} allows T48 and T120 to increase size after {pattern}. "
        f"{exception}The latest minute candle must point in the trade direction and close at least "
        f"{rule.location:.0%} through the three-candle range. Average true range must be at "
        f"least {rule.minimum:g} times estimated trading cost. A decline of 4% from peak closed "
        "balance, very quiet conditions or a volatility shock lowers the limit to 2× first."
    )
    payload = json.dumps(data, ensure_ascii=False, separators=(",",":"), allow_nan=False).replace("<",r"\u003c")
    return PAGE.replace("__DATA__",payload).replace("__GRADUAL__",gradual())


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · J18 reversal study</title>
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
.split{display:grid;grid-template-columns:1.43fr 1fr;gap:14px;margin-bottom:14px}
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
tbody tr{cursor:pointer}tbody tr:hover>*{background:#f4f7f4}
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
#deltas{margin:6px -4px}
#deltas button{display:grid;grid-template-columns:112px minmax(38px,1fr) 102px;align-items:center;gap:10px;width:100%;padding:4px 8px;text-align:left;background:white;border:1px solid transparent;font-size:14px;line-height:1.2}
#deltas button:nth-child(4){border-top-color:var(--line)}
#deltas button[aria-pressed=true]{background:#e3f3ec;border-color:#b5d9d1}
#deltas button:hover{background:#f0f5ee}
#deltas small{display:block;font-size:12px;color:var(--sub)}
#deltas .track{display:block;height:26px;background:linear-gradient(to right,#f2f5f4,#f8f9f7);position:relative;border-radius:4px}
#deltas .track:before{position:absolute;left:50%;top:0;bottom:0;border-left:1px solid #77928f;content:""}
#deltas i{position:absolute;top:7px;height:12px;background:currentColor;border-radius:2px}
#deltas b{text-align:right}summary{cursor:pointer;color:#09645e;margin-top:5px}
@media(max-width:420px){#deltas button{grid-template-columns:88px 1fr 78px;font-size:12px;gap:5px;padding:4px}#deltas small{font-size:11px}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</b>
<nav><a href="REPORT.md">Full report</a><a href="PLAN.md">Rules</a><a href="quotes/QUOTES.md">Quote tests</a><a href="gaps/GAPS.md">Gap risk</a></nav></header>
<h1>Did larger positions after confirmation pay off?</h1>
<p>Archived MT5 replay · February–December 2026 · $1,000 simulated balance · 1:500 leverage · 3.5% maximum planned risk per trade · 4% combined and daily budgets</p>
<p id="signals" class="fine"></p>
<div class="toolbar">
<label>Strategy <select id="pick"></select></label>
<label>Compare with <select id="ref"></select></label>
<div class="group" role="group" aria-label="Trading costs"><button data-cost="base" aria-pressed="true">Standard costs</button><button data-cost="stress" aria-pressed="false">Higher costs</button></div>
</div>
<div class="split">
<section>
<div class="line"><h2>Which sizing change helped?</h2>
<select id="metric" aria-label="Compare changes in"><option value="net">Full history net</option><option value="late">July restart net</option><option value="dd">Max drawdown</option><option value="jump">2% jump loss</option><option value="quote">Recorded quote net</option><option value="delay">Delay median net</option><option value="window">Median 42-session net</option></select></div>
<p class="fine">Each row compares the second strategy with the first. Choose a row to see the two accounts in detail.</p>
<div id="deltas"></div>
<p id="guide" class="fine"></p>
</section>
<aside aria-live="polite">
<h2><span id="model"></span> <span class="muted" id="against"></span></h2>
<p id="verdict"></p>
<div id="summary"></div>
<p id="context"></p>
<p id="trades"></p>
</aside>
</div>
<section>
<div class="line"><h2>All seven strategies</h2><label>Sort by <select id="sort"><option value="group">Exposure limit</option><option value="net">Highest historical net</option><option value="dd">Lowest drawdown</option><option value="gap">Lowest 2% jump loss</option><option value="quote">Highest quote net</option></select></label></div>
<div class="wrap" tabindex="0"><table><thead id="mainHead"></thead><tbody id="mainRows"></tbody></table></div>
<p id="quoteAlert" class="real"></p>
<p class="fine">The rule was fitted on 2025 and February–June 2026 prices. Full history includes part of that sample. The July restart and December quotes revisit earlier archives. Live profitability remains unproven.</p>
<p class="fine" id="costInfo"></p>
<details class="fine"><summary>How position limits work</summary><p>Position limits apply to new orders, including existing holdings, using the smaller of balance and equity. A lower limit leaves existing positions open. J18 uses 4×. F48 and F120 use 4.8× and 12×. A120 uses the earlier adaptive rule up to 12×. C04 can cut exposure and never raises its limit above 4×. T48 and T120 use the same cuts as C04 and can increase the limit after confirmation. DD is the largest percentage decline in equity from its prior peak.</p></details>
<p class="fine">Each row is selectable. Compare T48 and T120 against C04 to isolate the effect of raising the limit. Compare C04 against J18 to isolate the effect of cutting exposure.</p>
<details class="fine"><summary>Follow-up · Did cutting T48 exposure gradually help?</summary>__GRADUAL__<a href="FOLLOWUP.md">View the component tests and spread sensitivity</a></details>
</section>
<section>
<div class="line"><h2>Did the timing of larger orders matter?</h2><span class="key" id="timingCost"></span></div>
<p class="fine" id="timingNote"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>July restart</th><th>Random median</th><th>Difference</th><th>Schedules beaten</th><th>Random range</th><th>DD vs median</th><th>Raised limits vs median</th></tr></thead><tbody id="timingRows"></tbody></table></div>
<p class="fine">The schedules move permission to increase exposure among calm opportunities at the rate observed during development. The count of filled orders with a raised limit can differ. All schedules share the same prices.</p>
<details><summary>Which trades contributed to the difference from C04?</summary>
<p class="fine">Each amount is the net change relative to C04. Matched orders share entry time, direction, trade type and prices. Pattern columns show matched orders where the rule allowed a higher limit. Changes in account size can affect later profits. Counts are in parentheses.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>History</th><th>Breakouts</th><th>Spike resolutions</th><th>Reversals</th><th>Other matched</th><th>Added entries</th><th>Skipped entries</th><th>Net change</th></tr></thead><tbody id="partsRows"></tbody></table></div>
<p class="fine">A skipped entry adds value when C04 lost on that trade. The full history and July restart overlap.</p></details>
</section>
<nav class="tabs" aria-label="Detailed results">
<button data-tab="starts" aria-pressed="true">42-session restarts</button><button data-tab="timings" aria-pressed="false">Recorded quotes</button><button data-tab="jumps" aria-pressed="false">Adverse jumps</button><button data-tab="markets" aria-pressed="false">Simulated markets</button>
</nav>
<section id="jumps" hidden><div class="line"><h2>Loss if gold jumped through a stop</h2>
<label>Adverse movement <select id="jump"><option value="0.5">0.5%</option><option value="1.0">1%</option><option value="2.0" selected>2%</option></select></label></div>
<p class="fine">Each exposed minute is a separate hypothetical shock to the historical holdings at standard costs. Dollar loss and percentage loss can peak at different times.</p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Peak while held</th><th>Worst loss</th><th>Dollar loss</th><th>Minutes held</th><th>Margin warnings</th><th>Equity ≤ $0</th></tr></thead><tbody id="gapRows"></tbody></table></div>
<p class="fine" id="gapInfo"></p>
</section>
<section id="timings" hidden><h2>Recorded bid and ask quotes</h2><p class="fine" id="delayInfo"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Main net</th><th>Trades</th><th>Main DD</th><th>Profitable delays</th><th>Median net</th><th>Worst net</th><th>Worst DD</th><th>No trades</th></tr></thead><tbody id="quoteRows"></tbody></table></div>
<p class="real" id="raised"></p>
<p class="fine">Matched trades share the same entry and exit with C04. Their combined difference excludes any changes to other trades. Variable schedules replay the same dates to test timing sensitivity.</p>
</section>
<section id="starts"><div class="line"><h2>Starting later in 2026</h2><span id="windowKey" class="key"></span></div>
<p class="fine">Each overlapping 42-session account starts at $1,000. Adjacent windows share 41 sessions. Positive halves require a gain in each half on the same continuous account.</p>
<p id="paired" class="real"></p><div id="timeline">
<svg id="rolling" role="img" aria-label="Rolling 42-session net profit by start date"></svg>
<input type="range" min="0" value="0" id="range" aria-label="Rolling start date">
<div class="edges"><span id="first"></span><span>Choose a starting date</span><span id="last"></span></div>
<p id="windowCaption" aria-live="polite"></p></div>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Median net</th><th>Worst net</th><th>Best net</th><th>Worst DD</th><th>Behind C04</th><th>Non-overlapping wins</th></tr></thead><tbody id="windowRows"></tbody></table></div>
</section>
<section id="markets" hidden><div class="line"><h2>Simulated prices over 42 sessions</h2><div class="line">
<select id="design" aria-label="Simulated price design"><option value="short">5-session blocks</option><option value="long">21-session blocks</option></select><select id="regime" aria-label="Price condition"></select></div></div>
<p class="fine" id="simNote"></p>
<p class="real" id="matching"></p>
<div class="wrap" tabindex="0"><table><thead><tr><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Median net</th><th>Lowest net</th><th>Median DD</th><th>Worst DD</th><th>Ahead of C04</th><th>Better on both vs J18</th><th>Peak flat balance</th><th>No trades</th></tr></thead><tbody id="simRows"></tbody></table></div>
<p id="target" class="fine"></p>
</section>
<footer>Offline research using earlier MT5 archives. These replays and simulated markets reuse historical prices. They cannot establish future odds or prove live profitability. Position limits cannot guarantee a maximum loss. No orders were placed.</footer>
</main>
<script>
'use strict';
const data=__DATA__;
const {names,history:hist,quotes,gaps,windows:roll,rolling,sims,regimes}=data;
const $=id=>document.getElementById(id),each=(sel,f)=>document.querySelectorAll(sel).forEach(f);
const category=i=>i>=4?'adaptive':i===1||i===3?'fixed':'control';
const cap=i=>[4,4.8,12,12,4,4.8,12][i];
const label=i=>names[i]+' · '+['Fixed 4×','Fixed 4.8×','Earlier adaptive','Fixed 12×','Cuts only','Up to 4.8×','Up to 12×'][i];
const fmt=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const money=v=>(v>0?'+':'')+fmt.format(v),dollar=v=>fmt.format(v);
const pct=v=>v.toFixed(2)+'%',pp=v=>(v>0?'+':'')+v.toFixed(2)+' pp';
const td=(x,style='')=>'<td class="'+style+'">'+x+'</td>';
const cash=v=>td(money(v),v<0?'neg':v>0?'pos':'');
const ratio=(a,b)=>a+' / '+b;
const range=(n)=>Array.from({length:n},(_,i)=>i);
let cost='base',pick=5,ref=4,ticks=null;
const h=(i,phase='base')=>hist[cost+'|'+phase][i];
const q=(i,variable=false)=>quotes[cost==='base'?(variable?'jitter':'main'):(variable?'jitter_stress':'stress')][i];
const w=i=>roll[cost][i],gap=(i,key='2.0')=>gaps[key][i],loss=i=>gap(i).max_loss_pct;
const indices=()=>range(names.length);
function ordering(){
 const by=$('sort').value;
 const score={net:i=>-h(i).net,dd:i=>h(i).dd_pct,gap:loss,quote:i=>-q(i).median};
 return by==='group'?[0,4,5,1,6,3,2]:indices().sort((a,b)=>score[by](a)-score[by](b));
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
 $('trades').textContent=names[pick]+' exceeded 4× gross exposure at submission on '+a.above_four+' of '+a.trades+' filled orders. '+names[ref]+' did so on '+b.above_four+' of '+b.trades+'.';
}
function table(){
 $('mainHead').innerHTML='<tr><th>Strategy</th><th>Gross limit</th><th>Trades</th><th>'+h(0).sessions+'-session net</th><th>Max DD</th><th>July restart</th><th>Positive windows</th><th>Quote net</th><th>Delay median</th><th>2% jump loss</th></tr>';
 rows('mainRows',i=>td((i>=4||i===2?'Up to ':'')+cap(i)+'×')+td(h(i).trades)+cash(h(i).net)+td(pct(h(i).dd_pct))+
   cash(h(i,'late').net)+td(ratio(w(i).positive,w(i).runs))+cash(q(i).median)+cash(q(i,true).median)+td(pct(loss(i)),loss(i)>10?'warn':''));
 const main=indices().filter(i=>q(i).median>0).length,delay=indices().filter(i=>q(i,true).median>0).length;
 $('quoteAlert').textContent='On the 15 recorded December sessions, '+main+' of 7 strategies earned a profit at main timing. '+delay+' of 7 had a positive median with variable delays.';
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
 const group=data.exposure[cost==='base'?'main':'stress'];
 $('raised').textContent='At main timing, '+group.map((tr,j)=>{
   const name=names[j+5];
   if(!tr.length)return name+' had no orders above 4×';
   const shared=tr.filter(t=>t[2]!==null);
   const counts=[['break','breakout'],['spike','spike'],['turn','reversal']].map(([k,l])=>{
     const n=tr.filter(t=>t[0]===k).length;
     return n?n+' '+l+(n===1?'':'s'):'';
   }).filter(Boolean).join(', ');
   return name+' exceeded 4× on '+tr.length+' orders ('+counts+'). '+tr.filter(t=>t[1]>0).length+' were profitable. The '+shared.length+' matched trades contributed '+money(shared.reduce((sum,t)=>sum+t[2],0))+' versus C04';
 }).join('. ')+'.';
 rows('quoteRows',i=>{
   const m=q(i),v=q(i,true);
   return cash(m.median)+td(m.median_trades)+td(pct(m.median_dd_pct))+td(ratio(v.positive,v.runs))+cash(v.median)+cash(v.worst)+td(pct(v.worst_dd_pct))+td(v.no_trades);
 });
 $('delayInfo').textContent='The main replay uses a 150 ms check and 250 ms transmission. The '+q(0,true).runs+' alternate schedules vary checks from 50–300 ms and transmission from 100–500 ms. All strategies use the same December 4–24, 2026 quotes.';
}
function markets(){
 const design=$('design').value,regime=$('regime').value;
 const bucket=sims[design+'|'+cost+'|'+regime];
 const a=bucket[pick].ahead[ref],b=bucket[ref].ahead[pick],total=bucket[pick].runs;
 $('matching').textContent='On the same '+total+' simulated price paths, '+names[pick]+' finished ahead of '+names[ref]+' on '+a+', behind on '+b+' and tied on '+(total-a-b)+'.';
 rows('simRows',i=>{
   const s=bucket[i];
   return td(ratio(s.positive,s.runs))+td(ratio(s.both,s.runs))+cash(s.median)+cash(s.worst)+td(pct(s.median_dd))+td(pct(s.max_dd))+td(i===4?'—':ratio(s.ahead_c04,s.runs))+td(i===0?'—':ratio(s.joint,s.runs))+td(dollar(s.max_flat))+td(s.inactive);
 });
 $('simNote').textContent=(design==='short'?'Five-session blocks use the full archive.':'Pairs of 21-session blocks use prices from July onward.')+' Each transformation reuses the same source draws. Both halves positive means net profit in each 21-session half on one account. Ahead of C04 counts a higher net, including a smaller loss. Better on both means higher net and lower drawdown on the same simulated path as J18.';
 const result=Math.max(...bucket.map(r=>r.max_flat));
 $('target').textContent='The highest balance with no open positions in this group was '+dollar(result)+'. '+(result>=4000?'At least one path touched the $4,000 goal.':'No path in this group touched the $4,000 goal.');
}
function restarts(){
 rows('windowRows',i=>{
   const v=w(i);
   return td(ratio(v.positive,v.runs))+td(ratio(v.both,v.runs))+cash(v.median)+cash(v.worst)+cash(v.best)+td(pct(v.worst_dd))+td(i===4?'—':ratio(rolling[cost][i].filter((r,j)=>r[2]<rolling[cost][4][j][2]).length,v.runs))+td(ratio(v.separate_wins,v.disjoint));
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
function effects(){
 const pairs=[
   [0,4,'Cut size'],
   [4,5,'Allow 4.8×'],
   [4,6,'Allow 12×'],
   [1,5,'vs fixed 4.8×'],
   [3,6,'vs fixed 12×'],
   [2,6,'vs earlier rule']
 ];
 const field=$('metric').value;
 const value=({net:i=>h(i).net,late:i=>h(i,'late').net,dd:i=>h(i).dd_pct,jump:loss,quote:i=>q(i).median,delay:i=>q(i,true).median,window:i=>w(i).median})[field];
 const low=field==='dd'||field==='jump',format=low?pp:money;
 const change=pairs.map(([a,b])=>value(b)-value(a));
 const max=Math.max(.01,...change.map(Math.abs));
 $('deltas').innerHTML=pairs.map(([a,b,label],i)=>{
    const v=change[i],state=v===0?'':(v>0)!==low?'pos':'neg';
    const width=(Math.abs(v)*50/max).toFixed(3)+'%';
    return '<button aria-pressed="'+(a===ref&&b===pick)+'" aria-label="'+names[b]+' versus '+names[a]+', '+format(v)+'">'+
       '<span>'+label+'<small>'+names[a]+' → '+names[b]+'</small></span>'+
       '<span class="track"><i class="'+state+'" style="width:'+width+';'+(v>=0?'left:50%':'right:50%')+'"></i></span>'+
       '<b class="'+state+'">'+format(v)+'</b></button>';
 }).join('');
 $('deltas').querySelectorAll('button').forEach((el,i)=>el.onclick=()=>{
   [ref,pick]=pairs[i];refresh();
   $('deltas').querySelector('[aria-pressed=true]').focus({preventScroll:true});
 });
 $('guide').textContent=(low?'Left means less risk. Differences are in percentage points.':'Right means higher net profit, in US dollars.')+
   (field==='jump'?' Jumps always use standard-cost holdings.':field==='window'||field==='delay'?' Each bar is the difference between two medians.':'')+
   ' Each account starts with the same $1,000.';
}
function timing(){
 $('partsRows').innerHTML=['base','late'].map(phase=>data.parts[cost+'|'+phase].map((parts,j)=>{
   const i=j+5,delta=h(i,phase).net-h(4,phase).net;
   const cell=([n,v])=>n?td(money(v)+' ('+n+')',v>0?'pos':v<0?'neg':''):td('—');
   return '<tr><th>'+names[i]+'</th>'+td(phase==='base'?'Full':'July restart')+
     ['break','spike','turn','other','added','removed'].map(k=>cell(parts[k])).join('')+cash(delta)+'</tr>';
 }).join('')).join('');
 const group=data.timing[cost];
 $('timingCost').textContent=(cost==='base'?'Standard':'Higher')+' costs';
 $('timingNote').textContent='Both limits use the same candle patterns. The '+group[0].runs+' comparison schedules use random timing with a '+pct(100*group[0].rate)+' chance per eligible opportunity in July–December.';
 $('timingRows').innerHTML=group.map((r,j)=>{
   const i=j+5;
   return '<tr class="'+(i===pick?'selected':i===ref?'compared':'')+'"><th><button class="adaptive">'+names[i]+'</button></th>'+cash(r.actual)+cash(r.median)+cash(r.actual-r.median)+td(ratio(r.actual_ahead,r.runs))+td(money(r.worst)+' to '+money(r.best))+td(pct(r.actual_dd_pct)+' vs '+pct(r.median_dd_pct))+td(r.actual_boosted+' vs '+r.median_boosted)+'</tr>';
 }).join('');
 $('timingRows').querySelectorAll('tr').forEach((tr,j)=>tr.onclick=()=>{
   ref=4;pick=j+5;refresh();
   $('timingRows').querySelector('.selected button').focus({preventScroll:true});
 });
}
function refresh(){
 $('pick').value=String(pick);$('ref').value=String(ref);
 each('[data-cost]',b=>b.setAttribute('aria-pressed',b.dataset.cost===cost));
 compare();table();stress();executions();restarts();markets();timing();effects();
}
$('signals').textContent=data.rule;
for(const i of indices())for(const id of ['pick','ref'])$(id).add(new Option(label(i),String(i)));
for(const name of regimes)$('regime').add(new Option(name==='All'?'All markets':name,name));
$('regime').value='All';
$('pick').onchange=()=>change(+$('pick').value);
$('ref').onchange=()=>{const v=+$('ref').value;if(v===pick)pick=ref;ref=v;refresh()};
$('metric').onchange=effects;$('sort').onchange=refresh;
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
refresh();
</script></body></html>"""


if __name__ == "__main__":
    (DOC/"index.html").write_text(render(),encoding="utf-8")
