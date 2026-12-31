"""Exploratory follow-up. Once only, re-evaluate a changed quote while flat."""
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_entry import (CASES, WF, DOC, read, require, history, QuoteClock, FINAL, TICK_START,
                      END, engine, inputs, apply_schedule, AddBook, replay, save, ledger_entries)


class RefreshBook(AddBook):
    """Keep the original bid/ask and safety checks on both attempts."""
    def select(self,minute,plan,close,bid,ask,times,first):
        q,status = super().select(minute,plan,close,bid,ask,times,first)
        if status!="quote_changed" or self.active:
            return q,status
        original = self.requests[-1]
        check = minute*1000+original["send_ms"]
        j = int(times.searchsorted(check,side="right"))-1
        require(j>=0 and int(times[j])<=check and check-int(times[j])<=self.pre,
                "No fresh quote for reevaluation")
        # The first check is now complete. Use the quote visible then, bill the
        # entire second check, and preserve all subsequent tick timestamps.
        observed = times[j:].copy()
        observed[0] = check
        count = len(self.requests)
        next_q,reason = super().select(minute,plan,close,bid[j:],ask[j:],observed,0)
        if len(self.requests)>count:
            new = self.requests[-1]
            require(new["decision_ms"]==original["send_ms"] and new["send_ms"]==new["decision_ms"]+self.pre,
                    "Missing second check")
        return (None if next_q is None else j+next_q),reason


def main():
    schedule = {r["month"]:r["test"] for r in read("choices",DOC) if r["selected"]=="True"}
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Quote archive")
    study = engine(bars,FINAL)
    plans,hot = inputs(study)
    plans[WF.name] = apply_schedule(study.f.m,plans,schedule)
    factory = partial(RefreshBook,hot=hot,clock=QuoteClock(tape),pre=150,transport=250)
    original = {(r["test"],r["phase"]):r for r in read("ticks",DOC) if r["timing"]=="both"}
    rows,orders,trades = [],[],[]
    for c in CASES:
        for phase,start,end in (("prior",TICK_START,END),("recent",END,FINAL),("all",TICK_START,FINAL)):
            r,b = replay(c,study,plans,factory,phase,start,end,offset=0,ticks=tape)
            old = original[c.name,phase]
            seen,duplicates,filled = {},0,0
            for x in b.requests:
                require(x["planned_pct"]<=.5000001 and x["status"]!="submitted","Invalid request")
                if phase=="all":
                    orders.append(dict(test=c.name,attempt=1+int(x["minute"] in seen),**x))
                if x["minute"] in seen:
                    prev = seen[x["minute"]]
                    require(prev["status"]=="quote_changed" and not x["added"] and
                            prev["send_ms"]==x["decision_ms"],"Invalid retry")
                    duplicates+=1
                    filled+=int(x["status"]=="filled")
                seen[x["minute"]]=x
            require(sum(x["status"]=="filled" for x in b.requests)==r["closed"],"Unresolved refresh")
            rows.append(dict(**r,previous_net=old["net_usd"],previous_closed=old["closed"],
                             prepared_again=duplicates,filled_again=filled))
            if phase=="all":
                trades.extend(ledger_entries(c,b))
    save("refresh",rows)
    save("refresh-requests",orders)
    save("refresh-trades",trades)


if __name__=="__main__":
    main()
