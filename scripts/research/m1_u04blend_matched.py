"""Account for the change from capped U04 using matched entry decisions."""
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend import read,save,chosen,stamp,run,require,prepare
from m1_u04blend_history import periods,sim
import m1_u04blend_quotes as q


def compare(phase,books,ref,detail,summary):
    cap = chosen()+"D1"
    def keyed(model):
        tr = books[model].ledger
        index = {(t["opened"],t["side"],t["kind"]): t for t in tr}
        require(len(index)==len(tr) and abs(sum(t['usd'] for t in tr)-ref[model])<1e-5,
                "Entry identity or ledger mismatch")
        return index
    old = keyed(cap)
    for name in (chosen(),"J17"):
        current = keyed(name)
        rows = []
        for key in sorted(old.keys() | current.keys()):
            a,b = old.get(key),current.get(key)
            shared = a is not None and b is not None
            if shared:
                require(all(abs(a[k]-b[k])<1.e-6 for k in ("entry","original_sl","tp")),
                        "Different initial bracket")
            x,y = (a["usd"] if a else 0.),(b["usd"] if b else 0.)
            # Revalue the original exits with the adaptive lot size first.
            size = (b["lots"]/a["lots"]-1.)*x if shared else 0.
            fill = (y-x-size) if shared else 0.
            r = dict(phase=phase,model=name,opened=stamp(key[0]),side=key[1],kind=key[2],
                group="shared" if shared else "cap_only" if a else "adaptive_only",
                branch=b["branch"] if b else "",cap_lots=a["lots"] if a else 0.,
                new_lots=b["lots"] if b else 0.,cap_net=x,new_net=y,
                size_change=size,exit_change=fill,entry_set_change=0. if shared else y-x,
                difference=y-x)
            rows.append(r)
        require(abs(sum(r["difference"]for r in rows)-ref[name]+ref[cap])<1.e-5,"Net change")
        detail.extend(rows)
        groups = defaultdict(list)
        for r in rows:
            groups["all"].append(r)
            groups[r["group"]].append(r)
        for label,g in groups.items():
            vals = {k:round(sum(r[k]for r in g),6) for k in ("cap_net","new_net","size_change",
                     "exit_change","entry_set_change","difference")}
            require(abs(sum(vals[k]for k in ("size_change","exit_change","entry_set_change"))-
                        vals["difference"])<1.e-5,"Attribution")
            summary.append(dict(phase=phase,model=name,group=label,entries=len(g),**vals))


def main():
    require(chosen()=="J12","Follow-up study")
    models = ("J12D1","J12","J17")
    detail,summary = [],[]
    sim.init()
    for phase,data,a,z in periods():
        cost = "stress" if phase=="stress" else "base"
        ref = {r["model"]:float(r["net"])for r in read("followup-history") if r["phase"]==phase}
        books = {m:run(*data,m+"-P35",a,z,**sim.COSTS[cost])[1]for m in models}
        compare(phase,books,ref,detail,summary)
    raw = q.source()
    bars,clock = q.build(*raw,range(len(raw[2])),raw[2],q.TICK_START)
    data = prepare(q.engine(bars,q.FINAL))
    books = {}
    for m in models:
        tag = dict(scenario="main",sample="",code=m+"-P35")
        _,books[m] = q.trial((data,clock),tag,q.TICK_START,q.FINAL,[],q.settings("main"))
    ref = {r["model"]:float(r["net"])for r in read("followup-quotes") if r["scenario"]=="main"}
    compare("quotes",books,ref,detail,summary)
    save("matched-entries",[{k:round(v,8) if isinstance(v,float) else v for k,v in t.items()} for t in detail])
    save("profit-change",summary)


if __name__=="__main__":
    main()
