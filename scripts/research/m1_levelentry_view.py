"""Build a standalone comparison of the frozen filters and the subsequent hour exclusions."""
import json
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_levelentry import DOC, read, require, parent

LABELS = dict(E03Q="E03Q · baseline",UE48="UE48 · adaptive baseline",U04="U04 · uncapped benchmark",
              LE01="LE01 · sweep", LE02="LE02 · false breakout", LE03="LE03 · level rejection",
              LE04="LE04 · session range", LE05="LE05 · combined on E03Q", LE06="LE06 · combined on UE48")


def key(t):
    return t["model"]+(" / "+t["skip"] if "skip" in t else "")


def dataset():
    output = {}
    for prefix in ("","hours/"):
        hist = {(key(r),r["phase"],r["cost"]):r for r in read(prefix+"history")}
        quotes = {(key(r),r["scenario"]):r for r in read(prefix+"quote-summary" if prefix else "quotes/summary")}
        paths = read(prefix+"results")
        for k in dict.fromkeys(key(t) for t in paths):
            base = parent(k.split(" / ")[0])
            label = k.split(" / ")[0]+" · omit "+k.split(" / ")[-1] if prefix else LABELS[k]
            ref = ("UE48" if k=="E03Q" else "E03Q") if k==base else base
            model = dict(label=label,ref=ref,extra=bool(prefix))
            for cost,delay in (("base","jitter"),("stress","jitter_stress")):
                row = hist[k,"base",cost]
                quote = quotes[k,delay]
                sims = [r for r in paths if key(r)==k and r["cost"]==cost]
                require(len(sims)==576,"Missing paths")
                by_regime = {}
                for r in sims:
                    by_regime.setdefault(r["regime"],[]).append(float(r["net"]))
                require(len(by_regime)==12 and all(len(v)==48 for v in by_regime.values()),"Unbalanced paths")
                med = {n:median(v) for n,v in by_regime.items()}
                model[cost] = dict(net=float(row["net"]),dd=float(row["dd_pct"]),trades=int(row["trades"]),
                    late=float(hist[k,"late",cost]["net"]), older=float(hist[k,"older",cost]["net"]),
                    med=median(float(r["net"]) for r in sims),
                    positive=sum(float(r["net"])>0 for r in sims),blank=sum(int(r["trades"])==0 for r in sims),
                    quote=float(quote["median"]),no_trades=int(quote["no_trades"]),regimes=med)
            output[k] = model
    require(len(output)==15,"Incomplete comparison")
    return output


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gold M1 · Entry tests</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f2;color:#152b32;font:16px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}main{margin:auto;max-width:1040px;padding:28px 18px}h1{font-size:clamp(26px,5vw,40px);letter-spacing:-1.4px;margin:5px 0}h2{font-size:20px;margin:0 0 8px}p{margin:6px 0 15px;color:#415660}header{color:#916120;font-size:13px;letter-spacing:1.1px;font-weight:700}section{background:white;border:1px solid #dce1dd;margin:14px 0;border-radius:12px;padding:20px}
nav{display:flex;gap:14px;flex-wrap:wrap}label{font-weight:600;font-size:13px}select{display:block;padding:10px;font:inherit;font-size:16px;color:inherit;background:white;border:1px solid #a8b5b7;border-radius:8px;margin-top:4px;max-width:100%}
table{width:100%;border-collapse:collapse;font-size:15px}td,th{text-align:right;padding:6px 4px;border-bottom:1px solid #e2e6e5}th:first-child,td:first-child{text-align:left}small,footer{color:#4f626b;font-size:13px}.gain{color:#006754}.loss{color:#9d382b}.row{display:grid;grid-template-columns:190px 1fr 95px 95px;align-items:center;gap:8px;font-size:14px;padding:6px 0;border-bottom:1px solid #ecf0ef}.row span{text-align:right}.axis{height:22px;position:relative;background:linear-gradient(90deg,transparent 49.85%,#859699 49.85% 50.15%,transparent 50.15%)}.axis i{display:block;height:7px;position:absolute;border-radius:1px}.ink{color:#006e73}.gold{color:#92600e}b{font-weight:650}#note{margin:12px 0 4px}a{color:#006e73}
@media(max-width:650px){.row{grid-template-columns:1fr 76px 76px;gap:4px;font-size:13px}.axis{display:none}section{padding:12px}table{font-size:13px}main{padding:18px 10px}label{max-width:100%}}
</style>
<main><header>MT5 · XAUUSD-STDc · RESEARCH ONLY</header>
<h1>Which gold entries helped?</h1>
<p>Each simulation starts with $1,000 and models 1:500 leverage. Change the filter or the execution costs to compare the same price sequences.</p>
<nav><label>Strategy<select id="model"></select></label><label>Trading costs<select id="cost"><option value="base">Standard</option><option value="stress">Higher</option></select></label></nav>
<p id="note"></p><section><h2>Results after trading costs</h2><div id="metrics"></div>
<small>Each historical period starts fresh. The full period spans February 2 to December 22, 2026. Drawdown uses peak equity. The quotes cover 15 sessions in December. Delay schedules reuse the same prices.</small></section>
<section><h2>Median profit by simulated price pattern</h2><p>These comparisons use the first 576 paths. Each row shows 48 related paths of 42 sessions. Bars extend left for losses and right for gains. All rows share the same scale.</p><div id="patterns"></div></section>
<section><h2>Did the midday exclusion hold up?</h2><p>Skipping 12:00–14:59 improved the number of E03Q paths profitable at both costs in a second batch, from 254 to 303 out of 576. Worst drawdown rose from 7.53% to 7.82%. Across the two batches the modified strategy was profitable at both costs on 617 of 1,152 paths.</p><p>All 130 replays of the modified strategy on recorded December quotes lost money. No new independent MT5 demo sample was available.</p><a href="hours/pooled.csv">Compare the two batches by price pattern</a></section>
<footer>These are offline replays of archived data. Scenario counts cannot establish future probabilities. All times use the broker clock. Standard candle tests use a $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee per ounce. Higher costs use $0.32, $0.20 and $0.14. Quote replays use observed spreads.</footer></main>
<script>
const D=__DATA__;
const el=id=>document.getElementById(id), pick=el("model"), cost=el("cost");
for(const [k,v] of Object.entries(D))pick.add(new Option(v.label,k));
pick.value="E03Q / 12-15";
const usd=v=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",signDisplay:"exceptZero"}).format(v);
function show(){
 const k=pick.value, item=D[k], ref=item.ref, a=item[cost.value], b=D[ref][cost.value];
 el("note").textContent=item.extra?"Exploratory test chosen after inspecting history. Skip new entries in this broker-time block. Keep normal exits.":"Comparing "+k+" with "+ref+". All figures below use the selected costs.";
 const rows=[["Full historical profit","net",usd],["Trades in 231 sessions","trades"],["Max historical drawdown","dd",v=>v.toFixed(2)+"%"],["July restart profit","late",usd],["2025 profit · 80 sessions","older",usd],["42-session median","med",usd],["Profitable paths","positive",x=>x+" / 576"],["Paths without trades","blank"],["Quote median","quote",usd],["Delays without trades","no_trades",x=>x+" / 64"]];
 const label=k.replace(" / "," − ");
 el("metrics").innerHTML='<table><tr><th>Measure</th><th class="ink">'+label+'</th><th class="gold">'+ref+'</th></tr>'+rows.map(([n,key,f=String])=>'<tr><td>'+n+'</td>'+[a,b].map(z=>'<td class="'+(f===usd?(z[key]<0?'loss':z[key]>0?'gain':''):'')+'">'+f(z[key])+'</td>').join('')+'</tr>').join('')+'</table>';
 const max=Math.max(.01,...[a,b].flatMap(x=>Object.values(x.regimes).map(Math.abs)));
 function bar(v,y,c){const w=50*Math.abs(v)/max;return '<i style="top:'+y+'px;left:'+(v<0?50-w:50)+'%;width:'+w+'%;background:'+c+'"></i>'}
 el("patterns").innerHTML='<div class="row"><b>Market</b><div class="axis"></div><span class="ink">'+label+'</span><span class="gold">'+ref+'</span></div>'+Object.entries(a.regimes).map(([n,x])=>{let y=b.regimes[n];return '<div class="row"><div>'+n+'</div><div class="axis">'+bar(x,2,"#00777b")+bar(y,13,"#b47e21")+'</div><span class="ink">'+usd(x)+'</span><span class="gold">'+usd(y)+'</span></div>'}).join('');
}
pick.onchange=cost.onchange=show;show();
</script></html>"""


if __name__=="__main__":
    text = PAGE.replace("__DATA__",json.dumps(dataset(),separators=(",",":"),allow_nan=False))
    (DOC/"index.html").write_text(text,encoding="utf-8")
