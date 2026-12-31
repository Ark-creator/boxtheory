"""Build the offline U04, G15, G15D4 and selected adaptive model dashboard."""
import csv
import json
import math
import re
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend as model

DOC = model.DOC
PROFILES = ("P20", "P35", "P40")
COSTS = ("base", "stress")
PHASES = ("older", "early", "late", "base", "stress")
BRANCHES = ("drive", "swing", "shock", "mixed")
CONTRIBUTIONS = tuple(f"{name}_{field}" for name in BRANCHES for field in ("trades", "net"))
STATS = ("runs profitable both_positive median average p05 p95 worst best "
         "median_dd max_dd dd20 dd30 hit_4x").split()


def values(row, keys):
    result = {k: float(row[k]) for k in keys}
    if not all(math.isfinite(x) for x in result.values()):
        raise ValueError("A required measurement is missing or nonfinite")
    return result


def followup_data(selected, prefix="followup"):
    history = read(prefix+"-history",optional=True)
    quotes = read(prefix+"-quotes",optional=True)
    paths = read(prefix+"-summary",optional=True)
    gaps = read("gaps/"+prefix,optional=True)
    if not all((history,quotes,paths,gaps)):
        return None
    rows = []
    names = (selected+"D1", selected, "J17") if prefix=="followup" else (selected+"D1", "G15D4", selected, "J18")
    for m in names:
        hist, = [r for r in history if r["model"]==m and r["phase"]=="base" and r["profile"]=="P35"]
        main, = [r for r in quotes if r["model"]==m and r["scenario"]=="main" and r["profile"]=="P35"]
        delays = [float(r["net"]) for r in quotes if r["model"]==m and r["scenario"]=="jitter" and r["profile"]=="P35"]
        simulated = {r["cost"]:values(r,("runs","median","both_positive")) for r in paths
                     if r["model"]==m and r["regime"]=="All"}
        rows.append(dict(name="Capped U04" if m.endswith("D1") else m,
                         history=values(hist,("trades","net","dd_pct")),quotes=float(main["net"]),
                         delays=median(delays),simulated=simulated))
    loss, = [float(r["max_loss_pct"]) for r in gaps if r["code"]==names[-1]+"-P35" and float(r["jump_pct"])==2]
    return dict(rows=rows,loss=loss)


