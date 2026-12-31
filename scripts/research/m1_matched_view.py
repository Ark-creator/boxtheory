"""Build a standalone, sortable comparison of archived and simulated gold accounts."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_matched import DOC,read,REGIMES,require

PAGE = r"""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>GoldLogic · Historical profit and simulated performance</title>
<style>
*{box-sizing:border-box}body{background:#f4f5f0;margin:0;color:#153438;font:15px/1.52 "Segoe UI",Arial,sans-serif}
main{max-width:1320px;margin:auto;padding:26px clamp(14px,3vw,50px)}
h1{letter-spacing:-.04em;line-height:1.12;font-size:clamp(30px,3.3vw,48px);margin:12px 0 8px}
h2{font-size:20px;margin:6px 0 4px}p{margin:5px 0 12px}.sub,small,footer{color:#516467}
header{color:#f7f5e9;background:#0d3939;padding:24px 28px;border-radius:18px}
header b{font:600 13px Consolas,monospace;letter-spacing:1.2px;color:#f5c972}header p{color:#d6e8e6;margin:0}
.controls{display:flex;gap:18px;flex-wrap:wrap;margin:20px 0}label{display:grid;font-weight:600;gap:4px;font-size:13px}
select{color:#163a3c;background:white;border:1px solid #b9ccc7;border-radius:7px;padding:9px;font:inherit}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}
article,section{background:white;border:1px solid #d3e0dc;border-radius:14px;padding:16px 20px}
article strong{font-weight:650;font-size:24px;display:block;letter-spacing:-.03em}article small{display:block}
section{margin-top:16px}.scroll{overflow:auto}table{width:100%;border-spacing:0;white-space:nowrap;font:14px/1.4 "Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:11px 10px;border-bottom:1px solid #e5ebe8}
th{font-size:12px;color:#365b5b;background:#edf4f1;vertical-align:bottom}th:first-child,td:first-child{position:sticky;left:0;text-align:left;background:white;font-weight:bold}
th:first-child{background:#edf4f1}tr:first-child td{background-color:#f5f7ec}tr:hover td{background-color:#f1f6f6}
.good{color:#046957}.bad{color:#a23719}.track{display:flex;gap:8px;align-items:center;justify-content:flex-end}
.track i{display:block;height:7px;width:85px;border-radius:3px;background:#dce8e6;overflow:hidden}.track u{display:block;height:100%;background:#247e76}
.track span{min-width:55px} .warn{padding:12px 16px;border-left:4px solid #c9892f;background:#fff7e7;color:#6f4b16;margin:16px 0}
a{color:#00645f}footer{font-size:13px;margin-top:14px}summary{cursor:pointer;color:#105957;font-weight:600}details p{font-size:14px;margin:10px 0}
@media(max-width:650px){header,article,section{padding:14px}label{width:100%}.controls{gap:10px}.cards{gap:8px}article strong{font-size:22px}}
</style></head><body><main>
<header><b>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</b>
<h1>Historical profit and simulated consistency</h1>
<p>Each account starts at $1,000 with modeled 1:500 leverage. Results use archived MT5 prices with estimated trading costs.</p></header>
<div class="controls">
<label>Comparison<select id="pool"><option value="latest">18 strategies · latest 576 paths</option><option value="combined">9 strategies · 1,728 paths</option><option value="defensive">4 defensive strategies · 1,152 paths</option></select></label>
<label>Simulated price pattern<select id="regime"><option value="">All 12 conditions</option></select></label>
<label>Rank by<select id="sort"><option value="both">Positive at both costs</option><option value="standard_median">Median net · standard costs</option><option value="higher_median">Median net · higher costs</option><option value="history">Historical profit</option><option value="max_dd">Smallest worst simulated drawdown</option><option value="quote_delay">Recorded quote median</option></select></label>
</div>
<div id="cards" class="cards"></div>
<section><h2 id="heading"></h2>
<p class="sub" id="notes"></p>
<div class="scroll"><table><thead><tr><th>Rule</th><th>231 sessions<br>net</th><th>Historical<br>drawdown</th><th>Positive at both<br>cost levels</th><th>Median net<br>standard</th><th>Median net<br>higher costs</th><th>Worst simulated<br>drawdown</th><th>2% jump<br>loss</th><th>Recorded quotes<br>delay median</th></tr></thead><tbody id="body"></tbody></table></div>
<p class="warn">All 18 strategies lost money at the median across 64 execution delays on the same 15 recorded quote sessions. No live result is shown.</p>
<details open><summary>Reading the comparison</summary>
<p>The historical columns use February 2 through December 22, 2026 candles at standard costs. The separate jump test applies an adverse 2% price change to those holdings. A loss over 100% means the modeled equity was exhausted before any broker intervention or protection.</p>
<p>The middle four columns use the selected synthetic 42-session paths. A path counts once if the account finished above $1,000 at both costs. Drawdown measures the largest fall from peak equity across either cost level. The price-pattern filter changes only these columns.</p>
<p>The same 576 paths appear in all three comparisons. The nine-strategy panel adds two earlier studies. The defensive panel adds a different earlier study. Each study transforms 48 sequences of archived dates in 12 ways. These frequencies cannot establish future odds. The quote column reuses December 4–24, 2026 bid and ask prices at standard costs with varied delays.</p>
<p>Standard spread, adverse slippage per fill and round-trip fee per ounce were $0.22, $0.10 and $0.07. Higher costs used $0.32, $0.20 and $0.14. The quote replay replaces the assumed spread with the observed spread.</p></details>
<details><summary>Which rules are included?</summary><p>U04 is the original version. JU uses its sizing with J18 exits. J18 caps gross exposure at 4×. F48, F80 and F120 raise that ceiling to 4.8×, 8× or 12×. A48, A80 and A120 reduce their caps as trading conditions change.</p><p>The wider comparison adds V04, G15D4, J12D1 and K03 from earlier filtering and protection tests. M12 and M48 combine swing and trend rules. D1 disables added breakouts, D2 removes the larger swing sizing, and D3 restores J18 exits. All use the P35 risk profile.</p></details>
</section>
<footer>Offline analysis · <a href="comparison.csv">Summary CSV</a> · <a href="conditions.csv">Price conditions</a> · <a href="studies.csv">Individual studies</a> · <a href="https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&amp;Section=9">NFA guidance on hypothetical results</a></footer>
</main><script>
const data=__DATA__;
const el=id=>document.getElementById(id);
const money=x=>(x<0?'−':'')+'$'+Math.abs(x).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const pct=x=>(+x).toFixed(2)+'%';
const nameOf=r=>r.code.split('-')[0];
const cash=x=>'<td class="'+(+x>=0?'good':'bad')+'">'+money(x)+'</td>';
function rowsFor(pool,regime){
 const items=data.totals.filter(t=>t.pool===pool);
 if(!regime)return items;
 return items.map(t=>({...t,...data.regimes.find(g=>g.pool===pool&&g.regime===regime&&g.code===t.code)}));
}
function draw(){
 const pool=el('pool').value,reg=el('regime').value,sort=el('sort').value;
 const rows=rowsFor(pool,reg);
 const top=k=>rows.slice().sort((a,b)=>(k==='max_dd'?1:-1)*(a[k]-b[k])||b.higher_median-a.higher_median)[0];
 const n=Number(rows[0].paths);
 const a=top('history'),b=top('both'),c=top('max_dd');
 const card=(label,t,v,detail)=>'<article><small>'+label+'</small><strong>'+nameOf(t)+' · '+v+'</strong><small>'+detail+'</small></article>';
 el('cards').innerHTML=card('Highest historical net',a,money(a.history),pct(a.history_dd)+' historical drawdown')+
  card('Most paths positive at both costs',b,pct(100*b.both/n),b.both+' of '+n.toLocaleString()+' simulated paths')+
  card('Smallest worst simulated drawdown',c,pct(c.max_dd),money(c.higher_median)+' median net at higher costs');
 el('heading').textContent=(reg||'All market conditions')+' · '+n.toLocaleString()+' paths per strategy';
 el('notes').textContent='Sorted by '+el('sort').selectedOptions[0].textContent.toLowerCase()+'. All net results are in US dollars.';
 rows.sort((a,b)=>(sort==='max_dd'?1:-1)*(a[sort]-b[sort])||b.higher_median-a.higher_median);
 el('body').innerHTML=rows.map(t=>{
   const rate=100*t.both/n;
   return '<tr><td>'+nameOf(t)+'</td>'+cash(t.history)+'<td>'+pct(t.history_dd)+'</td><td><div class="track"><i><u style="width:'+rate+'%"></u></i><span>'+pct(rate)+'</span></div></td>'+cash(t.standard_median)+cash(t.higher_median)+'<td>'+pct(t.max_dd)+'</td><td>'+pct(t.gap)+'</td>'+cash(t.quote_delay)+'</tr>';
 }).join('');
}
for(const value of data.labels)el('regime').add(new Option(value,value));
for(const field of ['pool','regime','sort'])el(field).addEventListener('change',draw);
draw();
</script></body></html>"""


def render():
    totals,regimes = read("comparison"),read("conditions")
    require(len(totals)==31 and len(regimes)==372,"Incomplete summary")
    require(all(float(t["quote_delay"])<0 for t in totals),"Quote conclusion changed")
    data = dict(totals=totals,regimes=regimes,labels=REGIMES)
    return PAGE.replace("__DATA__",json.dumps(data,separators=(",",":"),allow_nan=False))


if __name__=="__main__":
    (DOC/"index.html").write_text(render(),encoding="utf-8")
