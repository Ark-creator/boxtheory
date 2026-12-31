"""Paired XAUUSD-STDc future quote scenarios. Offline replay only."""
from collections import Counter
from statistics import median
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_execution_data import frames
from m1_lab import DAY, FINAL, ROOT, TICK_START, QuoteClock, engine, history, label, require, stamp
from m1_dispatch_rules import DispatchBook
from m1_pace import PaceBook, S06, s, save

DOC = ROOT / "docs/research/m1-scenarios-mt5-2026-12-27/quotes"
SEED = 20261227
CASES = (("S06", "E0"), ("P12", "E0"), ("S06", "E3"), ("P12", "E3"))
START = label("2026-12-28")
SESSIONS = tuple(t for t in range(START, START+70*DAY, DAY)
                 if (t//DAY+3)%7 < 5 and t != label("2027-01-01"))[:42]


class Account(PaceBook, DispatchBook):
    """Keep PaceBook's loss handling and DispatchBook's quote-refresh settings."""


def draws(days, sessions=SESSIONS):
    """Paired paths. Keep weekdays matched and never wrap a source block."""
    rng = np.random.default_rng(SEED)
    for k in (1, 3):
        for j in range(12):
            picks = []
            while len(picks) < len(sessions):
                size = min(len(sessions)-len(picks), k)
                # Break at a holiday if consecutive weekdays do not match.
                while size:
                    idx = [i for i in range(len(days)-size+1)
                           if all((days[i+z]-sessions[len(picks)+z])%(7*DAY)==0
                                  for z in range(size))]
                    if idx:
                        break
                    size -= 1
                require(size>0, "Cannot match quote weekday")
                start = int(rng.choice(idx))
                picks.extend(range(start, start+size))
            yield f"B{k}-{j+1:02d}", picks


class Tape:
    """Expand just timestamps, translating bids and asks only when needed."""
    def __init__(self, parts):
        self.ends = np.cumsum([len(x[0]) for x in parts])
        self.ms = np.empty(self.ends[-1], dtype=np.int64)
        self.parts = parts
        self.cache = {}
        lo = 0
        for (source, delta_t, _), hi in zip(parts, self.ends):
            self.ms[lo:hi] = source["time_msc"] + delta_t*1000
            lo = hi
        require(np.all(self.ms[1:]>self.ms[:-1]), "Duplicate or unsorted quotes")

    def __getitem__(self, key):
        if key == "time_msc":
            return self.ms
        lo, hi = int(key.start), int(key.stop)
        if (lo, hi) not in self.cache:
            j = int(self.ends.searchsorted(lo, side="right"))
            require(lo<hi<=self.ends[j], "Minute outside quote day")
            offset = int(self.ends[j-1]) if j else 0
            quotes, _, shift = self.parts[j]
            chunk = quotes[lo-offset:hi-offset]
            self.cache[lo, hi] = dict(time_msc=self.ms[lo:hi],
                bid=np.round(chunk["bid"]+shift,2), ask=np.round(chunk["ask"]+shift,2))
        return self.cache[lo, hi]


def build(m, quotes, days, draws, sessions, warm_end):
    """Propagate each recorded opening gap relative to the preceding mock close."""
    prior = m[(m["time"]>=warm_end-35*DAY) & (m["time"]<warm_end)]
    series, parts = [prior], []
    for dest, x in zip(sessions, draws, strict=True):
        src = days[x]
        i, j = np.searchsorted(m["time"], [src, src+DAY])
        shift = round(float(series[-1]["close"][-1]-m["close"][i-1]),2)
        segment = m[i:j].copy()
        segment["time"] += dest-src
        for field in ("open","high","low","close"):
            segment[field] = np.round(segment[field]+shift,2)
        require(segment["low"].min()>0, "Non-positive simulated price")
        series.append(segment)
        parts.append((quotes[x], dest-src, shift))
    candles = frames(np.concatenate(series), sessions[0])
    return candles, QuoteClock(Tape(parts))


def signals(candles, until):
    study = engine(candles, until)
    data = s.features(study, {"L21":s.old.inputs(study)[0]["L21"]})["L21"]
    return study.f.m, data


def replay(path, m, data, clock, start, stop, code, policy, cost, *, pre=150, extra=0):
    case, plan, hot, strong, atr = data
    book = Account(code,case,S06,hot,strong,atr,clock=clock,policy=policy,pre=pre,
                   wire=250, cost=cost, extra=extra)
    r = s.replay(book, m, plan, start, stop, ticks=clock.tape)
    tr = book.ledger
    require(not book.active and len(tr)==sum(q["status"]=="filled" for q in book.requests)
            and not any(q["status"]=="submitted" for q in book.requests)
            and abs(sum(t["usd"] for t in tr)-r["net_usd"])<1e-5
            and max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10
            and r["max_stop_budget_pct"]<=2.000001
            and book.initial==1000 and book.leverage==500 and book.peak_open<=10
            and all(t["portfolio_pct"]<=3.000001 and t["projected_day_pct"]>=-3.000001
                    and t["opened"]//DAY==t["closed"]//DAY
                    and 0<t["planned"]<=t["tier"]*t["basis"]/100+1e-7 for t in tr),
            "Trade, ledger, or risk check failed")
    return dict(path=path, code=code, policy=policy, cost=cost, sessions=r["days"],
                trades=len(tr), buys=r["buy"]["n"], sells=r["sell"]["n"],
                end_usd=r["balance"], net_usd=r["net_usd"], max_dd_pct=r["equity_drawdown_pct"],
                peak_closed_usd=round(book.closed_peak,6), touched_4x=book.closed_peak>=4000.,
                finished_4x=book.balance>=4000., cost_usd=round(sum(t["friction"] for t in tr),6))


def run(m, quotes, days, name, picks, sessions, warm_end, costs):
    candles, clock = build(m, quotes, days, picks, sessions, warm_end)
    rows = []
    full, data = signals(candles, sessions[-1]+DAY)
    for horizon in ([21,42] if len(sessions)==42 else [len(sessions)]):
        stop = sessions[horizon-1]+DAY
        if horizon==21:
            prefix, sub = signals(candles, stop)
            require(sub[1]=={i:t for i,t in data[1].items() if i<len(prefix)}
                    and all(sub[i]=={v for v in data[i] if v<stop} for i in (2,3)),
                    "Future quotes affected earlier signals")
        for cost in costs:
            for code, policy in CASES:
                r = replay(name, full, data, clock, sessions[0], stop, code, policy, cost)
                require(r["sessions"]==horizon, "Incomplete quote history")
                rows.append(r)
    return rows


def summarize(rows):
    table = []
    for sessions in (21,42):
        for cost in (1,2):
            for code, policy in CASES:
                group = [x for x in rows if (x["code"],x["policy"],x["cost"],x["sessions"])
                         ==(code,policy,cost,sessions)]
                end = [x["end_usd"] for x in group]
                require(len(group)==24, "Missing quote scenarios")
                table.append(dict(code=code, policy=policy, sessions=sessions, cost=cost,
                    paths=len(group), positive=sum(v>1000 for v in end), flat=end.count(1000),
                    negative=sum(v<1000 for v in end), worst=min(end), median=round(median(end),6),
                    best=max(end), worst_dd_pct=max(x["max_dd_pct"] for x in group),
                    median_trades=median(x["trades"] for x in group),
                    touched_4x=sum(x["touched_4x"] for x in group),
                    finished_4x=sum(x["finished_4x"] for x in group)))
    return table


def source():
    bars,tape,coverage,_ = history()
    m = bars["M1"]
    days = [label(x["date"]) for x in coverage]
    require(len(days)==15 and len(tape)==6416280, "Input archive mismatch")
    quotes = [tape[i:j] for d in days for i,j in [np.searchsorted(
              tape["time_msc"],[d*1000,(d+DAY)*1000])]]
    return m, quotes, days


def main():
    m, quotes, days = source()
    ref = run(m, quotes, days, "archive", list(range(15)), days, TICK_START, [1,2])
    expected = {("S06","E0"):(17,-46.8223,-53.486), ("S06","E3"):(14,-28.1498,-35.0729),
                ("P12","E0"):(17,-37.8111,-45.3688)}
    for r in ref:
        if (r["code"],r["policy"]) in expected:
            target = expected[r["code"],r["policy"]]
            require(abs(r["net_usd"]-target[r["cost"]])<1e-5 and
                    (r["cost"]==2 or r["trades"]==target[0]), "Control changed")
        print(r,flush=True)
    save("controls", ref, DOC)
    rows, orders = [], []
    for name, picks in draws(days):
        orders.extend(dict(path=name,session=j+1,date=stamp(dest)[:10],
                      source_date=stamp(days[idx])[:10]) for j,(dest,idx)
                      in enumerate(zip(SESSIONS,picks)))
        rows.extend(run(m, quotes, days, name, picks, SESSIONS, FINAL, (1,2)))
        print(name, len(rows), flush=True)
    require(len({tuple(t["source_date"] for t in orders if t["path"]==key)
                 for key in set(x["path"] for x in orders)})==24, "Repeated path")
    save("schedule", orders, DOC)
    save("paths", rows, DOC)
    table = summarize(rows)
    save("summary", table, DOC)
    for r in table:
        print(r, flush=True)


if __name__=="__main__":
    main()
