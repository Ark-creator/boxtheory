"""Account for net differences trade by trade. No tuning or new trading rules."""
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_swingentry import panel,chosen,require,read,save,TIERS,unpack,gate,prepare,stamp
from m1_swingentry_fit import sim,engine,EXT_START
from m1_lab import EXT_END


def costs(tr):
    dollars = sum(float(t["usd"]) for t in tr)
    lots = sum(float(t["lots"]) for t in tr)
    friction = sum(float(t["friction"]) for t in tr)
    require(abs(.49*lots-friction)<1e-5,"Base costs")
    daily = defaultdict(float)
    for t in tr:
        daily[t["opened"][:10]]+=float(t["usd"])
    top = sorted(daily.values(),reverse=True)
    return dict(trades=len(tr),active_days=len(daily),profitable_days=sum(v>0 for v in top),
                buys=sum(t["side"]=="1" for t in tr),
                buy_net=round(sum(float(t["usd"])for t in tr if t["side"]=="1"),6),
                sell_net=round(sum(float(t["usd"])for t in tr if t["side"]=="-1"),6),
                net=round(dollars,6),volume_oz=round(lots,6),costs=round(friction,6),
                cost_per_trade=round(friction/len(tr),6) if tr else None,
                extra_per_oz_to_zero=round(dollars/lots,6) if tr else None,
                net_charge_only=round(dollars-.37*lots,6),
                net_less_top_day=round(dollars-sum(top[:1]),6),
                net_less_top_three_days=round(dollars-sum(top[:3]),6))


def explain(t,info,rule):
    side = int(t["side"])
    quote = float(t["entry"])-.10*side
    distance = abs(quote-float(t["original_sl"]))
    ctx = info[t["opened"]]
    return gate(rule,ctx,side,.49,distance)


def main():
    sim.init()
    _,data = prepare(engine(sim.SOURCE.bars,EXT_END))
    info = {stamp(t):ctx for t,ctx in data["U04"][-1].items() if t>=EXT_START}
    trades = read("trades")
    hist = {(t["code"],t["phase"]):t for t in read("history")}
    rows,monthly = [],[]
    for code in panel():
        tx = [t for t in trades if t["code"]==code]
        row = costs(tx)
        require(abs(row["net"]-float(hist[code,"base"]["net"]))<1e-5,"Base account")
        rows.append(dict(code=code,**row,net_full_stress=hist[code,"stress"]["net"]))
        for n in range(2,13):
            key = f"2026-{n:02d}"
            g = [t for t in tx if t["opened"].startswith(key)]
            monthly.append(dict(code=code,month=key,**costs(g)))
    save("costs",rows)
    save("months",monthly)
    out = []
    for p in TIERS:
        def ledger(strategy):
            return {x["opened"]:x for x in trades if x["code"]==strategy+"-"+p}
        old,new = ledger("H01D2"),ledger(chosen())
        rule,_ = unpack(chosen()+"-"+p)
        groups = defaultdict(list)
        for minute in old.keys()|new.keys():
            t,v = old.get(minute),new.get(minute)
            if v:
                require(not explain(v,info,rule),"Unexpected filter pass")
            if t and v:
                require(all(t[k]==v[k] for k in ("side","entry","original_sl","exit","closed")),"Same-minute brackets")
                kind = "retained"
            elif t:
                kind = explain(t,info,rule) or "state_change"
            else:
                kind = "new"
            groups[kind].append((float(t["usd"]) if t else 0.,float(v["usd"]) if v else 0.))
        for k in sorted(groups):
            pairs = groups[k]
            a,b = map(sum,zip(*pairs))
            out.append(dict(profile=p,group=k,trades=len(pairs),old_wins=sum(x>0 for x,y in pairs),
                     original=round(a,6),filtered=round(b,6),change=round(b-a,6)))
        for name,field in (("H01D2","original"),(chosen(),"filtered")):
            require(abs(sum(t[field]for t in out if t["profile"]==p)-
                         float(hist[name+"-"+p,"base"]["net"]))<1e-5,"Unexplained trade")
    save("attribution",out)


if __name__=="__main__":
    main()