def render(history, summary, results, selected, *, fixed=(), quotes=(), gaps=(), windows=(), delays=(), rule=None,
           longer=(), removals=(), diagnostics=(), followup=None, exits=None):
    summary = list(summary)
    models = ["U04", "G15", "G15D4", selected]
    if not re.fullmatch(r"J[0-9]+",selected) or {r["model"] for r in summary} != set(models):
        raise ValueError("Expected U04, G15, G15D4 and the selected J model")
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

    history = list(history)
    fields = "sessions trades buys sells balance net dd_pct peak_gross peak_risk trail_updates"
    if history and "active_sessions" in history[0] and "discounted" in history[0]:
        fields += " active_sessions discounted"
    if history and "drive_trades" in history[0]:
        fields += " "+" ".join(CONTRIBUTIONS)
    archive = index(history,["phase"],PHASES,fields.split())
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
        if r["model"]==selected and "drive_trades" in r:
            parts = values(r, CONTRIBUTIONS)
            if (sum(parts[b+"_trades"] for b in BRANCHES)!=a["trades"]
                    or abs(sum(parts[b+"_net"] for b in BRANCHES)-a["net"])>.011):
                raise ValueError("Trade mix does not reconcile with the selected account")
            a.update(parts)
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
        delays=replay(delays, "runs median positive", lambda r:r["scenario"]=="jitter"),
        gap=replay(gaps, "max_loss_pct", lambda r:float(r["jump_pct"])==2.0))
    quotes = list(quotes)
    metrics = "paths median positive both_positive median_dd_pct median_trades"
    if quotes and "no_trades" in quotes[0]:
        metrics += " no_trades"
    samples["blocks"] = sorted({int(r.get("block",0)) for r in quotes if int(r.get("block",0))})
    for timing in ("main","jitter"):
        for block in (0,*samples["blocks"]):
            key = timing if not block else f"{timing}{block}"
            samples[key] = replay(quotes, metrics,
                                  lambda r:r["scenario"]==timing and int(r.get("block",0))==block)
    samples["restarts"] = {}
    samples["followup"] = followup
    samples["exits"] = exits
    cap = selected+"D1-P35"
    samples["capHistory"] = {r["phase"]:values(r,("net","dd_pct","trades")) for r in removals if r["code"]==cap}
    samples["capMarkets"] = {r["cost"]:values(r,STATS) for r in diagnostics
                             if r["code"]==cap and r["regime"]=="All"}
    if samples["capMarkets"] and (set(samples["capMarkets"])!=set(COSTS) or
            any(samples["capMarkets"][c]["runs"]!=stats["All|"+c][0]["runs"] for c in COSTS)):
        raise ValueError("Incomplete capped U04 comparison")
    samples["longer"] = []
    if longer:
        lookup = {(r["model"], r["regime"], r["cost"]):r for r in longer}
        if len(lookup)!=len(longer) or len(lookup)!=len(models)*len(groups):
            raise ValueError("Incomplete longer-block results")
        for m in models:
            good = sum(all(float(lookup[m,name,c]["median"])>0 for c in COSTS) for name in regimes)
            for c in COSTS:
                row = values(lookup[m,"All",c], "runs profitable both_positive median median_dd max_dd inactive".split())
                weak = min(regimes,key=lambda name:float(lookup[m,name,c]["median"]))
                samples["longer"].append(dict(model=m,cost=c,positive=good,weak=weak,
                                              low=float(lookup[m,weak,c]["median"]),**row))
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
                  longer=read("long-summary",optional=True),
                  followup=followup_data(selected),
                  exits=followup_data(selected,"exits"),
                  removals=read("removals",optional=True),diagnostics=read("diagnostic-summary",optional=True),
                  fixed=read("quotes/fixed",optional=True),
                  delays=read("quotes/historical-summary",optional=True),
                  quotes=read("quotes/summary",optional=True),
                  gaps=read("gaps/summary",optional=True),windows=read("window-summary",optional=True),rule=rule)
    (DOC/"index.html").write_text(page,encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Risk and profit comparison</title>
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
.tight td,.tight th{padding:5px 6px}
.note{font-size:12px;margin-top:9px}
.row{margin:9px 0 4px;gap:6px;font-size:13px}
select{max-width:100%}
.legend{gap:16px;font-size:13px;margin-top:10px}
footer{padding:12px 4px;font-size:13px;color:var(--sub)}
@media(max-width:1140px){.grid{grid-template-columns:1fr}main{max-width:940px}}
@media(max-width:580px){main{padding:13px 9px}section{padding:12px}table,.list button{font-size:13px}.controls{font-size:13px}.controls button{padding:6px}.legend{gap:10px}td,th{padding:6px 4px}#cursor{font-size:12px}}

.controls{margin:14px 0 10px}
#riskHint{font-size:13px;margin-left:auto}
#headlines{background:#183d3b;border-radius:11px;margin-bottom:14px;padding:14px 17px;color:white}
#headlines h2{font-size:16px}
#headlines .bar{font-size:13px;color:#deeee8}
#metrics td,#metrics th{border-color:#365b56;padding:5px 10px}
#metrics td{font-weight:530}
#metrics .band{text-align:center;background:#244b48;border-left:1px solid #507370}
#metrics .archive{background:#355b58;color:#fff}
#metrics td.cut{border-left:1px solid #4a6d69}
#metrics .ratio{display:flex;align-items:center;justify-content:flex-end;gap:6px}
#metrics .ratio b{width:45px;height:6px;display:inline-block;background:#486864;border-radius:3px}
#metrics .ratio i{height:100%;display:block;background:#dcb672;border-radius:3px}
#metrics .coverage span{max-width:46px}
#metrics .low{color:#f8c8af}
#metrics .archive{border-top-left-radius:5px}
#metrics tr .cut{border-left:1px solid #4f6c66}
#metrics td,#metrics th{padding-inline:7px}
#standout{color:#fff;font-size:14px;margin:4px 0 8px}
#weakest{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:9px 0}
#weakest button{font-size:12px;background:#f8faf8;padding:3px 6px}
#weakest button:hover{background:#e5efeb}
#history .retained td{font-weight:600}
#history .retained .positive{color:var(--green)}
#historicSummary{font-size:14px;margin:6px 0;color:#264d47}
#metrics th{color:#e4f2f0}
#metrics .candidate{background:#2c504e}
#metrics th:first-child,#metrics td:first-child{padding-left:5px;position:sticky;left:0;background:#183d3b}
#metrics .candidate th:first-child{background:#2c504e}
#metrics td:last-child{padding-right:5px}
#metrics button{background:transparent;color:#fff;padding:2px 5px;border-color:transparent;text-decoration:underline;text-underline-offset:3px}
#metrics button:hover{border-color:#a6c6be}
#metrics td.place{color:#c7f5e5}
#metrics .low{color:#ffd2b9}
#metrics .coverage{display:flex;align-items:center;gap:10px;justify-content:end}
#metrics .coverage span{display:inline-block;width:65px;background:#52706e;height:7px;border-radius:6px;overflow:hidden}
#metrics .coverage i{display:block;background:#88e5cb;height:100%}
#hFooter{margin-top:8px;color:#d0e4e1;font-size:12px}
.tabs{display:flex;align-items:center;flex-wrap:wrap;gap:4px;margin:14px 0}
.tabs button{background:none;border:0;padding:7px 12px;border-radius:8px;font-size:14px;color:var(--sub)}
.tabs button[aria-pressed=true]{background:#e1eae5;color:#163633}
[hidden]{display:none!important}
#regimes td.positive{color:#075d47;background:#e5f4ee}
#regimes td.loss{color:#923e26;background:#f9ece6}
#regimes td.active{font-weight:680;box-shadow:inset 0 -2px #94afaa}
#regimes .chosen td{font-weight:680}
#lists th.pair{background:#f4f1fa;color:#56428e;text-align:center}
#lists th.ref{background:#eaf2ee;color:#245047;text-align:center}
#lists th.axis{background:#f7f8f7;color:var(--sub)}
#lists tr>:first-child{position:sticky;left:0;background:white}
#lists tr.chosen th{background:#e5f1ea;box-shadow:inset 3px 0 var(--green)}
#lists thead th{padding:4px 5px}
#evidence .subgroup{color:#574797;text-align:center;background:#f1eff7}
#evidence .historical{background:#eef6f3;color:#126658;text-align:center}
#evidence td.split{border-left:1px solid #cadad5}
#compare,#history,#evidence{margin-top:8px}
#summaryCopy{font-size:14px;color:#1e4441}
#stressNote{margin-top:8px;font-size:13px}
#scope{padding:4px 8px;border-left:3px solid #765eb3;font-size:14px;color:#2f4656;background:#f5f2fa;margin:6px 0 8px}
.label{display:flex;align-items:center;gap:5px;color:var(--sub);font-size:13px;flex-wrap:wrap}
#history{margin-bottom:14px}
#history td,#history th{padding:5px 8px}
#history .wrap{margin-top:7px}
#history .base{background:#f4f7f1}
#history .changes{background:#e7f4eb;color:#086553}
#history th.together{background:#eef6f3;text-align:center;color:var(--green)}
#history th.new{background:#f4f1fa;color:var(--violet)}
td.split{border-left:1px solid var(--line)}
#regimes .flag{display:inline-block;padding:1px 6px;border-radius:6px}
.up{color:#0c6554;background:#e7f4eb}
.down{color:#9c3a2b;background:#fceee6}
#regimes td,#regimes th{padding:4px 5px}
#regimes th{white-space:normal}
#compare{margin-top:14px}
#compare th,#compare td{padding:5px 8px}
#tiers .focus>*{background:#f0f6f3}
#tiers button{font-size:13px;font-weight:640}
#tiers .focus button{background:#173d3c;color:white}
#tiers .base th{border-left:3px solid #0b7f69}
#tiers .alternative th{border-left:3px solid #9a661d}
#tiers .filtered th{border-left:3px solid #51759d}
#tiers .updated th{border-left:3px solid var(--violet)}
#history .together.plain{color:#41678f;background:#eef4f8}
#history .together.control{color:#865618;background:#faf4e9}
#history td,#history th{padding:6px 6px}
#history th.sel{box-shadow:inset 0 -2px var(--green)}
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
#blockTable .pick{background:#f4f1fa}
#capBox,#exploration,#exitBox{margin-top:15px;padding-top:12px;border-top:1px solid #bfd4cc}
#followRows tr:last-child,#exitRows tr:last-child{background:#fff5e4}
#capResults tr:nth-child(3n){background:#f4f1fa}
#capResults tr:nth-child(3n+2){background:#f1f6f3}
#blockTable tbody tr:nth-child(even) td,#blockTable tbody tr:nth-child(even) th{border-bottom-color:#adbfb9}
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
@media(max-width:1140px){#riskHint{margin:0}#diag{max-width:570px;margin:auto}}
@media(max-width:620px){#headlines{padding:10px 12px}#metrics td,#metrics th{padding:5px 6px}#regimes th{min-width:108px}.list button{padding:4px 1px}#regimes td{font-size:13px}.tabs button{padding:6px 8px}.controls{display:grid;grid-template-columns:auto 1fr;justify-items:start}#riskHint{grid-column:1/-1}}
</style></head>
<body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b><nav>
<a href="REPORT.md">Report</a><a href="PLAN.md">Rule changes</a><a href="quotes/QUOTES.md">Quote tests</a><a href="gaps/GAPS.md">Gap risk</a>
</nav></header>
<h1>How much of U04’s profit survives lower exposure?</h1>
<p id="intro"></p>
<details><summary>How the strategies differ</summary><p id="policy"></p><a href="PLAN.md">Study rules and costs</a></details>
<div class="controls">
<b>Compare with</b>
<div role="group" aria-label="Benchmark"><button data-ref="0">U04</button><button data-ref="1">G15</button><button data-ref="2">G15D4</button></div>
<b>Max risk per trade</b>
<div role="group" aria-label="Maximum planned risk per ticket"><button data-risk="0">2%</button><button data-risk="1">3.5%</button><button data-risk="2">4%</button></div>
<b>Replay costs</b>
<div role="group" aria-label="Main history and simulated market costs"><button data-cost="0">Base</button><button data-cost="1">Higher</button></div>
<p id="riskHint"></p></div>
<div id="headlines" aria-live="polite"><div class="bar"><h2 id="hTitle"></h2><span id="hOrder"></span></div>
<p id="standout"></p>
<div class="wrap" tabindex="0" aria-label="Historical profit retained and simulated performance"><table id="metrics"></table></div>
<p id="hFooter">Profit retained compares each strategy’s historical net with U04 at the same risk and cost. A market counts if median net exceeds $0 at both costs. Each simulated path spans two 21-session halves. DD means maximum equity drawdown.</p></div>
<details id="screen"><summary id="pass"></summary><div id="criteria" class="groups"></div><p id="stressNote"></p></details>
<nav class="tabs" aria-label="Views"><button data-pane="marketPane" aria-pressed="true">Market conditions</button><button data-pane="history">MT5 history · J17 and J18</button><button id="longTab" data-pane="longer" hidden>21-session price blocks</button><button data-pane="evidence">Recorded and resampled quotes</button><button data-pane="compare">Risk and $4,000 goal</button></nav>
<section id="longer" hidden>
<div class="bar"><h2>July onward · Fixed 3.5% risk ceiling</h2><a href="long-summary.csv">All market types</a></div>
<p id="blockNote"></p>
<div class="wrap" tabindex="0" aria-label="Paired 21-session blocks at 3.5% risk"><table id="blockTable">
<thead><tr><th>Strategy</th><th>Costs</th><th>Positive at both costs</th><th>Lowest market median</th><th>Median net</th><th>Profitable</th><th>Both halves</th><th>No trades</th><th>Median DD</th><th>Worst DD</th></tr></thead>
<tbody id="longRows"></tbody></table></div>
<p class="note">Each simulated account joins two non-overlapping 21-session segments. The same draws recur across market types. This separate test always shows both cost levels and leaves the main research checks unchanged.</p>
</section>
<section id="history" hidden><div class="bar"><h2>Historical MT5 candles</h2><label class="label">Show <select id="hMetric">
<option value="net">Net profit and drawdown</option><option value="retention">Profit retained vs U04</option><option value="size">Trades and exposure</option></select></label></div>
<p id="historicSummary"></p>
<div class="wrap" tabindex="0" aria-label="Historical samples by strategy"><table id="archive"></table></div>
<p class="note" id="hInfo"></p>
<div id="capBox" hidden>
<div class="bar"><h2>What did the 4× limit alone change?</h2><a href="diagnostic-summary.csv">Diagnostic results</a></div>
<p class="note">This separate test uses a fixed 3.5% risk ceiling. Capped U04 changes only the maximum gross position value at entry. The historical figures use the full replay. Simulated results use all 42-session paths.</p>
<div class="wrap" tabindex="0" aria-label="U04 gross limit comparison"><table><thead><tr><th>Costs</th><th>Strategy</th><th>Historical net</th><th>Max DD</th><th>Trades</th><th>Simulated median</th><th>Both halves</th><th>Median DD</th><th>Worst DD</th></tr></thead><tbody id="capResults"></tbody></table></div>
<p id="capNote" class="note"></p></div>
<div id="exploration" hidden>
<div class="bar"><h2>Exploratory J17 follow-up · 3.5% only</h2><a href="FOLLOWUP.md">Follow-up rules</a></div>
<p class="note" id="followNote"></p>
<div class="wrap" tabindex="0" aria-label="Separate exploratory results">
<table><thead><tr><th>Strategy</th><th>Trades</th><th>Historical net</th><th>Max DD</th><th>Quote net</th><th>Variable median</th><th>Base median</th><th>Higher-cost median</th><th>Both halves · Base</th></tr></thead>
<tbody id="followRows"></tbody></table></div></div>
<div id="exitBox" hidden>
<div class="bar"><h2>Exploratory J18 exits · 3.5% only</h2><a href="EXITS.md">Exit rules</a><a href="exits-window-summary.csv">42-session restarts</a></div>
<p class="note" id="exitNote"></p>
<div class="wrap" tabindex="0" aria-label="Separate exploratory exit test">
<table><thead><tr><th>Strategy</th><th>Trades</th><th>Historical net</th><th>Max DD</th><th>Quote net</th><th>Variable median</th><th>Base median</th><th>Higher-cost median</th><th>Both halves · Base</th></tr></thead>
<tbody id="exitRows"></tbody></table></div></div>
</section>
<section id="evidence" hidden><div class="bar"><h2>Quote replay and resamples</h2>
<label class="label">Resampled timing <select id="timing"><option value="main">Main</option><option value="jitter">Variable delays</option></select></label>
<label class="label">Block size <select id="block"><option value="">Combined</option></select></label></div>
<p id="sampleNote"></p>
<div class="wrap" tabindex="0" aria-label="Execution evidence"><table id="replays"></table></div>
<p id="idle" hidden></p>
<p class="note">The resamples reuse all 15 recorded days, with each day appearing at most four times per path. Changing their order can alter entry signals and sizing. Timing and block controls apply only to the resamples. <a href="quotes/QUOTES.md">Quote methods</a></p>
</section>
<div class="grid" id="marketPane">
<section>
<div class="bar"><h2>Simulated markets</h2>
<label class="label">Compare <select id="metric"><option value="median">Median net</option>
<option value="both_positive">Both halves profitable</option>
<option value="profitable">Profitable at end</option><option value="average">Average net</option>
<option value="p05">5th percentile net</option><option value="worst">Lowest net</option><option value="median_dd">Median drawdown</option>
<option value="max_dd">Worst drawdown</option><option value="dd20">Drawdown ≥ 20%</option></select></label></div>
<p id="summaryCopy"></p><div id="weakest"></div>
<div class="wrap" tabindex="0" aria-label="Comparison across market designs"><table id="lists" class="list">
<thead id="columns"></thead>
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
<p id="scope"></p><p id="paired"></p>
<svg id="diag" role="img" aria-label="Matched results on the same simulated price paths"></svg>
<p class="note" id="axisHint"></p>
<div class="bar"><select id="path" aria-label="Price path"></select>
<div class="row"><button data-find="loss">Lowest net</button><button data-find="gain">Highest net</button><button data-find="dd">Worst DD</button></div></div>
<p id="point"></p>
<div class="wrap" tabindex="0" aria-label="Details of matched accounts"><table id="details" class="tight"></table></div>
<details id="tradeMix" hidden><summary id="mixTitle"></summary>
<div class="wrap" tabindex="0" aria-label="Selected strategy contribution by entry type"><table class="tight">
<thead><tr><th>Entry type</th><th>Trades</th><th>Path net</th><th>Avg trades</th><th>Avg net</th></tr></thead>
<tbody id="mixRows"></tbody></table></div>
<p class="note">Averages include all paths in the selected market, even those with no trades. The four branches share one account.</p></details>
</section>
</div>
<section id="compare" hidden><div class="bar"><h2 id="compareTitle"></h2><a href="summary.csv">All summaries</a></div>
<p>Compare all models on the same market paths. The lower tail is the 5th percentile of net profit. Drawdown includes open trades. Trades are the average count per path.</p>
<div class="wrap" tabindex="0" aria-label="Outcomes by risk setting"><table>
<thead><tr><th>Max risk</th><th>Strategy</th><th>Profitable</th><th>Both halves</th><th>Median net</th><th>Lower tail</th><th>Best net</th><th>Avg trades</th><th>No trades</th><th>Worst DD</th><th>DD ≥ 20%</th><th>Hit $4k</th></tr></thead>
<tbody id="tiers"></tbody></table></div>
<p id="quote"></p>
</section>
<footer>Each simulated path spans 42 sessions. A positive half means a profit over 21 sessions on a continuous account. Simulations share source data. They cannot establish future probabilities. The strategy was developed on these archives. No live trades. &nbsp;
<a href="history.csv">Historical replays</a> · <a href="results.csv">Paired results</a> · <a href="quotes/QUOTES.md">Separate quote tests</a></footer>
</main>
<script>
'use strict';
const {models,rule,samples,markets,history:archive,stats,paths}=__DATA__;
const width=models.length,last=width-1,model=models[last];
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
const bundle=(g,i=risk)=>g.slice(i*width,(i+1)*width);
const compare=(g,i=risk)=>[g[i*width+ref],g[i*width+last]];
const pair=p=>compare(p.data,cost*profiles.length+risk);
const accounts=p=>bundle(p.data,cost*profiles.length+risk);
const picked=()=>width*risk+last;
const retained=(net,benchmark)=>benchmark>0?(100*net/benchmark).toFixed(1)+'%':'—';
const means=(rows,index)=>rows.reduce((sum,r)=>sum+r[index],0)/rows.length;
const diff=(x,low=false)=>x===0?'':(x>0)!==low?'up':'down';
function historyTable(){
 const size=$('hMetric').value==='size';
 const labels={older:'2025 · Development',early:'Feb–Jun · Development',late:'Jul–Dec · Restart',base:'Feb–Dec 2026',stress:'2026 · Higher costs'};
 const base=bundle(archive.base);
 if(samples.capHistory.base&&samples.capHistory.stress&&samples.capMarkets.base&&samples.capMarkets.stress){
   $('capBox').hidden=false;
   $('capResults').innerHTML=costs.map((c,k)=>{
     const phase=k?'stress':'base',hist=bundle(archive[phase],1),sim=bundle(byCost(0,k),1);
     return [['U04',hist[0],sim[0]],['Capped U04',samples.capHistory[phase],samples.capMarkets[c]],[model,hist[last],sim[last]]].map(([name,h,r])=>
       '<tr><th>'+(k?'Higher':'Base')+'</th>'+td(name)+dollars(h.net)+td(pct(h.dd_pct))+td(h.trades)+dollars(r.median)+td(fmt(r.both_positive,r.runs))+td(pct(r.median_dd))+td(pct(r.max_dd))+'</tr>').join('');
   }).join('');
   const cap=samples.capHistory.base,x=bundle(archive.base,1)[last];
   $('capNote').textContent='At base costs, '+model+' changed historical net by '+sign(x.net-cap.net)+' and maximum drawdown by '+pp(x.dd_pct-cap.dd_pct)+' relative to capped U04.';
 }
 $('historicSummary').textContent=model+' vs U04 over '+base[0].sessions+' sessions at base costs · '+sign(base[last].net-base[0].net)+' net change · '+pp(base[last].dd_pct-base[0].dd_pct)+' maximum DD change';
 if($('hMetric').value==='branches'){
   const names=['drive','swing','shock','mixed'];
   $('archive').innerHTML='<thead><tr><th>Replay · '+model+'</th>'+names.map(b=>'<th class="together" colspan="2">'+b[0].toUpperCase()+b.slice(1)+'</th>').join('')+'<th>Total</th></tr><tr><th></th>'+'<th>Trades</th><th>Net</th>'.repeat(names.length)+'<th>Net</th></tr></thead><tbody>'+
     Object.entries(labels).map(([phase,label])=>{
       const r=archive[phase][picked()];
       return '<tr><th>'+label+'</th>'+names.map(b=>td(r[b+'_trades'],'split')+dollars(r[b+'_net'])).join('')+dollars(r.net)+'</tr>';
     }).join('')+'</tbody>';
   $('hInfo').textContent='Each order belongs to one branch at submission. These trades share the same account. Disabling a branch would also change later trade sizes and eligibility.';
   return;
 }
 if($('hMetric').value==='retention'){
    const head='<thead><tr><th>Historical replay</th><th>U04 net</th>'+models.slice(1).map(m=>'<th colspan="3" class="together '+(m===model?'new':'')+'">'+m+'</th>').join('')+'</tr><tr><th></th><th></th>'+'<th>Net</th><th>Retained</th><th>DD change</th>'.repeat(last)+'</tr></thead>';
    $('archive').innerHTML=head+'<tbody>'+Object.entries(labels).map(([phase,label])=>{
       const [u,...rest]=bundle(archive[phase]);
       return '<tr class="'+(phase==='base'?'retained base':'')+'"><th>'+label+'</th>'+dollars(u.net)+rest.map(r=>td(sign(r.net),'split '+tone(r.net))+td(retained(r.net,u.net))+td(pp(r.dd_pct-u.dd_pct),tone(u.dd_pct-r.dd_pct))).join('')+'</tr>';
    }).join('')+'</tbody>';
    $('hInfo').textContent='Retained profit divides net profit by U04 net for the same period. A dash means U04 earned no positive net. Drawdown change is measured in percentage points versus U04. Lower values mean less drawdown.';
    return;
 }
 if($('hMetric').value==='activity'){
   const header='<thead><tr><th>Period</th>'+models.map((m,i)=>'<th colspan="3" class="together '+['','control','plain','new'][i]+'">'+m+'</th>').join('')+'</tr>'+
     '<tr><th></th>'+'<th>Active days</th><th>Trades</th><th>Stop moves</th>'.repeat(width)+'</tr></thead>';
   $('archive').innerHTML=header+'<tbody>'+Object.entries(labels).map(([p,label])=>'<tr><th>'+label+'</th>'+
      bundle(archive[p]).map(r=>td(fmt(r.active_sessions,r.sessions),'split')+td(r.trades)+td(r.trail_updates)).join('')+'</tr>').join('')+'</tbody>';
   const full=archive.base[picked()];
   $('hInfo').textContent='Active days have at least one new trade. Stop moves count every trailing update. In the full replay, '+model+' reduced its risk and exposure limits on '+full.discounted+' of '+full.trades+' entries.';
   return;
 }
 if($('hMetric').value==='windows'){
   const header='<thead><tr><th>Period</th><th>Costs</th>'+models.map((m,i)=>'<th colspan="3" class="together '+['','control','plain','new'][i]+'">'+m+'</th>').join('')+'</tr>'+
     '<tr><th></th><th></th>'+'<th>Median net</th><th>Profitable</th><th>Separate wins</th>'.repeat(width)+'</tr></thead>';
   $('archive').innerHTML=header+'<tbody>'+Object.entries(samples.restarts).map(([name,rows])=>{
     const [phase,rate]=name.split('|');
     return '<tr><th>'+labels[phase]+'</th>'+td(rate==='base'?'Base':'Higher')+bundle(rows).map(r=>td(sign(r.median),'split '+tone(r.median))+td(fmt(r.profitable,r.runs))+td(fmt(r.separate_wins,r.separate))).join('')+'</tr>';
   }).join('')+'</tbody>';
   $('hInfo').textContent='Each 42-session account starts at $1,000. Profitable counts all overlapping starts. Separate wins counts only starts spaced 42 sessions apart. The three periods use the same archives as the continuous replays.';
   return;
 }
 const title=size?'<th>Trades</th><th>Peak risk</th><th>Peak gross</th>':'<th>Net</th><th>Max DD</th>';
 const head='<thead><tr><th colspan="2"></th>'+models.map((k,i)=>'<th class="together '+(i===ref?'sel ':'')+['','control','plain','new'][i]+'" colspan="'+(size?3:2)+'">'+k+'</th>').join('')+'<th class="together" colspan="2">vs '+models[ref]+'</th></tr><tr><th>Sample</th><th>Sessions</th>'+title.repeat(width)+(size?'<th>Trades</th><th>Gross</th>':'<th>Net</th><th>DD</th>')+'</tr></thead>';
 const x=v=>v.toFixed(2)+'×';
 $('archive').innerHTML=head+'<tbody>'+Object.entries(labels).map(([phase,label])=>{
   const [a,b]=compare(archive[phase]),n=b.net-a.net,dd=b.dd_pct-a.dd_pct;
   const cells=bundle(archive[phase]).map(r=>size?td(r.trades,'split')+td(pct(r.peak_risk))+td(x(r.peak_gross)):td(sign(r.net),'split '+tone(r.net))+td(pct(r.dd_pct))).join('');
   const cls=n>0&&dd<0?'changes':'';
   return '<tr class="'+(phase==='base'?'base':'')+'"><th>'+label+'</th>'+td(a.sessions)+cells+
     (size?td(b.trades-a.trades,'split')+td(x(b.peak_gross-a.peak_gross)):td(sign(n),'split '+cls)+td(pp(dd),cls))+'</tr>';
 }).join('')+'</tbody>';
 $('hInfo').textContent=size?'Peak risk is planned risk per order. Peak gross compares position value with the sizing basis at entry. Changes compare '+model+' with '+models[ref]+'.':
 'DD means maximum equity drawdown, including open trades. Changes compare '+model+' with '+models[ref]+' in dollars and percentage points. Green cells mark higher profit with lower drawdown. These dates overlap and have informed earlier research.';
}
function pane(name){
 each('[data-pane]',b=>{
    const active=b.dataset.pane===name;
    b.setAttribute('aria-pressed',active);$(b.dataset.pane).hidden=!active;
 });
 if(name==='marketPane')scatter();
}
const byCost=(i,c)=>stats[markets[i]+'|'+costs[c]];
const bothCosts=(i,n)=>[byCost(i,0)[n],byCost(i,1)[n]];
const coverage=n=>markets.slice(1).filter((m,i)=>bothCosts(i+1,n).every(r=>r.median>0)).length;
const countMarkets=markets.length-1;
const marketOrder=n=>markets.slice(1).map((_,i)=>i+1).sort((a,b)=>set(a)[n].median-set(b)[n].median);
function choose(next){
 if(next)current=groups[next].find(p=>current&&p.draw===current.draw)||null;
 market=next;refresh();pane('marketPane');
 $('regimes').querySelector('.chosen button').focus({preventScroll:true});
}
function highlights(){
 const rows=bundle(set(0)),rate=cost?'Higher':'Base';
 const hist=bundle(archive[cost?'stress':'base']),u=hist[0],candidate=hist[last];
 $('hTitle').textContent='Historical and simulated results';
 $('hOrder').textContent=profiles[risk]+' risk ceiling · '+rate+' costs · $1,000 per account';
 $('standout').textContent=model+' earned '+sign(candidate.net)+' in the historical replay'+(u.net>0?', retaining '+retained(candidate.net,u.net)+' of U04’s net':'')+'. Its median 42-session simulated net was '+sign(rows[last].median)+'.';
 $('metrics').innerHTML='<thead><tr><th></th><th colspan="3" class="band archive">MT5 candles · '+u.sessions+' sessions</th><th colspan="6" class="band">'+rows[0].runs+' simulated paths · 42 sessions each</th></tr>'+
   '<tr><th>Strategy</th><th>Net</th><th>U04 retained</th><th>Max DD</th><th>Median net</th><th>Markets at both costs</th><th>Both halves profitable</th><th>Median DD</th><th>Worst DD</th><th>Hit $4k</th></tr></thead><tbody>'+
   rows.map((r,j)=>{
     const n=width*risk+j,total=coverage(n),h=hist[j],frac=u.net>0?Math.max(0,h.net/Math.max(...hist.map(r=>r.net))):0;
     const bar='<div class="coverage"><span><i style="width:'+100*total/countMarkets+'%"></i></span>'+fmt(total,countMarkets)+'</div>';
     const hold='<span class="ratio"><b><i style="width:'+100*frac+'%"></i></b>'+retained(h.net,u.net)+'</span>';
     return '<tr class="'+(j===last?'candidate':'')+'"><th>'+models[j]+'</th>'+td(sign(h.net),'cut '+(h.net<0?'low':'place'))+td(hold)+td(pct(h.dd_pct))+
       td(sign(r.median),'cut '+(r.median<0?'low':'place'))+td(bar)+td(fmt(r.both_positive,r.runs))+td(pct(r.median_dd))+td(pct(r.max_dd))+td(r.hit_4x)+'</tr>';
   }).join('')+'</tbody>';
 $('weakest').innerHTML=[ref,last].map(j=>{
    const n=width*risk+j,weak=marketOrder(n)[0];
    return '<button data-weak="'+weak+'">'+models[j]+' low · '+esc(title(weak))+' · '+sign(set(weak)[n].median)+'</button>';
 }).join('');
 each('[data-weak]',b=>b.onclick=()=>choose(Number(b.dataset.weak)));
 $('riskHint').textContent=(risk?'4%':'3%')+' combined and daily budgets · '+(cost?'$0.32 spread, double fees and slippage':'$0.22 spread, standard fees and slippage');
 each('[data-ref]',b=>b.setAttribute('aria-pressed',Number(b.dataset.ref)===ref));
 each('[data-risk]',b=>b.setAttribute('aria-pressed',Number(b.dataset.risk)===risk));
 each('[data-cost]',b=>b.setAttribute('aria-pressed',Number(b.dataset.cost)===cost));
}
function scenarios(){
 const k=$('metric').value,count=['profitable','both_positive','dd20'].includes(k),dd=k.endsWith('_dd'),low=dd||k==='dd20';
 const order=marketOrder(picked());
 const format=r=>count?fmt(r[k],r.runs):dd?pct(r[k]):sign(r[k]);
 const delta=x=>dd?pp(x):count?(x>0?'+':'')+x:sign(x);
 const headers='<th>Base</th><th>Higher</th>';
 $('columns').innerHTML='<tr><th>Market</th><th colspan="2" class="ref">'+models[ref]+'</th><th colspan="2" class="pair">'+model+'</th><th>Change</th></tr><tr><th></th>'+headers.repeat(2)+'<th class="axis">'+(cost?'Higher':'Base')+' costs</th></tr>';
 $('regimes').innerHTML=[0,...order].map(i=>{
   const [a,b]=compare(set(i)),change=b[k]-a[k];
   const cells=[ref,last].map(j=>bothCosts(i,width*risk+j).map((r,c)=>{
     const tone=count||dd?'':r[k]<0?'loss':r[k]>0?'positive':'';
     return td(format(r),tone+(c===cost?' active':'')+(c===0?' split':''));
   }).join('')).join('');
   return '<tr class="'+(market===i?'chosen':'')+'" data-index="'+i+'"><th><button aria-pressed="'+(market===i)+'">'+esc(title(i))+'</button></th>'+cells+
     td('<span class="flag '+diff(change,low)+'">'+delta(change)+'</span>')+'</tr>';
 }).join('');
 each('[data-index]',r=>r.onclick=()=>choose(Number(r.dataset.index)));
 $('summaryCopy').textContent='Choose a market. The lowest '+model+' median net at '+(cost?'higher':'base')+' costs comes first.';
 $('rInfo').textContent='Change compares '+model+' with '+models[ref]+' at the selected cost. Green marks improvement. '+(count?'Values count paths.':dd?'Lower drawdown is better.':'Red cells show a net loss.')+' Each source draw is reused across the markets.';
}
function tierTable(){
 const group=set(market);
 $('compareTitle').textContent='Risk comparison · '+title(market)+' · '+(cost?'Higher costs':'Base costs');
 $('tiers').innerHTML=group.map((v,i)=>{
    const j=Math.floor(i/width),rows=groups[market].map(p=>p.data[cost*width*profiles.length+i]),avg=means(rows,5);
    return '<tr class="'+(j===risk?'focus ':'')+['base','alternative','filtered','updated'][i%width]+'"><th><button data-tier="'+j+'" aria-pressed="'+(j===risk)+'">'+profiles[j]+'</button></th>'+
    td(models[i%width])+td(fmt(v.profitable,v.runs))+td(fmt(v.both_positive,v.runs))+dollars(v.median)+dollars(v.p05)+dollars(v.best)+td(avg.toFixed(1))+td(rows.filter(r=>!r[5]).length)+td(pct(v.max_dd))+td(v.dd20)+td(v.hit_4x)+'</tr>';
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
 const i=picked(),timing=$('timing').value,block=$('block').value||'',path=samples[timing+block]||[];
 const tape=!!samples.history.length,quotes=!!path.length,gap=!!samples.gap.length,delays=!!samples.delays.length;
 $('timing').disabled=!samples.main.length;
 const hdr=[],head=[];
 if(tape){head.push('Main net','Trades','Max DD');if(delays)head.push('Variable median');hdr.push('<th class="historical" colspan="'+(delays?4:3)+'">Recorded quotes · '+samples.history[i].sessions+' sessions</th>')}
 if(quotes){head.push('Median net','Median DD','Profitable','Both halves','Median trades');if(path[i].no_trades!=null)head.push('No trades');hdr.push('<th class="subgroup" colspan="'+(path[i].no_trades!=null?6:5)+'">'+path[i].paths+' resamples · 42 sessions each</th>')}
 if(gap){head.push('2% gap loss');hdr.push('<th>Shock</th>')}
 $('replays').innerHTML='<thead><tr><th></th>'+hdr.join('')+'</tr><tr><th>Strategy</th>'+head.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+
  models.map((name,j)=>{
    const n=risk*width+j,h=samples.history[n],q=path[n],g=samples.gap[n],d=samples.delays[n];
    return '<tr><th>'+name+'</th>'+(h?dollars(h.net)+td(h.trades)+td(pct(h.dd_pct))+(d?dollars(d.median):''):'')+
       (q?td(sign(q.median),'split '+tone(q.median))+td(pct(q.median_dd_pct))+td(fmt(q.positive,q.paths))+td(fmt(q.both_positive,q.paths))+
         td(q.median_trades)+(q.no_trades!=null?td(q.no_trades):''):'')+(g?td(pct(g.max_loss_pct),'split '+(g.max_loss_pct>10?'bad':'')):'')+'</tr>';
  }).join('')+'</tbody>';
 $('sampleNote').textContent=(delays?'Variable median uses '+samples.delays[i].runs+' timing schedules on the original tape. ':'')+
  (quotes?'Resamples use balanced '+(block?block:'3- and 5')+'-session blocks. ':'')+(gap?'Gap loss is the largest hypothetical equity drop after a sudden 2% adverse price move.':'');
 const comment=[];
 if(tape&&samples.history[i].trades===0)comment.push(model+' placed no trades in the recorded quote replay.');
 if(quotes&&path[i].no_trades>0)comment.push(model+' was inactive on '+fmt(path[i].no_trades,path[i].paths)+' resampled paths.');
 $('idle').hidden=!comment.length;$('idle').textContent=comment.join(' ');
 const all=costs.map(c=>stats['All|'+c]);
 const u=risk*width,g=u+1;
 const checks=[
   ['Development eligibility',rule?rule.eligible==='True':null],
   ['Base net at least U04',archive.base[i].net>=archive.base[u].net],
   ['Base drawdown no higher than G15',archive.base[i].dd_pct<=archive.base[g].dd_pct],
   ['July restart profit',archive.late[i].net>0],
   ['Higher-cost history profit',archive.stress[i].net>0],
   ['Every market positive at both costs',coverage(i)===countMarkets],
   ['More paths positive in both halves than G15',all.every(rows=>rows[i].both_positive>rows[g].both_positive)],
   ['Recorded quote profit',tape?samples.history[i].net>0:null],
   ['Variable-delay median profit',delays?samples.delays[i].median>0:null],
   ['2% gap loss ≤ 10%',gap?samples.gap[i].max_loss_pct<=10:null]
 ];
 $('stressNote').textContent='The screen compares both halves against G15 at each cost. '+(tape?'Recorded quote net at main timing was '+sign(samples.history[i].net)+'. ':'')+(delays?'The median across alternate delays was '+sign(samples.delays[i].median)+'. ':'')+'A pass still needs fresh quote validation.';
 const status=checks.some(x=>x[1]===false)?'Failed':checks.some(x=>x[1]==null)?'Pending':'Passed';
 $('pass').className=status==='Failed'?'bad':'s';
 $('pass').textContent=model+' · '+profiles[risk]+' · '+status+' research screen · '+checks.filter(x=>x[1]).length+' of '+checks.length+' checks passed'+
   (tape?' · Recorded quotes '+sign(samples.history[i].net):'')+
   (delays?' · '+fmt(samples.delays[i].positive,samples.delays[i].runs)+' variable schedules profitable':'');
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
 const [a,b]=compare(set(market));
 $('scope').textContent=(cost?'Higher':'Base')+' costs · '+models[ref]+' → '+model+' · Median net '+sign(a.median)+' → '+sign(b.median)+' · Median DD '+pct(a.median_dd)+' → '+pct(b.median_dd);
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
 $('tradeMix').hidden=b.length<14;
 if(b.length>=14){
   const others=groups[market].map(p=>pair(p)[1]);
   $('mixTitle').textContent=model+' entry types · Path '+current.id+' and '+title(market).toLowerCase()+' averages';
   $('mixRows').innerHTML=['Drive','Swing','Shock','Mixed'].map((name,j)=>{
     const start=6+2*j;
     return '<tr><th>'+name+'</th>'+td(b[start])+dollars(b[start+1])+td(means(others,start).toFixed(1))+dollars(means(others,start+1))+'</tr>';
   }).join('');
 }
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
$('intro').textContent='U04 · G15 · G15D4 · '+model+' with a 4× gross limit at entry · Simulated $1,000 accounts · 1:500 modeled leverage · Costs included';
if(rule){
 const confirmations=n=>Number(n)===0?'no confirming candle':Number(n)===1?'one confirming candle':'two confirming candles';
 $('policy').textContent='U04 is the original strategy. G15 caps exposure and requires two confirmations. G15D4 removes the directional confirmation requirement. '+model+' adapts to price movement. It requires '+confirmations(rule.votes)+' when 30-minute directional efficiency reaches '+Math.round(100*Number(rule.cut))+'% and the last ten minutes agree, and '+confirmations(rule.mixed)+' in mixed conditions. Shock conditions require two confirmations. Swing entries need 14-minute average true range of at least '+Number(rule.swing)+'× estimated trading cost. The drive branch keeps a fixed stop. Other branches may trail from 1.75 times initial risk with two ATRs of spacing.';
}
$('timing').onchange=evidence;
for(const [sample,box,prefix] of [[samples.followup,'exploration','follow'],[samples.exits,'exitBox','exit']]){
 if(!sample)continue;
 const {rows,loss}=sample,count=rows[0].simulated.base.runs;
 $(box).hidden=false;
 const note=prefix==='follow'?'Earlier results informed J17. It keeps U04 signals, adjusts size and trails only swings and shocks. Its '+count+' price paths are separate from the main study.':
    'J18 adds adaptive stops to capped U04 and keeps its original sizing rules. This table uses '+count+' new price paths, separate from J17 and the main study.';
 $(prefix+'Note').textContent=note+' The worst modeled 2% gap cost '+pct(loss)+' of equity for '+rows.at(-1).name+'.';
 $(prefix+'Rows').innerHTML=rows.map(r=>'<tr><th>'+r.name+'</th>'+td(r.history.trades)+dollars(r.history.net)+td(pct(r.history.dd_pct))+
   dollars(r.quotes)+dollars(r.delays)+dollars(r.simulated.base.median)+dollars(r.simulated.stress.median)+td(fmt(r.simulated.base.both_positive,r.simulated.base.runs))+'</tr>').join('');
}
$('longTab').hidden=!samples.longer.length;
if(samples.longer.length){
 $('blockNote').textContent='The test uses '+samples.longer[0].runs+' paths from July–December prices. The strategy and risk controls above affect the main study only.';
 $('longRows').innerHTML=samples.longer.map(r=>'<tr class="'+(r.model===model?'pick':'')+'"><th>'+r.model+'</th>'+
   td(r.cost==='base'?'Base':'Higher')+td(fmt(r.positive,countMarkets))+td(esc(r.weak)+' · '+sign(r.low),tone(r.low))+dollars(r.median)+
   td(fmt(r.profitable,r.runs))+td(fmt(r.both_positive,r.runs))+td(r.inactive)+td(pct(r.median_dd))+td(pct(r.max_dd))+'</tr>').join('');
}
$('block').onchange=evidence;
$('block').disabled=!samples.blocks.length;
for(const b of samples.blocks)$('block').insertAdjacentHTML('beforeend','<option value="'+b+'">'+b+' sessions</option>');
if(archive.base[0].active_sessions!=null)$('hMetric').insertAdjacentHTML('beforeend','<option value="activity">Trade activity and trailing</option>');
if(archive.base[0].drive_trades!=null)$('hMetric').insertAdjacentHTML('beforeend','<option value="branches">'+model+' by trade type</option>');
if(Object.keys(samples.restarts).length)$('hMetric').insertAdjacentHTML('beforeend','<option value="windows">42-session restarts</option>');
each('[data-pane]',b=>b.onclick=()=>pane(b.dataset.pane));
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
