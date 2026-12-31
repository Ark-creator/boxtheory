"""Diagnostics run after the 30 fixed tests. Do not use them for selection."""
import sys
from collections import Counter
from functools import partial
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_lab import (DOC,DAY,EXT_START,EXT_END,FINAL,TICK_START,JULY,END,NOV,MODELS,
                    LabBook,QuoteClock,assert_control,compose,engine,history,label,
                    measure,read,require,save,stamp)


def compare(ledger,scope):
    e,l = [{(r["opened"],r["side"]):float(r["usd"]) for r in ledger
            if r["test"]==name and r.get("offset_ms","0")=="0"} for name in ("E06","L21")]
    change = Counter()
    items = []
    for k in sorted(e.keys()|l.keys()):
        amount = l.get(k,0.)-e.get(k,0.)
        change[k[0][:10]] += amount
        items.append(dict(sample=scope,opened=k[0],side=k[1],classification="matched" if k in e and k in l
                          else "new" if k in l else "removed",E06=round(e.get(k,0.),6),
                          L21=round(l.get(k,0.),6),delta=round(amount,6)))
    require(abs(sum(change.values())-sum(l.values())+sum(e.values()))<1e-6,"P&L attribution")
    return items,change


def main():
    candles,change = compare(read("trades"),"candles")
    ticks,daily_ticks = compare(read("tick-trades"),"ticks")
    save("match-L21-E06",candles+ticks)
    rows = [dict(sample=kind,day=day,delta=round(amount,6)) for kind,values in
            (("candles",change),("ticks",daily_ticks)) for day,amount in sorted(values.items())]
    save("daily-difference",rows)
    excluded = [label(day)//DAY for day,_ in change.most_common(2)]
    print("Largest positive days",change.most_common(2),flush=True)
    bars,tape,_,_ = history()
    study = engine(bars,FINAL)
    plans,hot = compose(study)
    base = {(r["test"],r["phase"]):r for r in read("candles")}
    actual = {(r["test"],r["phase"]):r for r in read("ticks")
              if r["delay_ms"]=="0" and r["cost_multiplier"]=="1"}
    impact,paired = [],[]
    for case in MODELS:
        if case.name not in ("L21","E06","L06","L28"):
            continue
        if case.name in ("L21","E06"):
            factory = partial(LabBook,hot=hot)
            first,_ = measure(case,study,plans,factory,"base",EXT_START,EXT_END)
            assert_control(first,base[case.name,"base"])
            impact.append(first)
            trimmed = {case.name:{i:p for i,p in plans[case.name].items()
                                  if study.f.m["time"][i]//DAY not in excluded}}
            second,_ = measure(case,study,trimmed,factory,"omit_both",EXT_START,EXT_END)
            impact.append(second)
            print(case.name,"without two days",second["net_usd"],second["equity_drawdown_pct"])
        for phase,a,b in (("prior",TICK_START,END),("recent",END,FINAL),("all",TICK_START,FINAL)):
            r,_ = measure(case,study,plans,partial(LabBook,hot=hot),phase,a,b)
            q = actual[case.name,phase]
            paired.append(dict(test=case.name,phase=phase,candle_trades=r["closed"],
                               candle_net=r["net_usd"],tick_trades=q["closed"],tick_net=q["net_usd"],
                               delta=round(float(q["net_usd"])-r["net_usd"],6)))
    save("concentration",impact)
    save("matched-dates",paired)


if __name__=="__main__":
    main()
