"""Match 3.5% diagnostics to the frozen model's 48 resampled quote paths."""
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04adaptive_quotes as q
from m1_u04adaptive import chosen,require,save,read,run,prepare
from m1_t01a_control import U04Capped


def main():
    raw = q.source()
    v = chosen()
    models = (v,v+"D3",v+"D6","U04x6")
    ref = {(int(t["path"]),t["scenario"]):t for t in read("quotes/paths") if t["code"]==v+"-P35"}
    out = []
    for i,block,picks in q.draws(raw[2]):
        bars,clock = q.build(*raw,picks,q.SESSIONS,q.FINAL)
        data = prepare(q.engine(bars,q.END))
        for mode in ("main","jitter"):
            opts = q.settings("main")
            if mode=="jitter":
                opts["schedule"] = q.timing(i,data[0]["time"])
            for model in models:
                if model=="U04x6":
                    from m1_exposure4 import run as baseline
                    t,b = baseline(*data,"U04-P35",q.START,q.END,book_type=U04Capped,clock=clock,**opts)
                else:
                    t,b = run(*data,model+"-P35",q.START,q.END,clock=clock,**opts)
                if model==v:
                    key = ref.pop((i,mode))
                    require(all(t[k]==float(key[k])for k in ("net","dd_pct","trades")),"Changed control")
                first = sum(x["usd"]for x in b.ledger if x["closed"]<q.CUT)
                require(t["peak_gross"]<=6.000001 and t["sessions"]==42 and
                        abs(sum(x["usd"]for x in b.ledger)-t["net"])<1.e-5,"Account")
                out.append(dict(path=i,scenario=mode,code=model+"-P35",trades=t["trades"],
                         net=t["net"],dd_pct=t["dd_pct"],first_net=round(first,6),
                         second_net=round(t["net"]-first,6)))
    require(len(out)==384 and not ref,"Missing matched paths")
    save("diagnostic-quotes",out)
    for model in models:
        for mode in ("main","jitter"):
            group = [r for r in out if r["code"]==model+"-P35" and r["scenario"]==mode]
            print(model,mode,sum(x["net"]>0 for x in group),median(x["net"]for x in group),
                  median(x["dd_pct"] for x in group))


if __name__=="__main__":
    main()
