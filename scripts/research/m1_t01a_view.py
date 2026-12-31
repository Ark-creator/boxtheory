"""Build a self-contained comparison from reconciled research outputs."""
from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_t01a import DOC,PROFILES,exposure,read,save,require


def lookup(rows,*keys):
    result = {tuple(r[k] for k in keys):r for r in rows}
    require(len(result)==len(rows),"Duplicate account")
    return result


def metrics(source):
    m = lookup(source("history"),"code","phase")
    s = lookup(source("summary"),"code","test")
    q = lookup(source("quotes/summary"),"code","scenario")
    gap = {r["code"]:r["max_loss_pct"] for r in source("gaps/summary") if float(r["jump_pct"])==2}
    daily = source("daily")
    def account(code):
        hist = m[code,"base"]
        paths = s[code,"sim42"]
        jitter = q[code,"jitter"]
        curve = [float(r["balance"]) for r in daily if r["code"]==code]
        require(len(curve)==231 and abs(float(hist["balance"])-curve[-1])<1e-5,"Daily balance mismatch")
        return dict(net=hist["net"],dd=hist["dd_pct"],two=s[code,"two"]["median"],
                    old=m[code,"older"]["net"],stress=m[code,"stress"]["net"],quote=jitter["median"],
                    profitable=paths["profitable"],sim=paths["median"],worst=paths["max_dd"],
                    gap=gap[code],curve=[1000]+curve)
    return account


