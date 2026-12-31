"""Matched rule removals on the original recorded tape. No further selection."""
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

import m1_u04shield_quotes as q
from m1_u04shield import chosen,prepare,save,read,stamp,require


def main():
    code = chosen()
    raw = q.source()
    bars,clock = q.build(*raw,range(len(raw[2])),raw[2],q.TICK_START)
    data = prepare(q.engine(bars,q.FINAL))
    labels = {int(t):stamp(t)for t in data[0]["time"]}
    rows,table = [],[]
    opts = q.settings("main")
    cases = [("main","",opts)]+[("jitter",str(n),dict(**opts,schedule=q.Schedule(pairs,labels)))
        for n,pairs in q.schedules(data[0]["time"])]
    refs = {(r["scenario"],r["sample"]):r for name in ("quotes/fixed","quotes/delay")
        for r in read(name) if r["code"]==code+"-P35" and r["scenario"] in ("main","jitter")}
    for suffix in ("","D1","D2","D3","D4"):
        name = code+suffix+"-P35"
        for scenario,n,options in cases:
            tag = dict(scenario=scenario,sample=n,code=name)
            t,_ = q.trial((data,clock),tag,q.TICK_START,q.FINAL,[],options)
            if not suffix:
                ref = refs.pop((scenario,n))
                require(all(float(ref[k])==t[k]for k in ("net","dd_pct","trades")),"Changed control")
            rows.append(t)
        g = [t for t in rows if t["code"]==name]
        base = g[0]
        delay = g[1:]
        table.append(dict(code=name,trades=base["trades"],net=base["net"],dd=base["dd_pct"],
             positive=sum(t["net"]>0 for t in delay),delay_median=round(median(t["net"]for t in delay),6),
             worst_delay=min(t["net"]for t in delay),best_delay=max(t["net"]for t in delay)))
    require(not refs and len(rows)==325,"Schedule coverage")
    save("diagnostic-quotes",rows)
    save("diagnostic-quote-summary",table)


if __name__=="__main__":
    main()
