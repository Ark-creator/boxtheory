"""Build the self-contained GoldLogic stability report from the offline study CSVs."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-stability-mt5-2026-12-27"
CONTROL = ("S06", "P12", "U04", "T01A", "U01B")
FAMILY = {"J": "T01A", "K": "U01B"}
PHASES = ("older", "early", "late", "base", "stress")
QUOTES = ("main", "fast", "slow", "recheck", "stress", "instant")
TESTS = ("one", "two", "older", "costs", "sim21", "sim42", "harsh42",
         "jitter", "extra", "omit")


def read(name):
    with (DOC / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def group(rows, key, expected, codes, metrics):
    out = {}
    for r in rows:
        sample, code = r[key], r["code"]
        g = out.setdefault(sample, {})
        if code in g:
            raise ValueError(f"Duplicate {sample} / {code}")
        values = {}
        for k in metrics.split():
            if k in ("joint", "touched", "finished") and r[k] in ("", None):
                values[k] = None
                continue
            v = float(r[k])
            if not math.isfinite(v):
                raise ValueError(f"Invalid {k} for {sample} / {code}")
            values[k] = v
        g[code] = values
    if set(out) != set(expected) or any(set(g) != set(codes) for g in out.values()):
        raise ValueError(f"Unexpected or incomplete {key} groups")
    return out


def render(selection, history, quotes, summary):
    families = {f"{f}{n:02}":p for f,p in FAMILY.items() for n in range(1,13)}
    names = {r["code"]: r["description"] for r in selection}
    parents = {r["code"]: r["parent"] for r in selection}
    codes = [*CONTROL, *families]
    if (len(names) != len(selection) or not set(codes) <= set(names)
            or any(parents[k] != families.get(k,k) for k in codes)):
        raise ValueError("Check strategy labels and parent assignments")
    picks = [r["code"] for r in selection if str(r["selected"]).lower() == "true"]
    if len(picks) != 2 or {families.get(k) for k in picks} != set(FAMILY.values()):
        raise ValueError("Expected a selected challenger from each family")
    picks.sort()
    base = [*CONTROL, *picks]
    extra = sorted({r["code"] for r in summary} - set(base))
    show = [*base, *extra]
    metrics = "sessions trades net dd_pct"
    data = dict(
        codes=codes, names=names, parents=parents, picks=picks, extra=extra, show=show,
        eligible={r["code"]: str(r["eligible"]).lower()=="true" for r in selection},
        history=group(history, "phase", PHASES, codes, metrics),
        quotes=group(quotes, "phase", QUOTES, codes, metrics),
        tests=group(summary, "test", TESTS, show,
                    "runs profitable median worst best max_dd joint touched finished"),
    )
    for test, rows in data["tests"].items():
        if len({r["runs"] for r in rows.values()}) != 1:
            raise ValueError(f"Unmatched samples in {test}")
        for code, r in rows.items():
            n = r["runs"]
            if (n < 1 or not r["worst"] <= r["median"] <= r["best"] or r["max_dd"] < 0
                    or any(x is not None and (x < 0 or x > n or not x.is_integer())
                           for x in [r[k] for k in ("profitable", "touched", "finished", "joint")])):
                raise ValueError(f"Invalid summary for {code} / {test}")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return PAGE.replace("__DATA__", encoded)


def build():
    html = render(*(read(k) for k in ("selection", "history", "quotes", "summary")))
    cases = ("T01A","J12","F1","F2")
    def matched(name,**where):
        subset = [t for t in read("pause/"+name) if all(t[k]==v for k,v in where.items())]
        if len(subset)!=4 or {r["code"] for r in subset}!=set(cases):
            raise ValueError("Unmatched follow-up rows")
        return {t["code"]:t for t in subset}
    history = matched("history",phase="base")
    q = matched("quotes",phase="main")
    paths = matched("repeat",source="both",test="sim42",regime="All")
    delays = matched("summary",test="jitter")
    omitted = matched("removed-summary",test="jitter")
    rows = []
    for code in cases:
        h,r,m,full,sub = (group[code] for group in (history,q,paths,delays,omitted))
        def cash(t,key="net"):
            amount = float(t[key])
            return f'<td style="color:var(--{"red" if amount<0 else "green"})">{"−" if amount<0 else "+"}${abs(amount):,.2f}</td>'
        rows.append(f'<tr><th scope="row">{code}</th><td>{"0.25" if code.startswith("F") else "0.50"}%</td>'
                    f'<td>{"Half" if code in ("J12","F2") else "Usual"}</td>{cash(h)}<td>{float(h["dd_pct"]):.2f}%</td>'
                    f'{cash(r)}<td>{int(m["profitable"])}/512</td>{cash(m,"median")}'
                    f'<td>{int(full["profitable"])}/64</td>{cash(full,"median")}'
                    f'<td>{int(sub["positive"])}/64</td>{cash(sub,"median")}</tr>')
    (DOC / "index.html").write_text(html.replace("__PAUSE_ROWS__","".join(rows)), encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Profit and drawdown across tests</title>
<style>
*{box-sizing:border-box}
:root{--ink:#153435;--muted:#486565;--line:#dbe5e0;--green:#086858;--red:#9c382a;--gold:#94600e;--purple:#604598}
body{margin:0;color:var(--ink);background:#f1f4f0;font:15px/1.46 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1260px;margin:auto;padding:21px 26px}
header,.bar,.group,nav,.tabs,.range{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
header,.bar,.range{justify-content:space-between}
header,footer,nav{font-size:13px}
header b{font-size:12px;letter-spacing:.1em}
header b:before{content:"";display:inline-block;width:9px;height:14px;background:#ae7416;transform:skewX(-14deg);margin-right:9px;vertical-align:-2px}
a{color:var(--green);text-underline-offset:3px}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(25px,3.4vw,37px);line-height:1.15;letter-spacing:-.04em;margin:18px 0 6px}
h2{font-size:19px;letter-spacing:-.023em}
h3{font-size:16px;letter-spacing:-.015em}
p,footer{font-size:14px;color:var(--muted)}
button,select{font:inherit;color:inherit;cursor:pointer;background:white;border:1px solid #c7d5cf;border-radius:7px;padding:6px 10px;font-size:13px;max-width:100%}
button:hover{background:#eef5ef}
:is(button,select,a,.scroll):focus-visible{outline:3px solid #b57c21;outline-offset:1px}
label{display:inline-flex;align-items:center;flex-wrap:wrap;gap:6px;color:var(--muted);font-size:13px}
select{color:var(--ink);font-weight:580}
.tabs{gap:1px;padding:3px;background:#e3ebe6;border-radius:10px}
.tabs button{border:0;background:transparent;font-weight:600;padding:6px 10px}
.tabs button[aria-pressed=true]{background:#193f3e;color:white}
section{padding:17px 19px;background:white;border:1px solid var(--line);border-radius:14px;min-width:0;margin-top:15px}
section p{margin:5px 0 9px}
header strong, .muted{color:var(--muted)}
#title{font-size:16px;letter-spacing:-.01em}
#title b{font-size:18px;color:var(--purple);margin-right:8px}
#status{font-size:13px}
.deck{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:12px}
article{background:#fafbf9;border:1px solid var(--line);border-top:3px solid var(--green);border-radius:10px;padding:13px 15px}
article:nth-child(2){border-top-color:#bd8a32}
article:nth-child(3){border-top-color:#7161a1}
article h3{margin-bottom:8px}
article select{width:100%}
article .value{display:flex;gap:10px;align-items:baseline;margin:12px 0 5px;flex-wrap:wrap;color:var(--muted);font-size:13px}
.value strong{font-size:clamp(23px,2vw,29px);letter-spacing:-.035em;line-height:1}
.range{font-size:12px;color:var(--muted);margin:5px 0 8px;gap:3px}
.rail{height:7px;margin:11px 2px 0;position:relative;background:#e6ebe9;border-radius:5px}
.rail i,.rail u,.rail b{position:absolute;display:block}
.rail i{background:#859e9a;height:7px;border-radius:5px}
.rail u{height:15px;width:1px;background:#304641;top:-4px}
.rail b{height:13px;width:13px;border:2px solid white;background:var(--purple);border-radius:100%;top:-3px;transform:translateX(-50%)}
dl{display:grid;grid-template-columns:1fr auto;margin:0;font-size:13px}
dt,dd{border-top:1px solid var(--line);padding:5px 0;color:var(--muted)}
dd{font-weight:650;margin:0;text-align:right;color:var(--ink)}
.note{font-size:13px;margin-top:9px}
.loss{color:var(--red)}.win{color:var(--green)}
.notice{border-left:4px solid #bc872f;background:#fff8e9;color:#684818;margin:10px 0 0;padding:8px 12px;font-size:13px}
.scroll{overflow:auto;margin:6px -4px 0}
table{width:100%;font-size:14px;border-collapse:collapse;text-align:right;white-space:nowrap}
th,td{border-bottom:1px solid var(--line);padding:6px 9px}
th{font-weight:620}
tbody th,thead tr:last-child th:first-child{position:sticky;left:0;background:white;text-align:left;z-index:1}
thead th{font-size:12px;color:var(--muted)}
th.col{color:var(--green);text-align:center;background:#eef6f3;font-size:13px}
th.col.sim{color:var(--gold);background:#fff8eb}
th.col.tick{color:var(--purple);background:#f5f3fc}
tbody tr:hover>*{background:#f5f9f8}
tbody tr:last-child>*{border-bottom:0}
td.label,th.label{text-align:left}
td.sep{border-left:1px solid var(--line)}
td.good{font-weight:650;background:#e8f5ec;color:var(--green)}
td.negative{background:#fff2ed;color:var(--red)}
tbody button{font-weight:650;padding:4px 9px;min-width:64px}
tr.current>*{background:#f4f2fc}
tr.current button{background:#624d97;color:white;border-color:#624d97}
tr.current th{border-left:3px solid #624d97}
#evidence{margin-top:13px}
#evidence td,#evidence th{padding:4px 8px}
#grid{max-height:420px}
#grid tbody td,#grid tbody th{padding:6px 8px}
#grid .label{white-space:normal;font-size:13px;min-width:160px;max-width:270px}
#grid thead th{position:sticky;top:0;z-index:2;background:white}
#grid thead th:first-child{z-index:3}
#grid tbody .selected th{color:var(--purple);background:#f4f0fe}
#grid tbody .reference>*{background:#f1f6f3}
#controls{margin-top:11px}
#controls label{flex:1 0 auto}
#controls select{min-width:116px;flex:1}
#hint{margin:10px 0 4px;color:var(--ink)}
footer{padding:12px 3px}
@media(max-width:965px){main{padding:16px 13px}.deck{grid-template-columns:1fr}.value strong{font-size:26px}article select{max-width:260px}article h3{margin:0}article>.bar{margin-bottom:4px}}
@media(max-width:650px){section{padding:13px 11px}main{padding:12px 8px}article{padding:12px}table{font-size:13px}td,th{padding:6px}#controls label{width:100%}.scroll{border-right:1px solid var(--line)}#controls{gap:6px}#controls label{justify-content:space-between}#controls select{flex:0 1 70%}}
</style></head><body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</b>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Test plan</a><a href="bridge/BRIDGE.md">Candles vs quotes</a><a href="data/DATA.md">Data coverage</a></nav></header>
<h1>Did higher profits come with lower drawdown?</h1>
<p>Offline simulations · $1,000 starting balance · 1:500 modeled leverage · Costs included · No live trades</p>
<div class="notice"><b>No model passed every check.</b> With December 23 entries excluded, J12 and F2 each lost money on all 64 timing schedules. <a href="pause/PAUSE.md">Review the daily pause experiment</a></div>
<section>
<div class="bar"><h2>Three tests of the same strategy</h2>
<div class="group"><label>Strategy <select id="strategy"></select></label><button id="swap">View parent</button></div></div>
<p id="title"></p><p id="status"></p>
<div class="deck">
<article><div class="bar"><h3>Historical starts</h3>
<select id="past" aria-label="Historical start period"><option value="one">One month · 2026</option>
<option value="two" selected>Two months · 2026</option><option value="older">42 eligible sessions · 2025</option>
<option value="costs">Two months · Higher costs</option></select></div><div id="pastData"></div></article>
<article><div class="bar"><h3>Simulated gold markets</h3>
<select id="paths" aria-label="Simulated market horizon"><option value="sim21">21 sessions</option>
<option value="sim42" selected>42 sessions</option><option value="harsh42">42 sessions · Higher costs</option></select></div>
<div id="pathsData"></div></article>
<article><div class="bar"><h3>December quotes</h3>
<select id="delay" aria-label="Quote execution test"><option value="jitter">Variable execution delays</option>
<option value="extra">Extra refresh check</option><option value="omit">Omit one entry day</option></select></div>
<div id="delayData"></div></article>
</div>
<p class="note">Each line spans the worst to best net result. The dot marks the median and the tick marks $0 on a shared dollar scale. Drawdown includes open positions. Losses can exceed the planned 2% per trade if prices jump.</p>
<div class="notice" id="outcome" aria-live="polite"></div>
<div class="bar" id="evidence"><h3>Compare the selected tests</h3>
<div class="tabs" role="group" aria-label="Table metrics"><button data-mode="net">Net and drawdown</button><button data-mode="counts">Profitable and improved</button></div></div>
<div class="scroll" tabindex="0" aria-label="Compare model results across the selected tests"><table id="compare"></table></div>
<p class="note" id="meaning"></p>
</section>
<section>
<div class="bar"><h2>How much did one trading day matter?</h2><a href="pause/removed-summary.csv">Timing results</a></div>
<p>In this follow-up, the smaller size applies when costs exceed 20% of the recent average true range. Each strategy pauses new entries after reaching the daily gain shown with no positions open.</p>
<div class="scroll" tabindex="0" aria-label="Profit and drawdown when omitting December 23 entries">
<table><thead><tr><th colspan="3">Rules</th><th colspan="2">2026 candles</th><th>MT5 quotes</th><th colspan="2">42-session simulations</th><th colspan="2">All December dates</th><th colspan="2">Omit Dec 23 entries</th></tr>
<tr><th>Model</th><th>Pause</th><th>Size</th><th>Net</th><th>Max DD</th><th>Main net</th><th>Profitable</th><th>Median</th><th>Profitable</th><th>Median</th><th>Profitable</th><th>Median</th></tr></thead>
<tbody>__PAUSE_ROWS__</tbody></table></div>
<p class="note">The simulation columns combine both batches of 256 markets. The last four columns reuse the same recorded quotes and 64 timing schedules, changing only whether new trades can open on December 23.</p>
<nav><a href="blocks/BLOCKS.md">Resampled quote days</a><a href="range/RANGE.md">Sideways markets</a><a href="pause/repeat.csv">All market environments</a></nav>
</section>
<section>
<div class="bar"><h2>All 24 refinements and five benchmarks</h2>
<div class="group"><a href="history.csv">Candle data</a><a href="quotes.csv">Quote data</a></div></div>
<p>Compare each change with its original model on the same prices. Changes in maximum equity drawdown (DD) are measured in percentage points (pp). A smaller loss can still improve net profit.</p>
<div class="group" id="controls">
<label>Candles <select id="phase"><option value="base">Feb–Dec 2026</option><option value="older">2025 sample</option>
<option value="early">Feb–Jun 2026</option><option value="late">July restart</option><option value="stress">Higher costs</option></select></label>
<label>Quotes <select id="quote"><option value="main">Main timing</option><option value="fast">Faster check</option><option value="slow">Slower check</option>
<option value="recheck">Extra check</option><option value="stress">Higher costs</option><option value="instant">Instant</option></select></label>
<label>Rows <select id="filter"><option value="all">All models</option><option value="J">T01A family</option>
<option value="K">U01B family</option><option value="joint">Better on both candle measures</option>
<option value="positive">Profitable on quotes</option></select></label>
<label>Sort <select id="sort"><option value="net">Highest candle net</option><option value="dd">Lowest candle DD</option>
<option value="quote">Highest quote net</option><option value="code">Strategy code</option></select></label>
</div>
<p class="note" id="hint" aria-live="polite"></p>
<div class="scroll" id="grid" tabindex="0" aria-label="Refinements and changes from their parents"><table>
<thead><tr><th>Code</th><th class="label">Rule</th><th>Parent</th><th>Trades</th><th>Net</th>
<th>Net change</th><th>Max DD</th><th>DD change</th><th>Quote net</th><th>Quote DD</th></tr></thead>
<tbody id="runs"></tbody></table></div>
<p class="note">Green change cells indicate higher net and lower drawdown together. Red quote cells indicate losses. The J models start from T01A. The K models start from U01B. Candle and quote periods overlap, so their profits cannot be added.</p>
</section>
<footer>These tests reuse historical prices and overlapping dates. Counts describe the tested cases and cannot establish the odds of future profit. &nbsp; <a href="summary.csv">All test summaries</a> · <a href="selection.csv">Selection results</a></footer>
</main><script>
'use strict';
const d=__DATA__;
const $=id=>document.getElementById(id),val=id=>$(id).value;
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const usd=x=>money.format(x),pct=x=>x.toFixed(2)+'%',tone=x=>x<0?'loss':x>0?'win':'';
const sign=x=>x!==0&&Math.abs(x)<.005?(x<0?'−':'+')+'$'+Math.abs(x).toFixed(4):(x>0?'+':'')+usd(x);
const pp=x=>(x>0?'+':'')+x.toFixed(x!==0&&Math.abs(x)<.005?6:2)+' pp';
const ids=['past','paths','delay'];
const labels=['Historical starts','Simulated markets','December quotes'];
const details={
 S06:'Original strategy with the full loss streak carried forward',
 P12:'Carry at most one loss into the next trading day',
 U04:'Half size on trend pullbacks when volatility is low',
 T01A:'6× exposure limit, tighter order checks and a 0.50% daily profit pause',
 U01B:'6× exposure limit and a 0.75% daily profit pause'
};
const name=k=>details[k]||d.names[k]||k;
const child=k=>d.parents[k]&&d.parents[k]!==k;
const ratio=(r,n)=>n==null?'—':n+' / '+r.runs;
const joint=(k,r)=>child(k)?ratio(r,r.joint):'—';
let mode='net',back=null;
function evidence(){
 const k=val('strategy'),p=d.parents[k],paired=child(k);
 const tests=ids.map(id=>d.tests[val(id)]),rs=tests.map(g=>g[k]);
 const low=Math.min(0,...rs.map(r=>r.worst)),high=Math.max(0,...rs.map(r=>r.best));
 const pos=x=>100*(x-low)/(high-low||1);
 $('title').innerHTML='<b>'+esc(k)+'</b>'+esc(name(k));
 const status=d.picks.includes(k)?(d.eligible[k]?'Passed the initial screen':'Selected despite failing the initial screen'):
              d.extra.includes(k)?'Exploratory follow-up chosen after review':'Unchanged benchmark';
 $('status').textContent=status+(paired?' · Compared with '+p:'')+'. The initial screen used 2025 and February–June 2026 results.';
 $('swap').hidden=!paired&&!back;
 $('swap').textContent=paired?'Compare with '+p:'Return to '+back;
 $('swap').onclick=()=>{
   if(paired){back=k;$('strategy').value=p}
   else if(back){$('strategy').value=back;back=null}
   evidence();
 };
 rs.forEach((r,i)=>{
   const target=i<2&&r.touched!=null&&r.finished!=null;
   const lines=[['Profitable runs',ratio(r,r.profitable)],['Worst drawdown',pct(r.max_dd)]];
   if(paired)lines.push(['Parent median · '+esc(p),sign(tests[i][p].median)],['Improved both vs '+esc(p),joint(k,r)]);
   if(target)lines.push(['$4k hits / finishes',r.touched+' / '+r.finished]);
   if(i===2)lines.push(['Flat or losing runs',ratio(r,r.runs-r.profitable)]);
   $(ids[i]+'Data').innerHTML='<div class="value"><strong class="'+tone(r.median)+'">'+sign(r.median)+'</strong>Median net</div>'+
     '<div class="rail" aria-hidden="true"><i style="left:'+pos(r.worst)+'%;width:'+(pos(r.best)-pos(r.worst))+'%"></i>'+
     '<u style="left:'+pos(0)+'%"></u><b style="left:'+pos(r.median)+'%"></b></div>'+
     '<div class="range"><span>Worst '+sign(r.worst)+'</span><span>Best '+sign(r.best)+'</span></div>'+
     '<dl>'+lines.map(([l,x])=>'<dt>'+l+'</dt><dd>'+x+'</dd>').join('')+'</dl>';
 });
 const quote=rs[2];
 const alert=quote.median<0?'The median quote result was a loss of '+usd(-quote.median)+'.':
   quote.median===0?'The median quote result was flat.':'Median quote profit was '+usd(quote.median)+'.';
 const hit=rs.slice(0,2).some(r=>r.touched>0);
 $('outcome').textContent=k+' · '+alert+' '+(hit?'At least one displayed historical or simulated run reached $4,000.':
 'None of the displayed historical or simulated runs for this model reached $4,000.')+' A hit requires at least $4,000 at a minute close with no open positions. Finishes use the final balance.';
 document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
 const cols=mode==='net'?'<th>Median net</th><th>Worst DD</th>':'<th>Profitable</th><th>Both better</th>';
 const top='<thead><tr><th></th>'+labels.map((l,i)=>'<th colspan="2" class="col '+['','sim','tick'][i]+'">'+l+'</th>').join('')+
           '</tr><tr><th>Model</th>'+cols.repeat(3)+'</tr></thead>';
 const body=d.show.map(code=>{
   const cells=tests.map((g,i)=>{
     const a=g[code];
     if(mode==='counts')return '<td class="sep">'+ratio(a,a.profitable)+'</td><td>'+joint(code,a)+'</td>';
     return '<td class="sep '+(i===2&&a.median<0?'negative':tone(a.median))+'">'+sign(a.median)+'</td><td>'+pct(a.max_dd)+'</td>';
   }).join('');
   return '<tr class="'+(code===k?'current':'')+'"><th scope="row"><button data-code="'+esc(code)+'" aria-pressed="'+
     (code===k)+'">'+esc(code)+'</button></th>'+cells+'</tr>';
 }).join('');
 $('compare').innerHTML=top+'<tbody>'+body+'</tbody>';
 $('compare').querySelectorAll('button').forEach(b=>b.onclick=()=>{
   $('strategy').value=b.dataset.code;back=null;evidence();
   $('compare').querySelector('button[aria-pressed="true"]').focus({preventScroll:true});
 });
 $('meaning').textContent='Choose a model to update the cards. Both measures improve if net profit rises and drawdown falls on the same run compared with the parent. The development picks were '+
   d.picks.join(' and ')+'.'+(d.extra.length?' Follow-ups chosen after review include '+d.extra.join(' and ')+'.':'')+
   ' Simulated paths use 21 or 42 sessions for roughly one or two months. The quotes reuse December prices.';
}
function grid(){
 const h=d.history[val('phase')],q=d.quotes[val('quote')],filter=val('filter');
 const rows=d.codes.map(k=>{
   const p=d.parents[k],r=h[k],t=q[k],gain=r.net-h[p].net,dd=r.dd_pct-h[p].dd_pct;
   return {k,p,r,t,gain,dd,better:gain>0&&dd<0};
 });
 const sorters={net:(a,b)=>b.r.net-a.r.net,dd:(a,b)=>a.r.dd_pct-b.r.dd_pct,
                quote:(a,b)=>b.t.net-a.t.net,code:(a,b)=>a.k.localeCompare(b.k)};
 const keep={all:()=>true,J:a=>a.p==='T01A',K:a=>a.p==='U01B',joint:a=>a.better,positive:a=>a.t.net>0};
 const visible=rows.filter(keep[filter]).sort(sorters[val('sort')]);
 const changed=rows.filter(z=>z.p!==z.k);
 const align=changed.filter(z=>z.better&&z.t.net>0).length;
 $('hint').textContent='Across '+h.S06.sessions+' candle sessions, '+changed.filter(z=>z.better).length+' of '+changed.length+
   ' refinements improved both measures. Of these, '+align+' also earned a profit on '+q.S06.sessions+' quote sessions. Showing '+visible.length+' rows.';
 $('runs').innerHTML=visible.map(({k,p,r,t,gain,dd,better})=>{
    const ref=k===p,css=better?'good':'';
    return '<tr class="'+(ref?'reference':d.picks.includes(k)?'selected':'')+'"><th scope="row">'+esc(k)+'</th>'+
      '<td class="label">'+esc(name(k))+'</td><td>'+(ref?'—':esc(p))+'</td><td>'+r.trades+'</td>'+
      '<td class="'+tone(r.net)+'">'+sign(r.net)+'</td><td class="'+css+'">'+(ref?'—':sign(gain))+'</td>'+
      '<td>'+pct(r.dd_pct)+'</td><td class="'+css+'">'+(ref?'—':pp(dd))+'</td>'+
      '<td class="sep '+(t.net<0?'negative':tone(t.net))+'">'+sign(t.net)+'</td><td>'+pct(t.dd_pct)+'</td></tr>';
 }).join('')||'<tr><td colspan="10" class="label">No models meet this filter in the selected samples.</td></tr>';
 $('grid').scrollTop=0;
}
for(const k of [...d.picks,...d.extra,...d.show.filter(c=>!child(c))]){
 $('strategy').add(new Option(k+(d.picks.includes(k)?' · Initial pick':d.extra.includes(k)?' · Follow-up':' · Benchmark'),k));
}
$('strategy').value=d.picks[0];
$('strategy').onchange=()=>{back=null;evidence()};
for(const id of ids)$(id).onchange=evidence;
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;evidence()});
for(const id of ['phase','quote','filter','sort'])$(id).onchange=grid;
evidence();grid();
</script></body></html>"""


if __name__ == "__main__":
    build()
