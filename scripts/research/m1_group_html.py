"""Build a standalone viewer from the archived group replay CSV files."""
import csv
import json
from itertools import accumulate
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-group-2026-12-26"
SCENARIOS = {
    "base": "Full period · $0.22 spread", "wide": "Full period · $0.32 spread",
    "stress": "Double fees and slippage", "early": "February–June", "later": "July–December",
    "january": "January 8–31", "ticks": "Recorded ticks", "delay": "Ticks · 1 s entry delay",
    "broker22": "Broker · $0.22", "twelve22": "Twelve Data · $0.22",
    "broker37": "Broker · $0.37", "twelve37": "Twelve Data · $0.37",
}
MODES = {
    "covered": ("Covered", "Add in the same direction once each existing trade on that side covers its costs."),
    "independent": ("Independent", "Take regular signals regardless of open profit or loss."),
    "swing": ("SwingOverlap", "Allow independent entries and opposite two-candle swing signals."),
    "single": ("Single hedge", "Allow one opposite trade without requiring a minimum open profit or loss."),
    "drawdown": ("LossHedge", "Hedge only when each open trade has lost at least 0.50R after costs."),
    "selective": ("Selective", "Hedge only when each open trade has gained at least 0.50R after costs."),
    "strong": ("Selective with stricter adds", "Require at least 0.50R net gain on each trade before adding or hedging."),
}


def rows(name):
    with (DOC / (name + ".csv")).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def dataset():
    runs, months, sequences = rows("comparison"), rows("months"), rows("sequences")
    fields = "net_usd equity_drawdown_pct closed per_day peak_open same opposite opposite_net groups group_trades mixed_groups group_net"
    data = {}
    for base in (r for r in runs if r["scenario"] == "base"):
        key = base["test"]
        assert key not in data and base["days"] == "231"
        metrics = {k: float(base[k]) for k in fields.split()}
        mode, target = base["mode"], float(base["group_r"])
        label, rule = MODES[mode]
        if key.isdigit():
            label = f"{key} · {label}"
        if mode in ("single", "drawdown", "selective", "strong"):
            rule += " Pause entries while both directions are open."
        if target:
            label += f" · {target:.2f}R group"
            rule += f" Close the group at {target:.2f}R net."
        else:
            rule += " Keep individual exits."
        monthly = {r["month"]: float(r["net_usd"]) for r in months if r["test"] == key}
        values = [monthly[f"2026-{m:02d}"] for m in range(2, 13)]
        balance = [round(n, 6) for n in accumulate(values, initial=1000.)]
        assert abs(balance[-1] - 1000 - metrics["net_usd"]) < .00001
        linked = [s for s in sequences if s["test"] == key and int(s["opposite"])]
        assert sum(int(s["opposite"]) for s in linked) == metrics["opposite"]
        scenarios = {r["scenario"]: [float(r["net_usd"]), int(r["days"])] for r in runs if r["test"] == key}
        assert scenarios.keys() == SCENARIOS.keys()
        data[key] = dict(**metrics, label=label, rule=rule, balance=balance, scenarios=scenarios,
                         linked=len(linked), linked_net=round(sum(float(s["net_usd"]) for s in linked), 6))
    assert len(data) == 13 and data["04"]["label"] == "04 · LossHedge"
    assert all(v["net_usd"] <= data["Covered"]["net_usd"] for v in data.values())
    return dict(runs=data, scenarios=SCENARIOS)


