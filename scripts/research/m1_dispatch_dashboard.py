"""Render the two local dispatch CSVs as one standalone comparison."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-dispatch-mt5-2026-12-26"
CODES = ("S06", *(f"F{i:02}" for i in range(1, 11)))
POLICIES = tuple(f"E{i}" for i in range(5))
CANDLE = ("base_net dd_pct trades positive_weeks week_count stress_net stress_dd late_net "
          "late_wins late_total median5 profitable5 total5").split()
EXECUTION = ("instant_net combined_net second_net prior_net recent_net stress_net fills dd_pct "
             "timings_positive timings_total").split()


def parse(row, keys, flag):
    values = {k: float(row[k]) for k in keys}
    truth = str(row[flag]).lower()
    if not all(map(math.isfinite, values.values())) or truth not in ("true", "false"):
        raise ValueError(f"Invalid values for {row['code']}")
    values[flag] = truth == "true"
    return values


def render(summary, execution):
    rules = {}
    for r in summary:
        code = r["code"]
        if code in rules or code not in CODES:
            raise ValueError(f"Unexpected or duplicate rule {code}")
        rules[code] = dict(code=code, description=r["description"], policies={},
                           **parse(r, CANDLE, "selected"))
    if set(CODES) != set(rules):
        raise ValueError(f"Missing market rules {sorted(set(CODES) - set(rules))}")
    names = {}
    for r in execution:
        p = r["policy"]
        table = rules[r["code"]]["policies"]
        if p in table or p not in POLICIES or names.setdefault(p, r["policy_name"]) != r["policy_name"]:
            raise ValueError(f"Duplicate or inconsistent execution policy {p}")
        table[p] = parse(r, EXECUTION, "passed")
    if any(set(r["policies"]) != set(POLICIES) for r in rules.values()):
        raise ValueError("Each market rule needs five execution policies")
    data = dict(rules=[rules[c] for c in CODES], names={k: names[k] for k in POLICIES})
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return PAGE.replace("__STUDY__", encoded.replace("<", r"\u003c"))


def read(name):
    with (DOC / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def build():
    page = render(read("summary.csv"), read("execution.csv"))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Market filters and execution</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f5f1;color:#173437;font:15px/1.43 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1280px;margin:auto;padding:23px 24px 36px}
header,nav,.row,.legend,label{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.row{justify-content:space-between}
header{font-size:13px;font-weight:650}
header strong{font-size:12px;letter-spacing:.08em}
header strong:before{content:"";display:inline-block;width:8px;height:13px;background:#ad741b;transform:skewX(-14deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,37px);letter-spacing:-.04em;line-height:1.14;margin:18px 0 6px}
h2{font-size:18px;letter-spacing:-.025em;margin:0}
p{margin:6px 0;color:#445d60}
.alert{font-size:14px;color:#714916;border-left:3px solid #b77d22;padding-left:10px}
button,select{color:inherit;cursor:pointer;font:inherit}
button{background:transparent;border:0}
button:focus-visible,select:focus-visible,.scroll:focus-visible,a:focus-visible{outline:3px solid #cf891a;outline-offset:-2px}
section{border:1px solid #d5dfd9;border-radius:15px;background:white;margin-top:16px;overflow:hidden}
.intro{padding:14px 17px 8px}
.intro p{font-size:14px}
label{gap:8px;font-size:13px;font-weight:650}
select{color:#163c3d;background:white;border:1px solid #bbcfc9;padding:6px 9px;border-radius:8px;font-size:14px}
.legend,footer,.note{font-size:13px;color:#476261}
.swatch{display:inline-block;width:10px;height:10px;margin-right:5px;border-radius:2px}
.ref{background:#fae7c0;border:2px solid #aa761a}
.work{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:14px;padding:0 15px 14px}
.scroll{overflow:auto}
table{border-spacing:0;width:100%;font-size:14px}
th,td{text-align:right;vertical-align:middle;padding:7px 9px;white-space:nowrap;border-bottom:1px solid #e6ebe7}
thead th{font-size:12px;background:#edf2ef;padding:0}
th:first-child{position:sticky;left:0;text-align:left;z-index:1}
tbody th{font-size:13px;font-weight:450;white-space:normal;background:white}
.matrix{border-spacing:3px;min-width:690px;table-layout:fixed}
.matrix th,.matrix td{padding:0;border:0}
.matrix th:first-child{width:34%;box-shadow:3px 0 white}
.matrix thead th{text-align:center;background:white;font-size:13px;vertical-align:bottom;padding:4px 0}
.matrix thead th:first-child{text-align:left;padding-left:4px}
.matrix thead small{display:block;white-space:normal;font-size:10px;color:#536964;font-weight:500}
.matrix thead th.primary{color:#0b6254;border-bottom:2px solid #16806c}
.matrix .tile{position:relative;width:100%;min-height:36px;padding:6px 1px;display:block;border-radius:5px;font-size:13px;font-weight:650}
.tile.refcell{box-shadow:inset 0 0 0 2px #b07d24}
.tile.refcell:before{content:"";position:absolute;top:3px;left:3px;border:4px solid transparent;border-left-color:#a4710e;border-top-color:#a4710e}
.tile:hover,.tile[aria-pressed=true]{outline:2px solid #152f36;outline-offset:-2px}
.tile[aria-pressed=true]{text-decoration:underline;text-underline-offset:3px}
.matrix .tile:focus-visible{outline:3px solid #df951f;outline-offset:0}
.rule{display:flex;align-items:center;gap:7px;text-align:left;width:100%;padding:3px 1px;line-height:1.25}
.rule b{font-size:12px;padding:4px 5px;background:#ecf1ed;border-radius:5px;min-width:42px;text-align:center}
.rule[aria-pressed=true] b{background:#153d40;color:white}
.rule small{display:block;font-size:10px;font-weight:650;color:#885b11}
aside{background:#153d40;color:white;border-radius:12px;padding:16px}
aside h3{margin:0;font-size:20px;letter-spacing:-.02em}
aside p{color:#e1edeb;font-size:13px}
aside .sub{color:#d6e6e2;margin-top:14px;font-size:12px}
#value{font-size:29px;letter-spacing:-.035em;font-weight:650}
#compare{font-size:12px;color:#e0ebe7}
#outcome{font-size:12px;font-weight:600;color:#ffda94}
dl{display:grid;grid-template-columns:1fr auto;font-size:13px;gap:5px 9px;margin:14px 0}
dt{color:#cce1dd}dd{margin:0;text-align:right;font-weight:650}
.rule-list{border-top:1px solid #dce5e1;padding:8px 17px;font-size:12px;color:#476261}
.rule-list span{display:inline-block;margin:2px 17px 2px 0}
.rule-list b{color:#163c3d}
.note{margin:0;background:#fafbf9;padding:10px 16px}
.candles{min-width:1080px}
.candles th:first-child{min-width:200px;width:21%;box-shadow:1px 0 #e4ebe8}
.candles thead button{padding:11px 7px;font-weight:650;width:100%;text-align:inherit}
.candles thead button:hover,.candles thead th[aria-sort]:not([aria-sort=none]){background:#d6ebe3;color:#0b5145}
.candles tbody tr:hover>*,.candles tr.active>*{background:#eff7f4}
.candles tbody tr:first-child>*{border-bottom:2px solid #bbd0c9}
.loss{color:#972f2c}.gain{color:#00614f}
footer{margin-top:15px}
@media(max-width:1080px){
.work{grid-template-columns:1fr}
aside{display:grid;grid-template-columns:1fr 1fr;gap:9px 22px;align-items:center}
dl{margin:0}.matrix .tile{min-height:33px}
}
@media(max-width:740px){
main{padding:16px 10px}.intro{padding:12px 11px 7px}.row{gap:8px}
.work{padding:0 7px 8px;gap:9px}.legend{gap:7px;font-size:12px}
.matrix{min-width:542px}.matrix th:first-child{width:28%}
.rule{font-size:12px;gap:4px}.rule b{font-size:11px;min-width:33px;padding:4px 2px}
.matrix .tile{font-size:12px}.matrix thead small{font-size:10px}
.candles th:first-child{min-width:147px;width:14%}
aside{grid-template-columns:1fr;padding:14px}#value{font-size:25px}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Test plan</a><a href="summary.csv">Candle CSV</a><a href="execution.csv">Quote CSV</a></nav></header>
<h1>Which gold signals survived trading costs?</h1>
<p>11 market rules × 5 execution policies · $1,000 starting balance · 1:500 modeled leverage</p>
<p class="alert">All 55 combinations reuse just 15 recorded sessions. A profitable cell can reflect only a few trades. There is no independent holdout.</p>
<noscript>Open the CSV files above or enable JavaScript to compare results.</noscript>
<section>
<div class="intro">
<div class="row"><h2>Recorded quotes · December 4–24, 2026</h2><label>Show <select id="metric"></select></label></div>
<p id="context"></p>
<div class="row"><div class="legend" id="scale"></div><div class="legend"><span><i class="swatch ref"></i>S06 × E0 reference</span><span>E2 primary alternative</span></div></div>
</div>
<div class="work">
<div class="scroll" tabindex="0" role="region" aria-label="Execution comparison">
<table class="matrix" aria-label="Recorded quote simulations by market rule and execution policy">
<thead id="policies"></thead><tbody id="grid"></tbody></table></div>
<aside aria-live="polite">
<div>
<div class="row"><h3 id="key"></h3><span id="outcome"></span></div>
<p id="detail"></p>
<div class="sub" id="measure"></div><div id="value"></div>
<div id="compare"></div>
</div>
<div><dl id="breakdown"></dl><p class="sub" id="warning"></p></div>
</aside>
</div>
<div class="rule-list" id="names"></div>
<p class="note">Select a cell to inspect fills and downside. The combined test checks the quote after 150 ms, then simulates 250 ms of transmission. The recheck adds another 150 ms to refreshed requests. All 16 timing tests reuse the same quotes.</p>
</section>
<section id="candles">
<div class="intro"><div class="row"><h2>Minute candles · February 2 to December 22, 2026</h2><span id="pick" class="legend"></span></div>
<p>231 broker sessions per rule. Max DD measures the largest equity decline from a peak. Stress doubles slippage and fees. July results restart at $1,000.</p></div>
<div class="scroll" tabindex="0" role="region" aria-label="Candle results">
<table class="candles" aria-label="Market rules on the longer minute archive">
<thead id="head"></thead><tbody id="body"></tbody></table></div>
<p class="note">Select a heading to sort. S06 stays first. Five-session figures use overlapping $1,000 restarts. The median is an ending balance. Positive counts use all starts, including those that finished flat.</p>
</section>
<footer>
<p>Dollar results include modeled trading costs. Dates use broker time. The longer candle runs and short quote simulations use different execution assumptions and overlap in December.</p>
<p>The early selection uses historical candle results. The primary execution policy is a separate research choice. Passing the study checks does not establish live profitability.</p>
</footer>
</main>
<script>
const {rules,names}=__STUDY__, policies=Object.keys(names), el=id=>document.getElementById(id);
const metric=el('metric'), reference=rules[0].policies.E0, selected=rules.find(r=>r.selected);
let code=selected?.code||'S06',policy='E2',sort='code',asc=true;
const metrics={
 combined_net:['Combined net','All 15 sessions with the quote check and transmission delay.'],
 second_net:['Recheck net','A second check on refreshed requests before transmission.'],
 prior_net:['First eight sessions','December 4–15 with the combined check and transmission delay.'],
 recent_net:['Last seven sessions','December 16–24 with the combined check and transmission delay.'],
 fills:['Combined fills','Completed trades under the combined timing. More fills do not imply a better return.'],
 stress_net:['Double costs','Combined timing with twice the slippage and fees.'],
 dd_pct:['Combined drawdown','Largest decline from an equity peak under the combined timing. Lower values indicate smaller declines.'],
 instant_net:['Immediate net','Immediate execution on the recorded quotes.']
};
const labels={code:'Market rule',base_net:'Net',dd_pct:'Max DD',trades:'Trades',positive_weeks:'Weeks +',stress_net:'Stress net',
 stress_dd:'Stress DD',late_net:'July net',late_wins:'July 5-day +',median5:'Median 5-day',profitable5:'All 5-day +'};
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const safe=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const cash=n=>usd.format(n), pct=n=>n.toFixed(2)+'%';
const fmt=(k,v)=>k==='fills'?String(v):k==='dd_pct'?pct(v):cash(v);
const tests=rules.flatMap(r=>Object.values(r.policies));
function nameCell(r){
 return '<button class="rule" data-rule="'+r.code+'" aria-pressed="'+(r.code===code)+'"><b>'+r.code+'</b><span>'+safe(r.description)+(r.selected?'<small>Early pick</small>':'')+'</span></button>';
}
function info(){
 const r=rules.find(a=>a.code===code),t=r.policies[policy],k=metric.value;
 const d=t[k]-reference[k], unit=k==='dd_pct'?Math.abs(d).toFixed(2)+' pp':fmt(k,Math.abs(d));
 el('key').textContent=code+' × '+policy;
 el('outcome').textContent=t.passed?'Passed checks':'Checks unmet';
 el('detail').textContent=r.description+' · '+names[policy];
 el('measure').textContent=metrics[k][0];
 el('value').textContent=fmt(k,t[k]);
 el('compare').textContent=code==='S06'&&policy==='E0'?'Reference result':(d===0?'No change':(d>0?'+':'−')+unit)+' vs S06 × E0 ('+fmt(k,reference[k])+')';
 const values=[['Combined fills',t.fills],['Max drawdown',pct(t.dd_pct)],['Immediate',cash(t.instant_net)],['Combined',cash(t.combined_net)],
  ['Recheck',cash(t.second_net)],['First eight sessions',cash(t.prior_net)],['Last seven sessions',cash(t.recent_net)],
  ['Double costs',cash(t.stress_net)],['Profitable timings',t.timings_positive+' / '+t.timings_total]];
 el('breakdown').innerHTML=values.map(([label,value])=>'<dt>'+label+'</dt><dd>'+value+'</dd>').join('');
 el('warning').textContent=t.fills===0?'No combined fills. A flat result gives no evidence of profitability.':
  (t.fills<20?'Below the study minimum of 20 combined fills. ':'Only 15 recorded sessions. ')+'Each shorter period begins with a fresh $1,000.';
}
function paint(){
 const k=metric.value, count=k==='fills',dd=k==='dd_pct';
 const max=Math.max(...tests.map(t=>Math.abs(t[k]))), scale=max||1;
 function color(v){
  const t=Math.abs(v)/scale;
  const target=count?[113,176,212]:dd||v<0?[239,150,125]:[101,195,169];
  return 'rgb('+target.map((a,i)=>Math.round([244,246,244][i]*(1-t)+a*t)).join(',')+')';
 }
 el('context').textContent=metrics[k][1];
 const ticks=count||dd?[0,max]:[-max,0,max];
 el('scale').innerHTML=(max===0?[0]:ticks).map(v=>'<span><i class="swatch" style="background:'+color(v)+'"></i>'+fmt(k,v)+'</span>').join('');
 el('grid').innerHTML=rules.map(r=>{
  const cells=policies.map(p=>{
   const t=r.policies[p],v=t[k],label=r.code+' × '+p+' · '+metrics[k][0]+' '+fmt(k,v)+' · '+t.fills+' combined fills';
   const ref=r.code==='S06'&&p==='E0',on=r.code===code&&p===policy;
   return '<td><button class="tile'+(ref?' refcell':'')+'" data-cell="'+r.code+p+'" aria-pressed="'+on+'" aria-label="'+label+'" title="'+label+'" style="background:'+color(v)+'">'+fmt(k,v)+'</button></td>';
  }).join('');
  return '<tr><th scope="row">'+nameCell(r)+'</th>'+cells+'</tr>';
 }).join('');
 info();
}
function cell(r,k){
 const v=r[k];
 if(k==='dd_pct'||k==='stress_dd')return '<td>'+pct(v)+'</td>';
 if(k==='trades')return '<td>'+v+'</td>';
 const total={positive_weeks:'week_count',late_wins:'late_total',profitable5:'total5'}[k];
 if(total)return '<td>'+v+' / '+r[total]+'</td>';
 const origin=k==='median5'?1000:0;
 return '<td class="'+(v>origin?'gain':v<origin?'loss':'')+'">'+cash(v)+'</td>';
}
function candles(){
 const keys=Object.keys(labels);
 el('head').innerHTML='<tr>'+keys.map(k=>{
  const active=k===sort,aria=active?(asc?'ascending':'descending'):'none';
  return '<th scope="col" aria-sort="'+aria+'"><button data-sort="'+k+'">'+labels[k]+(active?(asc?' ↑':' ↓'):' ↕')+'</button></th>';
 }).join('')+'</tr>';
 const ordered=rules.slice(1).sort((a,b)=>(asc?1:-1)*(sort==='code'?rules.indexOf(a)-rules.indexOf(b):a[sort]-b[sort]));
 el('body').innerHTML=[rules[0],...ordered].map(r=>'<tr class="'+(r.code===code?'active':'')+'"><th scope="row">'+nameCell(r)+'</th>'+keys.slice(1).map(k=>cell(r,k)).join('')+'</tr>').join('');
}
metric.innerHTML=Object.entries(metrics).map(([k,v])=>'<option value="'+k+'">'+v[0]+'</option>').join('');
metric.value='combined_net';
el('policies').innerHTML='<tr><th scope="col">Market rule</th>'+policies.map(p=>'<th scope="col" class="'+(p==='E2'?'primary':'')+'">'+p+'<small>'+safe(names[p])+'</small></th>').join('')+'</tr>';
el('names').innerHTML=policies.map(p=>'<span><b>'+p+'</b> '+safe(names[p])+'</span>').join('');
el('pick').textContent=(selected?'Early pick '+selected.code:'No early pick')+' · '+tests.filter(t=>t.passed).length+' of 55 combinations passed all checks';
function choose(r,p,source){
 code=r;policy=p;paint();candles();
 const isCell=source==='grid', selector=isCell?'[data-cell="'+r+p+'"]':'[data-rule="'+r+'"]';
 el(source).querySelector(selector).focus({preventScroll:true});
 if(!isCell||window.innerWidth<=1080)el('key').scrollIntoView({block:'center'});
}
metric.addEventListener('change',paint);
for(const id of ['grid','body'])el(id).addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b)return;
 const token=b.dataset.cell;
 choose(token?token.slice(0,3):b.dataset.rule,token?token.slice(3):policy,id);
});
el('head').addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b)return;
 const k=b.dataset.sort;
 asc=sort===k?!asc:['code','dd_pct','stress_dd'].includes(k);
 sort=k;candles();el('head').querySelector('[data-sort="'+k+'"]').focus({preventScroll:true});
});
paint();candles();
</script></body></html>"""


if __name__ == "__main__":
    build()