def main():
    t,u = metrics(read),metrics(exposure.read)
    capped = {r["profile"]:r for r in read("u04-capped-summary")}
    src = {k:[t("T01A-"+k),u("U04-"+k),capped[k]] for k in PROFILES}
    original = lookup(exposure.read("draws"),"draw","regime")
    require(original==lookup(read("draws"),"draw","regime"),"Unmatched prices")
    def paths(source):
        return lookup([r for r in source("markets") if r["test"]=="sim42"],"code","draw","regime")
    a,b = paths(read),paths(exposure.read)
    pairs = []
    for p in PROFILES:
        for i,r in original:
            x,y = a["T01A-"+p,i,r],b["U04-"+p,i,r]
            pairs.append(dict(profile=p,draw=i,regime=r,t01a_net=x["net"],u04_net=y["net"],
                              t01a_dd=x["dd_pct"],u04_dd=y["dd_pct"],
                              higher_net=float(x["net"])>float(y["net"]),
                              lower_dd=float(x["dd_pct"])<float(y["dd_pct"])))
    save("paired",pairs)
    (DOC/"index.html").write_text(PAGE.replace("__DATA__",json.dumps(src,separators=(",",":"))),encoding="utf-8")


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>T01A and U04 | MT5 gold replay</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;padding:28px 4%;max-width:1080px;background:#f3f5f2;color:#173438;font:16px/1.5 system-ui,sans-serif}
header,nav,.controls{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{font-size:14px}a{color:#006663}h1{font-size:clamp(25px,4vw,38px);letter-spacing:-.035em;line-height:1.12;margin-bottom:8px}
h2{font-size:19px;margin:0 0 8px}p{margin:6px 0;color:#415c60}section{background:white;border:1px solid #d1dfdb;border-radius:12px;padding:18px 22px;margin:16px 0}
.controls{background:#163a39;color:white;border-radius:10px;padding:12px 20px;margin-top:18px}
button{margin:2px;padding:8px 12px;border:1px solid #abd0c9;border-radius:6px;color:white;background:none;font-weight:700;cursor:pointer}
button[aria-pressed=true]{background:#ffda94;color:#143838;border-color:#ffda94}svg{width:100%;display:block}
table{width:100%;border-collapse:collapse;font-size:15px;font-variant-numeric:tabular-nums}td,th{text-align:right;border-bottom:1px solid #dbe5e1;padding:7px 6px}td:first-child,th:first-child{text-align:left}th:nth-child(2),td:nth-child(2),.a{color:#00695c;font-weight:700}
.b{color:#684ca0;font-weight:700}small{display:block;font-size:14px;color:#486065;margin-top:10px}aside{background:#fff0d2;padding:13px;border-left:4px solid #af6614;margin-top:10px}#note{font-size:15px}
@media(max-width:600px){section{padding:13px 10px}table{font-size:12px}td,th{padding:6px 3px}button{padding:7px 10px}.controls{padding:12px}svg{min-height:132px}}
</style>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; XAUUSD-STDc · M1</strong><nav><a href="REPORT.md">Findings</a><a href="quotes/QUOTES.md">Quotes</a><a href="gaps/GAPS.md">Gap tests</a></nav></header>
<h1>How much does T01A’s position limit help?</h1>
<p>Offline MT5 replay · $1,000 initial balance · 1:500 leverage · Net of modeled costs</p>
<div class="controls"><strong>Maximum planned risk per trade</strong><div id="opts"></div></div>
<section><h2>Account balance over 231 sessions</h2>
<p><span class="a">T01A · 6× cap</span> &nbsp; &nbsp; <span class="b">U04 · original</span></p>
<svg id="plot" viewBox="0 0 820 235" role="img" aria-label="Daily closing balances, February 2 to December 22, 2026"></svg>
<small>Daily closing balances from February 2 to December 22, 2026. Equity drawdown includes open positions. The 6× cap limits the gross value of orders relative to the smaller of balance and equity.</small></section>
<section><h2>Same data, three position sizing rules</h2><table><thead><tr><th>Test</th><th>T01A · 6×</th><th>U04 · original</th><th>U04 · 6×</th></tr></thead><tbody id="base"></tbody></table>
<small>The last column adds the same 6× position cap to U04. Other strategy differences remain. Each period starts from $1,000. Quotes cover 15 recorded sessions in December over 64 delay schedules.</small></section>
<section><h2>Short periods and adverse markets</h2><table><thead><tr><th>Test</th><th>T01A · 6×</th><th>U04 · original</th></tr></thead><tbody id="stress"></tbody></table>
<aside id="note"></aside><small>All 189 two-month starts overlap with other starts. The 512 simulated markets use 64 draws under eight transformations. The gap test is a hypothetical loss at the most exposed minute, before broker intervention. Values above 100% indicate possible account exhaustion.</small></section>
<p>Both models missed the $4,000 goal in all one- and two-month tests. These reused samples give no forward validation. No live orders were placed.</p>
<script>
const data=__DATA__,el=id=>document.getElementById(id),usd=x=>Number(x).toLocaleString('en-US',{style:'currency',currency:'USD'}),pct=x=>Number(x).toFixed(2)+'%';
const row=(label,values,fmt=usd)=>'<tr><td>'+label+'</td>'+values.map(x=>'<td>'+fmt(x)+'</td>').join('')+'</tr>';
function select(key){
 const [t,u,c]=data[key],both=[t,u];
 for(const b of el('opts').children)b.setAttribute('aria-pressed',b.value===key);
 el('base').innerHTML=row('2026 net profit',[t.net,u.net,c.base])+row('Max equity drawdown',[t.dd,u.dd,c.dd],pct)+row('Higher costs · net',[t.stress,u.stress,c.stress])+row('2025 archive · net',[t.old,u.old,c.older])+row('Variable delays · median net',[t.quote,u.quote,c.median]);
 el('stress').innerHTML=row('Two-month median net · 2026',both.map(x=>x.two))+row('Profitable 42-session simulations',both.map(x=>x.profitable),x=>x+' / 512')+row('Median simulated net',both.map(x=>x.sim))+row('Worst simulated drawdown',both.map(x=>x.worst),pct)+row('Loss on 2% adverse gap',both.map(x=>x.gap),pct);
 el('note').textContent='At this setting T01A’s median two-month profit was '+usd(t.two)+'. The median result on recorded quotes with variable delays was '+usd(t.quote)+'.';
 let s='',x=i=>70+i*641/231,top=Math.ceil(Math.max(...t.curve,...u.curve)/500)*500,y=v=>204-184*(v-750)/(top-750);
 for(let v=1000;v<=top;v+=top>3000?1000:500)s+='<path d="M70 '+y(v)+'H711" stroke="#dae5df"/><text x="58" y="'+(y(v)+5)+'" text-anchor="end">$'+v+'</text>';
 for(const [i,label] of [[0,'Feb'],[64,'May'],[130,'Aug'],[195,'Nov'],[231,'Dec 22']])s+='<text x="'+x(i)+'" y="228" text-anchor="middle">'+label+'</text>';
 for(const [d,col] of [[t,'#00695c'],[u,'#684ca0']])s+='<polyline fill="none" stroke-width="2.5" stroke="'+col+'" points="'+d.curve.map((v,i)=>x(i)+','+y(v)).join(' ')+'"/><text x="719" y="'+(y(d.curve.at(-1))+5)+'" fill="'+col+'" font-weight="700">'+usd(d.curve.at(-1))+'</text>';
 el('plot').innerHTML='<g fill="#465c61" font-size="15">'+s+'</g>';
}
for(const k of Object.keys(data)){let b=document.createElement('button');b.value=k;b.textContent=Number(k.slice(1))/10+'%';b.onclick=()=>select(k);el('opts').appendChild(b)}
select('P40');
</script></html>"""


if __name__=="__main__":
    main()
