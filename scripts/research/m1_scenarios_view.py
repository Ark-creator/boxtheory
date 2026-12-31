"""Build the offline paired MT5 price scenario explorer from verified summaries."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-scenarios-mt5-2026-12-27"
KEYS = ("S06", "P12")
COSTS = ("base", "stress")


def numbers(row, fields):
    values = [float(row[k]) for k in fields]
    if not all(map(math.isfinite, values)):
        raise ValueError("Missing or nonfinite observation")
    return values


def render(paths, daily):
    data = {}
    for row in paths:
        n, t = int(row["path"]), int(row["sessions"])
        c, k = row["cost"], row["code"]
        rep = int(row["replicate"])
        path = data.setdefault(n, dict(id=n, rep=rep, name=row["regime"], d=[None] * 43, m={}))
        key = f"{c}{t}{k}"
        if (path["name"] != row["regime"] or path["rep"] != rep or key in path["m"] or t not in (21, 42)
                or k not in KEYS or c not in COSTS):
            raise ValueError(f"Unexpected scenario {n} {key}")
        end, high, dd = numbers(row, ["balance", "peak_flat", "dd_pct"])
        if high + .0001 < max(1000, end) or dd < 0:
            raise ValueError(f"Check high or drawdown for {n} {key}")
        path["m"][key] = dict(end=end, high=high, dd=dd, trades=int(row["trades"]))

    series = [k + "_" + c for c in COSTS for k in KEYS]
    for row in daily:
        line = data[int(row["path"])]["d"]
        day = int(row["session"])
        if not 1 <= day <= 42 or line[day] is not None:
            raise ValueError("Duplicate or out-of-range session")
        line[day] = numbers(row, ["gold", *series])
    pairs = {(p["rep"], p["name"]) for p in data.values()}
    if not data or len(pairs) != len(data) or len(pairs) != len({r for r, _ in pairs}) * len({s for _, s in pairs}):
        raise ValueError("Incomplete sample and market pairs")
    for n, path in data.items():
        path["d"][0] = [100, 1000, 1000, 1000, 1000]
        if len(path["m"]) != 8 or None in path["d"]:
            raise ValueError(f"Incomplete path {n}")
        for c in COSTS:
            for k in KEYS:
                ix = 1 + series.index(k + "_" + c)
                for t in (21, 42):
                    r = path["m"][f"{c}{t}{k}"]
                    if (abs(r["end"] - path["d"][t][ix]) > .01 or
                            max(d[ix] for d in path["d"][:t+1]) > r["high"] + .01):
                        raise ValueError(f"Daily and final accounts disagree for path {n}")
    encoded = json.dumps([data[k] for k in sorted(data)], ensure_ascii=False, separators=(",", ":"))
    return PAGE.replace("__PATHS__", encoded.replace("<", r"\u003c"))


def build():
    with (DOC / "paths.csv").open(encoding="utf-8-sig", newline="") as p, \
            (DOC / "daily.csv").open(encoding="utf-8-sig", newline="") as d:
        html = render(csv.DictReader(p), csv.DictReader(d))
    (DOC / "index.html").write_text(html, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Simulated gold markets</title>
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
#costHint{margin-left:auto;font-size:13px}
#goal{border-left:4px solid #b27b1f;background:#fff8e8;margin-bottom:14px;padding:10px 14px;color:#664210}
.grid{display:grid;grid-template-columns:1.12fr 1fr;gap:15px;align-items:start}
section{padding:17px;background:#fff;border:1px solid var(--line);border-radius:14px;min-width:0}
section p{margin:4px 0 8px}
.wrap{overflow-x:auto;margin:0 -4px}
table{width:100%;font-size:14px;border-collapse:collapse;text-align:right;white-space:nowrap}
td,th{border-bottom:1px solid var(--line);padding:7px 6px}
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
#subset{padding:15px 0 4px;font-size:16px}
.tight td,.tight th{padding:5px 6px}
.note{font-size:12px;margin-top:9px}
.row{margin:9px 0 4px;gap:6px;font-size:13px}
select{max-width:100%}
.legend{gap:16px;font-size:13px;margin-top:10px}
.legend b:before{content:"";display:inline-block;margin-right:6px;width:20px;border-bottom:3px solid;vertical-align:middle}
.legend b.p:before{border-bottom-style:dashed}
svg{display:block;width:100%;touch-action:pan-y;cursor:crosshair}
text{font:12px system-ui,sans-serif;fill:#546d69}
#cursor{display:flex;flex-wrap:wrap;justify-content:space-between;gap:5px;font-size:14px}
input{accent-color:#047468;cursor:pointer}
#day{margin:10px 0 3px;width:100%}
label{cursor:pointer;display:flex;align-items:center;gap:4px;font-size:13px}
footer{padding:12px 4px;font-size:13px;color:var(--sub)}
@media(max-width:1050px){.grid{grid-template-columns:1fr}main{max-width:820px}#costHint{margin:0}}
@media(max-width:580px){main{padding:13px 9px}section{padding:12px}table,.list button{font-size:13px}.controls{font-size:13px}.controls button{padding:6px}.legend{gap:10px}td,th{padding:6px 4px}#cursor{font-size:12px}}
</style></head><body>
<main><header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b>
<nav><a href="REPORT.md">Study report</a><a href="quotes/QUOTES.md">Quote tests</a><a href="sensitivity-summary.csv">Volatility tests</a><a href="paths.csv">Path results</a></nav></header>
<h1>Could $1,000 grow to $4,000?</h1>
<p>Simulated gold markets · 1:500 modeled leverage · Fixed stops · Both strategies trade the same price paths.</p>
<div class="controls">
<div role="group" aria-label="Horizon"><button data-t="21">21 sessions</button><button data-t="42">42 sessions</button></div>
<div role="group" aria-label="Costs"><button data-c="base">Base costs</button><button data-c="stress">Higher costs</button></div>
<p id="costHint"></p></div>
<div id="goal" aria-live="polite"></div>
<div class="grid"><section>
<h2>How often did each account lose money?</h2>
<p>Choose a market to compare ending balances. Losses count paths finishing below $1,000.</p>
<div class="wrap" tabindex="0" aria-label="Market comparison">
<table class="list"><thead><tr><th rowspan="2">Market</th><th rowspan="2">Paths</th><th class="s" colspan="2">S06</th><th class="p" colspan="2">P12</th></tr>
<tr><th>Losses</th><th>Median</th><th>Losses</th><th>Median</th></tr></thead><tbody id="markets"></tbody></table>
</div>
<h2 id="subset"></h2>
<div class="wrap" tabindex="0" aria-label="Selected market">
<table class="tight"><thead><tr><th>All paths in this group</th><th class="s">S06</th><th class="p">P12</th></tr></thead><tbody id="stats"></tbody></table>
</div>
<p class="note">Each strategy starts fresh on each path. A target hit requires a minute ending with no open positions and at least $4,000 in the account.</p>
</section>
<section>
<div class="bar"><h2>Follow a single path</h2><select id="pick" aria-label="Price path"></select></div>
<p id="chosen"></p>
<label><input type="checkbox" id="pair" checked>Keep the same source sample when switching markets</label>
<div class="row"><span>Find the</span><select id="rank" aria-label="Rank by strategy"><option>S06</option><option>P12</option></select>
<button data-r="min">Lowest finish</button><button data-r="mid">Middle</button><button data-r="max">Highest</button><button id="jump">Gap example</button></div>
<p id="gapNote" class="note" hidden></p>
<div class="legend"><b class="s">S06 · USD</b><b class="p">P12 · USD</b><b class="g">Gold · start 100</b></div>
<svg id="plot" role="img" aria-label="Daily account balances above, gold index below"></svg>
<input id="day" min="0" max="42" type="range" aria-label="Session on chart">
<div id="cursor" aria-live="polite"></div>
<div class="wrap" tabindex="0" aria-label="Selected path results">
<table class="tight" style="margin-top:10px"><thead><tr><th id="finish"></th><th class="s">S06</th><th class="p">P12</th></tr></thead>
<tbody id="detail"></tbody></table></div>
<p class="note">The lines show session closes. Maximum equity drawdown includes open positions and intraday moves. It can exceed the visible decline.</p>
</section></div>
<footer>21 and 42 trading sessions approximate one and two months. The scenario mix is a design choice. Counts describe these simulations and cannot establish future probabilities. No live orders.</footer>
</main>
<script>
'use strict';
const data=__PATHS__;
const $=id=>document.getElementById(id), codes=['S06','P12'], each=(q,fn)=>document.querySelectorAll(q).forEach(fn);
const usd=x=>x.toLocaleString('en-US',{style:'currency',currency:'USD'}), pct=x=>x.toFixed(2)+'%';
const escapeHTML=t=>String(t).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
let t=42, cost='base', group=0, active, day=t;
const names=['All markets',...new Set(data.map(p=>p.name))];
const sets=names.map((n,i)=>i?data.filter(p=>p.name===n):data);
const get=(p,k)=>p.m[cost+t+k];
const count=(a,fn)=>a.filter(fn).length;
function stats(a,k){
 const r=a.map(p=>get(p,k)).sort((x,y)=>x.end-y.end), n=r.length;
 return {med:(r[(n-1)>>1].end+r[n>>1].end)/2, min:r[0].end,max:r[n-1].end,
   hits:count(r,x=>x.high>=4000),ends:count(r,x=>x.end>=4000),wins:count(r,x=>x.end>1000),
   losses:count(r,x=>x.end<1000),dd:Math.max(...r.map(x=>x.dd))};
}
function rows(a,fields){
 return fields.map(([label,key,format=String])=>'<tr><td>'+label+'</td>'+a.map(r=>'<td>'+format(r[key])+'</td>').join('')+'</tr>').join('');
}
function refresh(){
 each('[data-t]',b=>b.setAttribute('aria-pressed',Number(b.dataset.t)===t));
 each('[data-c]',b=>b.setAttribute('aria-pressed',b.dataset.c===cost));
 $('costHint').textContent=cost==='base'?'$0.22 spread with standard fees and slippage':'$0.32 spread with doubled fees and slippage';
 let totals=sets.map(set=>codes.map(k=>stats(set,k)));
 $('goal').innerHTML='<b>Reached $4,000 within '+t+' sessions</b> &nbsp; '+codes.map((k,i)=>k+' &nbsp; '+totals[0][i].hits+' of '+data.length+' paths').join(' &nbsp; · &nbsp; ');
 $('markets').innerHTML=totals.map((pair,i)=>'<tr data-i="'+i+'"><th><button>'+escapeHTML(names[i])+'</button></th><td>'+sets[i].length+'</td>'+pair.map(v=>'<td>'+v.losses+'</td><td class="'+(v.med<1000?'bad':'')+'">'+usd(v.med)+'</td>').join('')+'</tr>').join('');
 each('[data-i]',r=>r.onclick=()=>{
   group=Number(r.dataset.i);
   if(!$('pair').checked) active=null;
   else if(group) active=sets[group].find(p=>p.rep===active.rep);
   choose();
 });
 $('day').max=t;
 choose();
}
function choose(){
 const set=sets[group];
 each('[data-i]',r=>{const on=Number(r.dataset.i)===group;r.classList.toggle('chosen',on);r.querySelector('button').setAttribute('aria-pressed',on)});
 $('subset').textContent=names[group]+' · '+set.length+' paths';
 $('stats').innerHTML=rows(codes.map(k=>stats(set,k)),[
  ['Profitable finishes','wins'],['Lowest finish','min',usd],['Median finish','med',usd],['Highest finish','max',usd],
  ['Worst equity drawdown','dd',pct],['Reached $4,000','hits'],['Finished at $4,000 or above','ends']]);
 $('pick').innerHTML=set.map(p=>'<option value="'+p.id+'">Path '+p.id+'</option>').join('');
 if(!active)rank('mid');else show();
}
function rank(mode){
 const k=$('rank').value;
 const a=sets[group].slice().sort((x,y)=>get(x,k).end-get(y,k).end);
 active=a[mode==='min'?0:mode==='max'?a.length-1:(a.length-1)>>1]; show();
}
function show(){
 $('pick').value=active.id;
 $('gapNote').hidden=active.id!==419 || cost!=='base';
 $('gapNote').textContent='Session 1 · The simulated price jumped below the stop. Both accounts lost $199.42 against $9.99 planned. Select Mixed blocks with the same source sample for comparison.';
 $('chosen').textContent=active.name+' · Source sample '+(active.rep+1)+' · Path '+active.id+' of '+data.length;
 $('finish').textContent='Through session '+t;
 $('detail').innerHTML=rows(codes.map(k=>get(active,k)),[
 ['Ending balance','end',usd],['Highest flat balance','high',usd],['Max equity drawdown','dd',pct],['Trades','trades']]);
 draw();
}
function draw(){
 const D=active.d.slice(0,t+1),idx=cost==='base'?1:3;
 const plot=$('plot'),W=Math.max(302,plot.clientWidth),x=i=>64+(W-80)*i/t;
 plot.setAttribute('viewBox','0 0 '+W+' 312');
 let out='',marks='';
 function panel(cols,top,h,base){
   const v=D.flatMap(d=>cols.map(c=>d[c])),hi=Math.max(...v),lo=Math.min(...v);
   const pad=Math.max((hi-lo)*.1,base*.001), y=n=>top+h*(hi+pad-n)/(hi-lo+2*pad);
   const fmt=n=>base===100?n.toFixed(1):'$'+n.toFixed(hi-lo<3?2:0);
   for(const z of [hi+pad,base,lo-pad]){
     if(z!==base&&Math.abs(y(z)-y(base))<16)continue;
     out+='<path stroke="'+(z===base?'#9bada8':'#dfebe4')+'" stroke-dasharray="4 3" d="M64 '+y(z)+'H'+x(t)+'"/><text x="57" y="'+(y(z)+4)+'" text-anchor="end">'+fmt(z)+'</text>';
   }
   for(const c of cols){
     const ink=c===0?'#99610c':c===idx?'#067064':'#664db1';
     out+='<path fill="none" stroke-linejoin="round" stroke-width="2.4" stroke="'+ink+'" '+(c===idx+1?'stroke-dasharray="6 4"':'')+' d="M'+D.map((d,i)=>x(i)+','+y(d[c])).join(' L')+'"/>';
     marks+='<circle cx="'+x(day)+'" cy="'+y(D[day][c])+'" r="4" fill="'+ink+'" stroke="white"/>';
   }
 }
 panel([idx,idx+1],15,158,1000);panel([0],207,74,100);
 for(let i=0;i<=t;i+=7)out+='<text x="'+x(i)+'" y="304" text-anchor="middle">'+i+'</text>';
 plot.innerHTML=out+'<path stroke="#4d615c" d="M'+x(day)+' 8V285"/>'+marks;
 $('day').value=day;
 $('cursor').innerHTML='<b>Session '+day+'</b><b class="s">'+usd(D[day][idx])+'</b><b class="p">'+usd(D[day][idx+1])+'</b><b class="g">'+D[day][0].toFixed(2)+'</b>';
}
each('[data-c]',b=>b.onclick=()=>{cost=b.dataset.c;refresh()});
each('[data-t]',b=>b.onclick=()=>{t=Number(b.dataset.t);day=t;refresh()});
each('[data-r]',b=>b.onclick=()=>rank(b.dataset.r));
$('jump').onclick=()=>{
 const example=data.find(p=>p.id===419);
 if(!example)return;
 active=example;cost='base';group=names.indexOf(active.name);day=1;$('pair').checked=true;refresh();
};
$('pick').onchange=e=>{active=sets[group].find(p=>p.id===Number(e.target.value));show()};
$('day').oninput=e=>{day=Number(e.target.value);draw()};
function point(e){
 const box=$('plot').getBoundingClientRect();
 day=Math.min(t,Math.max(0,Math.round((e.clientX-box.left-64)*t/(box.width-80))));draw();
}
$('plot').onpointerdown=point;
$('plot').onpointermove=e=>{if(e.buttons)point(e)};
window.addEventListener('resize',draw);
refresh();
</script></body></html>"""


if __name__ == "__main__":
    build()
