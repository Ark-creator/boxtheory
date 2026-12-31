"""Standalone view of historical trade balances, simulated conditions and recorded quotes."""
from collections import defaultdict
from datetime import date,timedelta
import json
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_directional as main

TITLES = {
    "EGuard":"Guarded U04 sizing","BuyOnly":"Original buys alone","SellOnly":"Original sells alone",
    "Reversal":"Support sweep and confirmation","Retest":"Breakout and support retest",
    "Trend":"Uptrend breakout","BuyMix":"Three new buy rules","AddBuys":"New and original buys",
    "Bear":"Stricter sell confirmation","EntryPair":"BuyMix and Bear","BuyEarly":"Earlier buy trail",
    "BuyLate":"Later buy trail","SellEarly":"Earlier sell trail","SellLate":"Later sell trail",
    "TrailPair":"Earlier buys and later sells","BuyRisk":"Half buy risk","SellRisk":"75% sell risk",
    "RiskPair":"Both risk reductions","Split":"Combined entries, exits and limits",
    "BearRisk":"Stricter sells and half buy risk · exploratory"}


def table():
    read = main.read
    h = {(r["model"],r["phase"],r["cost"]):r for f in ("history","combo/history") for r in read(f)}
    quotes = {(r["model"],r["scenario"]):float(r["median"]) for r in read("quotes/summary")}
    extra = read("combo/quotes")
    for key in ("jitter","jitter_stress"):
        quotes["BearRisk",key] = median(float(t["net"]) for t in extra if t["scenario"]==key)
    dates = defaultdict(float)
    for f in ("trades","combo/trades"):
        for t in read(f):
            if t["phase"]=="base":
                dates[t["code"].split("-")[0],t["cost"],t["closed"][:10]] += float(t["usd"])
    data = {"main":read("results"),"explore":read("combo/results")}
    out = {}
    for name,title in TITLES.items():
        batch = "explore" if name=="BearRisk" else "main"
        info = defaultdict(list)
        tags = {}
        ref = "E03Q"
        for t in data[batch]:
            if t["model"] in (name,ref):
                info[t["model"],t["cost"],t["regime"]].append(float(t["net"]))
                tags[t["model"],t["cost"],t["sha256"]] = float(t["net"])
        regimes = list(dict.fromkeys(k[-1] for k in info))
        size = 384 if batch=="explore" else 576
        obj = {"label":name+" · "+title,"name":name,"reference":ref,"batch":batch,"size":size}
        for cost,delay in (("base","jitter"),("stress","jitter_stress")):
            pair = []
            for model in (name,ref):
                r = h[model,"base",cost]
                q = quotes[model,delay]
                balance = 1000.
                line = [balance]
                day = date(2026,2,2)
                while day<=date(2026,12,22):
                    balance += dates[model,cost,str(day)]
                    line.append(round(balance,4))
                    day += timedelta(days=1)
                assert abs(balance-float(r["balance"]))<.00001
                values = [v for (m,c,p),v in tags.items() if m==model and c==cost]
                assert len(values)==size
                both = sum(min(v,tags[m,"stress",p])>0 for (m,c,p),v in tags.items()
                           if m==model and c=="base")
                pair.append(dict(net=float(r["net"]),dd=float(r["dd_pct"]),trades=int(r["trades"]),
                     buys=int(r["buys"]),sells=int(r["sells"]),line=line,both=both,
                     july=float(h[model,"late",cost]["net"]),old=float(h[model,"older",cost]["net"]),
                     buy=float(r["buy_net"]),sell=float(r["sell_net"]),simulated=median(values),recorded=q,
                     conditions={k:median(info[model,cost,k]) for k in regimes}))
            obj[cost]=pair
        out[name]=obj
    return out


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gold M1 | Independent buy and sell rules</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f4ee;color:#12343c;font:16px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:930px;padding:25px 16px;margin:auto}h1{font-size:clamp(26px,5vw,38px);margin:5px 0;line-height:1.16;letter-spacing:-.8px}h2{font-size:19px;margin:0 0 10px}
p{margin:7px 0 14px}header{font-weight:700;font-size:12px;letter-spacing:1px;color:#83601b}nav{display:flex;gap:10px;flex-wrap:wrap}
select{max-width:100%;font:inherit;font-weight:600;color:inherit;padding:10px;border-radius:8px;border:1px solid #b7bdb9;background:white}
section{background:white;border-radius:12px;border:1px solid #dfdfd6;margin:14px 0;padding:18px}
table{width:100%;border-collapse:collapse;font-size:15px}th,td{padding:6px 4px;text-align:right;border-bottom:1px solid #e2e5e1}
th:first-child,td:first-child{text-align:left}td:first-child{width:55%}th:nth-child(2),.one{color:#006861}th:last-child,.two{color:#995918}
small,footer{font-size:14px;color:#466065}svg{width:100%;display:block;font-size:13px;fill:#4d6566}#label{font-weight:650}#label span{display:inline-block;margin-right:16px}
#note{background:#ece9d9;padding:12px;border-radius:8px}.gain{color:#006861}.loss{color:#b03729}
@media(max-width:540px){section{padding:12px}td:first-child{width:auto}table{font-size:13px}svg{font-size:18px}select{font-size:14px}}
</style></head>
<body><main><header>OFFLINE STUDY · XAUUSD-STDc · MT5</header><h1>Gold M1 buy and sell tests</h1>
<p>Each account starts with $1,000 and 1:500 leverage. Compare each change against E03Q. New entries pause from 12:00 through 14:59 broker time.</p>
<nav><select aria-label="Select comparison strategy" id="pick"></select><select aria-label="Cost setting" id="cost"><option value="base">Standard costs</option><option value="stress">Higher costs</option></select></nav>
<p id="note"></p>
<section><h2>Historical balance · February 2 to December 22, 2026</h2><div id="label"></div><svg id="chart" viewBox="0 0 800 234" role="img" aria-label="End of day balances from February to December 2026"></svg>
<small>The lines show realized balances. Maximum drawdown below includes changes in open positions.</small><div id="accounts"></div></section>
<section><h2>Alternative prices over 42 sessions</h2><p id="sample"></p><div id="scenarios"></div></section>
<footer>Results are simulations using archived MT5 prices. The quote medians use 64 timing schedules over the same 15 December sessions. Neither source can establish future odds. Gross exposure at entry is capped at 4× or less. Standard and higher costs use $0.22 and $0.32 spreads, $0.10 and $0.20 slippage per fill, and $0.07 and $0.14 fees per round trip per ounce. Quote replays use recorded spreads.</footer>
</main><script>
const D=__DATA__, el=id=>document.getElementById(id), pick=el("pick"),cost=el("cost");
for(const [k,v] of Object.entries(D))pick.add(new Option(v.label,k));
pick.value="Bear";
const usd=v=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",signDisplay:"exceptZero"}).format(v);
function draw(){
 const rule=D[pick.value], [a,b]=rule[cost.value], data=[a,b];
 el("note").textContent=rule.name+" earned "+usd(a.net-b.net)+" relative to "+rule.reference+" in the historical test. The December quote median was "+usd(a.recorded)+". No strategy earned a profit on the same quote schedule at both costs.";
 el("label").innerHTML='<span class="one">● '+rule.name+'</span><span class="two">● '+rule.reference+'</span>';
 const all=a.line.concat(b.line),min=Math.floor(Math.min(...all)/50)*50,max=Math.ceil(Math.max(...all)/50)*50;
 const x=i=>70+i*710/(a.line.length-1),y=v=>196-170*(v-min)/(max-min);
 let g="";
 for(let j=0;j<=4;j++){let v=min+(max-min)*j/4;g+='<path stroke="#ddd" d="M70 '+y(v)+' H780"/><text x="2" y="'+(y(v)+4)+'">$'+Math.round(v)+'</text>';}
 for(const [i,w] of [[0,"Feb 2"],[59,"Apr"],[120,"Jun"],[181,"Aug"],[242,"Oct"],[303,"Dec"]])g+='<text x="'+x(i)+'" y="224">'+w+'</text>';
 for(const [z,c] of [[b,"#ac702d"],[a,"#00766c"]])g+='<polyline fill="none" stroke="'+c+'" stroke-width="2.6" points="'+z.line.map((v,i)=>x(i)+","+y(v)).join(" ")+'"/>';
 el("chart").innerHTML=g;
 function table(rows){return '<table><tr><th>Measure</th><th>'+rule.name+'</th><th>'+rule.reference+'</th></tr>'+rows.map(([label,f])=>'<tr><td>'+label+'</td>'+data.map(t=>'<td>'+f(t)+'</td>').join('')+'</tr>').join('')+'</table>'}
 el("accounts").innerHTML=table([["Net · 231 sessions",v=>usd(v.net)],["Maximum drawdown",v=>v.dd.toFixed(2)+"%"],["Buys / sells",v=>v.buys+" / "+v.sells],["Buy net",v=>usd(v.buy)],["Sell net",v=>usd(v.sell)],["July restart net",v=>usd(v.july)],["2025 net · 80 sessions",v=>usd(v.old)],["Quote median · 15 sessions",v=>usd(v.recorded)]]);
 el("sample").textContent=(rule.batch==="main"?"Main study · 48 sequences × 12 conditions.":"Exploratory test · 32 new sequences × 12 conditions. E03Q is rerun on these same prices.")+" The first row requires a profit at both costs. Other rows show median net profit at the selected cost.";
 el("scenarios").innerHTML=table([["Profitable at both costs",v=>v.both+" / "+rule.size],["All price paths",v=>usd(v.simulated)],...Object.keys(a.conditions).map(k=>[k,v=>usd(v.conditions[k])])]);
}
pick.onchange=cost.onchange=draw;draw();
</script></body></html>"""


if __name__=="__main__":
    data = table()
    (main.DOC/"index.html").write_text(PAGE.replace("__DATA__",json.dumps(data,allow_nan=False,
                                            separators=(",",":"))),encoding="utf-8")
