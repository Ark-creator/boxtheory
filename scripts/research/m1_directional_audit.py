"""Reconcile paired accounts and separate volume, exit and trade-selection effects."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_directional as main
from m1_directional import require


def index(rows, *cols):
    by = {tuple(t[k] for k in cols):t for t in rows}
    require(len(rows)==len(by),"Duplicate key")
    return by


def ledger(m):
    history = index(m.read("history"),"model","phase","cost")
    trades = defaultdict(dict)
    for t in m.read("trades"):
        account = t["code"].split("-")[0],t["phase"],t["cost"]
        key = t["opened"],int(t["side"]),float(t["entry"])
        usd,lots = float(t["usd"]),float(t["lots"])
        fee = .07 if t["cost"]=="base" else .14
        require(abs(usd-lots*(key[1]*(float(t["exit"])-key[2])-fee))<1.e-6,"Cash mismatch")
        require(key not in trades[account] and int(t["opened"][11:13]) in (*range(9,12),*range(15,19)),
                "Trading hours or entry key")
        require(float(t["gross_at_order"])<=m.LIMITS[account[0]]+.000001,"Exposure")
        trades[account][key] = t
    attr,components,monthly = [],[],[]
    for account,r in history.items():
        name,phase,cost = account
        a = trades[account]
        tag = dict(model=name,phase=phase,cost=cost)
        require(len(a)==int(r["trades"]) and abs(sum(float(t["usd"]) for t in a.values())-
                float(r["net"]))<.00001,"Ledger mismatch")
        for side,key in ((1,"buy"),(-1,"sell")):
            group = [t for t in a.values() if int(t["side"])==side]
            require(abs(sum(float(t["usd"]) for t in group)-float(r[key+"_net"]))<1.e-5
                    and len(group)==int(r[key+"s"]), "Side net or count mismatch")
        for label in ("all","buy","sell","reversal","retest","trend","original","pullback"):
            group = [t for t in a.values() if label=="all" or
                     label==("buy" if t["side"]=="1" else "sell") or label==t["setup_type"]]
            days = defaultdict(float)
            months = defaultdict(float)
            for t in group:
                days[t["opened"][:10]] += float(t["usd"])
                months[t["opened"][:7]] += float(t["usd"])
            net = sum(days.values())
            if label in ("all","buy","sell"):
                monthly.extend(dict(**tag,group=label,month=k,net=round(v,6)) for k,v in sorted(months.items()))
            components.append(dict(**tag,group=label,trades=len(group),buys=sum(t["side"]=="1" for t in group),
                wins=sum(float(t["usd"])>0 for t in group),best_day=round(max(days.values(),default=0.),6),
                sells=sum(t["side"]=="-1" for t in group),net=round(net,6),
                sell_net=round(sum(float(t["usd"]) for t in group if t["side"]=="-1"),6),
                median_lots=median(float(t["lots"]) for t in group) if group else None,
                profit_months=sum(x>0 for x in months.values()),months=len(months),
                excluding_best_3_days=round(net-sum(sorted(days.values(),reverse=True)[:3]),6)))
        ref = "E03Q"
        if ref==name:
            continue
        b = trades[ref,phase,cost]
        common = a.keys()&b.keys()
        size = exits = 0.
        for key in common:
            x,y = a[key],b[key]
            l,k = float(x["lots"]),float(y["lots"])
            u,v = float(x["usd"])/l,float(y["usd"])/k
            size += (l-k)*(u+v)/2
            exits += (u-v)*(l+k)/2
        added = sum(float(a[t]["usd"]) for t in a.keys()-common)
        omitted = sum(float(b[t]["usd"]) for t in b.keys()-common)
        delta = float(r["net"])-float(history[ref,phase,cost]["net"])
        require(abs(delta-size-exits-added+omitted)<1.e-5,"Unreconciled profit")
        attr.append(dict(**tag,reference=ref,shared=len(common),added=len(a)-len(common),
                    missing=len(b)-len(common),size_change=round(size,6),exit_change=round(exits,6),
                    new_net=round(added,6),missing_net=round(omitted,6),change=round(delta,6)))
    m.save("effects",attr)
    m.save("components",components)
    m.save("monthly",monthly)
    return history


def audit(m,h):
    sim = {r["model"]:r for r in m.read("summary") if r.get("design","All")=="All"
           and r.get("regime","All")=="All"}
    quotes = index(m.read("quotes/summary"),"model","scenario")
    gaps = {t["code"].split("-")[0]:float(t["max_loss_pct"])
            for t in m.read("gaps/summary") if float(t["jump_pct"])==2.}
    paths = index(m.read("results"),"model","cost","sha256")
    prices = {t["sha256"] for t in m.read("prices")}
    require(len(prices)==576 and len(paths)==1152*len(m.panel()),"Wrong coverage")
    tests = []
    for name in (*m.BENCH,*m.NEW):
        ref = "E03Q"
        group = sim[name]
        a,b = [[paths[name,c,p] for p in sorted(prices)] for c in ("base","stress")]
        require(sum(min(float(t["net"]) for t in pair)>0 for pair in zip(a,b))==int(group["both_costs"])
                and sum(min(float(t[k]) for t in pair for k in ("first_net","second_net"))>0
                        for pair in zip(a,b))==int(group["halves_both_costs"])
                and max(float(t["dd_pct"]) for t in a+b)==float(group["worst_dd"])
                and max(float(t["peak_flat"]) for t in a+b)==float(group["max_flat"])
                and abs(median(float(t["net"]) for t in a)-float(group["median"]))<1.e-5
                and abs(median(float(t["net"]) for t in b)-float(group["high_median"]))<1.e-5,
                "Summary mismatch")
        if name==ref:
            continue
        def improved(phase):
            return all(float(h[name,phase,c]["net"])>max(0.,float(h[ref,phase,c]["net"]))
                       for c in ("base","stress"))
        checks = dict(full_profit=improved("base"),july_profit=improved("late"),
            older_nonnegative=all(float(h[name,"older",c]["net"])>=0 for c in ("base","stress")),
            history_dd=float(h[name,"base","base"]["dd_pct"])<=float(h[ref,"base","base"]["dd_pct"]),
            both_costs=int(group["both_costs"])>int(sim[ref]["both_costs"]),
            path_medians=min(float(group[k]) for k in ("median","high_median"))>0,
            simulated_dd=float(group["worst_dd"])<=float(sim[ref]["worst_dd"]),
            quotes=min(float(quotes[name,s]["median"]) for s in ("jitter","jitter_stress"))>0,
            gap=gaps[name]<=10.)
        tests.append(dict(model=name,reference=ref,**checks,passed=sum(checks.values()),total=len(checks),
                          passed_all=all(checks.values())))
    m.save("checks",tests)
    print(m.DOC.name,[(r["model"],r["passed"]) for r in tests])
    return prices



def signal_audit():
    """Independently rebuild decision-time conditions from closed broker candles."""
    from m1_directional_history import sim,engine,past,np,EXT_START,EXT_END
    from m1_u04select_gaps import is_strong,quote_history,FINAL,TICK_START
    sim.init()
    out = []
    for sample,study,start,end in (
            ("older",past.history(np.load(past.CACHE,allow_pickle=False))[0],past.START,past.END),
            ("base",engine(sim.SOURCE.bars,EXT_END),EXT_START,EXT_END),
            ("quotes",engine(quote_history()[0],FINAL),TICK_START,FINAL)):
        m,data = main.prepare(study)
        books = {n:main.inputs(data,n)["U04"] for n in main.LIMITS}
        def plans(name):
            return {i:p for i,p in books[name][1].items() if start<=m["time"][i]<end}
        def direction(i,n):
            k = i-int(m["time"][i]//60%n)
            return int(np.sign(m["close"][k-1]-m["open"][k-n]))
        def bearish(i):
            return direction(i,1)==direction(i,5)==-1 and -1 in (direction(i,15),direction(i,30))
        orig = plans("E03Q")
        buys = {k:p for k,p in orig.items() if p.side==1}
        sells = {k:p for k,p in orig.items() if p.side==-1}
        filtered = {k:p for k,p in sells.items() if bearish(k)}
        require(buys==plans("BuyOnly") and sells==plans("SellOnly") and
                plans("Bear")==buys|filtered,"Sell filter or isolation")
        counts = dict(sample=sample,original_buys=len(buys),original_sells=len(sells),
                      retained_sells=len(filtered))
        mixed = {}
        for key,pid in (("Trend",33),("Retest",32),("Reversal",31)):
            group = plans(key)
            proposed = {k:p for k,p in group.items() if p.side==1}
            require(group==sells|proposed and not proposed.keys()&sells.keys(),"Displaced short")
            mixed.update(proposed)
            counts[key.lower()] = len(proposed)
            prior = -1.e12
            for i,p in sorted(proposed.items()):
                t = int(m["time"][i])
                require(t-prior>=300 and (9<=t//3600%24<12 or 15<=t//3600%24<19)
                        and t-m["time"][i-75]==4500,"Time")
                prior = t
                hi,lo,c,o = [m[k] for k in ("high","low","close","open")]
                tr = [max(hi[k],c[k-1])-min(lo[k],c[k-1]) for k in range(i-74,i)]
                atr = round(float(sum(tr[-14:]))/14,8)
                def higher(tf,sec,n):
                    bars = study.f.bars[tf]
                    right = np.searchsorted(bars["time"],t-sec,side="right")
                    require(bars["time"][right-1]+sec==t//sec*sec,"Open higher timeframe")
                    return bars["close"][right-n:right]
                h,f = higher("H1",3600,50),higher("H4",14400,25)
                fast,slow,four = [round(sum(a)/len(a),8) for a in (h[-25:],h,f)]
                up = h[-1]>fast>slow and f[-1]>four
                down = h[-1]<fast<slow and f[-1]<four
                body = c[i-1]-o[i-1]
                width = hi[i-1]-lo[i-1]
                require(not down and p.period==pid and p.atr==atr and body+1.e-9>=.25*atr
                        and (hi[i-1]-c[i-1])*3<=width+1.e-9 and width+1.e-9<2.4*atr
                        and atr/(sum(tr[:60])/60)+1.e-9<1.8 and
                        abs(p.stop-min(c[i-1]-1.2*atr,min(lo[i-5:i])-.25*atr))<1.e-8,"Buy filter")
                if pid==31:
                    edge = min(lo[i-32:i-2])
                    valid = lo[i-2]<=edge-.10*atr+1.e-9 and c[i-2]>edge and c[i-1]>hi[i-2]
                elif pid==32:
                    edge = max(hi[i-34:i-4])
                    valid = (min(c[i-5:i-2])<=edge<min(c[i-2],c[i-1])
                             and abs(lo[i-1]-edge)<=.3*atr+1.e-9 and 1 in (direction(i,5),direction(i,15)))
                else:
                    edge = max(hi[i-11:i-1])
                    valid = (up and direction(i,5)==direction(i,15)==1 and
                             c[i-1]>edge and body+1.e-9>=.5*atr)
                require(valid and edge==p.level,"Entry level")
        counts["unique_new"] = len(mixed)
        require(plans("BuyMix")==mixed|sells and plans("AddBuys")==mixed|orig
                and plans("EntryPair")==plans("Split")==mixed|filtered,"Setup priority")
        for name,(args,_,info) in books.items():
            used = plans(name)
            if name.endswith(("Risk","Early","Late")) or name in ("TrailPair","RiskPair","EGuard"):
                require(used==orig,"Changed entry proposals")
            for i,p in used.items():
                t = int(m["time"][i])
                if p.period in (31,32,33):
                    require(info[t].kind==main.TYPES[p.period] and
                            (t in args[3])==is_strong(study,i,1),"Entry metadata mismatch")
                else:
                    require(orig[i]==p and (t in args[3])==(t in books["E03Q"][0][3]),"Original altered")
        out.append(counts)
    main.save("signals",out)
    print(out,flush=True)


if __name__=="__main__":
    if not sys.argv[1:] or "signals" in sys.argv:
        signal_audit()
    if not sys.argv[1:] or "ledger" in sys.argv:
        audit(main,ledger(main))
