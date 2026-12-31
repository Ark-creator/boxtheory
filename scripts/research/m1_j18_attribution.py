"""Offline four-cell comparison. No parameter search or use of the trading SDK."""
from pathlib import Path
import sys
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend as j
from m1_u04blend_gaps import gap,summarize
from m1_u04blend_history import sim,engine,EXT_START,EXT_END,JULY
import m1_u04blend_quotes as q

DOC = j.ROOT/"docs/research/m1-j18-attribution-mt5-2026-12-27"


class OriginalSize(j.Book):
    """Keep J18's exits, allow original U04 sizing subject to its ticket, book and day limits."""
    def __init__(self,code,*args,**kw):
        super().__init__(code,*args,**kw)
        if self.blend:
            self.limit = float("inf")


class Watch(gap.Observe,j.Book):
    pass


class UncappedWatch(gap.Observe,OriginalSize):
    pass


def key(b):
    return sorted((t["opened"],t["closed"],t["side"],t["entry"],t["original_sl"],t["tp"],
                   t["lots"],t["exit"],t["usd"]) for t in b.ledger)


def evaluate(data,a,z,phase,opts):
    rows,ledgers = [],{}
    for capped in (False,True):
        for trailing in (False,True):
            name = ("J18" if trailing else "J12D1")+"-P35"
            cls = (Watch if capped else UncappedWatch) if phase=="base" else (j.Book if capped else OriginalSize)
            r,b = j.base.run(*data,name,a,z,book_type=cls,**opts)
            ident = ("capped" if capped else "original")+("_adaptive" if trailing else "_fixed")
            ref = "J18-P35" if capped and trailing else "J12D1-P35" if capped else "U04-P35"
            if capped or not trailing:
                old,t = j.run(*data,ref,a,z,**opts)
                j.require(key(b)==key(t) and old["dd_pct"]==r["dd_pct"],"Control mismatch")
            j.require(all(x["side"]*(x["sl"]-x["original_sl"])>=-1.e-6 for x in b.ledger),"Loose stop")
            j.require((not b.moves or trailing) and b.limit==(4. if capped else float("inf")),"Treatment")
            shock = {}
            if phase=="base":
                gap.verify(b.ledger,b.snapshots,b.exit_index)
                stress,_,_ = summarize(ident,200,b.snapshots.values(),len(b.ledger))
                shock = dict(held=stress["peak_exposure"],jump=stress["max_loss_pct"])
            ledgers[ident] = b.ledger
            rows.append(dict(phase=phase,experiment=ident,trades=r["trades"],net=r["net"],dd_pct=r["dd_pct"],
                       median_lots=r["median_lot"],peak_at_order=r["peak_gross"],
                       median_ticket_pct=round(median(t["planned"]*100/t["basis"]for t in b.ledger),6),
                       stop_updates=len(b.moves),peak_held=shock.get("held",""),loss_at_2pct_jump=shock.get("jump","")))
    return rows,ledgers


def main():
    sim.init()
    data = j.prepare(engine(sim.SOURCE.bars,EXT_END))
    rows,tr = evaluate(data,EXT_START,EXT_END,"base",sim.COSTS["base"])
    refs = {t["code"]:t for name in ("history","exits-history")for t in j.read(name)if t["phase"]=="base"}
    for r,code in zip((rows[0],rows[2],rows[3]),("U04-P35","J12D1-P35","J18-P35")):
        j.require(all(r[k]==float(refs[code][k])for k in ("net","dd_pct","trades")),"Previous totals")
    for phase,start,cost in (("higher_cost",EXT_START,"stress"),("july_restart",JULY,"base")):
        rows.extend(evaluate(data,start,EXT_END,phase,sim.COSTS[cost])[0])
    raw = q.source()
    bars,clock = q.build(*raw,range(len(raw[2])),raw[2],q.TICK_START)
    data = j.prepare(engine(bars,q.FINAL))
    rows.extend(evaluate(data,q.TICK_START,q.FINAL,"recorded",dict(clock=clock,**q.settings("main")))[0])
    labels = {int(t):j.stamp(t) for t in data[0]["time"]}
    archived = {(t["code"],int(t["sample"])):t for t in j.read("exits-quotes")+j.read("quotes/delay")
                if t["scenario"]=="jitter" and t["code"] in ("U04-P35","J18-P35","J12D1-P35")}
    schedule = []
    for n,pairs in q.schedules(data[0]["time"]):
        opts = dict(clock=clock,**q.settings("main"),schedule=q.Schedule(pairs,labels))
        r,b = j.base.run(*data,"J18-P35",q.TICK_START,q.FINAL,book_type=OriginalSize,**opts)
        schedule.append(dict(sample=n,original_fixed=archived["U04-P35",n]["net"],
                  original_adaptive=r["net"],capped_fixed=archived["J12D1-P35",n]["net"],
                  capped_adaptive=archived["J18-P35",n]["net"]))
    j.require(len(schedule)==64,"Missing timings")
    j.f.pace.save("delay",schedule,DOC)
    for k in list(schedule[0])[1:]:
        net = [float(r[k])for r in schedule]
        print(k,median(net),sum(x>0 for x in net))
    idx = {k:{t["opened"]:t for t in g}for k,g in tr.items()}
    a,d = idx["original_fixed"],idx["capped_adaptive"]
    matches = []
    for m in sorted(a.keys()&d.keys()):
        x,y = a[m],d[m]
        if any(x[k]!=y[k]for k in ("side","entry","exit","closed","kind","original_sl","tp")):
            continue
        matches.append(dict(opened=j.stamp(m),closed=j.stamp(x["closed"]),side=x["side"],
            entry=x["entry"],exit=x["exit"],u04_lots=x["lots"],j18_lots=y["lots"],
            u04_net=round(x["usd"],6),j18_net=round(y["usd"],6)))
    j.f.pace.save("comparison",rows,DOC)
    j.f.pace.save("identical-moves",matches,DOC)
    for t in rows:
        print(*t.values())


if __name__=="__main__":
    main()
