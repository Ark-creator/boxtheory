"""Build a self-contained comparison of entry rules and trailing stops."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-ratchet-mt5-2026-12-27"
MODELS = ("P11", "P12")
ENTRIES = tuple(f"E{i}" for i in range(5))
TRAILS = tuple(f"T{i}" for i in range(6))
FIELDS = ("net dd trades stress_net stress_dd late_net positive5 total5 median5 worst5 "
          "quote_net fills recheck_net moved stopped positive_weeks weeks").split()


def render(summary):
    strategies, entries, trails = {m: {} for m in MODELS}, {}, {}
    for row in summary:
        model, e, t = row["model"], row["entry"], row["trail"]
        if model not in MODELS or e not in ENTRIES or t not in TRAILS or e+t in strategies[model]:
            raise ValueError(f"Unknown or duplicate combination {model} {e} {t}")
        if (entries.setdefault(e, row["entry_name"]) != row["entry_name"]
                or trails.setdefault(t, row["trail_name"]) != row["trail_name"]):
            raise ValueError(f"Changed entry or stop name at {model} {e} {t}")
        values = {k: float(row[k]) for k in FIELDS}
        flags = {k: str(row[k]).lower() for k in ("selected", "passed")}
        if (not all(map(math.isfinite, values.values())) or not set(flags.values()) <= {"true", "false"}
                or not 0 <= values["positive5"] <= values["total5"] or values["total5"] == 0
                or not 0 <= values["positive_weeks"] <= values["weeks"] or values["weeks"] == 0):
            raise ValueError(f"Invalid metrics for {model} {e} {t}")
        strategies[model][e+t] = dict(entry=e, trail=t, **values,
                                     **{k: v == "true" for k, v in flags.items()})
    if any(len(cases) != 30 for cases in strategies.values()):
        raise ValueError("Expected five entries and six stops in both sizing models")
    data = dict(models=strategies, entries={k: entries[k] for k in ENTRIES},
                trails={k: trails[k] for k in TRAILS})
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return PAGE.replace("__DATA__", encoded.replace("<", r"\u003c"))


def build():
    with (DOC / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        page = render(csv.DictReader(stream))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Entries and trailing stops</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f5f1;color:#173336;font:15px/1.44 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1270px;margin:auto;padding:23px 24px 36px}
header,nav,.line,.controls,.group,.legend,label{display:flex;gap:14px;flex-wrap:wrap;align-items:center}
header,.line,.controls{justify-content:space-between}
header{font-size:13px;font-weight:650}header strong{font-size:12px;letter-spacing:.08em}
header strong:before{content:"";display:inline-block;width:8px;height:13px;background:#ae7416;transform:skewX(-14deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,38px);letter-spacing:-.04em;line-height:1.13;margin:18px 0 6px}
h2{font-size:18px;letter-spacing:-.02em;margin:0}
p{margin:6px 0;color:#455e60}
.alert{font-size:14px;color:#734a15;border-left:3px solid #bc862e;padding-left:10px}
button,select{cursor:pointer;color:inherit;font:inherit}
button{border:0;background:transparent}
button:focus-visible,select:focus-visible,.scroll:focus-visible,a:focus-visible{outline:3px solid #ce8b1d;outline-offset:-2px}
.controls{margin:16px 0 10px;gap:9px}
.group{gap:2px;padding:4px;border-radius:11px;background:#e1e8e4}
.group button{padding:7px 11px;font-size:14px;font-weight:600;border-radius:8px}
.group button:hover{background:white}.group button[aria-pressed=true]{color:white;background:#153e40}
.group button:disabled{opacity:.48;cursor:default}
label{gap:7px;font-size:13px;font-weight:650}
select{border-radius:8px;border:1px solid #bbcdc7;padding:8px;background:white;font-size:14px;max-width:100%}
section{border:1px solid #d7e0dc;border-radius:15px;background:white;overflow:hidden;margin-bottom:14px}
.split{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:15px;padding:14px}
.panel{min-width:0}
.intro{padding:13px 16px 9px}.intro p,#context{font-size:14px}
.legend,.note,footer,#selection{font-size:13px;color:#476160}
.legend{margin:6px 0}
.legend i{display:inline-block;width:10px;height:10px;vertical-align:0;margin-right:5px;border-radius:2px}
.legend .ref{border:2px solid #946018;background:#f4ddaa}
.legend .pick{background:#5c4191;border-radius:50%}
.scroll{overflow:auto}
table{border-spacing:0;width:100%;font-size:14px}
td,th{padding:8px 10px;text-align:right;vertical-align:middle;white-space:nowrap;border-bottom:1px solid #e2ebe6}
th:first-child{position:sticky;left:0;text-align:left;z-index:1;box-shadow:1px 0 #e4ebe8}
thead th{font-size:12px;background:#ecf2ef}
tbody th{background:white;white-space:normal;font-weight:500;font-size:13px}
.matrix{table-layout:fixed;border-spacing:4px;min-width:700px}
.matrix th,.matrix td{white-space:normal;padding:0;border:0}
.matrix th:first-child{width:23%;box-shadow:4px 0 white}
.matrix thead th{padding:4px 0;text-align:center;background:white;vertical-align:bottom}
.matrix thead th:first-child{text-align:left;color:#496464}
.matrix thead span{display:block;color:#445e5e;font-size:11px;font-weight:500}
.matrix th.current{color:#075b4e;background:#e0f1eb;border-radius:5px}
.rule{display:flex;gap:7px;text-align:left;padding:4px;align-items:center;line-height:1.25}
.rule b{font-size:12px;padding:4px;background:#e9f0ec;border-radius:5px;min-width:30px;text-align:center}
.tile{width:100%;min-height:49px;position:relative;display:block;border-radius:6px;font-size:13px;font-weight:650;padding:6px 1px}
.tile.base{box-shadow:inset 0 0 0 2px #ac7718}
.tile.early:before{content:"";position:absolute;right:4px;top:4px;width:7px;height:7px;border-radius:50%;background:#5c4191;box-shadow:0 0 0 1px white}
.tile[aria-pressed=true],.tile:hover{outline:2px solid #142f32;outline-offset:-2px}
.tile[aria-pressed=true]{text-decoration:underline;text-underline-offset:3px}
.tile:focus-visible{outline:3px solid #cf8a16;outline-offset:0}
.note{padding:9px 13px;margin:8px 0 0;background:#f5f7f4;border-radius:9px}
aside{background:#153d40;color:white;border-radius:12px;padding:16px}
aside p{color:#e0eeeb;font-size:13px}
#flag{font-size:12px;color:#ffdd9b;font-weight:650}
#result{font-size:28px;font-weight:650;letter-spacing:-.03em}
#delta{color:#ddede9;font-size:13px}
dl{display:grid;grid-template-columns:1fr auto;gap:5px 8px;font-size:13px}
dt{color:#cce2de}dd{margin:0;font-weight:650;text-align:right}
#checks{font-size:12px;border-top:1px solid #ffffff30;padding-top:10px}
.details{min-width:960px}
.details th:first-child{min-width:155px;width:19%}
.details tbody tr:hover>*,.details tr.on>*{background:#eef7f3}
.details tr.on th{box-shadow:inset 4px 0 #148170}
.details button{width:100%}
.loss{color:#99312c}.gain{color:#006351}
@media(max-width:1120px){
.split{grid-template-columns:1fr}
aside{display:grid;gap:18px;grid-template-columns:1fr 1fr;align-items:center}
dl{margin:0}
}
@media(max-width:760px){
main{padding:16px 9px}.line,.controls{gap:8px}.group button{padding:7px 8px;font-size:13px}
.split{padding:10px 8px}.matrix{min-width:640px}.matrix th:first-child{width:19%}
.matrix .rule{display:block;font-size:12px}.matrix .rule b{display:inline-block;padding:2px 4px;margin-right:4px}
.tile{font-size:12px}aside{grid-template-columns:1fr;gap:8px}
.intro{padding:11px}td,th{padding:6px 8px}.details th:first-child{min-width:135px;width:14%}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Test plan</a><a href="summary.csv">Results CSV</a></nav></header>
<h1>Did trailing stops improve short-term results?</h1>
<p>5 entry rules × 6 stop rules × 2 sizing models · $1,000 starting balance · 1:500 modeled leverage</p>
<p class="alert">All 60 combinations reuse historical prices. Five-session windows overlap. Positive results remain exploratory and cannot guarantee future gains.</p>
<noscript>Open the results CSV above or enable JavaScript to compare the simulations.</noscript>
<div class="controls">
<div class="group" role="group" aria-label="Position sizing">
<button data-model="P11">P11 · Daily reset</button>
<button data-model="P12">P12 · Carry one loss</button>
</div>
<label>Show <select id="metric"></select></label>
<div class="group" role="group" aria-label="Comparison">
<button id="actual">Results</button><button id="difference">Change vs T0</button>
</div></div>
<section class="split">
<div class="panel">
<div class="line"><h2 id="heading"></h2><span id="selection"></span></div>
<p id="context"></p>
<div class="line"><div class="legend" id="scale"></div>
<div class="legend"><span><i class="ref"></i>E0 × T0 baseline</span><span><i class="pick"></i>Feb–Jun pick</span></div></div>
<div class="scroll" tabindex="0" role="region" aria-label="Entry and stop comparison">
<table class="matrix" aria-label="Simulated results by entry and stop rule">
<thead id="columns"></thead><tbody id="grid"></tbody></table></div>
<p class="note" id="hint"></p>
</div>
<aside aria-live="polite">
<div>
<div class="line"><h2 id="key"></h2><span id="flag"></span></div>
<p id="description"></p>
<p id="measure"></p><div id="result"></div><div id="delta"></div>
<p id="checks"></p>
</div>
<dl id="facts"></dl>
</aside></section>
<section>
<div class="intro"><h2 id="tableTitle"></h2>
<p>Each row uses the same entry rule and sizing model. The net change compares full-period profit with T0. Moved counts trades whose stop changed. Stopped counts trades that exited at a tightened stop.</p></div>
<div class="scroll" tabindex="0" role="region" aria-label="Details for the chosen entry">
<table class="details" aria-label="Stop outcomes">
<thead><tr><th>Stop rule</th><th>Net</th><th>Net change</th><th>Max DD</th><th>Trades</th><th>Moved</th><th>Stopped</th><th>5-session +</th><th>Median</th><th>Worst</th><th>Quote net</th></tr></thead>
<tbody id="details"></tbody></table></div>
</section>
<footer>
<p>Select a cell to inspect it. P11 resets the loss streak each session. P12 carries at most one prior loss into the next session. Each model’s early pick uses February through June.</p>
<p>Minute candles cover February 2 to December 22, 2026. Five-session results use fresh $1,000 starts from July onward. The positive count includes only profitable finishes. Median and worst are net dollars.</p>
<p>The 15 quote sessions from December 4 to 24 use a simulated 150 ms price check and 250 ms transmission. Recheck adds 150 ms for refreshed requests. All dates follow broker time and dollar results include modeled costs. These simulations offer no independent forward validation.</p>
</footer>
</main>
<script>
const {models,entries,trails}=__DATA__, el=id=>document.getElementById(id);
const metric=el('metric'),buttons=[...document.querySelectorAll('[data-model]')];
const metrics={
 median5:['Five-session median net','Median profit or loss from overlapping five-session restarts beginning in July.'],
 positive5:['Profitable five-session share','Share of five-session restarts from July onward that finished above $1,000.'],
 worst5:['Worst five-session net','Lowest net result from the same five-session restarts.'],
 late_net:['July restart net','A fresh $1,000 account from July 1 to December 22.'],
 net:['Full-period net','Continuous account from February 2 to December 22, 2026.'],
 dd:['Maximum drawdown','Largest percentage decline from an equity peak. Lower is better.'],
 positive_weeks:['Profitable weeks','Share of profitable weeks in the continuous account.'],
 trades:['Trades','Completed trades over the full candle history.'],
 moved:['Trades with a moved stop','Trades whose stop changed at least once during the candle replay.'],
 stopped:['Tightened stop exits','Exits at a tightened stop. This count does not measure whether an exit increased profit.'],
 stress_net:['Stress net','Continuous account with doubled fees and slippage.'],
 stress_dd:['Stress drawdown','Maximum equity drawdown when fees and slippage double. Lower is better.'],
 quote_net:['Quote net','Recorded bid and ask prices with a 150 ms check and 250 ms transmission.'],
 fills:['Quote fills','Number of fills in the combined 150 ms check and 250 ms transmission scenario.'],
 recheck_net:['Recheck net','Quote replay with another 150 ms check for each refreshed request.']
};
const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const usd=v=>money.format(v),pct=v=>v.toFixed(2)+'%';
const safe=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const isDD=k=>k==='dd'||k==='stress_dd';
const isMoney=k=>k==='net'||k.endsWith('_net')||k==='median5'||k==='worst5';
const isShare=k=>k==='positive5'||k==='positive_weeks';
const deltaOK=k=>isDD(k)||isMoney(k);
const sign=v=>v>0?'+':v<0?'−':'';
const raw=(r,k)=>k==='positive5'?100*r.positive5/r.total5:k==='positive_weeks'?100*r.positive_weeks/r.weeks:r[k];
const format=(k,v,d=false)=>{
 const a=d?Math.abs(v):v;
 const text=isDD(k)&&d?a.toFixed(2)+' pp':isDD(k)||isShare(k)?pct(a):isMoney(k)?usd(a):String(a);
 return (d?sign(v):'')+text;
};
const picked=m=>Object.entries(models[m]).find(([id,r])=>r.selected)?.[0];
let model='P11',key=picked('P11')||'E0T0',delta=false;
function stats(){
 const r=models[model][key],ref=models[model][r.entry+'T0'],k=metric.value;
 const amount=raw(r,k),base=raw(ref,k);
 el('key').textContent=model+' · '+r.entry+' × '+r.trail;
 el('description').textContent=entries[r.entry]+' · '+trails[r.trail];
 el('flag').textContent=r.selected?'Early pick':key==='E0T0'?'Baseline':'';
 el('measure').textContent=metrics[k][0]+(delta?' · change vs T0':'');
 el('result').textContent=format(k,delta?amount-base:amount,delta);
 el('delta').textContent=delta?'Result '+format(k,amount)+' · T0 '+format(k,base):
  'Same entry with T0 '+format(k,base)+(deltaOK(k)?' ('+format(k,amount-base,true)+')':'');
 el('checks').textContent=(r.passed?'Passed the historical checks.':'Did not pass all historical checks.')+' '+r.fills+' quote fills in 15 sessions.';
 const facts=[['Profitable starts',r.positive5+' / '+r.total5],['Median five-session net',usd(r.median5)],
  ['Worst five-session net',usd(r.worst5)],['Full-period net',usd(r.net)],['Max drawdown',pct(r.dd)],
  ['Profitable weeks',r.positive_weeks+' / '+r.weeks],['Stress net',usd(r.stress_net)],['Stress drawdown',pct(r.stress_dd)],
  ['July restart',usd(r.late_net)],['Quote net',usd(r.quote_net)],['Recheck net',usd(r.recheck_net)]];
 el('facts').innerHTML=facts.map(([a,b])=>'<dt>'+a+'</dt><dd>'+b+'</dd>').join('');
 el('tableTitle').textContent=model+' · '+r.entry+' · '+entries[r.entry];
 function cash(v,d=false){return '<td class="'+(v<0?'loss':v>0?'gain':'')+'">'+format('net',v,d)+'</td>';}
 el('details').innerHTML=Object.keys(trails).map(t=>{
  const id=r.entry+t,q=models[model][id];
  return '<tr class="'+(key===id?'on':'')+'"><th scope="row"><button class="rule" data-cell="'+id+'" aria-pressed="'+(key===id)+'"><b>'+t+'</b>'+safe(trails[t])+'</button></th>'+
   cash(q.net)+cash(q.net-ref.net,true)+'<td>'+pct(q.dd)+'</td><td>'+q.trades+'</td><td>'+q.moved+'</td><td>'+q.stopped+'</td><td>'+q.positive5+' / '+q.total5+'</td>'+
   cash(q.median5)+cash(q.worst5)+cash(q.quote_net)+'</tr>';
 }).join('');
}
function draw(){
 const k=metric.value,table=models[model],focus=table[key];
 if(!deltaOK(k))delta=false;
 buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.model===model)));
 el('actual').setAttribute('aria-pressed',String(!delta));
 el('difference').setAttribute('aria-pressed',String(delta));
 el('difference').disabled=!deltaOK(k);
 const value=(r,m)=>raw(r,k)-(delta?raw(m[r.entry+'T0'],k):0);
 const all=Object.values(models).flatMap(m=>Object.values(m).map(r=>value(r,m)));
 const limit=Math.max(...all.map(Math.abs)), opposing=delta||isMoney(k);
 const tint=v=>{
  const target=opposing?((isDD(k)?-v:v)>0?[98,191,165]:[239,146,120]):
   isDD(k)?[239,146,120]:isShare(k)?[98,191,165]:[120,179,213];
  const fraction=Math.abs(v)/(limit||1);
  return 'rgb('+target.map((a,i)=>Math.round([244,246,244][i]*(1-fraction)+a*fraction)).join(',')+')';
 };
 el('heading').textContent=metrics[k][0]+(delta?' · change vs T0':'');
 el('context').textContent=metrics[k][1];
 el('selection').textContent=(picked(model)?'Early pick '+picked(model).replace('T',' × T'):'No early pick')+
   ' · '+Object.values(table).filter(r=>r.passed).length+' of 30 passed';
 const ticks=limit===0?[0]:opposing?[-limit,0,limit]:[0,limit];
 el('scale').innerHTML=ticks.map(v=>'<span><i style="background:'+tint(v)+'"></i>'+format(k,v,delta)+'</span>').join('');
 el('columns').innerHTML='<tr><th scope="col">Entry ↓ &nbsp; Stop →</th>'+Object.keys(trails).map(t=>
  '<th scope="col" class="'+(t===focus.trail?'current':'')+'">'+t+'<span>'+safe(trails[t])+'</span></th>').join('')+'</tr>';
 el('grid').innerHTML=Object.keys(entries).map(e=>{
  const row='<th scope="row" class="'+(e===focus.entry?'current':'')+'"><div class="rule"><b>'+e+'</b>'+safe(entries[e])+'</div></th>';
  const cells=Object.keys(trails).map(t=>{
   const id=e+t,r=table[id],v=value(r,table),text=format(k,v,delta);
   const desc=model+' '+e+' '+t+' · '+metrics[k][0]+(delta?' vs T0':'')+' '+text+(r.selected?' · early pick':'');
   return '<td><button class="tile'+(id==='E0T0'?' base':'')+(r.selected?' early':'')+'" data-cell="'+id+'" aria-pressed="'+(key===id)+'" aria-label="'+desc+'" title="'+desc+'" style="background:'+tint(v)+'">'+text+'</button></td>';
  }).join('');
  return '<tr>'+row+cells+'</tr>';
 }).join('');
 el('hint').textContent=delta?
  'Each cell subtracts T0 for its own entry rule. Green marks improvement. '+(isDD(k)?'A negative change means less drawdown. Values are in percentage points (pp).':'A positive change means more profit.'):
  'Both sizing models share one color scale. '+(deltaOK(k)?'Switch to Change vs T0 to isolate each stop rule’s effect for the same entry.':'Change vs T0 is available for dollar results and drawdowns.');
 stats();
}
metric.innerHTML=Object.entries(metrics).map(([k,v])=>'<option value="'+k+'">'+v[0]+'</option>').join('');
metric.value='median5';
buttons.forEach(b=>b.addEventListener('click',()=>{
 const prior=key===(picked(model)||'E0T0');
 model=b.dataset.model;
 if(prior)key=picked(model)||'E0T0';
 draw();
}));
el('actual').addEventListener('click',()=>{delta=false;draw();});
el('difference').addEventListener('click',()=>{delta=true;draw();});
metric.addEventListener('change',draw);
for(const id of ['grid','details'])el(id).addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b)return;
 key=b.dataset.cell;draw();
 el(id).querySelector('[data-cell="'+key+'"]').focus({preventScroll:true});
});
draw();
</script></body></html>"""


if __name__ == "__main__":
    build()
