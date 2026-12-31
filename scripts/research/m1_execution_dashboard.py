"""Build the standalone MT5 execution comparison from the local study results."""
import csv
import json
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-execution-mt5-2026-12-26"
NAMES = {
    "Trial07": "Trial 07", "Momentum09": "Momentum 09", "E01": "Breakout retest",
    "E02": "Breakout limits", "E03": "All flat-entry limits", "E04": "Spread filter",
    "E05": "Retry entry", "E06": "Adaptive exits", "E07": "Trailing stop",
    "E08": "09:00–13:59", "E09": "14:00–18:59", "E10": "Combined rules",
}
DELAYS = [0, 250, 500, 1000]


def rows(filename):
    with (DOC / filename).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def build():
    checks = {r["test"]: r for r in rows("checks.csv")}
    ticks = {}
    fields = "net_usd closed equity_drawdown_pct buys sells peak_open costs_usd worst_trade_pct".split()
    for r in rows("ticks.csv"):
        key = (r["phase"] + r["cost_multiplier"], r["test"], int(r["delay_ms"]))
        if key in ticks:
            raise ValueError(f"Duplicate case {key}")
        ticks[key] = [float(r[k]) if r[k] else None for k in fields]
    if len(ticks) != 288 or set(checks) != set(NAMES):
        raise ValueError("Expected 12 strategies, three windows, two cost settings and four delays")
    data = []
    for code, name in NAMES.items():
        check = checks[code]
        series = {p+c: [ticks[p+c, code, d] for d in DELAYS]
                  for p in ("all", "prior", "recent") for c in "12"}
        hits = sum(t[0] > 0 for s in ("prior1", "recent1") for t in series[s])
        if hits != int(check["positive_tick_splits_of_8"]):
            raise ValueError(f"Split mismatch for {code}")
        data.append(dict(code=code, name=name, hits=hits, passed=check["qualified"] == "True", series=series))
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (DOC / "index.html").write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · MT5 tick replay</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f1;color:#172f32;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1140px;margin:auto;padding:28px 24px}header,.controls,.group,.line{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}
header{font-size:12px;letter-spacing:.11em;font-weight:750}a{color:#12615e;letter-spacing:0}h1{font-size:clamp(26px,4vw,40px);letter-spacing:-.04em;margin:18px 0 2px;line-height:1.14}
p{margin:8px 0;color:#465b5f}.controls{margin:22px 0 12px}.group{gap:3px;padding:4px;background:#e2e8e4;border-radius:11px}
button{cursor:pointer;font:inherit;font-weight:600;color:inherit;background:transparent;border:0;border-radius:8px;padding:7px 13px;font-size:14px}
button:hover{background:#fff}button[aria-pressed=true]{background:#153f41;color:white}button:focus-visible{outline:3px solid #c4850b;outline-offset:2px}
section{border:1px solid #d7e0dc;border-radius:16px;background:white;overflow:hidden}.line{padding:16px 20px 8px}.line span,footer,p.note{font-size:13px;color:#4c6364}
.scroll{overflow:auto;padding:0 12px 10px}table{border-collapse:collapse;width:100%;min-width:724px;font-size:14px}
th,td{text-align:center;padding:4px 3px}thead th{font-size:12px;color:#526469}th:first-child{text-align:left;white-space:nowrap;padding-left:8px}
tbody th{font-weight:600}th small{display:inline-block;color:#546769;width:42px;font-size:12px}tr+tr{border-top:1px solid #edf0ec}
thead button{font-size:13px;padding:5px 9px;border:1px solid #d7e0dc}tbody tr:hover{background:#f5f8f7}.v{position:relative;min-width:80px;height:26px;display:grid;place-items:center;font-weight:650;background:#fafbfa;border-radius:4px}
.v:before{content:"";position:absolute;left:50%;height:100%;width:1px;background:#e2e6e4}
.v i{position:absolute;top:0;height:100%;border-radius:3px}.v span{z-index:1}.neg{color:#8e312c}.pos{color:#005f50}.neg i{background:#ffd8cf;right:50%}.pos i{background:#aee9d9;left:50%}
.selected{background:#eef5f3}caption{text-align:left}footer{padding:8px 2px 0}.note{padding:0 20px 10px}strong{font-weight:700}
@media(max-width:780px){main{padding:18px 10px}.group button{font-size:12px;padding:7px}.scroll{padding-left:2px}th:first-child{position:sticky;left:0;background:white;z-index:2;font-size:12px;box-shadow:1px 0 #e2e8e4}th small{width:30px}.line{padding:12px}.note{padding:0 12px 10px}}
</style>
<main>
<header><span>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</span><a href="REPORT.md">Read the study report ↗</a></header>
<h1>How entry timing changed gold returns</h1>
<p>Recorded MT5 quotes · December 2026 · $1,000 starting balance · 1:500 modeled leverage · 0.50% planned risk per trade</p>
<p id="verdict"></p>
<div class="controls">
<div class="group" role="group" aria-label="Broker dates"><button data-period="all">Dec 4–24</button><button data-period="prior">Dec 4–15</button><button data-period="recent">Dec 16–24</button></div>
<div class="group" role="group" aria-label="Slippage and commission"><button data-cost="1">Base costs</button><button data-cost="2">Double costs</button></div>
</div>
<section>
<div class="line"><strong id="heading"></strong><span id="summary" aria-live="polite"></span></div>
<div class="scroll" tabindex="0" role="region" aria-label="Comparison by decision time">
<table aria-label="Net USD after costs for each entry offset">
<thead><tr><th>Strategy</th><th><button data-delay="0">0 ms</button></th><th><button data-delay="1">250 ms</button></th><th><button data-delay="2">500 ms</button></th><th><button data-delay="3">1,000 ms</button></th><th>Buys / sells</th><th>Peak open</th><th>Max DD</th></tr></thead>
<tbody id="body"></tbody></table></div>
<p class="note" id="detail"></p></section>
<footer>
<p id="pricing"></p>
<p>Each date range starts fresh. The 15-session run compounds across both periods. The later quotes are newly collected, but some earlier research used their minute candles. Times follow the broker clock.</p>
<p>Offsets measure time from each minute boundary to the first eligible quote. Order processing time remains untested. These are offline simulations. Native MT5 testing and prospective demo observation remain pending. Gaps can cause losses above the planned risk.</p>
<a href="ticks.csv">Tick results</a> · <a href="checks.csv">Qualification checks</a> · <a href="PLAN.md">Rules and assumptions</a></footer></main>
<script>
const data=__DATA__, delays=[0,250,500,1000], sessions={all:15,prior:8,recent:7}, state={period:'all',cost:'1',delay:'0'};
const el=id=>document.getElementById(id), buttons=[...document.querySelectorAll('button')];
const scale=Math.max(...data.flatMap(row=>Object.values(row.series).flat().map(t=>Math.abs(t[0]))),1);
el('verdict').textContent=data.filter(r=>r.passed).length+' of 12 strategies passed all checks. The strongest timing result was positive in '+Math.max(...data.map(r=>r.hits))+' of 8 base-cost tests across both periods.';
function cell(t,i){
 const n=t[0], sign=n===0?'':n>0?'+':'−', cls=n===0?'':n>0?'pos':'neg';
 return '<td class="'+(i==state.delay?'selected':'')+'"><div class="v '+cls+'"><i style="width:'+50*Math.abs(n)/scale+'%"></i><span>'+sign+'$'+Math.abs(n).toFixed(2)+'</span></div></td>';
}
function draw(){
 for(const b of buttons){const k=Object.keys(b.dataset)[0]; b.setAttribute('aria-pressed',String(state[k]===b.dataset[k]));}
 const key=state.period+state.cost, i=+state.delay, count=data.filter(r=>r.series[key][i][0]>0).length;
 el('heading').textContent='Net profit or loss · '+sessions[state.period]+' sessions';
 el('summary').textContent=count+' of 12 profitable at '+delays[i].toLocaleString('en-US')+' ms';
 el('body').innerHTML=data.map(r=>{
  const series=r.series[key], t=series[i], label=r.code.startsWith('E')?r.code:'';
  return '<tr><th scope="row"><small>'+label+'</small>'+r.name+'</th>'+series.map(cell).join('')+'<td>'+t[3]+' / '+t[4]+'</td><td>'+t[5]+'</td><td>'+t[2].toFixed(2)+'%</td></tr>';
 }).join('');
 el('detail').textContent='Select a timing column to update buys, sells, peak simultaneous positions and maximum equity drawdown (DD). Bars share one scale centered at $0.';
 el('pricing').textContent='Observed spreads plus $'+(.10*state.cost).toFixed(2)+' slippage per market fill and $'+(.07*state.cost).toFixed(2)+' round-trip fees per ounce. Simulated limit entries fill at the limit after a one-point crossing. They carry no entry slippage.';
}
for(const b of buttons)b.addEventListener('click',()=>{Object.assign(state,b.dataset);draw();});
draw();
</script></html>"""


if __name__ == "__main__":
    build()
