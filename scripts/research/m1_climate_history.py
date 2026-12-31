"""Replay historical MT5 candles with a separate price archive and cost stresses."""
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_execution_2025 as past
from m1_history_extension import load_extension
from m1_climate import prepare, run, save, CODES, pace, require, DAY
from m1_lab import EXT_START, EXT_END, JULY, COSTS, engine, stamp


def history():
    older = past.history(np.load(past.CACHE,allow_pickle=False))[0]
    yield "older",prepare(older),past.START,past.END,{}
    bars = load_extension()[0]
    m,data = prepare(engine(bars,EXT_END))
    early,prior = prepare(engine(bars,JULY))
    for code in CODES:
        args,plan,info = data[code]
        require(prior[code][1]=={i:p for i,p in plan.items() if i<len(early)} and
                prior[code][2]=={i:p for i,p in info.items() if i<JULY} and
                all(prior[code][0][j]=={i for i in args[j] if i<JULY} for j in (2,3)),
                "Signals depend on later prices")
    for phase,opts in (*COSTS,("late",{})):
        yield phase,(m,data),JULY if phase=="late" else EXT_START,EXT_END,opts


def main():
    refs = {(t["code"],t["phase"]):t for t in pace.read("candles",pace.DOC)}
    rows,tickets,breakdown,skips = [],[],[],[]
    for phase,(m,data),a,z,opts in history():
        for code in CODES:
            row,b = run(m,data,code,a,z,**opts)
            if code in ("S06","P12","P12E3"):
                ref = refs[code[:3],phase]
                require(abs(row["balance"]-float(ref["balance"]))<1e-5 and
                        row["trades"]==int(ref["closed"]) and
                        abs(row["dd_pct"]-float(ref["equity_drawdown_pct"]))<1e-5,
                        f"Reference {phase} {code}")
            rows.append(dict(phase=phase,**row))
            if phase=="base":
                by = defaultdict(list)
                for t in b.ledger:
                    rec = dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"]),
                               cut_at=stamp(t["cut_at"]) if t["cut_at"] else None)
                    tickets.append(dict(code=code,**rec))
                    by[t["kind"],t["regime"]].append(t)
                for (kind,regime),ts in sorted(by.items()):
                    breakdown.append(dict(code=code,kind=kind,regime=regime,trades=len(ts),
                        buys=sum(t["side"]>0 for t in ts),wins=sum(t["usd"]>0 for t in ts),
                        partials=sum(t["partial_lots"]>0 for t in ts),
                        net=round(sum(t["usd"] for t in ts),6)))
                for k,v in sorted(b.skips.items()):
                    skips.append(dict(code=code,reason=k,count=v))
                print(code,row["net"],row["dd_pct"],row["trades"],flush=True)
        print(phase,flush=True)
    for file,records in (("candles",rows),("trades",tickets),("by-entry",breakdown),("skips",skips)):
        save(file,records)


if __name__=="__main__":
    main()
