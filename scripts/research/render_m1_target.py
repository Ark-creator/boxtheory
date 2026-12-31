"""Build the offline calendar-window comparison from the three results tables."""
import csv
import json
from datetime import date
from pathlib import Path
from statistics import median


DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-target-2026-12-26"
NAMES = {
    "Covered": "Covered", "LossHedge": "LossHedge",
    "01": "Candle strength", "02": "M5 direction", "03": "SMA25 and SMA50",
    "04": "Cost filter", "05": "Room for profit", "06": "Longer hold",
    "07": "Longer hold and target", "08": "Longer trade with cost filter",
    "09": "Longer trade with room filter", "10": "M5 direction and cost filter",
}


def read(name, directory=DOC):
    with (directory / (name + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def data(directory=DOC, names=NAMES):
    base = {r["test"]: r for r in read("comparison", directory) if r["scenario"] == "base"}
    details = read("windows", directory)
    check = {(r["test"], r["months"]): r for r in read("window-summary", directory)}
    assert base.keys() == names.keys() and len(check) == 24 and len(details) == 12 * 399
    out = {"dates": {}, "series": {}}
    for key, name in names.items():
        b = base[key]
        label = (key + " · " if key.isdigit() else "") + name
        trial = out["series"][key] = dict(label=label, minutes=int(b["minutes"]), cap=int(b["target"]))
        for h, count in (("1", 210), ("2", 189)):
            rows = sorted((r for r in details if r["test"] == key and r["months"] == h),
                          key=lambda r: r["start"])
            dates = [[r["start"], r["end_exclusive"]] for r in rows]
            assert len({d[0] for d in dates}) == len(dates) == count
            assert all(date.fromisoformat(a) < date.fromisoformat(z) for a, z in dates)
            assert out["dates"].setdefault(h, dates) == dates
            values = [float(r["end_usd"]) for r in rows]
            s = check[key, h]
            assert int(s["windows"]) == count and sum(v < 1000 for v in values) == int(s["losing"])
            assert all(abs(n - float(s[k])) < 1.e-6 for n, k in (
                (min(values), "worst_end"), (median(values), "median_end"), (max(values), "best_end")))
            assert sum(r["doubled"] == "True" for r in rows) == int(s["doubled"])
            trial[h] = dict(ends=values, median=float(s["median_end"]), losing=int(s["losing"]),
                            doubled=int(s["doubled"]), trades=[int(r["trades"]) for r in rows])
    return out


HTML = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · __TITLE__</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:#162e3d;background:#f3f5f5;font:15px/1.48 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1030px;padding:28px 21px;margin:auto}h1,h2,p{margin:0}
h1{font-size:clamp(27px,4.7vw,39px);letter-spacing:-.04em;line-height:1.15;margin:7px 0}
h2{font-size:18px;letter-spacing:-.02em;line-height:1.35}p,footer{color:#4d636f}
.tag{color:#026b60;font-size:12px;letter-spacing:.11em;font-weight:700}
form,section{margin:15px 0;background:white;border:1px solid #dce5e7;border-radius:15px;padding:17px 20px}
form{display:grid;grid-template-columns:2fr 1fr;gap:14px}label{font-size:13px;color:#4d636f;font-weight:600;min-width:0}
select{width:100%;font:600 15px system-ui,sans-serif;border:1px solid #c2d0d6;border-radius:7px;padding:9px 7px;background:white;color:#152e3b;margin-top:5px}
summary,select{cursor:pointer}#config{grid-column:1/-1;font-size:13px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:15px}.stats div{min-width:0}.stats b{display:block;font-size:clamp(23px,4vw,30px);letter-spacing:-.04em}
.stats{background:#133646;color:white;border:0}.stats small{color:#d0e7e6;font-size:13px}
.legend{display:flex;gap:18px;flex-wrap:wrap;margin-top:8px;color:#355462;font-size:13px;font-weight:600}
.legend span:before{content:"";display:inline-block;width:23px;border-top:3px solid #007969;vertical-align:middle;margin-right:6px}
.legend span+span:before{border-top:3px dashed #af641a}svg{display:block;width:100%;height:268px;font:12px system-ui,sans-serif;touch-action:pan-y;cursor:crosshair}
#cursor{border-top:1px solid #e0e7e8;padding-top:10px;display:flex;flex-wrap:wrap;gap:4px 15px;font-size:14px}
input{width:100%;accent-color:#007969;margin:10px 0}
table{width:100%;border-collapse:collapse;margin:8px 0 11px}td,th{padding:7px 3px;text-align:right;border-bottom:1px solid #e6eced}
td:first-child,th:first-child{text-align:left}td{white-space:nowrap}th{font-size:13px;color:#4d636f}
td small{font-size:12px;display:inline-block;min-width:67px}.pos{color:#00695b}.neg{color:#a22c25}
footer,section p{font-size:13px}footer{margin-bottom:14px}footer p+p{margin-top:6px}
@media(max-width:630px){main{padding:20px 10px}section,form{padding:14px 12px}form{grid-template-columns:1fr;gap:8px}.stats{grid-template-columns:1fr 1fr;gap:8px}.stats div:last-child{grid-column:1/-1;border-top:1px solid #54707a;padding-top:6px}.stats div:last-child b{display:inline;margin-left:12px}td{font-size:14px}td small{display:block}th{font-size:12px}.legend{gap:8px}}
</style></head><body><main>
<div class="tag">GOLDLOGIC &nbsp; / &nbsp; XAUUSD · M1 &nbsp; / &nbsp; 2026</div>
<h1>__HEADING__</h1>
<p>Each test starts with a fresh $1,000 on a broker session date. Switch the rule or calendar window to compare outcomes after costs.</p>
<form>
<label>Strategy<select id="trial"></select></label>
<label>Calendar window<select id="horizon"><option value="1">One month</option><option value="2" selected>Two months</option></select></label>
<p id="config"></p>
</form>
<section class="stats" id="stats" aria-live="polite"></section>
<section>
<h2>Ending balance by start date</h2>
<div class="legend"><span id="selected"></span><span>__REF_NAME__ benchmark</span></div>
<svg id="chart" role="img" aria-label="Two series of ending balances by start date. Use the slider to inspect individual windows."></svg>
<div id="cursor"></div>
<input id="slider" type="range" min="0" value="0" aria-label="Choose window by start date">
<p>Point to the line or move the slider to inspect a window. Each point shows a fresh account. The horizontal axis shows when that account started.</p>
</section>
<section>
<h2>Distribution of results</h2>
<div id="metrics"></div>
<p>Overlapping windows share trading days. The counts describe this sample and cannot be treated as independent odds of success.</p>
</section>
<footer>
<p>Offline broker simulation · February 2 to December 22, 2026 · 1:500 leverage · 0.50% planned risk per trade · $0.22 spread, $0.10 slippage each side and $0.07 round-trip fee per ounce.</p>
<p>Only complete calendar windows are included. Each starts before that session’s trades, includes inactive days and ends before the matching date one or two months later, clipped at month end. Historical results do not establish future returns.</p>
</footer></main>
<script>
"use strict";
const {dates,series}=__DATA__;
const benchmark="__REF_ID__", label="__REF_NAME__";
const $=id=>document.getElementById(id), trial=$("trial"), horizon=$("horizon"), slider=$("slider"), chart=$("chart");
const usd=n=>n.toLocaleString("en-US",{style:"currency",currency:"USD"});
const money=n=>usd(n)+' <small class="'+(n<1000?'neg':'pos')+'">'+(n>=1000?'+':'')+((n-1000)/10).toFixed(2)+'%</small>';
const day=n=>new Date(n).toLocaleDateString("en-US",{month:"short",day:"numeric",timeZone:"UTC"});
const best=a=>Math.max(...a.ends);
for(const id of Object.keys(series).filter(i=>i!==benchmark).sort())trial.add(new Option(series[id].label,id));
trial.value="__DEFAULT__";horizon.value="2";
let a,b,d,x,y,w;
function move(i){
 slider.value=i;
 const when=day(d[i][0])+' – '+day(Date.parse(d[i][1])-86400000);
 $("cursor").innerHTML='<b>'+when+'</b><span>Selected '+usd(a.ends[i])+' · '+a.trades[i]+' trades</span><span>'+label+' '+usd(b.ends[i])+' · '+b.trades[i]+' trades</span>';
 slider.setAttribute("aria-valuetext",$("cursor").textContent);
 $("pointer").innerHTML='<line x1="'+x(i)+'" x2="'+x(i)+'" y1="12" y2="235" stroke="#8599a5"/>'+
 [[b,"#af641a"],[a,"#007969"]].map(([run,c])=>'<circle cx="'+x(i)+'" cy="'+y(run.ends[i])+'" r="4.4" stroke="white" stroke-width="1.3" fill="'+c+'"/>').join("");
}
function plot(){
 w=Math.max(236,chart.clientWidth);
 chart.setAttribute("viewBox","0 0 "+w+" 268");
 const times=d.map(q=>Date.parse(q[0])), low=Math.floor(Math.min(1000,...a.ends,...b.ends)/50)*50;
 const high=Math.ceil(Math.max(1000,...a.ends,...b.ends)/50)*50;
 x=i=>54+(times[i]-times[0])/(times.at(-1)-times[0])*(w-72);
 y=n=>12+(high-n)/(high-low)*223;
 let html="";
 for(let n=low;n<=high;n+=50)html+='<path stroke="'+(n===1000?'#738994':'#e7eced')+'" d="M52 '+y(n)+'H'+(w-15)+'"/><text fill="#496271" text-anchor="end" x="46" y="'+(y(n)+4)+'">$'+n+'</text>';
 let prior=-100;
 for(let i=0;i<d.length;i++){
   if((i===0||d[i][0].slice(5,7)!==d[i-1][0].slice(5,7))&&x(i)-prior>42){
     html+='<text x="'+x(i)+'" y="257" fill="#496271" text-anchor="middle">'+day(d[i][0]).slice(0,3)+'</text>';prior=x(i);
   }
 }
 for(const [run,c,dash] of [[b,"#af641a","5 3"],[a,"#007969","none"]]){
   html+='<polyline fill="none" stroke="'+c+'" stroke-width="2.1" stroke-linejoin="round" stroke-dasharray="'+dash+'" points="'+run.ends.map((v,i)=>x(i)+','+y(v)).join(" ")+'"/>';
 }
 chart.innerHTML=html+'<g id="pointer"></g>';
 move(+slider.value);
}
function update(){
 const h=horizon.value, s=series[trial.value];
 a=s[h];b=series[benchmark][h];d=dates[h];
 $("selected").textContent=s.label;
 $("config").textContent="Selected rule · "+s.minutes+" min maximum per trade · "+s.cap+"R target cap. __REF_NAME__ allows __REF_MINS__ min and __REF_CAP__R. R means initial price risk.";
 const gap=2000-best(a);
 $("stats").innerHTML=[["Reached $2,000",a.doubled+" of "+d.length],["Best ending balance",usd(best(a))],["Shortfall from $2,000",usd(gap)]].map(([label,v])=>"<div><small>"+label+"</small><b>"+v+"</b></div>").join("");
 const rows=[["Best finish",v=>money(best(v))],["Median finish",v=>money(v.median)],["Worst finish",v=>money(Math.min(...v.ends))],["Losing windows",v=>v.losing+" / "+d.length],["Reached $2,000",v=>v.doubled+" / "+d.length]];
 $("metrics").innerHTML="<table><thead><tr><th>Measure</th><th>Selected</th><th>__REF_NAME__</th></tr></thead><tbody>"+rows.map(([k,f])=>"<tr><td>"+k+"</td><td>"+f(a)+"</td><td>"+f(b)+"</td></tr>").join("")+"</tbody></table>";
 slider.max=d.length-1;slider.value=a.ends.lastIndexOf(best(a));plot();
}
function nearest(ev){
 const rect=chart.getBoundingClientRect(), px=(ev.clientX-rect.left)*w/rect.width;
 let i=0;
 while(i+1<d.length&&(x(i)+x(i+1))/2<px)i++;
 move(i);
}
trial.addEventListener("change",update);horizon.addEventListener("change",update);
slider.addEventListener("input",()=>move(+slider.value));
chart.addEventListener("pointermove",nearest);chart.addEventListener("pointerdown",nearest);
window.addEventListener("resize",plot);update();
</script></body></html>
"""


def render(directory=DOC, names=NAMES, benchmark="Covered", chosen="07",
           title="The $2,000 target", heading="How close did $1,000 get to $2,000?"):
    content = data(directory, names)
    ref = content["series"][benchmark]
    assert chosen in names and chosen != benchmark
    page = HTML
    for token, value in (("TITLE",title), ("HEADING",heading), ("REF_ID",benchmark),
                          ("REF_NAME",names[benchmark]), ("REF_MINS",ref["minutes"]),
                          ("REF_CAP",ref["cap"]), ("DEFAULT",chosen)):
        page = page.replace("__"+token+"__", str(value))
    payload = json.dumps(content, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (directory/"windows.html").write_text(page.replace("__DATA__", payload), encoding="utf8", newline="\n")


if __name__ == "__main__":
    render()