HTML = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Hedge and group exits</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f4ee;color:#172f38;font:15px/1.48 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1080px;margin:auto;padding:32px 22px}h1,h2,p{margin:0}h1{font:normal clamp(30px,5vw,48px)/1.12 Georgia,serif;margin:8px 0 12px;letter-spacing:-.035em}
h2{font-size:18px;letter-spacing:-.02em}header{margin-bottom:20px}small,.note{color:#53656b;font-size:13px}
.kicker{font-weight:750;color:#036759;font-size:12px;letter-spacing:.12em;text-transform:uppercase}
section{background:#fffefa;border:1px solid #d8dfda;border-radius:15px;padding:20px;min-width:0}
.choose,.panels,.summary{display:grid;gap:14px;align-items:start}.choose{grid-template-columns:1fr 1.3fr;align-items:center;background:#143740;color:white}
select{display:block;width:100%;max-width:100%;padding:10px 8px;font:inherit;border:1px solid #abc4c7;border-radius:6px;background:white;color:#12313b;margin-top:5px}
label{font-size:14px;min-width:0}.choose p{font-size:14px;color:#e5f4f1}.summary{grid-template-columns:repeat(3,1fr);border-bottom:1px solid #d9e0dc;padding-bottom:16px;margin-bottom:16px}
.summary b{display:block;font-size:clamp(20px,3.7vw,30px);letter-spacing:-.03em}.up{color:#006958}.down{color:#aa3d29}
.panels{grid-template-columns:1fr 1fr;margin:14px 0}.chart{margin-top:14px}
#plot{display:block;width:100%;height:238px;color:#54696d;font:12px system-ui,sans-serif}
.legend{display:flex;gap:20px;flex-wrap:wrap;font-size:13px;margin-top:7px}.legend span:before{content:'';display:inline-block;width:23px;border-top:3px solid #007967;vertical-align:middle;margin-right:6px}
.legend span:last-child:before{border-top:3px dashed #88501e}
table{width:100%;border-collapse:collapse;font-size:14px;margin:9px 0}th,td{padding:6px 2px;border-bottom:1px solid #e0e6e2;text-align:right}
th:first-child,td:first-child{text-align:left}th{font-weight:650;font-size:12px;color:#50646a}td:not(:first-child){white-space:nowrap}
summary{cursor:pointer;color:#006958;font-size:14px;margin-top:10px}section h2:not(:first-child){margin-top:18px}
footer{font-size:13px;color:#475e64;line-height:1.6}footer p+p{margin-top:8px}
@media(max-width:840px){.panels,.choose{grid-template-columns:1fr}}
@media(max-width:540px){main{padding:18px 10px}section{padding:12px}.summary{grid-template-columns:1fr 1fr}.summary div:last-child{grid-column:1/-1}.summary div:last-child b{display:inline;margin-left:9px}table{font-size:12px}.legend{gap:8px 14px}}
</style></head><body>
<main>
<header><div class="kicker">GoldLogic / XAUUSD · 1 minute · Simulation only</div>
<h1>Did hedging improve the result?</h1>
<p>None of the ten changes earned more than Covered over 231 sessions. Covered also lost money on both Twelve Data runs.</p></header>
<section class="choose"><label>Compare with Covered<select id="choice"></select></label><p id="rule"></p></section>
<section class="chart"><div class="summary" id="summary" aria-live="polite"></div>
<h2>Balance after closed trades</h2>
<div class="legend"><span id="selected"></span><span id="reference"></span></div>
<svg id="plot" role="img" aria-label="Month-end balances in US dollars. Exact values in the table below."></svg>
<p class="note">February 2 to December 22, 2026 · Broker history · $1,000 start. Monthly points include closed trades only. Maximum equity drawdown also includes open gains and losses between these points.</p>
<details><summary>Monthly balances in USD</summary><div id="monthly"></div></details></section>
<div class="panels"><section>
<h2>Entries and exits</h2><div id="activity"></div>
<p class="note">An opposite entry opens against an existing trade. A sequence runs from the first entry until all positions close. The sequence net includes all trades in sequences with an opposite entry. These totals overlap and cannot be added.</p>
<h2>Matched July–August prices</h2><div id="matched"></div>
<p class="note">Both histories cover the same 44 sessions. Dollar amounts beside the source are assumed spreads per ounce.</p>
</section><section><h2>Net after costs</h2><div id="scenarios"></div>
<p class="note">Each scenario starts from $1,000. Periods overlap, so results cannot be summed. The tick sample covers just eight sessions.</p>
</section></div>
<footer><p>Each ticket risks up to 0.50% at sizing. The model uses 1:500 leverage, ten open positions at most and ten entries per day. The base spread is $0.22 per ounce, with $0.10 slippage per side and a $0.07 round-trip fee per ounce.</p>
<p>R measures planned stop loss including costs. A group needs at least two open trades. The first quote of each minute determines whether net profit reaches the stated fraction of combined risk, after individual stops, targets and expiries. All tests reuse historical data. They do not establish future profitability.</p></footer>
</main><script>
const {runs,scenarios}=__DATA__;
const el=id=>document.getElementById(id), picker=el("choice"), ref=runs.Covered;
const money=n=>Math.abs(n).toLocaleString("en-US",{style:"currency",currency:"USD"});
const net=n=>`<span class="${n<0?'down':'up'}">${n<0?'−':n>0?'+':''}${money(n)}</span>`;
const months=['Start','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec 22'];
const table=(rows,head='Metric')=>`<table><thead><tr><th>${head}</th><th>Selected</th><th>Covered</th></tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')}</tbody></table>`;
for(const id of Object.keys(runs).filter(id=>id!=='Covered').sort())picker.add(new Option(runs[id].label,id));
picker.value='04';
function plot(){
 const svg=el('plot'), w=Math.max(svg.clientWidth,245), h=238, v=runs[picker.value].balance, r=ref.balance;
 svg.setAttribute('viewBox',`0 0 ${w} ${h}`);
 const low=Math.floor(Math.min(...v,...r)/50)*50, high=Math.ceil(Math.max(...v,...r)/50)*50;
 const x=i=>49+(w-71)*i/11, y=n=>12+198*(high-n)/(high-low);
 let out='';
 for(let n=low;n<=high;n+=50){
  out+=`<path d="M48 ${y(n)}H${w-17}" stroke="${n===1000?'#91aaa5':'#dce4e1'}"/><text x="41" y="${y(n)+4}" text-anchor="end" fill="currentColor">$${n}</text>`;
 }
 months.forEach((name,i)=>{
  if(w>520||i===0||i===11||(i%2===0&&i<10))
   out+=`<text x="${x(i)}" y="230" text-anchor="middle" fill="currentColor">${name}</text>`;
 });
 for(const [d,color,dash] of [[r,'#88501e','6 4'],[v,'#007967','none']]){
  out+=`<polyline points="${d.map((n,i)=>x(i)+','+y(n)).join(' ')}" stroke="${color}" stroke-width="2.6" stroke-dasharray="${dash}" fill="none"/>`;
  d.forEach((n,i)=>out+=`<circle cx="${x(i)}" cy="${y(n)}" r="3" fill="${color}"><title>${months[i]} · ${money(n)}</title></circle>`);
 }
 svg.innerHTML=out;
}
function update(){
 const d=runs[picker.value], fmt=n=>n.toFixed(2)+'%';
 el('rule').textContent=d.rule;
 el('summary').innerHTML=`<div>Selected net<b>${net(d.net_usd)}</b><small>Covered ${net(ref.net_usd)}</small></div>
 <div>Max equity drawdown<b>${fmt(d.equity_drawdown_pct)}</b><small>Covered ${fmt(ref.equity_drawdown_pct)}</small></div>
 <div>Net vs Covered<b>${net(d.net_usd-ref.net_usd)}</b></div>`;
 el('selected').textContent=d.label+' · '+money(d.balance.at(-1));
 el('reference').textContent='Covered · '+money(ref.balance.at(-1));
 el('monthly').innerHTML=table(months.map((m,i)=>[m,money(d.balance[i]),money(ref.balance[i])]),'Period');
 const metrics=[['Trades','closed'],['Trades per session','per_day',n=>n.toFixed(2)],['Peak open','peak_open'],['Same-side adds','same'],['Opposite entries','opposite'],['Opposite net','opposite_net',net],['Sequences with hedges','linked'],['Sequence net','linked_net',net],['Group exits','groups'],['Mixed group exits','mixed_groups'],['Trades closed in groups','group_trades'],['Group net','group_net',net]];
 el('activity').innerHTML=table(metrics.map(([label,key,format=String])=>[label,format(d[key]),format(ref[key])]));
 for(const id of ['matched','scenarios']){
  const keys=Object.keys(scenarios).filter(k=>/^(broker|twelve)/.test(k)===(id==='matched'));
  el(id).innerHTML=table(keys.map(k=>[scenarios[k],net(d.scenarios[k][0]),net(ref.scenarios[k][0])]),id==='matched'?'Source and spread':'Scenario');
 }
 plot();
}
picker.addEventListener('change',update);window.addEventListener('resize',plot);update();
</script></body></html>
"""


if __name__ == "__main__":
    payload = json.dumps(dataset(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    (DOC / "comparison.html").write_text(HTML.replace("__DATA__", payload), encoding="utf-8", newline="\n")
