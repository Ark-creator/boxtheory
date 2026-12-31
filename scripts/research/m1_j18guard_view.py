"""Self-contained, offline comparison of J18, K03 and the controls."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18guard import DOC,read,chosen,require


def render():
    require(chosen()=="K03" and read("checks")[0]["hits"]=="2","Study changed")
    data = {name:read(name)for name in ("history","quotes/historical-summary","window-summary",
                                        "diagnostic-summary","summary")}
    data["windows"] = [{k:t[k]for k in ("code","cost","net","dd_pct","trades","start","last")}
                       for t in read("windows")]
    return PAGE.replace("__DATA__",json.dumps(data,separators=(",",":")))


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gold M1  |  J18 and K03</title>
<style>
*{box-sizing:border-box}body{background:#f4f4ef;color:#1a3639;margin:0;font:15px/1.45 'Segoe UI',sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1160px;margin:auto;padding:26px 24px 48px}nav,header,.row,.line{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
a{color:#036360;text-underline-offset:3px}nav{font-size:14px}header{font-weight:650;font-size:13px;letter-spacing:.06em}h1{font-size:clamp(26px,3vw,38px);letter-spacing:-.04em;line-height:1.15;margin:22px 0 10px}
h2{font-size:19px;margin:0;letter-spacing:-.02em}p{margin:6px 0 10px}.sub,footer{font-size:14px;color:#435b60}
section{background:white;padding:18px 21px;margin-top:15px;border-radius:12px;border:1px solid #dde3df}
.badge{color:#812b23;background:#ffebe5;padding:5px 10px;border-radius:6px;font-size:13px;font-weight:650}
.controls{background:#e2e9e6;padding:4px;display:inline-flex;border-radius:9px;gap:3px}
button,select{font:inherit;font-size:14px;cursor:pointer;background:transparent;border:none;padding:6px 11px;color:inherit;border-radius:6px}
select{background:white;border:1px solid #9eb6b2}button[aria-pressed=true]{background:#164444;color:#fff}
.wrap{overflow-x:auto;margin-top:6px}table{width:100%;border-collapse:collapse;font-size:14px;text-align:right;white-space:nowrap}
th,td{padding:7px 9px;border-bottom:1px solid #e7edeb}th{font-size:13px;color:#425e64;font-weight:600}
td:first-child,th:first-child{text-align:left;padding-left:6px;font-weight:650}
tr:last-child td{border:0}.j18{background:#eef7f4}.k03{background:#f1effb}.neg{color:#a73627}.pos{color:#006450}
.fine{font-size:13px;color:#50686d;margin:7px 0 0}
.split{display:grid;grid-template-columns:1.5fr 1fr;gap:16px}
#plot{width:100%;display:block;touch-action:pan-y;cursor:crosshair}input[type=range]{accent-color:#186560;width:100%;margin:4px 0}
.key{font-weight:650;font-size:14px}.teal{color:#006b64}.purple{color:#6751a7}
#callout{font-size:14px;font-weight:600;margin:4px 0 0}summary{font-weight:650;cursor:pointer}
footer{margin:16px 0}.aside{background:#173e40;color:white}.aside p{color:#dcebe7}.aside a{color:#d0f7ec}.aside b{color:white}
@media(max-width:820px){main{padding:16px 12px}.split{display:block}section{padding:14px}nav{letter-spacing:0}.row{gap:8px}body{font-size:14px}}
</style></head><body><main>
<header>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1
<nav><a href="REPORT.md">Full report</a><a href="PLAN.md">Rules</a><a href="quotes/QUOTES.md">Quotes</a><a href="gaps/GAPS.md">Gaps</a></nav></header>
<h1>Did filtering entries improve J18?</h1>
<p>K03 skipped profitable reversals. It earned less than J18 and had deeper drawdowns in the 2026 candle replay at both cost levels.</p>
<div class="row"><span class="sub">MT5 archives · $1,000 simulated accounts · 1:500 leverage · 3.5% maximum planned trade risk · 4× gross limit</span>
<span class="badge">K03 passed 2 of 10 checks</span></div>
<section><div class="row"><h2>Net results after trading costs</h2>
<div class="controls" role="group" aria-label="Costs"><button data-cost="base" aria-pressed="true">Standard costs</button><button data-cost="stress" aria-pressed="false">Higher costs</button></div></div>
<div class="wrap"><table><thead><tr><th>Strategy</th><th>Trades</th><th>231 sessions</th><th>Max equity DD</th><th>July restart</th><th>Positive / 84</th><th>Quote net</th><th>Delay median</th></tr></thead><tbody id="mainRows"></tbody></table></div>
<p class="fine">Candle replay from February 2 to December 22, 2026. DD means peak-to-trough drawdown. Quotes cover 15 sessions from December 4–24 with 64 variable timing schedules. The two samples overlap.</p>
<p class="fine" id="costInfo"></p></section>
<div class="split"><section><div class="row"><h2>What if we started later?</h2><div class="key"><span class="teal">● J18</span> &nbsp; <span class="purple">● K03</span></div></div>
<p class="fine">Net USD over 42 sessions. Adjacent windows share 41 sessions.</p>
<svg id="plot" viewBox="0 0 600 172" role="img" aria-label="Rolling account net by opening date"></svg>
<input type="range" id="position" aria-label="Starting session" min="0" max="83" value="0">
<div class="line fine"><span id="left"></span><span>Choose a starting date</span><span id="right"></span></div>
<div id="callout" aria-live="polite"></div></section>
<section class="aside"><h2>What changed?</h2><p>K03 checked the last 10 minutes, the preceding 20 minutes and the last completed M5 candle. It blocked trades with two opposing signals. It also limited trades when costs were high relative to volatility.</p>
<p><b>On December 23</b> the filter skipped a buy worth $14.96. A later sell lost $3.52. This accounted for most of the difference on the recorded quotes at standard costs.</p>
<p>All four accounts lost on the recorded quotes. No new demo sessions were available at the December 27 freeze.</p>
<a href="FORWARD.md">Frozen demo comparison at 21 and 42 sessions</a></section></div>
<section><div class="row"><h2>Simulated markets • 42 sessions</h2><div class="line">
<select id="design" aria-label="Block length"><option value="short">Five-session blocks</option><option value="long">21-session blocks</option></select>
<select id="regime" aria-label="Market condition"></select></div></div>
<div class="wrap"><table><thead><tr><th>Strategy</th><th>Profitable</th><th>Both halves positive</th><th>Median net</th><th>Median DD</th><th>Worst DD</th><th>Worst net</th></tr></thead><tbody id="simRows"></tbody></table></div>
<p class="fine" id="simNote"></p></section>
<section><h2>Which filter made the difference?</h2>
<p class="fine">These extra tests remove one rule at a time. We ran them after seeing K03’s results and kept the original selection frozen.</p>
<div class="wrap"><table><thead><tr><th>Rules</th><th>231 sessions</th><th>Max DD</th><th>July restart</th><th>Rolling median</th><th>Quote net</th><th>Delay median</th></tr></thead><tbody id="diagRows"></tbody></table></div>
</section><footer>Research only. The simulated paths reuse historical observations. Their frequencies do not predict future odds. The gross limit applies at submission and cannot guarantee a maximum loss.</footer>
</main><script>
const data=__DATA__, $=id=>document.getElementById(id);
const codes=['J12D1-P35','G15D4-P35','J18-P35','K03-P35'],labels=['Capped U04','G15D4','J18','K03'];
let cost='base',a=[],b=[];
function money(x){return (x<0?'−':x>0?'+':'')+'$'+Math.abs(x).toFixed(2)}
function td(x){return '<td>'+x+'</td>'}
function cash(x){return '<td class="'+(x<0?'neg':'pos')+'">'+money(x)+'</td>'}
function pct(x){return td((+x).toFixed(2)+'%')}
function row(i,s){return '<tr class="'+(i===2?'j18':i===3?'k03':'')+'">'+td(labels[i])+s+'</tr>'}
function hist(i,phase){return data.history.find(t=>t.phase===phase&&t.code===codes[i]&&t.cost===cost)}
function quote(i,delay){let mode=cost==='base'?(delay?'jitter':'main'):(delay?'jitter_stress':'stress');return data['quotes/historical-summary'].find(t=>t.code===codes[i]&&t.scenario===mode).median}
function win(i){return data['window-summary'].find(t=>t.code===codes[i]&&t.cost===cost)}
function sims(){
 let design=$('design').value,market=$('regime').value;
 $('simRows').innerHTML=codes.map((c,i)=>{let t=data.summary.find(t=>t.code===c&&t.design===design&&t.cost===cost&&t.regime===market);
 return row(i,td(t.positive+' / '+t.runs)+td(t.both+' / '+t.runs)+cash(t.median)+pct(t.median_dd)+pct(t.max_dd)+cash(t.worst))}).join('');
 $('simNote').textContent=(design==='short'?'32 draws from the full 2026 sample':'16 pairs of non-overlapping blocks from July onward')+' × 12 market conditions. Each half covers 21 sessions. Prices and costs match across strategies.';
}
function chart(){
 const i=+$('position').value,values=[...a,...b].map(x=>+x.net),lo=Math.floor(Math.min(...values,0)/25)*25,hi=Math.ceil(Math.max(...values,0)/25)*25;
 const x=n=>53+535*n/83,y=v=>12+148*(hi-v)/(hi-lo);
 let svg=[hi,0,lo].map(v=>'<text text-anchor="end" font-size="12" x="45" y="'+(y(v)+4)+'" fill="#4d6366">'+v+'</text><path d="M53 '+y(v)+' H589" stroke="'+(v?'#e2e9e7':'#7d9091')+'"/>').join('');
 svg+='<path d="M'+x(i)+' 10 V162" stroke="#738888" stroke-dasharray="3 3"/>';
 for(let [g,color] of [[a,'#006b64'],[b,'#6751a7']]){
 svg+='<polyline fill="none" stroke-width="2.2" stroke="'+color+'" points="'+g.map((v,k)=>x(k)+','+y(v.net)).join(' ')+'"/><circle r="4.5" cx="'+x(i)+'" cy="'+y(g[i].net)+'" fill="'+color+'" stroke="white"/>'}
 $('plot').innerHTML=svg;
 $('left').textContent=a[0].start;$('right').textContent=a[83].start;
 $('callout').textContent=a[i].start+' to '+a[i].last+'   ·   J18 '+money(a[i].net)+'   ·   K03 '+money(b[i].net);
}
function refresh(){
 document.querySelectorAll('[data-cost]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.cost===cost)));
 $('costInfo').textContent=(cost==='base'?'Candle spread $0.22, slippage $0.10 per fill, fee $0.07 round trip.':'Candle spread $0.32, slippage $0.20 per fill, fee $0.14 round trip.')+' Prices and fees per ounce. Quote tests use recorded spreads.';
 $('mainRows').innerHTML=codes.map((c,i)=>{let h=hist(i,'base');return row(i,td(h.trades)+cash(h.net)+pct(h.dd_pct)+cash(hist(i,'late').net)+td(win(i).positive+' / 84')+cash(quote(i,false))+cash(quote(i,true)))}).join('');
 [a,b]=codes.slice(2).map(c=>data.windows.filter(t=>t.code===c&&t.cost===cost));
 function original(i){let h=hist(i,'base');return row(i,cash(h.net)+pct(h.dd_pct)+cash(hist(i,'late').net)+cash(win(i).median)+cash(quote(i,false))+cash(quote(i,true)))}
 $('diagRows').innerHTML=original(2)+['cost_only','direction_only'].map((rule,i)=>{
 let d=key=>data['diagnostic-summary'].find(t=>t.cost===cost&&t.rule===rule&&t.sample===key);
 return '<tr>'+td(i?'Direction only':'Cost only')+cash(d('base').median)+pct(d('base').worst_dd)+['late','windows','quotes','variable'].map(k=>cash(d(k).median)).join('')+'</tr>'}).join('')+original(3);
 chart();sims()
}
for(let s of new Set(data.summary.map(t=>t.regime)))$('regime').add(new Option(s==='All'?'All conditions':s,s));
$('position').oninput=chart;
$('plot').onclick=e=>{let r=$('plot').getBoundingClientRect();$('position').value=Math.round(((e.clientX-r.left)*600/r.width-53)*83/535);chart()};
$('design').onchange=sims;$('regime').onchange=sims;
document.querySelectorAll('[data-cost]').forEach(btn=>btn.onclick=()=>{cost=btn.dataset.cost;refresh()});
refresh();
</script></body></html>"""

if __name__=="__main__":
    (DOC/"index.html").write_text(render(),encoding="utf8")
