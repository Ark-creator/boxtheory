"""Compare the two entry branches and trail policies on the same 48 quote paths."""
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_hybrid_quotes as q
from m1_hybrid import chosen,require,save,read,run,prepare


def main():
    raw = q.source()
    h = chosen()
    models = (h,*(h+"D"+str(i) for i in range(1,5)))
    out = []
    for i,block,picks in q.draws(raw[2]):
        bars,clock = q.build(*raw,picks,q.SESSIONS,q.FINAL)
        data = prepare(q.engine(bars,q.END))
        for mode in ("main","jitter"):
            opts = q.settings("main")
            if mode=="jitter":
                opts["schedule"] = q.timing(i,data[0]["time"])
            for name in models:
                t,b = run(*data,name+"-P35",q.START,q.END,clock=clock,**opts)
                one = sum(x["usd"]for x in b.ledger if x["closed"]<q.CUT)
                require(t["peak_gross"]<=6.000001 and t["sessions"]==42 and
                        abs(sum(x["usd"]for x in b.ledger)-t["net"])<1e-5,"Account")
                out.append(dict(path=i,scenario=mode,**t,first_net=round(one,6),
                         second_net=round(t["net"]-one,6)))
        if i%12==0:
            print(i,flush=True)
    require(len(out)==480,"Missing matched paths")
    save("diagnostic-quotes",out)


def summarize():
    h = chosen()
    out = read("diagnostic-quotes")
    refs = {(t["path"],t["scenario"]):t for t in read("quotes/paths") if t["code"]==h+"-P35"}
    for t in out:
        if t["code"]==h+"-P35":
            old = refs.pop((t["path"],t["scenario"]))
            require(all(t[k]==old[k] for k in ("net","dd_pct","trades")),"Quote control")
    require(not refs,"Missing controls")
    table = []
    for c in sorted({r["code"]for r in out}):
        for mode in ("main","jitter"):
            g = [r for r in out if r["code"]==c and r["scenario"]==mode]
            table.append(dict(code=c,scenario=mode,runs=len(g),profitable=sum(float(x["net"])>0 for x in g),
                        consistent=sum(min(float(x["first_net"]),float(x["second_net"]))>0 for x in g),
                        median=round(median(float(x["net"])for x in g),6),
                        median_dd=round(median(float(x["dd_pct"])for x in g),6)))
    save("diagnostic-quote-summary",table)


if __name__=="__main__":
    if "--check" in sys.argv:
        summarize()
    else:
        main()
